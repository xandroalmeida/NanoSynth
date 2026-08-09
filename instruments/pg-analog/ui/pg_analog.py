"""PG Analog — painel de controle serial para o Arduino Nano.

Requer Python 3, Tkinter e pyserial. Os knobs aceitam arrasto vertical, roda do
mouse e duplo clique para restaurar o valor inicial. O teclado do computador
(Z–M, com sustenidos em S/D/G/H/J) também toca o sintetizador.
"""

from __future__ import annotations

import math
import tkinter as tk
from tkinter import ttk
from typing import Callable

import serial
from serial.tools import list_ports


BG = "#111211"
PANEL = "#1c1e1d"
PANEL_2 = "#292b29"
EDGE = "#070807"
RED = "#d43323"
RED_DARK = "#7e1915"
CREAM = "#e8dfc8"
MUTED = "#aaa48f"
METAL = "#aaa99f"
BLACK = "#0c0d0c"
AMBER = "#f2b64b"
GREEN = "#82c878"
KEY_WHITE = "#e5dfd0"
KEY_BLACK = "#171918"

FONT = "DejaVu Sans"
MONO = "DejaVu Sans Mono"


class Knob(tk.Canvas):
    """Knob vetorial leve, adequado ao pequeno painel Tkinter."""

    def __init__(
        self,
        parent: tk.Widget,
        label: str,
        variable: tk.IntVar,
        limits: tuple[int, int],
        unit: str,
        sender: Callable[[int], None],
        default: int,
    ) -> None:
        super().__init__(
            parent,
            width=112,
            height=135,
            bg=PANEL,
            highlightthickness=0,
            cursor="hand2",
        )
        self.label = label.upper()
        self.variable = variable
        self.minimum, self.maximum = limits
        self.unit = unit
        self.sender = sender
        self.default = default
        self.drag_y: int | None = None
        self.drag_value = 0
        self.variable.trace_add("write", self._value_changed)
        self.bind("<ButtonPress-1>", self._begin_drag)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<MouseWheel>", self._wheel)
        self.bind("<Button-4>", lambda _event: self._nudge(1))
        self.bind("<Button-5>", lambda _event: self._nudge(-1))
        self.bind("<Double-Button-1>", lambda _event: self.variable.set(self.default))
        self.draw()

    def _value_changed(self, *_args: object) -> None:
        self.draw()
        self.sender(self.variable.get())

    def _set(self, value: float) -> None:
        self.variable.set(max(self.minimum, min(self.maximum, round(value))))

    def _begin_drag(self, event: tk.Event) -> None:
        self.drag_y = event.y
        self.drag_value = self.variable.get()

    def _drag(self, event: tk.Event) -> None:
        if self.drag_y is None:
            return
        scale = (self.maximum - self.minimum) / 130
        self._set(self.drag_value + (self.drag_y - event.y) * scale)

    def _wheel(self, event: tk.Event) -> None:
        self._nudge(1 if event.delta > 0 else -1)

    def _nudge(self, direction: int) -> None:
        step = max(1, round((self.maximum - self.minimum) / 120))
        self._set(self.variable.get() + direction * step)

    def display_value(self) -> str:
        value = self.variable.get()
        if self.unit == "0.1 Hz":
            return f"{value / 10:.1f} Hz"
        return f"{value}{(' ' + self.unit) if self.unit else ''}"

    def draw(self) -> None:
        self.delete("all")
        value = self.variable.get()
        ratio = (value - self.minimum) / max(1, self.maximum - self.minimum)
        cx, cy = 56, 69

        self.create_text(cx, 10, text=self.label, fill=CREAM, font=(FONT, 8, "bold"))
        for tick in range(11):
            angle = math.radians(135 + tick * 27)
            outer, inner = 45, 39 if tick not in (0, 5, 10) else 36
            self.create_line(
                cx + math.cos(angle) * inner,
                cy + math.sin(angle) * inner,
                cx + math.cos(angle) * outer,
                cy + math.sin(angle) * outer,
                fill=CREAM if tick in (0, 5, 10) else "#77786f",
                width=2 if tick in (0, 5, 10) else 1,
            )

        self.create_oval(cx - 33, cy - 30, cx + 35, cy + 38, fill="#090a09", outline="#050505")
        self.create_oval(cx - 31, cy - 34, cx + 31, cy + 28, fill="#6e706d", outline="#bab9ae", width=2)
        self.create_arc(cx - 28, cy - 31, cx + 28, cy + 25, start=25, extent=125,
                        style="arc", outline="#d0cec2", width=2)
        self.create_oval(cx - 25, cy - 28, cx + 25, cy + 22, fill="#343634", outline="#171817")

        angle = math.radians(135 + ratio * 270)
        self.create_line(
            cx,
            cy - 3,
            cx + math.cos(angle) * 20,
            cy + math.sin(angle) * 20,
            fill=AMBER,
            width=3,
            capstyle=tk.ROUND,
        )
        self.create_text(cx, 124, text=self.display_value(), fill=AMBER,
                         font=(MONO, 8, "bold"))


class Selector(tk.Frame):
    def __init__(
        self,
        parent: tk.Widget,
        label: str,
        variable: tk.IntVar,
        choices: list[tuple[str, int]],
        sender: Callable[[int], None],
    ) -> None:
        super().__init__(parent, bg=PANEL)
        tk.Label(self, text=label.upper(), bg=PANEL, fg=CREAM,
                 font=(FONT, 8, "bold")).pack(pady=(4, 7))
        row = tk.Frame(self, bg=PANEL)
        row.pack()
        self.buttons: dict[int, tk.Button] = {}
        self.variable = variable
        self.sender = sender
        for name, value in choices:
            button = tk.Button(
                row,
                text=name,
                command=lambda selected=value: self.variable.set(selected),
                width=max(2, len(name)),
                bg="#474943",
                fg=CREAM,
                activebackground=RED,
                activeforeground="white",
                relief=tk.RAISED,
                bd=2,
                font=(MONO, 7, "bold"),
                cursor="hand2",
            )
            button.pack(side=tk.LEFT, padx=2)
            self.buttons[value] = button
        self.variable.trace_add("write", self._changed)
        self._paint()

    def _changed(self, *_args: object) -> None:
        self._paint()
        self.sender(self.variable.get())

    def _paint(self) -> None:
        current = self.variable.get()
        for value, button in self.buttons.items():
            button.configure(bg=RED_DARK if value == current else "#474943")


class Section(tk.Frame):
    def __init__(self, parent: tk.Widget, title: str, subtitle: str = "") -> None:
        super().__init__(parent, bg=PANEL, highlightbackground=EDGE, highlightthickness=3)
        cap = tk.Frame(self, bg=RED, height=31)
        cap.pack(fill=tk.X)
        cap.pack_propagate(False)
        tk.Label(cap, text=title, bg=RED, fg=CREAM,
                 font=(FONT, 11, "bold")).pack(side=tk.LEFT, padx=11)
        if subtitle:
            tk.Label(cap, text=subtitle, bg=RED, fg="#ffd0c9",
                     font=(FONT, 7, "bold")).pack(side=tk.RIGHT, padx=9)
        self.body = tk.Frame(self, bg=PANEL)
        self.body.pack(fill=tk.BOTH, expand=True, padx=5, pady=7)


class PGAnalogApp:
    DEFAULTS = {
        "frequency": 220, "volume": 205,
        "dco1_level": 108, "dco2_level": 78, "dco1_wave": 0, "dco2_wave": 1,
        "detune": 0, "octave": 0, "cross_mod": 0, "noise": 0,
        "cutoff": 1700, "resonance": 35, "filter_env": 70,
        "filter_lfo": 12, "key_follow": 40,
        "lfo_rate": 38, "pitch_lfo": 5, "chorus": 42,
        "attack": 35, "decay": 260, "sustain": 175, "release": 420,
    }

    COMMANDS = {
        "frequency": "F", "volume": "V",
        "dco1_level": "B", "dco2_level": "M", "dco1_wave": "1", "dco2_wave": "2",
        "detune": "D", "octave": "O", "cross_mod": "P", "noise": "N",
        "cutoff": "C", "resonance": "R", "filter_env": "J",
        "filter_lfo": "Y", "key_follow": "K",
        "lfo_rate": "L", "pitch_lfo": "X", "chorus": "S",
        "attack": "A", "decay": "E", "sustain": "H", "release": "Q",
    }

    PRESETS = {
        "BRASS": {
            "dco1_wave": 0, "dco2_wave": 0, "dco1_level": 112, "dco2_level": 78,
            "detune": 7, "cutoff": 1250, "resonance": 22, "filter_env": 78,
            "attack": 55, "decay": 420, "sustain": 178, "release": 330, "chorus": 38,
        },
        "STRINGS": {
            "dco1_wave": 0, "dco2_wave": 1, "dco1_level": 94, "dco2_level": 92,
            "detune": -11, "cutoff": 2200, "resonance": 18, "filter_env": 34,
            "lfo_rate": 45, "pitch_lfo": 10, "attack": 620, "decay": 850,
            "sustain": 205, "release": 1250, "chorus": 88,
        },
        "BASS": {
            "dco1_wave": 1, "dco2_wave": 0, "dco1_level": 118, "dco2_level": 82,
            "octave": -1, "detune": 4, "cutoff": 620, "resonance": 48,
            "filter_env": 92, "attack": 5, "decay": 280, "sustain": 95,
            "release": 170, "chorus": 15,
        },
        "SPACE": {
            "dco1_wave": 2, "dco2_wave": 1, "dco1_level": 102, "dco2_level": 68,
            "octave": 1, "cross_mod": 55, "noise": 17, "cutoff": 1450,
            "resonance": 62, "filter_env": -42, "filter_lfo": 72,
            "lfo_rate": 18, "pitch_lfo": 14, "attack": 210, "decay": 900,
            "sustain": 140, "release": 1800, "chorus": 76,
        },
    }

    KEY_NOTES = {
        "z": 0, "s": 1, "x": 2, "d": 3, "c": 4, "v": 5,
        "g": 6, "b": 7, "h": 8, "n": 9, "j": 10, "m": 11, "comma": 12,
    }

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("PG Analog · Arduino Performance Synthesizer")
        self.root.geometry("1280x850")
        self.root.minsize(960, 650)
        self.root.configure(bg=BG)
        self.connection: serial.Serial | None = None
        self.port_name = tk.StringVar()
        self.status = tk.StringVar(value="OFFLINE")
        self.status_detail = tk.StringVar(value="Selecione a porta USB")
        self.base_octave = tk.IntVar(value=3)
        self.held_keys: set[str] = set()
        self.mouse_gate = False

        self.vars: dict[str, tk.IntVar] = {
            name: tk.IntVar(value=value) for name, value in self.DEFAULTS.items()
        }

        self._build()
        self.refresh_ports()
        self.root.bind_all("<KeyPress>", self._key_down, add="+")
        self.root.bind_all("<KeyRelease>", self._key_up, add="+")
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _build(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Synth.TCombobox", fieldbackground="#20221f", background="#77786f",
                        foreground=CREAM, arrowcolor=CREAM, padding=5)

        self.canvas = tk.Canvas(self.root, bg=BG, highlightthickness=0)
        scroll = ttk.Scrollbar(self.root, orient=tk.VERTICAL, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scroll.set)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.content = tk.Frame(self.canvas, bg=BG)
        self.content_id = self.canvas.create_window(0, 0, anchor=tk.NW, window=self.content)
        self.content.bind("<Configure>", lambda _e: self.canvas.configure(
            scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(
            self.content_id, width=max(e.width, 960)))
        self.canvas.bind_all("<MouseWheel>", lambda e: self.canvas.yview_scroll(
            -1 if e.delta > 0 else 1, "units"))

        self._header()
        panel = tk.Frame(self.content, bg="#0a0b0a", highlightbackground="#3d3e39",
                         highlightthickness=2)
        panel.pack(fill=tk.X, padx=18, pady=(0, 12))
        top = tk.Frame(panel, bg="#0a0b0a")
        top.pack(fill=tk.X, padx=7, pady=7)

        dco1 = Section(top, "DCO–1", "PRIMARY")
        dco1.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 4))
        self._selector(dco1.body, "Waveform", "dco1_wave",
                       [("SAW", 0), ("PULSE", 1), ("TRI", 2)]).grid(row=0, column=0, columnspan=2)
        self._knob(dco1.body, "Level", "dco1_level", 0, 127).grid(row=1, column=0)
        self._knob(dco1.body, "Pitch", "frequency", 32, 2000, "Hz").grid(row=1, column=1)

        dco2 = Section(top, "DCO–2", "CROSS MOD")
        dco2.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4)
        self._selector(dco2.body, "Waveform", "dco2_wave",
                       [("SAW", 0), ("PULSE", 1), ("TRI", 2)]).grid(row=0, column=0, columnspan=3)
        self._knob(dco2.body, "Level", "dco2_level", 0, 127).grid(row=1, column=0)
        self._knob(dco2.body, "Fine", "detune", -50, 50, "ct").grid(row=1, column=1)
        self._knob(dco2.body, "Cross", "cross_mod", 0, 127).grid(row=1, column=2)
        self._selector(dco2.body, "Range", "octave",
                       [("16′", -1), ("8′", 0), ("4′", 1)]).grid(row=2, column=0, columnspan=3, pady=4)

        vcf = Section(top, "VCF", "12 dB RESONANT")
        vcf.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4)
        controls = [
            ("Cutoff", "cutoff", 80, 3900, "Hz"),
            ("Resonance", "resonance", 0, 100, "%"),
            ("ENV Mod", "filter_env", -100, 100, "%"),
            ("LFO Mod", "filter_lfo", 0, 100, "%"),
            ("Key Follow", "key_follow", 0, 100, "%"),
            ("Noise", "noise", 0, 127, ""),
        ]
        for i, args in enumerate(controls):
            self._knob(vcf.body, *args).grid(row=i // 3, column=i % 3)

        vca = Section(top, "VCA", "OUTPUT")
        vca.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(4, 0))
        self._knob(vca.body, "Level", "volume", 0, 255).grid(row=0, column=0)
        self._knob(vca.body, "Chorus", "chorus", 0, 127).grid(row=0, column=1)
        self._meter(vca.body).grid(row=1, column=0, columnspan=2, sticky="ew", padx=11, pady=10)

        lower = tk.Frame(panel, bg="#0a0b0a")
        lower.pack(fill=tk.X, padx=7, pady=(0, 7))
        lfo = Section(lower, "LFO", "MODULATOR")
        lfo.pack(side=tk.LEFT, fill=tk.BOTH, padx=(0, 4))
        self._knob(lfo.body, "Rate", "lfo_rate", 1, 200, "0.1 Hz").grid(row=0, column=0)
        self._knob(lfo.body, "Pitch Mod", "pitch_lfo", 0, 100, "ct").grid(row=0, column=1)

        env = Section(lower, "ENVELOPE", "ADSR")
        env.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=4)
        env_controls = [
            ("Attack", "attack", 0, 3000, "ms"),
            ("Decay", "decay", 0, 3000, "ms"),
            ("Sustain", "sustain", 0, 255, ""),
            ("Release", "release", 0, 5000, "ms"),
        ]
        for i, args in enumerate(env_controls):
            self._knob(env.body, *args).grid(row=0, column=i, padx=5)

        performance = Section(lower, "PERFORMANCE", "PATCH MEMORY")
        performance.pack(side=tk.LEFT, fill=tk.BOTH, padx=(4, 0))
        for i, name in enumerate(self.PRESETS):
            tk.Button(
                performance.body, text=name, command=lambda patch=name: self.apply_preset(patch),
                bg="#41433f", fg=CREAM, activebackground=RED, activeforeground="white",
                relief=tk.RAISED, bd=3, width=8, pady=5, font=(FONT, 8, "bold"),
                cursor="hand2",
            ).grid(row=i // 2, column=i % 2, padx=4, pady=4)
        tk.Button(
            performance.body, text="PANIC", command=self.panic, bg=RED_DARK, fg="white",
            activebackground=RED, relief=tk.RAISED, bd=3, width=19, pady=5,
            font=(FONT, 8, "bold"), cursor="hand2",
        ).grid(row=2, column=0, columnspan=2, padx=4, pady=(12, 4))

        self._keyboard()

    def _header(self) -> None:
        header = tk.Frame(self.content, bg=PANEL_2, highlightbackground="#4c4d47",
                          highlightthickness=2)
        header.pack(fill=tk.X, padx=18, pady=(16, 11))
        brand = tk.Frame(header, bg=PANEL_2)
        brand.pack(side=tk.LEFT, padx=16, pady=12)
        tk.Label(brand, text="PG", bg=PANEL_2, fg=CREAM,
                 font=(FONT, 23, "bold")).pack(side=tk.LEFT)
        tk.Label(brand, text="ANALOG", bg=PANEL_2, fg=RED,
                 font=(FONT, 23, "bold")).pack(side=tk.LEFT)
        tk.Label(brand, text="  VIRTUAL", bg=PANEL_2, fg=MUTED,
                 font=(FONT, 11, "bold")).pack(side=tk.LEFT, pady=(8, 0))

        status = tk.Frame(header, bg=PANEL_2)
        status.pack(side=tk.RIGHT, padx=15)
        self.led = tk.Canvas(status, width=18, height=18, bg=PANEL_2, highlightthickness=0)
        self.led.pack(side=tk.LEFT, padx=7)
        self._draw_led(False)
        labels = tk.Frame(status, bg=PANEL_2)
        labels.pack(side=tk.LEFT, padx=(0, 10))
        self.status_label = tk.Label(labels, textvariable=self.status, bg=PANEL_2, fg=RED,
                                     font=(FONT, 8, "bold"))
        self.status_label.pack(anchor=tk.W)
        tk.Label(labels, textvariable=self.status_detail, bg=PANEL_2, fg=MUTED,
                 font=(FONT, 7)).pack(anchor=tk.W)

        self.connect_button = self._button(status, "CONNECT", self.toggle_connection)
        self.connect_button.pack(side=tk.RIGHT)
        self._button(status, "↻", self.refresh_ports, 3).pack(side=tk.RIGHT, padx=6)
        self.ports = ttk.Combobox(status, textvariable=self.port_name, width=17,
                                  state="readonly", style="Synth.TCombobox")
        self.ports.pack(side=tk.RIGHT)

    def _button(self, parent: tk.Widget, text: str, command: Callable[[], None],
                width: int | None = None) -> tk.Button:
        return tk.Button(parent, text=text, command=command, width=width, bg="#8b8a80",
                         fg=BLACK, activebackground=CREAM, relief=tk.RAISED, bd=3,
                         padx=8, pady=6, font=(FONT, 8, "bold"), cursor="hand2")

    def _knob(self, parent: tk.Widget, label: str, name: str, minimum: int,
              maximum: int, unit: str = "") -> Knob:
        return Knob(parent, label, self.vars[name], (minimum, maximum), unit,
                    lambda value, key=name: self.send(self.COMMANDS[key], value),
                    self.DEFAULTS[name])

    def _selector(self, parent: tk.Widget, label: str, name: str,
                  choices: list[tuple[str, int]]) -> Selector:
        return Selector(parent, label, self.vars[name], choices,
                        lambda value, key=name: self.send(self.COMMANDS[key], value))

    def _meter(self, parent: tk.Widget) -> tk.Canvas:
        meter = tk.Canvas(parent, width=205, height=72, bg="#111311",
                          highlightbackground="#484943", highlightthickness=1)
        meter.create_text(102, 13, text="AUDIO / PWM", fill=MUTED, font=(FONT, 7, "bold"))
        for index, colour in enumerate(("#557d4d", "#669b59", "#7cb768", "#d7ad4e", "#c44b37")):
            meter.create_rectangle(19 + index * 35, 31, 44 + index * 35, 53,
                                   fill=colour, outline="#080908")
        return meter

    def _keyboard(self) -> None:
        shell = tk.Frame(self.content, bg="#0a0b0a", highlightbackground="#3d3e39",
                         highlightthickness=2)
        shell.pack(fill=tk.X, padx=18, pady=(0, 18))
        toolbar = tk.Frame(shell, bg=PANEL_2)
        toolbar.pack(fill=tk.X)
        tk.Label(toolbar, text="KEYBOARD", bg=PANEL_2, fg=CREAM,
                 font=(FONT, 9, "bold")).pack(side=tk.LEFT, padx=12, pady=7)
        tk.Label(toolbar, text="teclas Z S X D C V G B H N J M ,", bg=PANEL_2, fg=MUTED,
                 font=(MONO, 8)).pack(side=tk.LEFT)
        tk.Label(toolbar, text="OITAVA", bg=PANEL_2, fg=MUTED,
                 font=(FONT, 7, "bold")).pack(side=tk.RIGHT, padx=(0, 5))
        octave = tk.Spinbox(toolbar, from_=1, to=6, textvariable=self.base_octave, width=3,
                            bg="#181a18", fg=CREAM, buttonbackground="#77786f",
                            insertbackground=CREAM, font=(MONO, 9), state="readonly")
        octave.pack(side=tk.RIGHT, padx=(0, 12), pady=4)

        keys = tk.Frame(shell, bg=BLACK)
        keys.pack(fill=tk.X, padx=7, pady=7)
        names = ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B", "C"]
        computer = ["Z", "S", "X", "D", "C", "V", "G", "B", "H", "N", "J", "M", ","]
        for semitone, (note, key) in enumerate(zip(names, computer)):
            black = "♯" in note
            button = tk.Button(
                keys,
                text=f"{note}\n{key}",
                bg=KEY_BLACK if black else KEY_WHITE,
                fg=CREAM if black else BLACK,
                activebackground=RED,
                activeforeground="white",
                relief=tk.RAISED,
                bd=2,
                height=3 if black else 5,
                font=(FONT, 8, "bold"),
                cursor="hand2",
            )
            button.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=1,
                        pady=(0, 23) if black else 0)
            token = f"mouse-{semitone}"
            button.bind("<ButtonPress-1>", lambda _e, n=semitone, t=token: self.note_on(n, t))
            button.bind("<ButtonRelease-1>", lambda _e, t=token: self.note_off(t))
            button.bind("<Leave>", lambda e, t=token: self.note_off(t) if e.state & 0x0100 else None)

    def _draw_led(self, online: bool) -> None:
        self.led.delete("all")
        colour = GREEN if online else "#a53629"
        self.led.create_oval(2, 2, 16, 16, fill="#090a09", outline="#050505")
        self.led.create_oval(5, 5, 13, 13, fill=colour,
                             outline="#d7f4cc" if online else "#68241f")

    def _set_status(self, title: str, detail: str, online: bool = False) -> None:
        self.status.set(title)
        self.status_detail.set(detail)
        self.status_label.configure(fg=GREEN if online else RED)
        self._draw_led(online)

    def refresh_ports(self) -> None:
        detected = list(list_ports.comports())
        preferred = [port.device for port in detected
                     if "ttyACM" in port.device or "ttyUSB" in port.device]
        ports = preferred or [port.device for port in detected]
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
            self._set_status("NO PORT", "Conecte o Arduino e pressione ↻")
            return
        try:
            self.connection = serial.Serial(self.port_name.get(), 115200, timeout=0.05)
            self.connect_button.configure(text="DISCONNECT")
            self._set_status("BOOTING", "Aguardando o Nano reiniciar…", True)
            self.root.after(1600, self.send_all)
            self.canvas.focus_set()
        except (serial.SerialException, OSError) as error:
            self.connection = None
            self._set_status("PORT ERROR", str(error))

    def disconnect(self) -> None:
        if self.connection:
            try:
                self.connection.write(b"!:0\n")
                self.connection.close()
            except (serial.SerialException, OSError):
                pass
        self.connection = None
        self.held_keys.clear()
        self.connect_button.configure(text="CONNECT")
        self._set_status("OFFLINE", "Porta serial fechada")

    def send_all(self) -> None:
        if not self.connection:
            return
        for name, command in self.COMMANDS.items():
            self.send(command, self.vars[name].get())
        self.send("G", 0)
        self._set_status("ONLINE", self.port_name.get(), True)

    def send(self, command: str, value: int) -> None:
        if not self.connection or not self.connection.is_open:
            return
        try:
            self.connection.write(f"{command}:{value}\n".encode("ascii"))
        except (serial.SerialException, OSError) as error:
            self.disconnect()
            self._set_status("SERIAL LOST", str(error))

    def midi_to_hz(self, midi_note: int) -> int:
        return round(440 * (2 ** ((midi_note - 69) / 12)))

    def note_on(self, semitone: int, token: str) -> None:
        midi = 12 * (self.base_octave.get() + 1) + semitone
        frequency = self.midi_to_hz(midi)
        self.held_keys.add(token)
        self.vars["frequency"].set(frequency)
        self.send("G", 1)
        self.status_detail.set(f"{frequency} Hz · MIDI {midi}")

    def note_off(self, token: str) -> None:
        self.held_keys.discard(token)
        if not self.held_keys:
            self.send("G", 0)

    def _key_down(self, event: tk.Event) -> None:
        key = event.keysym.lower()
        if key in ("up", "down"):
            self.base_octave.set(max(1, min(6, self.base_octave.get() + (1 if key == "up" else -1))))
            return
        if key in self.KEY_NOTES and key not in self.held_keys:
            self.note_on(self.KEY_NOTES[key], key)

    def _key_up(self, event: tk.Event) -> None:
        key = event.keysym.lower()
        if key in self.KEY_NOTES:
            self.note_off(key)

    def apply_preset(self, name: str) -> None:
        values = dict(self.DEFAULTS)
        values.update(self.PRESETS[name])
        for key, value in values.items():
            self.vars[key].set(value)
        self._set_status("ONLINE" if self.connection else "PATCH",
                         f"Preset {name}", bool(self.connection))

    def panic(self) -> None:
        self.held_keys.clear()
        self.send("!", 0)
        self._set_status("ONLINE" if self.connection else "OFFLINE",
                         "Todas as notas desligadas", bool(self.connection))

    def close(self) -> None:
        self.disconnect()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    PGAnalogApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
