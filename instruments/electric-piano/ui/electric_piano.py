"""Painel serial e teclado para o Electric Piano Mozzi."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

import serial
from serial.tools import list_ports


BG = "#17120f"
WOOD = "#5d3020"
WOOD_LIGHT = "#8d5130"
PANEL = "#24201c"
PANEL_LIGHT = "#332d27"
CREAM = "#f0dfbc"
MUTED = "#b7a98c"
ORANGE = "#e47a35"
GREEN = "#86b96b"
WHITE_KEY = "#eee5d3"
BLACK_KEY = "#171717"
FONT = "DejaVu Sans"
MONO = "DejaVu Sans Mono"


class ElectricPianoApp:
    DEFAULTS = {
        "volume": 205,
        "brightness": 86,
        "decay": 4200,
        "release": 480,
        "tremolo": 22,
        "tremolo_rate": 46,
        "chorus": 36,
        "velocity": 108,
    }
    COMMANDS = {
        "volume": "V",
        "brightness": "B",
        "decay": "D",
        "release": "R",
        "tremolo": "T",
        "tremolo_rate": "L",
        "chorus": "C",
    }
    PRESETS = {
        "SUITCASE": {"brightness": 72, "decay": 4700, "release": 560, "tremolo": 34, "tremolo_rate": 48, "chorus": 24},
        "DYNO": {"brightness": 116, "decay": 3300, "release": 360, "tremolo": 8, "tremolo_rate": 38, "chorus": 48},
        "MELLOW": {"brightness": 45, "decay": 6100, "release": 850, "tremolo": 18, "tremolo_rate": 32, "chorus": 30},
    }
    KEY_NOTES = {
        "z": 0, "s": 1, "x": 2, "d": 3, "c": 4, "v": 5,
        "g": 6, "b": 7, "h": 8, "n": 9, "j": 10, "m": 11,
        "comma": 12, "l": 13, "period": 14, "semicolon": 15, "slash": 16,
    }
    KEY_LABELS = ["Z", "S", "X", "D", "C", "V", "G", "B", "H", "N", "J", "M", ",", "L", ".", ";", "/"]
    NOTE_NAMES = ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B"]

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Electric Piano · Mozzi")
        self.root.geometry("1120x700")
        self.root.minsize(900, 620)
        self.root.configure(bg=BG)
        self.connection: serial.Serial | None = None
        self.port_name = tk.StringVar()
        self.status = tk.StringVar(value="OFFLINE")
        self.detail = tk.StringVar(value="Conecte o Arduino Nano")
        self.octave = tk.IntVar(value=3)
        self.vars = {name: tk.IntVar(value=value) for name, value in self.DEFAULTS.items()}
        self.held: dict[str, int] = {}
        self.note_buttons: dict[int, tk.Button] = {}

        self._build()
        self.refresh_ports()
        self.root.bind_all("<KeyPress>", self._key_down, add="+")
        self.root.bind_all("<KeyRelease>", self._key_up, add="+")
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _build(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Piano.TCombobox", fieldbackground=PANEL, background=WOOD_LIGHT,
                        foreground=CREAM, arrowcolor=CREAM, padding=6)

        frame = tk.Frame(self.root, bg=BG)
        frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        self._header(frame)

        case = tk.Frame(frame, bg=WOOD, highlightbackground="#2a140d", highlightthickness=4)
        case.pack(fill=tk.BOTH, expand=True)
        top = tk.Frame(case, bg=PANEL)
        top.pack(fill=tk.BOTH, expand=True, padx=12, pady=(12, 5))

        title = tk.Frame(top, bg=PANEL)
        title.pack(fill=tk.X, padx=14, pady=(12, 8))
        tk.Label(title, text="ELECTRIC", bg=PANEL, fg=CREAM,
                 font=(FONT, 22, "bold")).pack(side=tk.LEFT)
        tk.Label(title, text=" PIANO", bg=PANEL, fg=ORANGE,
                 font=(FONT, 22, "bold")).pack(side=tk.LEFT)
        tk.Label(title, text="  4-VOICE FM TINE ENGINE", bg=PANEL, fg=MUTED,
                 font=(MONO, 8, "bold")).pack(side=tk.LEFT, pady=(8, 0))

        controls = tk.Frame(top, bg=PANEL)
        controls.pack(fill=tk.X, padx=10, pady=8)
        specs = [
            ("Volume", "volume", 0, 255, lambda v: str(v)),
            ("Tine / brilho", "brightness", 0, 127, lambda v: str(v)),
            ("Decay", "decay", 500, 10000, lambda v: f"{v / 1000:.1f} s"),
            ("Release", "release", 40, 3000, lambda v: f"{v} ms"),
            ("Tremolo", "tremolo", 0, 127, lambda v: str(v)),
            ("Velocidade", "tremolo_rate", 1, 120, lambda v: f"{v / 10:.1f} Hz"),
            ("Chorus", "chorus", 0, 127, lambda v: str(v)),
            ("Tecla / velocity", "velocity", 1, 127, lambda v: str(v)),
        ]
        for column, spec in enumerate(specs):
            self._control(controls, *spec).grid(row=0, column=column, padx=4, sticky="nsew")
            controls.grid_columnconfigure(column, weight=1)

        patches = tk.Frame(top, bg=PANEL_LIGHT)
        patches.pack(fill=tk.X, padx=14, pady=(5, 12))
        tk.Label(patches, text="PATCHES", bg=PANEL_LIGHT, fg=MUTED,
                 font=(MONO, 8, "bold")).pack(side=tk.LEFT, padx=10)
        for name in self.PRESETS:
            tk.Button(patches, text=name, command=lambda patch=name: self.apply_preset(patch),
                      bg=WOOD_LIGHT, fg=CREAM, activebackground=ORANGE,
                      relief=tk.RAISED, bd=2, padx=12, pady=5,
                      font=(FONT, 8, "bold"), cursor="hand2").pack(side=tk.LEFT, padx=4, pady=7)
        tk.Button(patches, text="PANIC", command=self.panic, bg="#9d3428", fg="white",
                  activebackground="#d14c39", relief=tk.RAISED, bd=2, padx=14,
                  pady=5, font=(FONT, 8, "bold"), cursor="hand2").pack(side=tk.RIGHT, padx=8)

        self._keyboard(case)

    def _header(self, parent: tk.Widget) -> None:
        header = tk.Frame(parent, bg=PANEL_LIGHT, highlightbackground=WOOD_LIGHT, highlightthickness=1)
        header.pack(fill=tk.X, pady=(0, 10))
        tk.Label(header, text="NANO INSTRUMENTS", bg=PANEL_LIGHT, fg=CREAM,
                 font=(FONT, 12, "bold")).pack(side=tk.LEFT, padx=14, pady=12)
        self.status_label = tk.Label(header, textvariable=self.status, bg=PANEL_LIGHT,
                                     fg=ORANGE, font=(MONO, 8, "bold"))
        self.status_label.pack(side=tk.LEFT, padx=(18, 8))
        tk.Label(header, textvariable=self.detail, bg=PANEL_LIGHT, fg=MUTED,
                 font=(FONT, 8)).pack(side=tk.LEFT)
        self.connect_button = tk.Button(header, text="CONECTAR", command=self.toggle_connection,
                                        bg=ORANGE, fg="#20130d", activebackground="#f5a05e",
                                        relief=tk.RAISED, bd=2, padx=12, pady=6,
                                        font=(FONT, 8, "bold"), cursor="hand2")
        self.connect_button.pack(side=tk.RIGHT, padx=10)
        tk.Button(header, text="↻", command=self.refresh_ports, bg=WOOD_LIGHT, fg=CREAM,
                  activebackground=ORANGE, relief=tk.RAISED, bd=2, width=3, pady=6,
                  cursor="hand2").pack(side=tk.RIGHT)
        self.ports = ttk.Combobox(header, textvariable=self.port_name, width=18,
                                  state="readonly", style="Piano.TCombobox")
        self.ports.pack(side=tk.RIGHT, padx=7)

    def _control(self, parent: tk.Widget, label: str, name: str, minimum: int,
                 maximum: int, formatter: Callable[[int], str]) -> tk.Frame:
        box = tk.Frame(parent, bg=PANEL_LIGHT, highlightbackground="#4b4238", highlightthickness=1)
        value_label = tk.Label(box, bg=PANEL_LIGHT, fg=ORANGE, font=(MONO, 8, "bold"))
        value_label.pack(side=tk.BOTTOM, pady=(0, 7))
        tk.Label(box, text=label.upper(), bg=PANEL_LIGHT, fg=CREAM,
                 font=(FONT, 7, "bold")).pack(side=tk.TOP, pady=(8, 0))
        scale = tk.Scale(box, variable=self.vars[name], from_=maximum, to=minimum,
                         orient=tk.VERTICAL, showvalue=False, length=125, width=13,
                         sliderlength=18, bg=PANEL_LIGHT, fg=CREAM,
                         troughcolor="#12100e", activebackground=ORANGE,
                         highlightthickness=0, bd=0)
        scale.pack(padx=8, pady=2)

        def changed(*_args: object) -> None:
            value = self.vars[name].get()
            value_label.configure(text=formatter(value))
            if name in self.COMMANDS:
                self.send(self.COMMANDS[name], value)

        self.vars[name].trace_add("write", changed)
        changed()
        return box

    def _keyboard(self, parent: tk.Widget) -> None:
        shell = tk.Frame(parent, bg="#0d0c0b")
        shell.pack(fill=tk.X, padx=12, pady=(5, 12))
        toolbar = tk.Frame(shell, bg=WOOD_LIGHT)
        toolbar.pack(fill=tk.X)
        tk.Label(toolbar, text="TECLADO  Z S X D C V G B H N J M , L . ; /",
                 bg=WOOD_LIGHT, fg=CREAM, font=(MONO, 8, "bold")).pack(side=tk.LEFT, padx=10, pady=6)
        tk.Label(toolbar, text="↑ ↓ mudam a oitava", bg=WOOD_LIGHT, fg="#f2c79f",
                 font=(FONT, 8)).pack(side=tk.LEFT)
        tk.Label(toolbar, text="OITAVA", bg=WOOD_LIGHT, fg=CREAM,
                 font=(FONT, 8, "bold")).pack(side=tk.RIGHT, padx=(0, 5))
        tk.Spinbox(toolbar, from_=1, to=6, textvariable=self.octave, width=3,
                   state="readonly", bg=PANEL, fg=CREAM, buttonbackground=PANEL_LIGHT,
                   font=(MONO, 9)).pack(side=tk.RIGHT, padx=(0, 10), pady=3)

        keys = tk.Frame(shell, bg="#0d0c0b")
        keys.pack(fill=tk.X, padx=7, pady=7)
        for semitone in range(17):
            black = semitone % 12 in (1, 3, 6, 8, 10)
            note = self.NOTE_NAMES[semitone % 12]
            button = tk.Button(keys, text=f"{note}\n{self.KEY_LABELS[semitone]}",
                               bg=BLACK_KEY if black else WHITE_KEY,
                               fg=CREAM if black else "#211d18",
                               activebackground=ORANGE, activeforeground="white",
                               relief=tk.RAISED, bd=2, height=3 if black else 5,
                               font=(FONT, 8, "bold"), cursor="hand2")
            button.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=1,
                        pady=(0, 25) if black else 0)
            self.note_buttons[semitone] = button
            token = f"mouse-{semitone}"
            button.bind("<ButtonPress-1>", lambda _e, n=semitone, t=token: self.note_on(n, t))
            button.bind("<ButtonRelease-1>", lambda _e, t=token: self.note_off(t))
            button.bind("<Leave>", lambda e, t=token: self.note_off(t) if e.state & 0x0100 else None)

    def refresh_ports(self) -> None:
        detected = list(list_ports.comports())
        preferred = [p.device for p in detected if "ttyACM" in p.device or "ttyUSB" in p.device]
        ports = preferred or [p.device for p in detected]
        self.ports["values"] = ports
        if ports and self.port_name.get() not in ports:
            self.port_name.set(ports[0])
            self._set_status("READY", f"Encontrado {ports[0]}")
        elif not ports:
            self.port_name.set("")
            self._set_status("OFFLINE", "Nenhum Arduino detectado")

    def toggle_connection(self) -> None:
        if self.connection:
            self.disconnect()
            return
        if not self.port_name.get():
            self._set_status("SEM PORTA", "Conecte o Nano e pressione ↻")
            return
        try:
            self.connection = serial.Serial(self.port_name.get(), 115200, timeout=0.05)
            self.connect_button.configure(text="DESCONECTAR")
            self._set_status("BOOTING", "Aguardando o Arduino reiniciar…", True)
            self.root.after(1600, self.send_all)
        except (serial.SerialException, OSError) as error:
            self.connection = None
            self._set_status("ERRO", str(error))

    def disconnect(self) -> None:
        if self.connection:
            try:
                self.connection.write(b"!:0\n")
                self.connection.close()
            except (serial.SerialException, OSError):
                pass
        self.connection = None
        self.held.clear()
        self.connect_button.configure(text="CONECTAR")
        self._set_status("OFFLINE", "Porta serial fechada")
        self._paint_keys()

    def send_all(self) -> None:
        if not self.connection:
            return
        for name, command in self.COMMANDS.items():
            self.send(command, self.vars[name].get())
        self.send("!", 0)
        self._set_status("ONLINE", f"4 vozes · {self.port_name.get()}", True)

    def send(self, command: str, value: int | str) -> None:
        if not self.connection or not self.connection.is_open:
            return
        try:
            self.connection.write(f"{command}:{value}\n".encode("ascii"))
        except (serial.SerialException, OSError) as error:
            self.disconnect()
            self._set_status("CONEXÃO PERDIDA", str(error))

    def note_on(self, semitone: int, token: str) -> None:
        if token in self.held:
            return
        midi = 12 * (self.octave.get() + 1) + semitone
        self.held[token] = midi
        self.send("N", f"{midi}:{self.vars['velocity'].get()}")
        self.detail.set(f"{self.NOTE_NAMES[midi % 12]}{midi // 12 - 1} · MIDI {midi}")
        self._paint_keys()

    def note_off(self, token: str) -> None:
        midi = self.held.pop(token, None)
        if midi is not None:
            self.send("F", midi)
            self._paint_keys()

    def _key_down(self, event: tk.Event) -> None:
        key = event.keysym.lower()
        if key in ("up", "down"):
            self.octave.set(max(1, min(6, self.octave.get() + (1 if key == "up" else -1))))
            return
        if key in self.KEY_NOTES:
            self.note_on(self.KEY_NOTES[key], key)

    def _key_up(self, event: tk.Event) -> None:
        key = event.keysym.lower()
        if key in self.KEY_NOTES:
            self.note_off(key)

    def _paint_keys(self) -> None:
        sounding = {midi - 12 * (self.octave.get() + 1) for midi in self.held.values()}
        for semitone, button in self.note_buttons.items():
            black = semitone % 12 in (1, 3, 6, 8, 10)
            button.configure(bg=ORANGE if semitone in sounding else (BLACK_KEY if black else WHITE_KEY))

    def apply_preset(self, name: str) -> None:
        values = dict(self.DEFAULTS)
        values.update(self.PRESETS[name])
        for key, value in values.items():
            self.vars[key].set(value)
        self._set_status("ONLINE" if self.connection else "PATCH", name, bool(self.connection))

    def panic(self) -> None:
        self.held.clear()
        self.send("!", 0)
        self._paint_keys()
        self.detail.set("Todas as notas desligadas")

    def _set_status(self, title: str, detail: str, online: bool = False) -> None:
        self.status.set(title)
        self.detail.set(detail)
        self.status_label.configure(fg=GREEN if online else ORANGE)

    def close(self) -> None:
        self.disconnect()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    ElectricPianoApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
