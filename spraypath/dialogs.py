"""Diálogos da interface: otimizar, calibrar a pegada, comparar com medição e animar o percurso."""
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from .animation import build_frames
from .calibration import fit_line_profile, load_profile
from .compare import compare, load_measurement
from .i18n import T
from .optimize import optimize
from .ui_common import BG, PANEL, FONT_B, Job


def _toplevel(app, title, size):
    top = tk.Toplevel(app.root)
    top.title(title)
    top.geometry(size)
    top.configure(bg=BG)
    top.transient(app.root)
    return top


def _entry(parent, label, default, row, width=10):
    ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=2, padx=(0, 6))
    var = tk.StringVar(value=default)
    ttk.Entry(parent, textvariable=var, width=width, justify="right").grid(row=row, column=1, sticky="e", pady=2)
    return var


def _num(var, name, optional=False):
    t = var.get().strip().replace(",", ".")
    if optional and not t:
        return None
    try:
        return float(t)
    except ValueError:
        raise ValueError(f"{T('Invalid number in field')} '{name}': '{t}'")


# ------------------------------------------------------------------ otimização
def optimize_dialog(app):
    try:
        s = app.read_settings()
    except ValueError as exc:
        messagebox.showerror(T("Error"), str(exc))
        return
    top = _toplevel(app, T("Optimize parameters"), "760x520")
    frm = ttk.Frame(top, padding=10)
    frm.pack(fill="both", expand=True)
    form = ttk.Frame(frm)
    form.pack(fill="x")
    kinds = [T("None (keep velocity and layers)"), T("Target dose (model units)"), T("Target thickness (µm)")]
    ttk.Label(form, text=T("Goal")).grid(row=0, column=0, sticky="w")
    kind = tk.StringVar(value=kinds[0])
    ttk.Combobox(form, textvariable=kind, values=kinds, state="readonly", width=32).grid(row=0, column=1, sticky="we")
    tgt = _entry(form, T("Target value"), "", 1)
    tmax = _entry(form, T("Max time (min, optional)"), "", 2)
    vmin = _entry(form, T("Min velocity (mm/min)"), "300", 3)
    vmax = _entry(form, T("Max velocity (mm/min)"), "12000", 4)
    lmax = _entry(form, T("Max layers"), "6", 5)
    ttk.Label(frm, style="Muted.TLabel", wraplength=720, justify="left", text=T(
        "Tries several steps, layers and (with a target) velocities, simulates each one and ranks them by "
        "predicted non-uniformity (CV). Pick a row and press Apply.")).pack(fill="x", pady=6)
    cols = ("step", "layers", "speed", "centred", "cv", "time", "result")
    heads = (T("Step (mm)"), T("Layers"), T("Velocity (mm/min)"), T("Centred return"), T("CV (%)"), T("Time (min)"),
             T("Mean dose / thickness"))
    tree = ttk.Treeview(frm, columns=cols, show="headings", height=10)
    for c, h in zip(cols, heads):
        tree.heading(c, text=h)
        tree.column(c, width=95, anchor="center")
    tree.pack(fill="both", expand=True)
    bar = ttk.Progressbar(frm, mode="determinate")
    bar.pack(fill="x", pady=4)
    info = tk.StringVar()
    ttk.Label(frm, textvariable=info, style="Muted.TLabel").pack(fill="x")
    results, job = [], [None]

    def run():
        try:
            k = kinds.index(kind.get())
            v = _num(tgt, "target") if k else None
            kw = dict(target_dose_value=v if k == 1 else None, target_um=v if k == 2 else None,
                      max_time_min=_num(tmax, "max time", True), vmin=_num(vmin, "vmin"), vmax=_num(vmax, "vmax"),
                      max_layers=int(_num(lmax, "layers")))
            s2 = app.read_settings()
        except ValueError as exc:
            messagebox.showerror(T("Error"), str(exc))
            return
        run_btn.state(["disabled"])
        info.set(T("Optimizing..."))
        tree.delete(*tree.get_children())

        def work(report):
            return optimize(s2, progress=report, cancel=lambda: job[0].cancelled, **kw)

        def done(res):
            run_btn.state(["!disabled"])
            results[:] = res
            for i, c in enumerate(res):
                last = (f"{c.thickness_um:.2f} µm" if c.thickness_um else f"{c.mean_dose:.4g}")
                tree.insert("", "end", iid=str(i), values=(f"{c.step:.2f}", c.layers, f"{c.speed:.0f}",
                                                           T("yes") if c.centered_return else T("no"),
                                                           f"{c.cv * 100:.2f}", f"{c.time_min:.2f}", last))
            info.set(T("Done.") if res else T("No combination met the constraints."))
            bar["value"] = 0

        def fail(exc):
            run_btn.state(["!disabled"])
            info.set("")
            messagebox.showerror(T("Error"), str(exc))

        job[0] = Job(app.root, work, done, fail, lambda i, n: bar.configure(maximum=max(n, 1), value=i))

    def apply():
        sel = tree.selection()
        if not sel:
            return
        c = results[int(sel[0])]
        app.vars["STEP"].set(f"{c.step:.2f}")
        app.vars["ZIGZAGS"].set(str(c.layers))
        app.vars["SPEED"].set(f"{c.speed:.0f}")
        app.bools["CENTERED_RETURN"].set(int(c.centered_return))
        app.update_preview()

    btns = ttk.Frame(frm)
    btns.pack(fill="x", pady=6)
    run_btn = ttk.Button(btns, text=T("Run"), style="Accent.TButton", command=run)
    run_btn.pack(side="left")
    ttk.Button(btns, text=T("Apply selected"), command=apply).pack(side="left", padx=6)
    ttk.Button(btns, text=T("Close"), command=lambda: (job[0] and job[0].cancel(), top.destroy())).pack(side="right")


# ------------------------------------------------------------------ calibração
def calibrate_dialog(app):
    top = _toplevel(app, T("Calibrate spray footprint"), "720x560")
    frm = ttk.Frame(top, padding=10)
    frm.pack(fill="both", expand=True)
    ttk.Label(frm, style="Muted.TLabel", wraplength=680, justify="left", text=T(
        "Spray a single straight line at a known velocity, measure the transverse profile "
        "(CSV: position in mm, value) and load it here. A Gaussian is fitted to get the footprint width "
        "and the deposition rate.")).pack(fill="x")
    form = ttk.Frame(frm)
    form.pack(fill="x", pady=6)
    path = tk.StringVar()
    ttk.Entry(form, textvariable=path, width=48).grid(row=0, column=0, columnspan=2, sticky="we")
    speed = _entry(form, T("Velocity of the test line (mm/min)"), app.vars["SPEED"].get(), 1)
    fig = Figure(figsize=(6.4, 3.6), facecolor=BG)
    ax = fig.add_subplot(111)
    canvas = FigureCanvasTkAgg(fig, master=frm)
    canvas.get_tk_widget().pack(fill="both", expand=True)
    out = tk.StringVar()
    ttk.Label(frm, textvariable=out, font=FONT_B, justify="left").pack(fill="x", pady=4)
    state = {}

    def browse():
        f = filedialog.askopenfilename(parent=top, filetypes=[("CSV/TXT", "*.csv *.txt *.dat"), ("All", "*")])
        if f:
            path.set(f)

    def fit():
        try:
            pos, val = load_profile(path.get())
            r = fit_line_profile(pos, val, _num(speed, "velocity"))
        except (ValueError, OSError, RuntimeError) as exc:
            messagebox.showerror(T("Error"), str(exc), parent=top)
            return
        state.update(r)
        ax.clear()
        ax.plot(pos, val, "o", ms=3, label=T("measured"))
        ax.plot(pos, r["fit"], "-", color="tab:red", label=T("Gaussian fit"))
        ax.set_xlabel(T("position (mm)"))
        ax.legend()
        ax.grid(True, alpha=0.4)
        fig.tight_layout()
        canvas.draw_idle()
        out.set(f"σ = {r['sigma']:.3f} mm   r90 = {r['r90']:.2f} mm (width 2·r90 = {2 * r['r90']:.2f} mm)\n"
                f"Q = {r['Q']:.4g}   R² = {r['r2']:.4f}")

    def apply():
        if "sigma" not in state:
            return
        app.calibration = {"sigma": state["sigma"], "Q": state["Q"]}
        app.update_calibration_label()
        app.update_preview()
        top.destroy()

    def clear():
        app.calibration = None
        app.update_calibration_label()
        app.update_preview()
        top.destroy()

    ttk.Button(form, text=T("Browse..."), command=browse).grid(row=0, column=2, padx=4)
    b = ttk.Frame(frm)
    b.pack(fill="x")
    ttk.Button(b, text=T("Fit"), style="Accent.TButton", command=fit).pack(side="left")
    ttk.Button(b, text=T("Use this footprint"), command=apply).pack(side="left", padx=6)
    ttk.Button(b, text=T("Remove calibration"), command=clear).pack(side="left")
    ttk.Button(b, text=T("Close"), command=top.destroy).pack(side="right")


# ------------------------------------------------------------------ comparação
def compare_dialog(app):
    r = app.last
    if not r:
        messagebox.showinfo(T("Compare"), T("Calculate a plan first."))
        return
    n = len(r["areas"])
    bb = r["subs"][0].bbox
    top = _toplevel(app, T("Compare with measurement"), "1180x560")
    frm = ttk.Frame(top, padding=10)
    frm.pack(fill="both", expand=True)
    ttk.Label(frm, style="Muted.TLabel", wraplength=1100, justify="left", text=T(
        "Load the measured deposition map (matrix CSV/NPY, image PNG/TIF or x,y,value columns). For matrices and "
        "images give the physical extent in mm. Both maps are normalised by their mean inside the deposition area.")
              ).pack(fill="x")
    form = ttk.Frame(frm)
    form.pack(fill="x", pady=4)
    path = tk.StringVar()
    ttk.Entry(form, textvariable=path, width=60).grid(row=0, column=0, columnspan=6, sticky="we")
    x0 = _entry(form, "x0", f"{bb[0]:.1f}", 1, 7)
    y0 = _entry(form, "y0", f"{bb[1]:.1f}", 2, 7)
    x1 = _entry(form, "x1", f"{bb[2]:.1f}", 3, 7)
    y1 = _entry(form, "y1", f"{bb[3]:.1f}", 4, 7)
    inv = tk.IntVar()
    ttk.Checkbutton(form, text=T("Invert values (dark = more material)"), variable=inv).grid(row=5, column=0,
                                                                                            columnspan=2, sticky="w")
    sample = _entry(form, T("Sample #"), "1", 6, 4)
    fig = Figure(figsize=(11, 3.8), facecolor=BG)
    canvas = FigureCanvasTkAgg(fig, master=frm)
    canvas.get_tk_widget().pack(fill="both", expand=True)
    out = tk.StringVar()
    ttk.Label(frm, textvariable=out, font=FONT_B, justify="left").pack(fill="x")

    def browse():
        f = filedialog.askopenfilename(parent=top, filetypes=[
            ("Maps", "*.csv *.txt *.npy *.png *.jpg *.tif *.tiff"), ("All", "*")])
        if f:
            path.set(f)

    def run():
        try:
            i = int(_num(sample, "sample")) - 1
            if not 0 <= i < n:
                raise ValueError(f"{T('Sample #')} 1–{n}")
            ext = tuple(_num(v, nm) for v, nm in ((x0, "x0"), (y0, "y0"), (x1, "x1"), (y1, "y1")))
            meas = load_measurement(path.get(), ext, bool(inv.get()))
            c = compare(r["dm"], meas, r["areas"][i])
        except (ValueError, OSError, KeyError) as exc:
            messagebox.showerror(T("Error"), str(exc), parent=top)
            return
        fig.clear()
        ext_plot = [c["x"][0], c["x"][-1], c["y"][0], c["y"][-1]]
        for k, (key, title, cmap, lim) in enumerate((("sim", T("Simulated"), "viridis", (0.7, 1.3)),
                                                     ("meas", T("Measured"), "viridis", (0.7, 1.3)),
                                                     ("diff", T("Simulated − measured"), "coolwarm", (-0.3, 0.3)))):
            ax = fig.add_subplot(1, 3, k + 1)
            im = ax.imshow(c[key], origin="lower", extent=ext_plot, cmap=cmap, vmin=lim[0], vmax=lim[1])
            ax.set_title(title, fontsize=10)
            ax.set_xlabel("X (mm)", fontsize=8)
            fig.colorbar(im, ax=ax, fraction=0.046)
        fig.tight_layout()
        canvas.draw_idle()
        m = c["metrics"]
        out.set(f"CV sim = {m['cv_sim'] * 100:.2f}%   CV meas = {m['cv_meas'] * 100:.2f}%   "
                f"RMSE = {m['rmse'] * 100:.2f}%   {T('max error')} = {m['max_abs_err'] * 100:.1f}%   "
                f"r = {m['corr']:.3f}   N = {m['points']}")

    ttk.Button(form, text=T("Browse..."), command=browse).grid(row=0, column=6, padx=4)
    ttk.Button(form, text=T("Compare"), style="Accent.TButton", command=run).grid(row=5, column=3, columnspan=2,
                                                                               sticky="we")


# ------------------------------------------------------------------ animação
def animate_window(app):
    r = app.last
    if not r:
        messagebox.showinfo(T("Animate"), T("Calculate a plan first."))
        return
    s = r["settings"]
    top = _toplevel(app, T("Path animation"), "900x760")
    frm = ttk.Frame(top, padding=6)
    frm.pack(fill="both", expand=True)
    msg = tk.StringVar(value=T("Computing frames..."))
    ttk.Label(frm, textvariable=msg, style="Muted.TLabel").pack(fill="x")
    bar = ttk.Progressbar(frm, mode="determinate")
    bar.pack(fill="x")
    box = r["dm"]
    ext = (box.x[0], box.y[0], box.x[-1], box.y[-1])
    job = [None]
    top.protocol("WM_DELETE_WINDOW", lambda: (job[0] and job[0].cancel(), top.destroy()))

    def work(report):
        return build_frames(r["moves"], r["fp"], s.accel, ext, n_frames=60, progress=report)

    def show(a):
        bar.destroy()
        msg.set("")
        fig = Figure(figsize=(8, 6.6), facecolor=BG)
        ax = fig.add_subplot(111)
        vmax = max(float(np.percentile(r["dm"].roi_region(r["areas"][0]), 99.5)) * 1.15, 1e-12)
        extent = [a["x"][0], a["x"][-1], a["y"][0], a["y"][-1]]
        im = ax.imshow(a["frames"][0][1], origin="lower", extent=extent, cmap="viridis", vmin=0, vmax=vmax)
        (line,) = ax.plot([], [], color="white", lw=0.8)
        (dot,) = ax.plot([], [], "o", color="red", ms=6)
        for reg in r["subs"]:
            ax.add_patch(app.patch(reg, lw=1.5, ec="red", ls="--"))
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("X (mm)")
        ax.set_ylabel("Y (mm)")
        title = ax.set_title("")
        fig.colorbar(im, ax=ax, fraction=0.046)
        canvas = FigureCanvasTkAgg(fig, master=frm)
        canvas.get_tk_widget().pack(fill="both", expand=True)
        path = a["path"]
        state = {"k": 0, "play": False}
        slider = tk.Scale(frm, from_=0, to=len(a["frames"]) - 1, orient="horizontal", showvalue=False, bg=BG)

        def draw(k):
            state["k"] = k
            last, D = a["frames"][k]
            im.set_data(D)
            line.set_data(path[:last + 2, 0], path[:last + 2, 1])
            dot.set_data([path[last + 1, 0]], [path[last + 1, 1]])
            title.set_text(f"{T('Step')} {k + 1}/{len(a['frames'])}")
            canvas.draw_idle()

        def on_slide(v):
            if int(float(v)) != state["k"]:
                draw(int(float(v)))

        def tick():
            if state["play"] and state["k"] < len(a["frames"]) - 1:
                slider.set(state["k"] + 1)
                top.after(90, tick)
            else:
                state["play"] = False
                play.configure(text=T("Play"))

        def toggle():
            state["play"] = not state["play"]
            if state["play"]:
                if state["k"] >= len(a["frames"]) - 1:
                    slider.set(0)
                play.configure(text=T("Pause"))
                tick()
            else:
                play.configure(text=T("Play"))

        slider.configure(command=on_slide)
        slider.pack(fill="x")
        play = ttk.Button(frm, text=T("Play"), command=toggle, style="Accent.TButton")
        play.pack(pady=4)
        draw(0)

    def fail(exc):
        messagebox.showerror(T("Error"), str(exc), parent=top)
        top.destroy()

    job[0] = Job(app.root, work, show, fail, lambda i, n: bar.configure(maximum=max(n, 1), value=i))
