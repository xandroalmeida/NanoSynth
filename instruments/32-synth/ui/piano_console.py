from __future__ import annotations

import math
import sys
from typing import Final

import serial
from serial.tools import list_ports
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal, QObject
from PySide6.QtGui import (
    QColor,
    QCloseEvent,
    QFocusEvent,
    QFont,
    QKeyEvent,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDial,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)


BAUD_RATE: Final = 115200
SERIAL_RESET_MS: Final = 1600
FIRST_MIDI_NOTE: Final = 48
LAST_MIDI_NOTE: Final = 84
BLACK_PITCH_CLASSES: Final = {1, 3, 6, 8, 10}

COMPUTER_KEY_MAP: Final = {
    "z": 48,
    "s": 49,
    "x": 50,
    "d": 51,
    "c": 52,
    "v": 53,
    "g": 54,
    "b": 55,
    "h": 56,
    "n": 57,
    "j": 58,
    "m": 59,
    ",": 60,
    "l": 61,
    ".": 62,
    ";": 63,
    "/": 64,
    "q": 60,
    "2": 61,
    "w": 62,
    "3": 63,
    "e": 64,
    "r": 65,
    "5": 66,
    "t": 67,
    "6": 68,
    "y": 69,
    "7": 70,
    "u": 71,
    "i": 72,
    "9": 73,
    "o": 74,
    "0": 75,
    "p": 76,
    "[": 77,
}


class SerialBridge(QObject):
    connection_changed = Signal(bool, str)
    line_received = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.port: serial.Serial | None = None
        self.ready = False
        self._rx_text = ""
        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(15)
        self._poll_timer.timeout.connect(self._poll)

    @property
    def connected(self) -> bool:
        return self.port is not None and self.port.is_open

    def connect_port(self, device: str) -> None:
        self.disconnect(silent=True)
        try:
            self.port = serial.Serial(
                device,
                BAUD_RATE,
                timeout=0,
                write_timeout=0.15,
            )
        except serial.SerialException as error:
            self.port = None
            self.connection_changed.emit(False, f"Falha: {error}")
            return

        self.ready = False
        self._rx_text = ""
        self._poll_timer.start()
        self.connection_changed.emit(True, "REINICIANDO")
        QTimer.singleShot(SERIAL_RESET_MS, self._synchronize)

    def _synchronize(self) -> None:
        if not self.connected:
            return
        try:
            assert self.port is not None
            self.port.reset_input_buffer()
            self.send("LIVE")
            self.send("SUSTAIN 0")
            self.send("PANIC")
            self.send("PING")
        except serial.SerialException as error:
            self._fail(error)
            return
        self.ready = True
        self.connection_changed.emit(True, "AO VIVO")

    def send(self, command: str) -> None:
        if not self.connected:
            return
        assert self.port is not None
        try:
            self.port.write(f"{command}\n".encode("ascii"))
        except (serial.SerialException, serial.SerialTimeoutException) as error:
            self._fail(error)

    def disconnect(self, silent: bool = False) -> None:
        if self.connected:
            try:
                assert self.port is not None
                self.port.write(b"PANIC\n")
                self.port.close()
            except (serial.SerialException, serial.SerialTimeoutException):
                pass
        self._poll_timer.stop()
        self.port = None
        self.ready = False
        self._rx_text = ""
        if not silent:
            self.connection_changed.emit(False, "DESCONECTADO")

    def _poll(self) -> None:
        if not self.connected:
            return
        try:
            assert self.port is not None
            waiting = self.port.in_waiting
            if waiting == 0:
                return
            self._rx_text += self.port.read(waiting).decode("ascii", errors="replace")
            while "\n" in self._rx_text:
                line, self._rx_text = self._rx_text.split("\n", 1)
                line = line.strip()
                if line:
                    self.line_received.emit(line)
        except serial.SerialException as error:
            self._fail(error)

    def _fail(self, error: Exception) -> None:
        if self.port is not None:
            try:
                self.port.close()
            except serial.SerialException:
                pass
        self._poll_timer.stop()
        self.port = None
        self.ready = False
        self.connection_changed.emit(False, f"ERRO: {error}")


class StatusLamp(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setFixedSize(24, 24)
        self._active = False

    def set_active(self, active: bool) -> None:
        self._active = active
        self.update()

    def paintEvent(self, event: object) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#17120d"), 2))
        glow = QRadialGradient(12, 10, 12)
        if self._active:
            glow.setColorAt(0.0, QColor("#e8ffb2"))
            glow.setColorAt(0.35, QColor("#8bd33c"))
            glow.setColorAt(1.0, QColor("#26440d"))
        else:
            glow.setColorAt(0.0, QColor("#76433c"))
            glow.setColorAt(1.0, QColor("#321713"))
        painter.setBrush(glow)
        painter.drawEllipse(QRectF(3, 3, 18, 18))


class VelocityKnob(QDial):
    def __init__(self) -> None:
        super().__init__()
        self.setRange(30, 127)
        self.setValue(96)
        self.setFixedSize(112, 112)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def paintEvent(self, event: object) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        center = QPointF(self.width() / 2, self.height() / 2)

        painter.setPen(QPen(QColor("#26170f"), 2))
        painter.setBrush(QColor("#0e0c0a"))
        painter.drawEllipse(center, 42, 42)

        metal = QRadialGradient(center, 38)
        metal.setColorAt(0.0, QColor("#8c8377"))
        metal.setColorAt(0.55, QColor("#393530"))
        metal.setColorAt(1.0, QColor("#171513"))
        painter.setPen(QPen(QColor("#b49b67"), 2))
        painter.setBrush(metal)
        painter.drawEllipse(center, 35, 35)

        for index in range(11):
            angle = math.radians(225 - index * 27)
            inner = QPointF(center.x() + math.cos(angle) * 43,
                            center.y() - math.sin(angle) * 43)
            outer = QPointF(center.x() + math.cos(angle) * 48,
                            center.y() - math.sin(angle) * 48)
            painter.setPen(QPen(QColor("#cbb884"), 2))
            painter.drawLine(inner, outer)

        normalized = (self.value() - self.minimum()) / (
            self.maximum() - self.minimum()
        )
        angle = math.radians(225 - normalized * 270)
        tip = QPointF(center.x() + math.cos(angle) * 27,
                      center.y() - math.sin(angle) * 27)
        painter.setPen(QPen(QColor("#f0d89a"), 4, Qt.PenStyle.SolidLine,
                            Qt.PenCapStyle.RoundCap))
        painter.drawLine(center, tip)

        painter.setPen(QColor("#f2e4bf"))
        painter.setFont(QFont("DejaVu Sans", 8, QFont.Weight.Bold))
        painter.drawText(QRectF(0, 83, self.width(), 24),
                         Qt.AlignmentFlag.AlignCenter,
                         f"VELOCITY  {self.value()}")


class PianoKeyboard(QWidget):
    note_on = Signal(int)
    note_off = Signal(int)
    sustain_changed = Signal(bool)

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(245)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Expanding)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.active_notes: set[int] = set()
        self.pressed_chars: set[str] = set()
        self.mouse_note: int | None = None

    def _key_rects(self) -> tuple[dict[int, QRectF], dict[int, QRectF]]:
        white_notes = [
            note for note in range(FIRST_MIDI_NOTE, LAST_MIDI_NOTE + 1)
            if note % 12 not in BLACK_PITCH_CLASSES
        ]
        white_width = self.width() / len(white_notes)
        white_rects = {
            note: QRectF(index * white_width, 0, white_width + 0.5, self.height())
            for index, note in enumerate(white_notes)
        }

        black_width = white_width * 0.62
        black_height = self.height() * 0.61
        black_rects: dict[int, QRectF] = {}
        for note in range(FIRST_MIDI_NOTE, LAST_MIDI_NOTE + 1):
            if note % 12 not in BLACK_PITCH_CLASSES:
                continue
            whites_before = sum(1 for white_note in white_notes if white_note < note)
            boundary = whites_before * white_width
            black_rects[note] = QRectF(
                boundary - black_width / 2,
                0,
                black_width,
                black_height,
            )
        return white_rects, black_rects

    def paintEvent(self, event: object) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        white_rects, black_rects = self._key_rects()

        painter.fillRect(self.rect(), QColor("#1a120d"))
        for note, rect in white_rects.items():
            gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            if note in self.active_notes:
                gradient.setColorAt(0.0, QColor("#d9b96b"))
                gradient.setColorAt(1.0, QColor("#fff0b0"))
            else:
                gradient.setColorAt(0.0, QColor("#fffdf2"))
                gradient.setColorAt(0.78, QColor("#e9e2ce"))
                gradient.setColorAt(1.0, QColor("#bcb39e"))
            painter.setBrush(gradient)
            painter.setPen(QPen(QColor("#564f43"), 1))
            painter.drawRoundedRect(rect.adjusted(1, 1, -1, -2), 2, 2)

            if note % 12 == 0:
                octave = note // 12 - 1
                painter.setPen(QColor("#796d59"))
                painter.setFont(QFont("DejaVu Sans", 8, QFont.Weight.Bold))
                painter.drawText(rect.adjusted(0, 0, 0, -10),
                                 Qt.AlignmentFlag.AlignBottom |
                                 Qt.AlignmentFlag.AlignHCenter,
                                 f"C{octave}")

        for note, rect in black_rects.items():
            shadow = rect.translated(2, 4)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(0, 0, 0, 110))
            painter.drawRoundedRect(shadow, 3, 3)

            gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            if note in self.active_notes:
                gradient.setColorAt(0.0, QColor("#826529"))
                gradient.setColorAt(1.0, QColor("#d8b25a"))
            else:
                gradient.setColorAt(0.0, QColor("#34302c"))
                gradient.setColorAt(0.72, QColor("#080706"))
                gradient.setColorAt(1.0, QColor("#3a3632"))
            painter.setBrush(gradient)
            painter.setPen(QPen(QColor("#050403"), 1))
            painter.drawRoundedRect(rect.adjusted(1, 0, -1, -2), 3, 3)

        painter.setPen(QPen(QColor("#b3904e"), 3))
        painter.drawLine(0, 1, self.width(), 1)

    def _note_at(self, point: QPointF) -> int | None:
        white_rects, black_rects = self._key_rects()
        for note, rect in black_rects.items():
            if rect.contains(point):
                return note
        for note, rect in white_rects.items():
            if rect.contains(point):
                return note
        return None

    def press_note(self, note: int) -> None:
        if note in self.active_notes or not self.isEnabled():
            return
        self.active_notes.add(note)
        self.note_on.emit(note)
        self.update()

    def release_note(self, note: int) -> None:
        if note not in self.active_notes:
            return
        self.active_notes.remove(note)
        self.note_off.emit(note)
        self.update()

    def release_all(self, emit: bool = True) -> None:
        notes = tuple(self.active_notes)
        self.active_notes.clear()
        self.pressed_chars.clear()
        self.mouse_note = None
        if emit:
            for note in notes:
                self.note_off.emit(note)
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self.setFocus()
        self.mouse_note = self._note_at(event.position())
        if self.mouse_note is not None:
            self.press_note(self.mouse_note)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.mouse_note is not None:
            self.release_note(self.mouse_note)
            self.mouse_note = None

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.isAutoRepeat():
            return
        if event.key() == Qt.Key.Key_Space:
            self.sustain_changed.emit(True)
            event.accept()
            return
        character = event.text().lower()
        note = COMPUTER_KEY_MAP.get(character)
        if note is not None:
            self.pressed_chars.add(character)
            self.press_note(note)
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        if event.isAutoRepeat():
            return
        if event.key() == Qt.Key.Key_Space:
            self.sustain_changed.emit(False)
            event.accept()
            return
        character = event.text().lower()
        note = COMPUTER_KEY_MAP.get(character)
        if note is not None and character in self.pressed_chars:
            self.pressed_chars.remove(character)
            self.release_note(note)
            event.accept()
            return
        super().keyReleaseEvent(event)

    def focusOutEvent(self, event: QFocusEvent) -> None:
        self.release_all()
        self.sustain_changed.emit(False)
        super().focusOutEvent(event)


class WoodPanel(QWidget):
    def paintEvent(self, event: object) -> None:
        del event
        painter = QPainter(self)
        wood = QLinearGradient(0, 0, 0, self.height())
        wood.setColorAt(0.0, QColor("#3b1d11"))
        wood.setColorAt(0.45, QColor("#6a3520"))
        wood.setColorAt(1.0, QColor("#2b150d"))
        painter.fillRect(self.rect(), wood)
        for y in range(5, self.height(), 9):
            offset = int(3 * math.sin(y * 0.08))
            painter.setPen(QPen(QColor(28, 10, 5, 42), 1))
            painter.drawLine(0, y + offset, self.width(), y - offset)
        painter.setPen(QPen(QColor("#b28a50"), 2))
        painter.drawRect(self.rect().adjusted(5, 5, -6, -6))


class PianoConsole(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.bridge = SerialBridge()
        self.setWindowTitle("Nano Concert — Piano Modal")
        self.setMinimumSize(1120, 650)

        panel = WoodPanel()
        self.setCentralWidget(panel)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(28, 22, 28, 28)
        layout.setSpacing(18)

        title_row = QHBoxLayout()
        title = QLabel("NANO  CONCERT")
        title.setObjectName("title")
        subtitle = QLabel("MODAL PIANO · ESP32")
        subtitle.setObjectName("subtitle")
        title_box = QVBoxLayout()
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        title_row.addLayout(title_box)
        title_row.addSpacerItem(QSpacerItem(20, 10, QSizePolicy.Policy.Expanding))
        self.lamp = StatusLamp()
        self.mode_label = QLabel("DESCONECTADO")
        self.mode_label.setObjectName("mode")
        title_row.addWidget(self.lamp)
        title_row.addWidget(self.mode_label)
        layout.addLayout(title_row)

        controls = QHBoxLayout()
        controls.setSpacing(12)
        self.port_combo = QComboBox()
        self.port_combo.setMinimumWidth(270)
        self.refresh_button = QPushButton("Atualizar")
        self.connect_button = QPushButton("Conectar")
        self.velocity_knob = VelocityKnob()
        self.sustain_button = QPushButton("SUSTAIN\nESPAÇO")
        self.sustain_button.setCheckable(True)
        self.sustain_button.setObjectName("pedal")
        self.demo_button = QPushButton("DEMO")
        self.demo_button.setObjectName("demo")
        self.panic_button = QPushButton("PANIC")
        self.panic_button.setObjectName("panic")

        controls.addWidget(QLabel("PORTA"))
        controls.addWidget(self.port_combo)
        controls.addWidget(self.refresh_button)
        controls.addWidget(self.connect_button)
        controls.addSpacerItem(QSpacerItem(16, 10, QSizePolicy.Policy.Expanding))
        controls.addWidget(self.velocity_knob)
        controls.addWidget(self.sustain_button)
        controls.addWidget(self.demo_button)
        controls.addWidget(self.panic_button)
        layout.addLayout(controls)

        hint = QLabel(
            "TOQUE COM O MOUSE OU COM AS FILEIRAS Z / Q  ·  "
            "SEGURE ESPAÇO PARA O PEDAL"
        )
        hint.setObjectName("hint")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hint)

        self.keyboard = PianoKeyboard()
        self.keyboard.setEnabled(False)
        layout.addWidget(self.keyboard, 1)

        self.status_label = QLabel("Selecione a porta serial da ESP32.")
        self.status_label.setObjectName("status")
        layout.addWidget(self.status_label)

        self._configure_style()
        self._connect_signals()
        self.refresh_ports()

    def _configure_style(self) -> None:
        self.setStyleSheet("""
            QWidget { color: #ead9b2; font-family: 'DejaVu Sans'; }
            QLabel#title { color: #f1d58d; font-size: 29px; font-weight: 800;
                         letter-spacing: 4px; }
            QLabel#subtitle { color: #ad9163; font-size: 11px;
                            letter-spacing: 3px; }
            QLabel#mode { color: #e6d5a9; font-weight: 700; font-size: 12px; }
            QLabel#hint { color: #bc9e70; font-size: 10px; letter-spacing: 2px; }
            QLabel#status { color: #d8c6a0; background: rgba(20, 10, 6, 150);
                           border: 1px solid #79532d; border-radius: 5px;
                           padding: 7px 12px; }
            QComboBox { color: #eadfca; background: #1c1814;
                        border: 2px inset #9b7542; border-radius: 5px;
                        padding: 8px 12px; }
            QComboBox QAbstractItemView { color: #eadfca; background: #24201b;
                                         selection-background-color: #7a4b28; }
            QPushButton { color: #ead9b2;
                          background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
                                      stop:0 #5e5549, stop:0.48 #342f29,
                                      stop:1 #181512);
                          border: 2px outset #9b855e; border-radius: 7px;
                          padding: 9px 16px; min-height: 26px; font-weight: 700; }
            QPushButton:pressed { border: 2px inset #9b855e;
                                  background: #1c1915; padding-top: 11px; }
            QPushButton:disabled { color: #796f61; border-color: #564b3d; }
            QPushButton#pedal:checked { color: #18200e; background: #a9d66e;
                                       border-color: #e5efb9; }
            QPushButton#demo { color: #f2d38b; }
            QPushButton#panic { color: #ffd8cc; border-color: #ad5540; }
        """)
        for control in (
            self.refresh_button,
            self.connect_button,
            self.sustain_button,
            self.demo_button,
            self.panic_button,
        ):
            control.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def _connect_signals(self) -> None:
        self.refresh_button.clicked.connect(self.refresh_ports)
        self.connect_button.clicked.connect(self.toggle_connection)
        self.demo_button.clicked.connect(self.start_demo)
        self.panic_button.clicked.connect(self.panic)
        self.sustain_button.toggled.connect(self.send_sustain)
        self.keyboard.note_on.connect(self.send_note_on)
        self.keyboard.note_off.connect(self.send_note_off)
        self.keyboard.sustain_changed.connect(self.keyboard_sustain)
        self.bridge.connection_changed.connect(self.connection_changed)
        self.bridge.line_received.connect(self.serial_line_received)

    def refresh_ports(self) -> None:
        previous = self.port_combo.currentData()
        self.port_combo.clear()
        ports = sorted(
            (
                port
                for port in list_ports.comports()
                if port.vid is not None and port.pid is not None
            ),
            key=lambda port: port.device,
        )
        for port in ports:
            usb_id = f"{port.vid:04X}:{port.pid:04X}"
            label = f"{port.device}  —  {port.description}  [{usb_id}]"
            self.port_combo.addItem(label, port.device)
        if previous is not None:
            index = self.port_combo.findData(previous)
            if index >= 0:
                self.port_combo.setCurrentIndex(index)
        if not ports:
            self.port_combo.addItem("Nenhuma placa USB conectada", None)

    def toggle_connection(self) -> None:
        if self.bridge.connected:
            self.keyboard.release_all(emit=False)
            self.bridge.disconnect()
            return
        device = self.port_combo.currentData()
        if device is None:
            self.status_label.setText("Conecte a ESP32 e atualize a lista de portas.")
            return
        self.bridge.connect_port(str(device))

    def connection_changed(self, connected: bool, state: str) -> None:
        self.lamp.set_active(connected and self.bridge.ready)
        self.mode_label.setText(state)
        self.connect_button.setText("Desconectar" if connected else "Conectar")
        self.keyboard.setEnabled(connected and self.bridge.ready)
        self.port_combo.setEnabled(not connected)
        self.refresh_button.setEnabled(not connected)
        if connected and self.bridge.ready:
            self.status_label.setText(
                "ESP32 sincronizada. O primeiro toque encerra a demo e entra ao vivo."
            )
            self.keyboard.setFocus()
        elif connected:
            self.status_label.setText(
                "A porta serial reiniciou a placa; aguardando 1,6 segundo…"
            )
        else:
            self.status_label.setText(state)

    def send_note_on(self, note: int) -> None:
        if self.bridge.ready:
            self.bridge.send(f"NOTE_ON {note} {self.velocity_knob.value()}")
            self.mode_label.setText("AO VIVO")

    def send_note_off(self, note: int) -> None:
        if self.bridge.ready:
            self.bridge.send(f"NOTE_OFF {note}")

    def send_sustain(self, enabled: bool) -> None:
        if self.bridge.ready:
            self.bridge.send(f"SUSTAIN {1 if enabled else 0}")

    def keyboard_sustain(self, enabled: bool) -> None:
        self.sustain_button.blockSignals(True)
        self.sustain_button.setChecked(enabled)
        self.sustain_button.blockSignals(False)
        self.send_sustain(enabled)

    def start_demo(self) -> None:
        if not self.bridge.ready:
            return
        self.keyboard.release_all(emit=False)
        self.bridge.send("DEMO")
        self.mode_label.setText("DEMO")
        self.status_label.setText("Composição interna tocando; pressione uma tecla para tocar ao vivo.")
        self.keyboard.setFocus()

    def panic(self) -> None:
        self.keyboard.release_all(emit=False)
        self.sustain_button.blockSignals(True)
        self.sustain_button.setChecked(False)
        self.sustain_button.blockSignals(False)
        if self.bridge.connected:
            self.bridge.send("SUSTAIN 0")
            self.bridge.send("PANIC")
        self.status_label.setText("Todas as vozes foram encerradas.")
        self.keyboard.setFocus()

    def serial_line_received(self, line: str) -> None:
        if line.startswith("ERR"):
            self.status_label.setText(f"Placa respondeu: {line}")
        elif line.startswith("READY"):
            self.status_label.setText("Firmware 32 Synth respondeu e está pronto.")
        elif line.startswith("MODE "):
            self.mode_label.setText(line.removeprefix("MODE "))

    def closeEvent(self, event: QCloseEvent) -> None:
        self.keyboard.release_all(emit=False)
        self.bridge.disconnect(silent=True)
        event.accept()


def main() -> int:
    application = QApplication(sys.argv)
    application.setApplicationName("Nano Concert")
    window = PianoConsole()
    window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
