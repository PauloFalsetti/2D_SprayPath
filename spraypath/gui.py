"""
Interface gráfica (Tkinter/ttk + Matplotlib) do 2D SprayPath.

Executar:  python -m spraypath      ou      python SprayCoating_15.py
Empacotar: python build_exe.py      (ver README)
Teste rápido do programa (sem interação): SprayPath --selftest
"""
import json
import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
from matplotlib.patches import Ellipse, Polygon, Rectangle

from . import __version__, config, dialogs
from .footprint import SprayFootprint
from .i18n import T, set_language
from .planner import DIRECTION_ORDER, parse_directions
from .preflight import ERROR, WARNING, INFO
from .session import Settings, compute, make_footprint
from .shapes_io import load_shape
from .simulate import parse_gcode, deposition_map, uniformity
from .ui_common import (BG, ERROR as C_ERROR, FONT, MUTED, PANEL, TEXT, WARN, Job, ScrollFrame, ToolTip,
                        apply_theme)

RESTART = {"flag": False}

DIR_COLORS = {"h": "#1f77b4", "v": "#2ca02c", "d1": "#9467bd", "d2": "#17becf"}
EXTRA_COLORS = ["#e377c2", "#8c564b", "#bcbd22", "#ff7f0e", "#7f7f7f"]

# valores internos de cada lista; os rótulos (traduzidos) são montados em `_combo`
SHAPES = [("Rectangle", "rectangle"), ("Circle", "circle"), ("Ellipse", "ellipse"), ("Polygon (from file)", "polygon")]
AREA_MODES = [("Offset from substrate edge", "offset"), ("Typed dimensions", "typed")]
PATTERNS = [("Zigzag", "zigzag"), ("Spiral", "spiral"), ("Concentric contours", "concentric")]
SPRAY_MODES = [("Continuous (M106 once)", "continuous"), ("Per pass (M106/M107)", "per_pass"),
               ("Manual (no M106/M107)", "manual")]
COMBOS = {"SUB_SHAPE": SHAPES, "AREA_MODE": AREA_MODES, "PATTERN": PATTERNS, "SPRAY_MODE": SPRAY_MODES}
DIR_TEXT = {"h": "Horizontal  ( — )", "v": "Vertical  ( | )", "d1": "Diagonal  ( / )  left → right",
            "d2": "Diagonal  ( \\ )  right → left"}
DIR_SHORT = {"h": "Pass horizontal", "v": "Pass vertical", "d1": "Pass diagonal /", "d2": "Pass diagonal \\"}

# chave -> (atributo de Settings, padrão, inteiro?)
NUMERIC = {
    "Z_HEIGHT": ("z_height", "10", False), "Z_SAFE": ("z_safe", "5", False),
    "SPRAY_WIDTH": ("spray_width", "5", False),
    "SUB_W": ("sub_w", "50", False), "SUB_H": ("sub_h", "20", False), "SUB_T": ("sub_t", "2", False),
    "GRID_NX": ("grid_nx", "1", True), "GRID_NY": ("grid_ny", "1", True),
    "GRID_PX": ("grid_px", "70", False), "GRID_PY": ("grid_py", "40", False),
    "OFF_X": ("off_x", "0", False), "OFF_Y": ("off_y", "0", False),
    "AREA_X": ("area_w", "50", False), "AREA_Y": ("area_h", "20", False),
    "AREA_DX": ("area_dx", "0", False), "AREA_DY": ("area_dy", "0", False),
    "STEP": ("step", "2.25", False), "ZIGZAGS": ("layers", "4", True), "SPEED": ("speed", "5000", False),
    "ACCEL": ("accel", "500", False), "SETTLE": ("settle", "0.5", False), "PWM_MIN": ("pwm_min", "40", True),
    "BED_X": ("bed_x", "220", False), "BED_Y": ("bed_y", "220", False), "BED_TEMP": ("bed_temp", "35", True),
    "FEED_Z": ("feed_z", "600", False), "NOZ_OFF_X": ("nozzle_off_x", "0", False),
    "NOZ_OFF_Y": ("nozzle_off_y", "0", False),
}
OPTIONAL = {"SUB_CX": "sub_cx", "SUB_CY": "sub_cy"}          # vazio / "auto" = centro da mesa
STRINGS = {"SPRAY_ON_CMD": ("spray_on_cmd", "M106 S255"), "SPRAY_OFF_CMD": ("spray_off_cmd", "M107"),
           "SPRAY_PWM_CMD": ("spray_pwm_cmd", "M106 S{pwm}"), "ANGLES": (None, "")}
TEXTS = {"ZONES": "zones_text", "START_GCODE": "start_gcode", "END_GCODE": "end_gcode"}
BOOLS = {"DIR_H": True, "DIR_V": True, "DIR_D1": False, "DIR_D2": False, "CENTERED_RETURN": False,
         "INTERLEAVE": True, "AUTO_MARGIN": True, "FLOW_COMP": False, "TEST_LINE": True}
MACHINE_KEYS = ["BED_X", "BED_Y", "BED_TEMP", "ACCEL", "Z_SAFE", "FEED_Z", "NOZ_OFF_X", "NOZ_OFF_Y",
                "SPRAY_ON_CMD", "SPRAY_OFF_CMD", "SPRAY_PWM_CMD"]
MACHINE_TEXTS = ["START_GCODE", "END_GCODE"]


def resource_path(rel):
    """Caminho de um recurso, dentro ou fora do executável (PyInstaller)."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return os.path.join(base, rel)


class App:
    def __init__(self, root, restore=True):
        self.root = root
        root.title(f"2D SprayPath {__version__}")
        root.geometry("1480x920")
        root.minsize(1100, 700)
        self.spray_model = None
        self.calibration = None          # {"sigma", "Q"}
        self.sub_poly = ()
        self.last = {}
        self.vars, self.bools, self.texts = {}, {}, {}
        self.maps, self.inv, self._widgets = {}, {}, {}
        self._after = None
        self._job = None
        self._pending = None
        apply_theme(root)
        try:
            icon = resource_path(os.path.join("assets", "icon.png"))
            if os.path.exists(icon):
                root.iconphoto(True, tk.PhotoImage(file=icon))
        except tk.TclError:
            pass
        self._build_menu()
        self._build_layout()
        saved = config.load_last() if restore else None
        if saved:
            try:
                self.apply_state(saved, update=False)
            except (ValueError, KeyError, TypeError):
                pass
        self._on_mode_change()
        root.protocol("WM_DELETE_WINDOW", self.close)
        if restore:
            root.after(150, lambda: self.update_preview(quiet=True))

    # ------------------------------------------------------------ menu
    def _build_menu(self):
        mb = tk.Menu(self.root)
        f = tk.Menu(mb, tearoff=0, postcommand=lambda: self._fill_recent())
        f.add_command(label=T("Save parameters..."), command=self.save_preset)
        f.add_command(label=T("Load parameters..."), command=self.load_preset)
        self.recent_menu = tk.Menu(f, tearoff=0)
        f.add_cascade(label=T("Recent parameters"), menu=self.recent_menu)
        f.add_separator()
        f.add_command(label=T("Generate G-code..."), command=self.generate_gcode)
        f.add_command(label=T("Analyze G-code file..."), command=self.analyze_gcode)
        f.add_separator()
        f.add_command(label=T("Quit"), command=self.close)
        mb.add_cascade(label=T("File"), menu=f)
        t = tk.Menu(mb, tearoff=0)
        t.add_command(label=T("Optimize parameters..."), command=lambda: dialogs.optimize_dialog(self))
        t.add_command(label=T("Animate path..."), command=lambda: dialogs.animate_window(self))
        t.add_command(label=T("Compare with measurement..."), command=lambda: dialogs.compare_dialog(self))
        t.add_command(label=T("Calibrate spray footprint..."), command=lambda: dialogs.calibrate_dialog(self))
        mb.add_cascade(label=T("Tools"), menu=t)
        lang = tk.Menu(mb, tearoff=0)
        lang.add_command(label="English", command=lambda: self.change_language("en"))
        lang.add_command(label="Português", command=lambda: self.change_language("pt"))
        mb.add_cascade(label=T("Language"), menu=lang)
        h = tk.Menu(mb, tearoff=0)
        h.add_command(label=T("About the software"), command=lambda: messagebox.showinfo(
            T("About the software"),
            f"2D SprayPath {__version__}\nCreated by Paulo Henrique Eleuterio Falsetti and "
            "Prof. Dr. Carlos Henrique da Silva Santos"))
        mb.add_cascade(label=T("Help"), menu=h)
        self.root.config(menu=mb)

    def _fill_recent(self):
        self.recent_menu.delete(0, "end")
        items = config.recent_presets()
        for p in items:
            self.recent_menu.add_command(label=os.path.basename(p), command=lambda p=p: self._load_file(p))
        if not items:
            self.recent_menu.add_command(label=T("(none)"), state="disabled")

    def change_language(self, lang):
        if lang == config.get_language():
            return
        config.set_language(lang)
        config.save_last(self.collect_state())
        RESTART["flag"] = True
        self.root.destroy()

    def shutdown(self):
        """Cancela temporizadores e cálculos pendentes antes de destruir a janela."""
        if self._after:
            self.root.after_cancel(self._after)
            self._after = None
        self._pending = None
        if self._job is not None:
            self._job.cancel()
        try:
            self.root.update_idletasks()
        except tk.TclError:
            pass

    def close(self):
        config.save_last(self.collect_state())
        self.shutdown()
        self.root.destroy()

    # ------------------------------------------------------------ construtores de campos
    def _row(self, parent, label, key, default, tip=None, unit="", width=11):
        row = parent.grid_size()[1]
        lab = ttk.Label(parent, text=T(label))
        lab.grid(row=row, column=0, sticky="w", pady=2, padx=(0, 6))
        var = tk.StringVar(value=default)
        ent = ttk.Entry(parent, textvariable=var, width=width, justify="right")
        ent.grid(row=row, column=1, sticky="e", pady=2)
        if unit:
            ttk.Label(parent, text=unit, style="Muted.TLabel").grid(row=row, column=2, sticky="w", padx=(3, 0))
        var.trace_add("write", lambda *_: self.schedule())
        self.vars[key] = var
        self._widgets[key] = (lab, ent)
        if tip:
            ToolTip(lab, T(tip))
        return var

    def _combo(self, parent, label, key, tip=None):
        options = COMBOS[key]
        self.maps[key] = {T(l): v for l, v in options}
        self.inv[key] = {v: T(l) for l, v in options}
        row = parent.grid_size()[1]
        lab = ttk.Label(parent, text=T(label))
        lab.grid(row=row, column=0, sticky="w", pady=2, padx=(0, 6))
        var = tk.StringVar(value=T(options[0][0]))
        cb = ttk.Combobox(parent, textvariable=var, values=[T(l) for l, _ in options], state="readonly", width=26)
        cb.grid(row=row, column=1, columnspan=2, sticky="we", pady=2)
        cb.bind("<<ComboboxSelected>>", lambda e: (self._on_mode_change(), self.schedule(0)))
        self.vars[key] = var
        self._widgets[key] = (lab, cb)
        if tip:
            ToolTip(lab, T(tip))
        return var

    def _check(self, parent, text, key, tip=None):
        var = tk.IntVar(value=int(BOOLS[key]))
        cb = ttk.Checkbutton(parent, text=T(text), variable=var, command=lambda: self.schedule(0))
        cb.grid(row=parent.grid_size()[1], column=0, columnspan=3, sticky="w", pady=1)
        self.bools[key] = var
        if tip:
            ToolTip(cb, T(tip))
        return var

    def _text(self, parent, label, key, height=3):
        row = parent.grid_size()[1]
        ttk.Label(parent, text=T(label)).grid(row=row, column=0, columnspan=3, sticky="w")
        t = tk.Text(parent, height=height, width=34, font=FONT, relief="solid", borderwidth=1, wrap="none")
        t.grid(row=row + 1, column=0, columnspan=3, sticky="we", pady=(0, 3))
        t.bind("<KeyRelease>", lambda e: self.schedule())
        self.texts[key] = t
        return t

    def _button(self, parent, text, cmd, style="TButton", **grid):
        b = ttk.Button(parent, text=T(text), command=cmd, style=style)
        b.grid(**grid)
        return b

    def _section(self, title):
        f = ttk.LabelFrame(self.scroll.inner, text=f" {T(title)} ", padding=(8, 4))
        f.pack(fill="x", padx=8, pady=(6, 2))
        f.columnconfigure(1, weight=1)
        return f

    # ------------------------------------------------------------ layout
    def _build_layout(self):
        left = ttk.Frame(self.root)
        left.pack(side="left", fill="y")
        self.scroll = ScrollFrame(left, width=380)
        self.scroll.pack(side="top", fill="both", expand=True)

        f = self._section("Machine profile")
        row = f.grid_size()[1]
        self.machine_var = tk.StringVar(value=T("(custom)"))
        self.machine_cb = ttk.Combobox(f, textvariable=self.machine_var, state="readonly", width=22)
        self.machine_cb.grid(row=row, column=0, columnspan=2, sticky="we", pady=2)
        self.machine_cb.bind("<<ComboboxSelected>>", lambda e: self.pick_machine())
        self._button(f, "Save as...", self.save_machine, row=row, column=2, padx=(4, 0))
        self._button(f, "Delete", self.delete_machine, row=row + 1, column=2, padx=(4, 0))
        self._refresh_machines()

        f = self._section("Nozzle")
        self._row(f, "Nozzle height", "Z_HEIGHT", "10", unit="mm")
        self._row(f, "Safety height", "Z_SAFE", "5", unit="mm")

        f = self._section("Spray footprint")
        self._row(f, "Spray width (90% mass)", "SPRAY_WIDTH", "5", unit="mm")
        r = f.grid_size()[1]
        self._button(f, "Load spray_model.json", self.load_model, row=r, column=0, columnspan=2, sticky="we", pady=2)
        self._button(f, "Use width", self.use_width, row=r, column=2, sticky="we", padx=(4, 0), pady=2)
        self.model_label = ttk.Label(f, text=T("(gaussian from width)"), style="Muted.TLabel")
        self.model_label.grid(row=r + 1, column=0, columnspan=3, sticky="w")

        f = self._section("Substrate")
        self._combo(f, "Shape", "SUB_SHAPE")
        self._row(f, "Width (x) / Diameter", "SUB_W", "50", unit="mm")
        self._row(f, "Length (y)", "SUB_H", "20", unit="mm")
        self._row(f, "Thickness (z)", "SUB_T", "2", unit="mm")
        self._row(f, "Centre X", "SUB_CX", "auto", unit="mm",
                  tip="Position of the substrate centre on the bed. 'auto' = bed centre.")
        self._row(f, "Centre Y", "SUB_CY", "auto", unit="mm")
        r = f.grid_size()[1]
        self.shape_btn = self._button(f, "Load shape file (DXF/SVG/CSV)", self.load_shape_file, row=r, column=0,
                                      columnspan=3, sticky="we", pady=2)
        self.shape_label = ttk.Label(f, text="", style="Muted.TLabel")
        self.shape_label.grid(row=r + 1, column=0, columnspan=3, sticky="w")

        f = self._section("Sample grid")
        self._row(f, "Samples in X", "GRID_NX", "1", tip="Several identical samples on the bed, sprayed in one run "
                                                        "(serpentine order). Centred on the substrate position.")
        self._row(f, "Samples in Y", "GRID_NY", "1")
        self._row(f, "Pitch X (centre to centre)", "GRID_PX", "70", unit="mm")
        self._row(f, "Pitch Y (centre to centre)", "GRID_PY", "40", unit="mm")

        f = self._section("Deposition area (zigzag limit)")
        self._combo(f, "Defined by", "AREA_MODE",
                    tip="Offset: area = substrate edge moved outwards (+) or inwards (−) by X/Y.\n"
                        "Typed: type the area size (and, optionally, shift its centre).")
        self._row(f, "Offset X (each side)", "OFF_X", "0", unit="mm",
                  tip="Distance from the substrate edge to the limit of the zigzag in X. "
                      "For a circle or polygon this is the radial offset.")
        self._row(f, "Offset Y (each side)", "OFF_Y", "0", unit="mm")
        self._row(f, "Area width (x) / Diameter", "AREA_X", "50", unit="mm")
        self._row(f, "Area length (y)", "AREA_Y", "20", unit="mm")
        self._row(f, "Centre shift X", "AREA_DX", "0", unit="mm")
        self._row(f, "Centre shift Y", "AREA_DY", "0", unit="mm")
        self.area_info = ttk.Label(f, text="", style="Muted.TLabel")
        self.area_info.grid(row=f.grid_size()[1], column=0, columnspan=3, sticky="w", pady=(2, 0))

        f = self._section("Path pattern")
        self._combo(f, "Pattern", "PATTERN",
                    tip="Zigzag: parallel lines. Spiral / concentric contours: follow the outline "
                        "(best for circles and ellipses; use low velocity or flow compensation).")
        ttk.Label(f, text=T("Line directions (zigzag; pick one or combine):")).grid(
            row=f.grid_size()[1], column=0, columnspan=3, sticky="w")
        for key in DIRECTION_ORDER:
            self._check(f, DIR_TEXT[key], "DIR_" + key.upper())
        self._row(f, "Extra angles (°)", "ANGLES", "", unit="",
                  tip="Any other angle(s), comma separated, e.g. 30, 60, 120. They are added after the "
                      "selected directions.")
        self._check(f, "Centred return (fill between passed lines)", "CENTERED_RETURN",
                    tip="The zigzag goes forward with lines spaced 2×Step; the return pass runs exactly in the "
                        "middle of each pair of lines already sprayed. The final pitch is still Step, but "
                        "neighbouring lines are not sprayed one right after the other, which reduces "
                        "peaks and valleys.")
        self._check(f, "Interleave layers (offset Δ/m, alternate order)", "INTERLEAVE")
        self._check(f, "Automatic margins / overrun (uniform edges)", "AUTO_MARGIN")
        self._check(f, "Compensate acceleration with spray power (PWM)", "FLOW_COMP",
                    tip="Where the nozzle is still accelerating, braking or turning over the useful area, the "
                        "spray power is reduced in proportion to the speed (M106 S<pwm>), so the dose per area "
                        "stays constant. Needs a spray that responds to PWM.")
        self._row(f, "Minimum PWM", "PWM_MIN", "40", unit="/255")
        self._row(f, "Step", "STEP", "2.25", unit="mm")
        self._row(f, "Max ripple per layer", "MAX_RIPPLE", "2", unit="%")
        r = f.grid_size()[1]
        self._button(f, "Suggest step from spray", self.suggest_step, row=r, column=0, columnspan=3, sticky="we",
                     pady=2)
        self._button(f, "Optimize parameters...", lambda: dialogs.optimize_dialog(self), row=r + 1, column=0,
                     columnspan=3, sticky="we", pady=2)
        self._row(f, "Layers (repetitions)", "ZIGZAGS", "4",
                  tip="Layers cycle through the selected directions in this order.")
        self._row(f, "Velocity", "SPEED", "5000", unit="mm/min")
        self._row(f, "Printer acceleration", "ACCEL", "500", unit="mm/s²")

        f = self._section("Spray control")
        self._combo(f, "Spray ON/OFF", "SPRAY_MODE")
        self._row(f, "Settle after ON", "SETTLE", "0.5", unit="s")
        self._check(f, "Include test / purge line", "TEST_LINE")

        f = self._section("Keep-out zones")
        ttk.Label(f, text=T("One per line: rect x0 y0 x1 y1 | circle cx cy d | ellipse cx cy w l. "
                            "Add h=12 for a clamp height."), style="Muted.TLabel", wraplength=330,
                  justify="left").grid(row=0, column=0, columnspan=3, sticky="w")
        self._text(f, "Spray is switched OFF inside these zones:", "ZONES", height=3)

        f = self._section("Bed")
        self._row(f, "Width (x)", "BED_X", "220", unit="mm")
        self._row(f, "Length (y)", "BED_Y", "220", unit="mm")
        self._row(f, "Temperature (0 = off)", "BED_TEMP", "35", unit="°C")

        f = self._section("Machine / G-code")
        self._row(f, "Z feed rate", "FEED_Z", "600", unit="mm/min")
        self._row(f, "Nozzle offset X", "NOZ_OFF_X", "0", unit="mm",
                  tip="Position of the spray tip relative to the tool reference (the G-code coordinates are "
                      "target − offset).")
        self._row(f, "Nozzle offset Y", "NOZ_OFF_Y", "0", unit="mm")
        for key, label in (("SPRAY_ON_CMD", "Spray ON command"), ("SPRAY_OFF_CMD", "Spray OFF command"),
                           ("SPRAY_PWM_CMD", "Spray PWM command")):
            self._row(f, label, key, STRINGS[key][1], width=16)
        self._text(f, "Extra G-code at start:", "START_GCODE", height=2)
        self._text(f, "Extra G-code at end:", "END_GCODE", height=2)

        # botões fixos
        btns = ttk.Frame(left)
        btns.pack(side="bottom", fill="x", padx=8, pady=6)
        btns.columnconfigure((0, 1), weight=1)
        self._button(btns, "Update preview", self.update_preview, "Accent.TButton", row=0, column=0, sticky="we",
                     padx=2, pady=2)
        self._button(btns, "Generate G-code", self.generate_gcode, "Go.TButton", row=0, column=1, sticky="we",
                     padx=2, pady=2)
        self._button(btns, "Animate path", lambda: dialogs.animate_window(self), row=1, column=0, sticky="we",
                     padx=2, pady=2)
        self._button(btns, "Compare with measurement", lambda: dialogs.compare_dialog(self), row=1, column=1,
                     sticky="we", padx=2, pady=2)
        self._button(btns, "Save parameters", self.save_preset, row=2, column=0, sticky="we", padx=2, pady=2)
        self._button(btns, "Load parameters", self.load_preset, row=2, column=1, sticky="we", padx=2, pady=2)
        self._button(btns, "Analyze G-code file...", self.analyze_gcode, row=3, column=0, columnspan=2, sticky="we",
                     padx=2, pady=2)

        # direita: gráficos
        right = ttk.Frame(self.root)
        right.pack(side="right", fill="both", expand=True)
        status_row = ttk.Frame(right)
        status_row.pack(side="bottom", fill="x")
        self.busy = ttk.Progressbar(status_row, mode="indeterminate", length=90)
        self.status = tk.StringVar(value="")
        self.status_lab = ttk.Label(status_row, textvariable=self.status, style="Status.TLabel", anchor="w",
                                    wraplength=1000, justify="left")
        self.status_lab.pack(side="left", fill="x", expand=True)
        self.fig = Figure(figsize=(12, 8), facecolor=BG)
        gs = self.fig.add_gridspec(2, 2, left=0.06, right=0.97, top=0.95, bottom=0.07, wspace=0.28, hspace=0.32)
        self.ax_xy = self.fig.add_subplot(gs[0, 0])
        self.ax_dose = self.fig.add_subplot(gs[0, 1])
        self.ax_prof = self.fig.add_subplot(gs[1, 0])
        self.ax_z = self.fig.add_subplot(gs[1, 1])
        self.canvas = FigureCanvasTkAgg(self.fig, master=right)
        tb = NavigationToolbar2Tk(self.canvas, right, pack_toolbar=False)
        tb.update()
        tb.pack(side="bottom", fill="x")
        self.canvas.get_tk_widget().pack(side="top", fill="both", expand=True)
        self.cax = self.ax_dose.inset_axes([1.02, 0.0, 0.035, 1.0])
        self._cbar = None

    # ------------------------------------------------------------ estado dos campos
    def val(self, key):
        """Valor interno (independente do idioma) de uma lista de opções."""
        return self.maps[key][self.vars[key].get()]

    def set_val(self, key, value):
        self.vars[key].set(self.inv[key].get(value, self.vars[key].get()))

    def _on_mode_change(self):
        shape, typed = self.val("SUB_SHAPE"), self.val("AREA_MODE") == "typed"
        pattern = self.val("PATTERN")

        def enable(key, on):
            lab, ent = self._widgets[key]
            if isinstance(ent, ttk.Combobox):
                ent.configure(state="readonly" if on else "disabled")
            else:
                ent.state(["!disabled"] if on else ["disabled"])
            lab.configure(foreground=TEXT if on else MUTED)

        circle, poly = shape == "circle", shape == "polygon"
        enable("SUB_W", not poly)
        enable("SUB_H", not circle and not poly)
        self.shape_btn.state(["!disabled"] if poly else ["disabled"])
        self.shape_label.configure(text=(T("%d vertices loaded") % len(self.sub_poly)) if poly and self.sub_poly
                                   else (T("Load a file to define the outline") if poly else ""))
        for k in ("OFF_X", "OFF_Y"):
            enable(k, not typed and not ((circle or poly) and k == "OFF_Y"))
        enable("AREA_X", typed)
        enable("AREA_Y", typed and not circle)
        enable("AREA_DX", typed)
        enable("AREA_DY", typed)
        enable("ANGLES", pattern == "zigzag")

    # ------------------------------------------------------------ leitura dos campos
    def _num(self, key, integer=False):
        txt = self.vars[key].get().strip().replace(",", ".")
        try:
            v = float(txt)
        except ValueError:
            raise ValueError(f"{T('Invalid number in field')} '{key}': '{txt}'")
        return int(round(v)) if integer else v

    def read_settings(self):
        kw = {attr: self._num(key, integer=is_int) for key, (attr, _, is_int) in NUMERIC.items()}
        for key, attr in OPTIONAL.items():
            txt = self.vars[key].get().strip().lower()
            kw[attr] = None if txt in ("", "auto") else self._num(key)
        for key, (attr, _) in STRINGS.items():
            if attr:
                kw[attr] = self.vars[key].get().strip()
        for key, attr in TEXTS.items():
            kw[attr] = self.texts[key].get("1.0", "end").strip()
        named = tuple(d for d in DIRECTION_ORDER if self.bools["DIR_" + d.upper()].get())
        dirs = named + parse_directions(self.vars["ANGLES"].get())
        cal = self.calibration or {}
        return Settings(
            spray_model=self.spray_model, cal_sigma=cal.get("sigma"), cal_Q=cal.get("Q"),
            sub_shape=self.val("SUB_SHAPE"), sub_poly=tuple(self.sub_poly), area_mode=self.val("AREA_MODE"),
            pattern=self.val("PATTERN"), directions=dirs, spray_mode=self.val("SPRAY_MODE"),
            centered_return=bool(self.bools["CENTERED_RETURN"].get()),
            interleave=bool(self.bools["INTERLEAVE"].get()), auto_margin=bool(self.bools["AUTO_MARGIN"].get()),
            flow_comp=bool(self.bools["FLOW_COMP"].get()), test_line=bool(self.bools["TEST_LINE"].get()), **kw)

    # ------------------------------------------------------------ atualização
    def schedule(self, delay=700):
        if self._after:
            self.root.after_cancel(self._after)
        self._after = self.root.after(delay, lambda: self.update_preview(quiet=True))

    def set_status(self, text, level=INFO):
        self.status.set(text)
        self.status_lab.configure(foreground={ERROR: C_ERROR, WARNING: WARN}.get(level, TEXT))

    def calculate(self, quiet=False):
        """Cálculo síncrono (usado ao gerar o G-code e no teste automático)."""
        try:
            s = self.read_settings()
            result = compute(s)
        except (ValueError, OSError, KeyError) as exc:
            self.set_status(f"✖ {T(str(exc))}", ERROR)
            if not quiet:
                messagebox.showerror(T("Error"), T(str(exc)))
            return None
        result["settings"] = s
        return result

    def update_preview(self, quiet=False, sync=False):
        if self._after:
            self.root.after_cancel(self._after)
            self._after = None
        try:
            s = self.read_settings()
        except ValueError as exc:
            self.set_status(f"✖ {exc}", ERROR)
            if not quiet:
                messagebox.showerror(T("Error"), str(exc))
            return
        if sync:
            r = self.calculate(quiet)
            if r:
                self._show(r)
            return
        if self._job is not None:
            self._pending = (s, quiet)
            return
        self._start(s, quiet)

    def _start(self, s, quiet):
        def work(report):
            fp, fw = make_footprint(s)
            r = compute(s, fp, fw)
            r["settings"] = s
            return r

        def done(r):
            self._finish()
            if self._pending is None:
                self._show(r)

        def fail(exc):
            self._finish()
            if self._pending is None:
                msg = T(str(exc))
                self.set_status(f"✖ {msg}", ERROR)
                if not quiet and isinstance(exc, (ValueError, OSError)):
                    messagebox.showerror(T("Error"), msg)

        self.busy.pack(side="right", padx=6, pady=2)
        self.busy.start(12)
        self._job = Job(self.root, work, done, fail)

    def _finish(self):
        self._job = None
        self.busy.stop()
        self.busy.pack_forget()
        if self._pending:
            s, q = self._pending
            self._pending = None
            self._start(s, q)

    def _show(self, r):
        self.last = r
        s, plan, fp, dm = r["settings"], r["plan"], r["fp"], r["dm"]
        area = r["area"]
        extra = f" × {len(r['areas'])}" if len(r["areas"]) > 1 else ""
        self.area_info.configure(text=f"→ {T('area')}: {area.width:g} × {area.length:g} mm"
                                      f"{' (' + T(area.kind) + ')' if area.kind != 'rect' else ''}{extra}")
        self._draw_path(r)
        self._draw_dose(dm, r["subs"], r["areas"], fp, r["u_sub"], r["u_area"],
                        f"{T('Simulated deposition')} ({T('ripple/layer')} {r['ripple_layer'] * 100:.1f}%)",
                        n=len(r["areas"]))
        self._draw_profiles(dm, r["sub"], r["areas"][0] if r["areas"] else None)
        self._draw_side(r["sub"], fp, s)
        self.canvas.draw_idle()
        msgs = [(ERROR, "✖ " + T(m)) for l, m in r["checks"] if l == ERROR]
        msgs += [(WARNING, "⚠ " + T(m)) for l, m in r["checks"] if l == WARNING]
        msgs += [(WARNING, "⚠ " + T(w)) for w in plan.warnings]
        if msgs:
            top = ERROR if any(l == ERROR for l, _ in msgs) else WARNING
            self.set_status(" | ".join(m for _, m in msgs[:3]) + (f"  (+{len(msgs) - 3})" if len(msgs) > 3 else ""),
                            top)
        else:
            self.set_status(fp.describe().replace("\n", " | "), INFO)

    # ------------------------------------------------------------ gráficos
    def patch(self, region, **kw):
        if region.kind == "ellipse":
            return Ellipse((region.cx, region.cy), region.width, region.length, fill=False, **kw)
        if region.kind == "polygon":
            return Polygon(list(region.pts), closed=True, fill=False, **kw)
        x0, y0, x1, y1 = region.bbox
        return Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, **kw)

    def _style_axes(self, ax):
        ax.set_facecolor(PANEL)
        ax.grid(True, color="#e5e7eb", lw=0.7)
        ax.tick_params(labelsize=8)
        for sp in ax.spines.values():
            sp.set_color("#9ca3af")

    @staticmethod
    def _color(tok):
        if tok in DIR_COLORS:
            return DIR_COLORS[tok]
        if tok in ("spiral", "concentric"):
            return DIR_COLORS["h"]
        return EXTRA_COLORS[sum(map(ord, tok)) % len(EXTRA_COLORS)]

    def _draw_path(self, r):
        plan, s = r["plan"], r["settings"]
        ax = self.ax_xy
        ax.clear()
        self._style_axes(ax)
        for i, (sub, area) in enumerate(zip(r["subs"], r["areas"])):
            ax.add_patch(self.patch(sub, lw=2.5, ec="red", ls="--",
                                    label=T("Substrate boundaries") if i == 0 else None))
            ax.add_patch(self.patch(area, lw=1.4, ec="black", label=T("Deposition area") if i == 0 else None))
        for k, (z, _) in enumerate(s.zones()):
            ax.add_patch(self.patch(z, lw=1.2, ec="#6b7280", ls="-.", hatch="//",
                                    label=T("Keep-out zone") if k == 0 else None))
        groups = {}

        def put(key, seg, **style):
            g = groups.setdefault(key, ([], [], style))
            g[0].extend([seg.x0, seg.x1, None])
            g[1].extend([seg.y0, seg.y1, None])

        for sg in plan.segments:
            if sg.kind == "pass":
                o = plan.layer_info[sg.layer]["orientation"]
                if o in DIR_SHORT:
                    lab = T(DIR_SHORT[o])
                elif o in ("spiral", "concentric"):
                    lab = T("Pass") + " " + T(o)
                else:
                    lab = f"{T('Pass')} {o}°"
                put(o, sg, color=self._color(o), lw=1, label=lab)
            elif sg.kind == "test":
                put("test", sg, color="purple", lw=2, ls="--", label=T("Test line"))
            elif sg.spray:
                put("aux", sg, color="orange", lw=0.8, label=T("Spray ON (outside area)"))
            else:
                put("off", sg, color="gray", lw=0.8, ls=":", label=T("Travel (spray OFF)"))
        for gx, gy, style in groups.values():
            ax.plot(gx, gy, **style)
        bx0, by0, bx1, by1 = plan.bbox
        sx0 = min(sub.bbox[0] for sub in r["subs"])
        sy0 = min(sub.bbox[1] for sub in r["subs"])
        sx1 = max(sub.bbox[2] for sub in r["subs"])
        sy1 = max(sub.bbox[3] for sub in r["subs"])
        pad = 15
        ax.set_xlim(max(0, min(bx0, sx0) - pad), min(s.bed_x, max(bx1, sx1) + pad))
        ax.set_ylim(max(0, min(by0, sy0) - pad - (15 if plan.params.test_line else 0)),
                    min(s.bed_y, max(by1, sy1) + pad))
        ax.set_title(T("Spray movement - plane x-y"), fontsize=10, fontweight="bold")
        ax.set_xlabel("X (mm)", fontsize=8)
        ax.set_ylabel("Y (mm)", fontsize=8)
        ax.set_aspect("equal", adjustable="box")
        ax.legend(loc="upper left", fontsize=6.5, framealpha=0.85)
        ax.text(0.98, 0.02, f"{T('Estimated time')}: {r['dm'].total_time_s / 60:.2f} min\n"
                            f"{T('margins')}: {T('side')} {plan.params.edge_margin:.1f} / "
                            f"{T('overrun')} {plan.params.overrun:.1f} mm",
                transform=ax.transAxes, ha="right", va="bottom", fontsize=7.5,
                bbox=dict(facecolor="white", alpha=0.8, edgecolor="#cbd5e1"))

    def _draw_dose(self, dm, subs, areas, fp, u_sub, u_area, title, n=1):
        ax = self.ax_dose
        ax.clear()
        self._style_axes(ax)
        ext = [dm.x[0] - dm.dx / 2, dm.x[-1] + dm.dx / 2, dm.y[0] - dm.dx / 2, dm.y[-1] + dm.dx / 2]
        ref = dm.roi_region((areas or subs)[0])
        vmax = max(float(np.percentile(ref, 99.5)) * 1.15, 1e-12) if ref.size else None
        im = ax.imshow(dm.D, origin="lower", extent=ext, cmap="viridis", vmin=0, vmax=vmax, interpolation="nearest")
        for sub in subs:
            ax.add_patch(self.patch(sub, lw=2, ec="red", ls="--"))
        for a in areas or []:
            ax.add_patch(self.patch(a, lw=1.2, ec="white"))
        self.cax.clear()
        self._cbar = self.fig.colorbar(im, cax=self.cax)
        self._cbar.set_label(f"{T('dose')} [{fp.unit}]", fontsize=8)
        self._cbar.ax.tick_params(labelsize=7)
        ax.set_title(title, fontsize=10, fontweight="bold")
        ax.set_xlabel("X (mm)", fontsize=8)
        ax.set_ylabel("Y (mm)", fontsize=8)
        ax.set_aspect("equal", adjustable="box")
        ax.grid(False)
        worst = f" ({T('worst of')} {n})" if n > 1 else ""
        txt = (f"{T('Substrate')}{worst}: CV = {u_sub['cv'] * 100:.2f}%  "
               f"(min/mean {u_sub['min_rel']:.3f}, max/mean {u_sub['max_rel']:.3f})\n"
               f"{T('mean')} = {u_sub['mean']:.4g} {fp.unit}")
        th = fp.thickness_um(u_sub["mean"])
        if th is not None:
            txt += f"  (≈ {th:.2f} µm)"
        ax.text(0.02, 0.98, txt, transform=ax.transAxes, va="top", ha="left", fontsize=7.5,
                bbox=dict(facecolor="white", alpha=0.85, edgecolor="#cbd5e1"))

    def _draw_profiles(self, dm, sub, area):
        ax = self.ax_prof
        ax.clear()
        self._style_axes(ax)
        ref = dm.roi_region(area if area is not None else sub)
        m = float(ref.mean()) if ref.size and ref.mean() > 0 else 1.0
        x, px = dm.profile("x", sub.cy)
        y, py = dm.profile("y", sub.cx)
        ax.plot(x - sub.cx, px / m, color="tab:blue", lw=1.3, label=T("along X (y = centre)"))
        ax.plot(y - sub.cy, py / m, color="tab:green", lw=1.3, label=T("along Y (x = centre)"))
        for e in (-sub.hx, sub.hx, -sub.hy, sub.hy):
            ax.axvline(e, color="red", ls="--", lw=0.8)
        ax.axhspan(0.98, 1.02, color="gray", alpha=0.15, label="±2%")
        ax.set_ylim(0, max(1.3, float(min(np.nanmax(px / m), np.nanmax(py / m), 3)) * 1.05))
        ax.set_xlabel(T("distance from substrate centre (mm)"), fontsize=8)
        ax.set_ylabel(T("dose / mean"), fontsize=8)
        ax.set_title(T("Dose profiles"), fontsize=10, fontweight="bold")
        ax.legend(loc="lower center", fontsize=7)

    def _draw_side(self, sub, fp, s):
        ax = self.ax_z
        ax.clear()
        self._style_axes(ax)
        w = sub.width
        thick = s.sub_t if s.sub_t <= s.z_height else max(s.z_height - 1, 0.1)
        ax.add_patch(Rectangle((0, 0), w, thick, lw=2, ec="black", fc="gray", alpha=0.5,
                               label=T("Substrate thickness")))
        bx, size = w / 2, 5
        ax.add_patch(Polygon([[bx - size, s.z_height + size], [bx + size, s.z_height + size], [bx, s.z_height]],
                             closed=True, color="purple", label=T("Nozzle")))
        r90 = fp.r90
        ax.add_patch(Polygon([[bx - r90, 0], [bx + r90, 0], [bx, s.z_height]], closed=True, facecolor="lightblue",
                             edgecolor="blue", linewidth=2, alpha=0.3,
                             label=f"{T('Spray')} (90% {T('mass')}, Ø {2 * r90:.1f} mm)"))
        ax.hlines(s.z_safe, 0, w, colors="brown", linestyles="--", linewidth=2, label=T("Safe height"))
        ax.set_xlim(0, w)
        ax.set_ylim(0, s.z_height + 10)
        ax.set_xlabel("X (mm)", fontsize=8)
        ax.set_ylabel("Z (mm)", fontsize=8)
        ax.set_title(T("Side view - plane x-z"), fontsize=10, fontweight="bold")
        ax.legend(loc="upper right", fontsize=7)

    # ------------------------------------------------------------ ações
    def suggest_step(self):
        try:
            s = self.read_settings()
            fp, _ = make_footprint(s)
            max_r = self._num("MAX_RIPPLE") / 100.0
        except (ValueError, OSError) as exc:
            messagebox.showerror(T("Error"), str(exc))
            return
        d = fp.suggest_pitch(max_r)
        if s.interleave and s.directions and s.pattern == "zigzag":
            m = max(1, -(-s.layers // len(s.directions)))      # camadas por orientação
            msg = (T("Step for ripple ≤ %g%% in EACH layer: %.2f mm\nWith interleaving (%d layer(s) per direction) "
                     "the summed layers reach the same ripple with a step up to %.2f mm.\n\nUse %.2f mm?")
                   % (max_r * 100, d, m, d * m, d))
        else:
            msg = T("Step for ripple ≤ %g%%: %.2f mm\n\nUse this value?") % (max_r * 100, d)
        if messagebox.askyesno(T("Step suggestion"), msg):
            self.vars["STEP"].set(f"{d:.2f}")
            self.update_preview()

    def load_model(self):
        path = filedialog.askopenfilename(title="spray_model.json (SprayCoater Precision)",
                                          filetypes=[("Spray model (*.json)", "*.json")])
        if not path:
            return
        try:
            SprayFootprint.from_model_json(path, self._num("Z_HEIGHT"))
        except Exception as exc:
            messagebox.showerror(T("Error"), f"{T('Could not read the model')}:\n{exc}")
            return
        self.spray_model = path
        self.calibration = None
        self.update_calibration_label()
        self.update_preview()

    def use_width(self):
        self.spray_model = None
        self.calibration = None
        self.update_calibration_label()
        self.update_preview()

    def update_calibration_label(self):
        if self.calibration:
            self.model_label.configure(text=f"{T('calibrated')}: σ = {self.calibration['sigma']:.3f} mm")
        elif self.spray_model:
            self.model_label.configure(text=os.path.basename(self.spray_model))
        else:
            self.model_label.configure(text=T("(gaussian from width)"))

    def load_shape_file(self):
        path = filedialog.askopenfilename(filetypes=[("Outline", "*.dxf *.svg *.csv *.txt"), ("All", "*")])
        if not path:
            return
        try:
            pts, warns = load_shape(path)
        except Exception as exc:
            messagebox.showerror(T("Error"), str(exc))
            return
        self.sub_poly = tuple(pts)
        if warns:
            messagebox.showinfo(T("Shape"), "\n".join(T(w) for w in warns))
        self._on_mode_change()
        self.update_preview()

    # ---- perfis de máquina ----
    def _refresh_machines(self, select=None):
        names = config.list_machines()
        self.machine_cb["values"] = [T("(custom)")] + names
        self.machine_var.set(select if select in names else T("(custom)"))

    def machine_state(self):
        d = {k: self.vars[k].get() for k in MACHINE_KEYS}
        d.update({k: self.texts[k].get("1.0", "end").strip() for k in MACHINE_TEXTS})
        return d

    def pick_machine(self):
        name = self.machine_var.get()
        if name == T("(custom)"):
            return
        try:
            d = config.load_machine(name)
        except (OSError, ValueError) as exc:
            messagebox.showerror(T("Error"), str(exc))
            return
        for k in MACHINE_KEYS:
            if k in d:
                self.vars[k].set(str(d[k]))
        for k in MACHINE_TEXTS:
            if k in d:
                self.texts[k].delete("1.0", "end")
                self.texts[k].insert("1.0", d[k])
        self.update_preview()

    def save_machine(self):
        name = simpledialog.askstring(T("Machine profile"), T("Profile name:"), parent=self.root)
        if not name:
            return
        config.save_machine(name, self.machine_state())
        self._refresh_machines(select=name.strip())

    def delete_machine(self):
        name = self.machine_var.get()
        if name != T("(custom)") and messagebox.askyesno(T("Machine profile"), f"{T('Delete')} '{name}'?"):
            config.delete_machine(name)
            self._refresh_machines()

    # ---- G-code ----
    def generate_gcode(self):
        r = self.calculate()
        if r is None:
            return
        errors = [T(m) for l, m in r["checks"] if l == ERROR]
        warns = [T(m) for l, m in r["checks"] if l == WARNING] + [T(w) for w in r["plan"].warnings]
        if errors:
            messagebox.showerror(T("Pre-flight check failed"), "\n\n".join(errors))
            return
        if warns and not messagebox.askyesno(T("Warnings"), "\n\n".join(warns) + "\n\n" + T("Generate anyway?")):
            return
        out = filedialog.asksaveasfilename(defaultextension=".gcode", filetypes=[("G-code files", "*.gcode")])
        if not out:
            return
        with open(out, "w") as f:
            f.write("\n".join(r["gcode"]))
        side = os.path.splitext(out)[0] + "_plan.json"
        fp, s = r["fp"], r["settings"]
        with open(side, "w") as f:
            json.dump({"format": "spraypath-plan", "version": 3, "software": f"2D SprayPath {__version__}",
                       "gcode": os.path.basename(out), "plan": r["plan"].to_dict(),
                       "machine": r["machine"].to_dict(),
                       "footprint": {"source": fp.source, "Q": fp.Q, "sigma_eff": fp.sigma_eff, "r90": fp.r90,
                                     "unit": fp.unit, "height": fp.height},
                       "predicted": {"area": r["u_area"], "substrate": r["u_sub"],
                                     "per_sample_cv": [u["cv"] for u in r["u_areas"]],
                                     "ripple_single_layer": r["ripple_layer"],
                                     "thickness_um": fp.thickness_um(r["u_sub"]["mean"]),
                                     "time_s_with_accel": r["dm"].total_time_s},
                       "substrates": [{"shape": s.sub_shape, "bbox": sb.bbox} for sb in r["subs"]],
                       "areas": [{"shape": a.kind, "bbox": a.bbox} for a in r["areas"]],
                       "checks": r["checks"]}, f, indent=2, ensure_ascii=False)
        messagebox.showinfo(T("Success"), f"{T('G-code saved to')}:\n{out}\n{T('Plan')}: {side}\n\n"
                                          f"{T('Estimated time')}: {r['dm'].total_time_s / 60:.2f} min")

    def analyze_gcode(self):
        """Simula a deposição de um G-code qualquer (versões antigas, SprayCoater etc.)."""
        path = filedialog.askopenfilename(filetypes=[("G-code files", "*.gcode *.gco *.nc"), ("All", "*")])
        if not path:
            return
        with open(path, "r", errors="replace") as f:
            text = f.read()
        manual = "M106" not in text.upper() or messagebox.askyesno(
            "Spray", T("The file has M106/M107.\nConsider the spray ON all the time (manual switching)?"))
        try:
            s = self.read_settings()
            fp, _ = make_footprint(s)
            moves = parse_gcode(text, spray_initially_on=manual,
                                xy_offset=(s.nozzle_off_x, s.nozzle_off_y))
            if manual:
                for m in moves:
                    m.spray = True
            dm = deposition_map(moves, fp, accel=s.accel)
            sub = s.base_substrate()
            u = uniformity(dm.roi_region(sub))
        except Exception as exc:
            messagebox.showerror(T("Error"), f"{T('Simulation failed')}:\n{exc}")
            return
        self._draw_dose(dm, [sub], [], fp, u, u, f"{T('Deposition')} - {os.path.basename(path)}")
        self._draw_profiles(dm, sub, None)
        self.canvas.draw_idle()

    # ------------------------------------------------------------ presets
    def collect_state(self):
        data = {}
        for k, var in self.vars.items():
            data[k] = self.val(k) if k in COMBOS else var.get()
        data.update({k: v.get() for k, v in self.bools.items()})
        data.update({k: t.get("1.0", "end").strip() for k, t in self.texts.items()})
        data.update(SPRAY_MODEL=self.spray_model, SUB_POLY=[list(p) for p in self.sub_poly],
                    CAL=self.calibration, FORMAT=16)
        return data

    def apply_state(self, data, update=True):
        for key, var in self.vars.items():
            if key not in data:
                continue
            if key in COMBOS:
                v = data[key]
                allowed = [val for _, val in COMBOS[key]]
                if v not in allowed:                       # presets antigos guardavam o rótulo em inglês
                    v = dict(COMBOS[key]).get(v)
                if v:
                    self.set_val(key, v)
            else:
                var.set(str(data[key]))
        for key, var in self.bools.items():
            if key in data:
                var.set(int(data[key]))
        for key, t in self.texts.items():
            if key in data:
                t.delete("1.0", "end")
                t.insert("1.0", data[key])
        if "FORMAT" not in data:                          # presets das versões 13/14
            self.vars["ANGLES"].set("")
            if "TEST_LINE_ON" in data:
                self.bools["TEST_LINE"].set(int(data["TEST_LINE_ON"]))
            dirs = {"cross": ("h", "v"), "x": ("h",), "y": ("v",)}.get(data.get("PATTERN", "cross"), ("h", "v"))
            for d in DIRECTION_ORDER:
                self.bools["DIR_" + d.upper()].set(int(d in dirs))
            self.set_val("PATTERN", "zigzag")
            if "AREA_X" in data:
                self.set_val("AREA_MODE", "typed")
        sm = data.get("SPRAY_MODEL")
        self.spray_model = sm if sm and os.path.exists(sm) else None
        self.calibration = data.get("CAL") or None
        self.sub_poly = tuple(tuple(p) for p in data.get("SUB_POLY") or ())
        self.update_calibration_label()
        self._on_mode_change()
        if update:
            self.update_preview()

    def save_preset(self):
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("Preset (*.json)", "*.json")])
        if not path:
            return
        with open(path, "w") as f:
            json.dump(self.collect_state(), f, indent=4)
        config.add_recent(path)
        messagebox.showinfo(T("Success"), T("Parameters saved."))

    def load_preset(self):
        path = filedialog.askopenfilename(filetypes=[("Preset (*.json)", "*.json")])
        if path:
            self._load_file(path)

    def _load_file(self, path):
        try:
            with open(path, "r") as f:
                data = json.load(f)
            self.apply_state(data)
        except (OSError, ValueError, TypeError) as exc:
            messagebox.showerror(T("Error"), f"{T('Could not read the preset')}:\n{exc}")
            return
        config.add_recent(path)

    # ------------------------------------------------------------ scripts / teste automático
    def set_values(self, **kw):
        """Atribui campos por chave (para o teste automático e para scripts)."""
        for k, v in kw.items():
            if k in COMBOS:
                self.set_val(k, v)
            elif k in self.bools:
                self.bools[k].set(int(v))
            elif k in self.texts:
                self.texts[k].delete("1.0", "end")
                self.texts[k].insert("1.0", v)
            else:
                self.vars[k].set(str(v))
        self._on_mode_change()


SELFTEST_CASES = [
    {},
    dict(SUB_SHAPE="circle", SUB_W=30, OFF_X=2, DIR_D1=True, DIR_D2=True, CENTERED_RETURN=True),
    dict(SUB_SHAPE="ellipse", SUB_W=50, SUB_H=25, PATTERN="spiral", SPEED=1500, FLOW_COMP=True, ZIGZAGS=2),
    dict(SUB_SHAPE="rectangle", SUB_W=40, SUB_H=20, PATTERN="zigzag", DIR_V=False, DIR_H=True, ANGLES="30, 120",
         ZIGZAGS=3, GRID_NX=2, GRID_NY=2, ZONES="rect 150 100 160 120 h=3"),
]


def run_selftest(out_path=None):
    """Abre a interface, exercita cálculo, desenho e ferramentas e fecha. Devolve 0 se tudo funcionou."""
    log = []
    ok = True
    root = tk.Tk()
    app = None
    try:
        app = App(root, restore=False)
        root.update()
        defaults = app.collect_state()
        for i, case in enumerate(SELFTEST_CASES):
            app.apply_state(defaults, update=False)
            app.set_values(**case)
            app.update_preview(quiet=True, sync=True)
            r = app.last
            cv = r["u_area"]["cv"]
            root.update()
            app.canvas.draw()
            log.append(f"case {i}: CV = {cv:.4f}, lines = {len(r['gcode'])}")
            if not cv < 0.15:
                raise AssertionError(f"case {i}: CV too high ({cv})")
        from .animation import build_frames
        from .compare import compare
        from .optimize import optimize
        r = app.last
        fr = build_frames(r["moves"], r["fp"], 500, (r["dm"].x[0], r["dm"].y[0], r["dm"].x[-1], r["dm"].y[-1]),
                          n_frames=4)
        log.append(f"animation frames: {len(fr['frames'])}")
        dm = r["dm"]
        c = compare(dm, (dm.x[::4], dm.y[::4], dm.D[::4, ::4]), r["areas"][0])
        log.append(f"compare rmse = {c['metrics']['rmse']:.4f}")
        res = optimize(app.read_settings(), max_layers=2)
        log.append(f"optimize candidates = {len(res)}")
        state = app.collect_state()
        app.apply_state(state, update=False)
        json.dumps(state)
        log.append("OK")
    except Exception as exc:  # noqa: BLE001
        ok = False
        import traceback
        log.append("FAILED: " + "".join(traceback.format_exception(exc)))
    finally:
        try:
            if app:
                app.shutdown()
            root.destroy()
        except tk.TclError:
            pass
    text = "\n".join(log)
    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    elif sys.stdout:
        print(text)
    return 0 if ok else 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in argv:
        out = argv[argv.index("--selftest-out") + 1] if "--selftest-out" in argv else None
        os.environ.setdefault("SPRAYPATH_HOME", os.path.join(os.path.expanduser("~"), ".spraypath_selftest"))
        set_language("en")
        return run_selftest(out)
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    while True:
        set_language(config.get_language())
        RESTART["flag"] = False
        root = tk.Tk()
        App(root)
        root.mainloop()
        if not RESTART["flag"]:
            return 0


if __name__ == "__main__":
    sys.exit(main())
