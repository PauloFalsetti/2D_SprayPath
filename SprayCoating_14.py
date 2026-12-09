import json
import os
import tkinter as tk
import warnings
from tkinter import filedialog, messagebox

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.patches import Rectangle

from spraypath import (SprayFootprint, RasterParams, plan_raster, auto_margins, MachineParams,
                       plan_to_gcode, parse_gcode, deposition_map, uniformity, __version__)

# ------------------------------
# Default settings
# ------------------------------
DEFAULTS = {
    "Z_HEIGHT": 10,
    "Z_SAFE": 5,
    "AREA_X": 50,          # área que deve ficar homogênea (antes: área varrida)
    "AREA_Y": 20,
    "STEP": 2.25,
    "ZIGZAGS": 4,
    "SPEED": 5000,
    "BED_TEMP": 35,
    "SUB_W": 50,
    "SUB_H": 20,
    "SUB_T": 2,
    "SPRAY_WIDTH": 5,
    "MAX_RIPPLE": 2,
    "ACCEL": 500,
    "SETTLE": 0.5,
    "BED_X": 220,
    "BED_Y": 220,
}

PATTERNS = {"Cross (X then Y)": "cross", "Lines along X": "x", "Lines along Y": "y"}
SPRAY_MODES = {"Continuous (M106 once)": "continuous", "Per pass (M106/M107)": "per_pass",
               "Manual (no M106/M107)": "manual"}

spray_model = {"path": None}     # spray_model.json do SprayCoater Precision, se carregado
last = {}                        # último plano calculado (para exportar)


def ler_float(widget):
    return float(widget.get().replace(",", "."))


# ------------------------------
# Pegada do spray
# ------------------------------
def obter_footprint(z_height):
    if spray_model["path"]:
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            fp = SprayFootprint.from_model_json(spray_model["path"], z_height)
        return fp, [str(x.message) for x in w]
    return SprayFootprint.from_width(ler_float(spray_width_entry), height=z_height), []


# ------------------------------
# Function to calculate the plan, G-code and deposition
# ------------------------------
def calcular():
    try:
        Z_HEIGHT = ler_float(z_height_spin)
        Z_SAFE = ler_float(z_safe_entry)
        AREA_X = ler_float(area_x_entry)
        AREA_Y = ler_float(area_y_entry)
        STEP = ler_float(step_entry)
        LAYERS = int(zigzags_entry.get())
        SPEED = ler_float(speed_entry)
        ACCEL = ler_float(accel_entry)
        SETTLE = ler_float(settle_entry)
        SUB_W = ler_float(substrate_w_entry)
        SUB_H = ler_float(substrate_h_entry)
        BED_X = ler_float(bed_x_entry)
        BED_Y = ler_float(bed_y_entry)
        BED_TEMP = int(bed_temp_entry.get())
    except ValueError:
        messagebox.showerror("Erro", "Insira valores numéricos válidos!")
        return None

    if AREA_X > BED_X or AREA_Y > BED_Y:
        messagebox.showerror("Erro", "Area larger than the available bed!")
        return None
    if STEP <= 0 or SPEED <= 0 or LAYERS <= 0:
        messagebox.showerror("Erro", "Step, velocity, and number of repetitions must be positive!")
        return None

    try:
        fp, fp_warn = obter_footprint(Z_HEIGHT)
    except (ValueError, OSError) as exc:
        messagebox.showerror("Erro", f"Pegada do spray inválida:\n{exc}")
        return None

    SUB_X = (BED_X - SUB_W) / 2
    SUB_Y = (BED_Y - SUB_H) / 2
    if auto_margin_var.get():
        edge, over = auto_margins(fp, SPEED, ACCEL)
    else:
        edge = over = 0.0

    p = RasterParams(cx=BED_X / 2, cy=BED_Y / 2, width=AREA_X, length=AREA_Y, step=STEP, layers=LAYERS,
                     feed=SPEED, pattern=PATTERNS[pattern_var.get()], interleave=bool(interleave_var.get()),
                     alternate_order=bool(interleave_var.get()), edge_margin=edge, overrun=over,
                     spray_mode=SPRAY_MODES[spray_mode_var.get()], settle_s=SETTLE,
                     test_line=bool(test_line_var.get()), bed=(BED_X, BED_Y))
    plan = plan_raster(p)
    plan.warnings[:0] = fp_warn
    machine = MachineParams(z_height=Z_HEIGHT, z_safe=Z_SAFE, bed_temp=BED_TEMP)
    gcode = plan_to_gcode(plan, machine, header_note=f"2D SprayPath v{__version__}\nSpray: {fp.source}")

    moves = parse_gcode(gcode, spray_initially_on=(p.spray_mode == "manual"))
    sub = (SUB_X, SUB_Y, SUB_X + SUB_W, SUB_Y + SUB_H)
    tgt = plan.target
    pad = fp.r_max + 2
    ext = (min(sub[0], tgt[0]) - pad, min(sub[1], tgt[1]) - pad,
           max(sub[2], tgt[2]) + pad, max(sub[3], tgt[3]) + pad)
    dm = deposition_map(moves, fp, accel=ACCEL, extent=ext)
    u_t = uniformity(dm.roi(tgt))
    u_s = uniformity(dm.roi(sub))

    result = dict(plan=plan, gcode=gcode, fp=fp, dm=dm, u_target=u_t, u_sub=u_s, sub=sub,
                  machine=machine, ripple_layer=fp.ripple(STEP))
    last.clear()
    last.update(result)
    return result


def sugerir_passo():
    try:
        fp, _ = obter_footprint(ler_float(z_height_spin))
        max_r = ler_float(max_ripple_entry) / 100.0
        layers = int(zigzags_entry.get())
    except (ValueError, OSError) as exc:
        messagebox.showerror("Erro", str(exc))
        return
    d = fp.suggest_pitch(max_r)
    # com entrelaçamento, m camadas da mesma orientação equivalem a passo Δ/m
    if interleave_var.get():
        pat = PATTERNS[pattern_var.get()]
        m = (layers + 1) // 2 if pat == "cross" else layers
        d_eff = d * max(m, 1)
        msg = (f"Passo para ondulação ≤ {max_r * 100:g}% em CADA camada: {d:.2f} mm\n"
               f"Com entrelaçamento ({m} camadas por orientação), a soma das camadas atinge a "
               f"mesma ondulação com passo de até {d_eff:.2f} mm.\n\nUsar {d:.2f} mm?")
    else:
        msg = f"Passo para ondulação ≤ {max_r * 100:g}%: {d:.2f} mm\n\nUsar este valor?"
    if messagebox.askyesno("Sugestão de passo", msg):
        step_entry.delete(0, tk.END)
        step_entry.insert(0, f"{d:.2f}")
        atualizar_grafico()


def carregar_modelo():
    arquivo = filedialog.askopenfilename(title="spray_model.json (SprayCoater Precision)",
                                         filetypes=[("Spray model (*.json)", "*.json")])
    if not arquivo:
        return
    try:
        SprayFootprint.from_model_json(arquivo, ler_float(z_height_spin))
    except Exception as exc:
        messagebox.showerror("Erro", f"Não foi possível ler o modelo:\n{exc}")
        return
    spray_model["path"] = arquivo
    model_label.config(text=os.path.basename(arquivo))
    atualizar_grafico()


def usar_largura():
    spray_model["path"] = None
    model_label.config(text="(gaussian from width)")
    atualizar_grafico()


# --- Função para garantir Z_HEIGHT >= Z_SAFE ---
def corrigir_z_height(*args):
    try:
        z_h = float(z_height_spin.get())
        z_s = float(z_safe_entry.get())
        if z_h < z_s:
            z_height_spin.delete(0, tk.END)
            z_height_spin.insert(0, str(z_s))
    except ValueError:
        pass


# ------------------------------
# Funções GUI
# ------------------------------
def gerar_gcode():
    result = calcular()
    if result is None:
        return
    if result["plan"].warnings and not messagebox.askyesno(
            "Avisos", "\n\n".join(result["plan"].warnings) + "\n\nGerar mesmo assim?"):
        return
    output_file = filedialog.asksaveasfilename(defaultextension=".gcode",
                                               filetypes=[("G-code files", "*.gcode")])
    if not output_file:
        return
    with open(output_file, "w") as f:
        f.write("\n".join(result["gcode"]))
    # arquivo lateral com o plano e a previsão de deposição, para comparar
    # depois com a medição (SprayCoater Precision / microscopia)
    side = os.path.splitext(output_file)[0] + "_plan.json"
    fp = result["fp"]
    with open(side, "w") as f:
        json.dump({"format": "spraypath-plan", "version": 1, "software": f"2D SprayPath {__version__}",
                   "gcode": os.path.basename(output_file), "plan": result["plan"].to_dict(),
                   "machine": vars(result["machine"]),
                   "footprint": {"source": fp.source, "Q": fp.Q, "sigma_eff": fp.sigma_eff, "r90": fp.r90,
                                 "unit": fp.unit, "height": fp.height},
                   "predicted": {"target": result["u_target"], "substrate": result["u_sub"],
                                 "ripple_single_layer": result["ripple_layer"],
                                 "thickness_um": fp.thickness_um(result["u_target"]["mean"]),
                                 "time_s_with_accel": result["dm"].total_time_s},
                   "substrate_rect": result["sub"]}, f, indent=2, ensure_ascii=False)
    messagebox.showinfo("Sucesso",
                        f"G-code salvo em:\n{output_file}\nPlano: {side}\n\n"
                        f"Estimated time: {result['dm'].total_time_s / 60:.2f} min")


def analisar_gcode():
    """Simula a deposição de um G-code qualquer (versões antigas, SprayCoater, etc.)."""
    arquivo = filedialog.askopenfilename(filetypes=[("G-code files", "*.gcode *.gco *.nc"), ("All", "*")])
    if not arquivo:
        return
    with open(arquivo, "r", errors="replace") as f:
        text = f.read()
    has_cmd = "M106" in text.upper()
    manual = not has_cmd or messagebox.askyesno(
        "Spray", "O arquivo tem M106/M107.\nConsiderar o spray ligado o tempo todo (acionamento manual)?")
    try:
        fp, _ = obter_footprint(ler_float(z_height_spin))
        moves = parse_gcode(text, spray_initially_on=manual)
        if manual:
            for m in moves:
                m.spray = True
        dm = deposition_map(moves, fp, accel=ler_float(accel_entry))
    except Exception as exc:
        messagebox.showerror("Erro", f"Falha ao simular:\n{exc}")
        return
    BED_X, BED_Y = ler_float(bed_x_entry), ler_float(bed_y_entry)
    SUB_W, SUB_H = ler_float(substrate_w_entry), ler_float(substrate_h_entry)
    sub = ((BED_X - SUB_W) / 2, (BED_Y - SUB_H) / 2, (BED_X + SUB_W) / 2, (BED_Y + SUB_H) / 2)
    u = uniformity(dm.roi(sub))
    ax_dose.clear()
    _desenhar_dose(dm, sub, None, fp, u, f"Deposition - {os.path.basename(arquivo)}")
    ax_prof.clear()
    _desenhar_perfis(dm, sub, None)
    canvas.draw()


FIELD_KEYS = {}


def salvar_padrao():
    data = {key: widget.get() for key, widget in FIELD_KEYS.items()}
    data["TEST_LINE_ON"] = test_line_var.get()
    data["INTERLEAVE"] = interleave_var.get()
    data["AUTO_MARGIN"] = auto_margin_var.get()
    data["PATTERN"] = PATTERNS[pattern_var.get()]
    data["SPRAY_MODE"] = SPRAY_MODES[spray_mode_var.get()]
    data["SPRAY_MODEL"] = spray_model["path"]
    arquivo = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("Preset (*.json)", "*.json")])
    if not arquivo:
        return
    with open(arquivo, "w") as f:
        json.dump(data, f, indent=4)
    messagebox.showinfo("Sucesso", "Padrão salvo com sucesso.")


def carregar_padrao():
    arquivo = filedialog.askopenfilename(filetypes=[("Preset (*.json)", "*.json")])
    if not arquivo:
        return
    with open(arquivo, "r") as f:
        data = json.load(f)
    for key, widget in FIELD_KEYS.items():
        if key in data:
            widget.delete(0, tk.END)
            widget.insert(0, data[key])
    for key, var in (("TEST_LINE_ON", test_line_var), ("INTERLEAVE", interleave_var),
                     ("AUTO_MARGIN", auto_margin_var)):
        if key in data:
            var.set(data[key])
    inv = {v: k for k, v in PATTERNS.items()}
    if data.get("PATTERN") in inv:
        pattern_var.set(inv[data["PATTERN"]])
    inv = {v: k for k, v in SPRAY_MODES.items()}
    if data.get("SPRAY_MODE") in inv:
        spray_mode_var.set(inv[data["SPRAY_MODE"]])
    if data.get("SPRAY_MODEL") and os.path.exists(data["SPRAY_MODEL"]):
        spray_model["path"] = data["SPRAY_MODEL"]
        model_label.config(text=os.path.basename(data["SPRAY_MODEL"]))
    if "ZIGZAGS" in data and "AUTO_MARGIN" not in data:
        messagebox.showinfo("Preset antigo",
                            "Preset de versão anterior: Scan area agora é a área que deve ficar homogênea; "
                            "as margens são acrescentadas automaticamente.")
    atualizar_grafico()


# ------------------------------
# Gráficos
# ------------------------------
def _desenhar_dose(dm, sub, tgt, fp, u, title):
    ext = [dm.x[0] - dm.dx / 2, dm.x[-1] + dm.dx / 2, dm.y[0] - dm.dx / 2, dm.y[-1] + dm.dx / 2]
    roi = dm.roi(tgt if tgt else sub)
    vmax = max(float(np.percentile(roi, 99.5)) * 1.15, 1e-12) if roi.size else None
    im = ax_dose.imshow(dm.D, origin="lower", extent=ext, cmap="viridis", vmin=0, vmax=vmax,
                        interpolation="nearest")
    ax_dose.add_patch(Rectangle(sub[:2], sub[2] - sub[0], sub[3] - sub[1], lw=2, ec="red", fc="none", ls="--"))
    if tgt:
        ax_dose.add_patch(Rectangle(tgt[:2], tgt[2] - tgt[0], tgt[3] - tgt[1], lw=1.2, ec="white", fc="none"))
    if not hasattr(ax_dose, "_cb"):
        ax_dose._cb = fig.colorbar(im, ax=ax_dose, fraction=0.046, pad=0.04)
    else:
        ax_dose._cb.update_normal(im)
    ax_dose._cb.set_label(f"dose [{fp.unit}]")
    ax_dose.set_title(title)
    ax_dose.set_xlabel("X (mm)")
    ax_dose.set_ylabel("Y (mm)")
    ax_dose.set_aspect("equal", adjustable="box")
    txt = (f"Substrate: CV = {u['cv'] * 100:.2f}%\n"
           f"min/mean = {u['min_rel']:.3f}  max/mean = {u['max_rel']:.3f}\n"
           f"mean = {u['mean']:.4g} {fp.unit}")
    th = fp.thickness_um(u["mean"])
    if th is not None:
        txt += f"  (≈ {th:.2f} µm)"
    ax_dose.text(0.02, 0.98, txt, transform=ax_dose.transAxes, va="top", ha="left", fontsize=8,
                 bbox=dict(facecolor="white", alpha=0.8))


def _desenhar_perfis(dm, sub, tgt):
    cx, cy = (sub[0] + sub[2]) / 2, (sub[1] + sub[3]) / 2
    ref = dm.roi(tgt if tgt else sub)
    m = float(ref.mean()) if ref.size and ref.mean() > 0 else 1.0
    x, px = dm.profile("x", cy)
    y, py = dm.profile("y", cx)
    ax_prof.plot(x - cx, px / m, color="tab:blue", lw=1.2, label="along X (y = centre)")
    ax_prof.plot(y - cy, py / m, color="tab:green", lw=1.2, label="along Y (x = centre)")
    for v in ((sub[0] - cx, sub[2] - cx), (sub[1] - cy, sub[3] - cy)):
        for e in v:
            ax_prof.axvline(e, color="red", ls="--", lw=0.8)
    ax_prof.axhspan(0.98, 1.02, color="gray", alpha=0.15, label="±2%")
    ax_prof.set_ylim(0, max(1.3, float(min(np.nanmax(px / m), np.nanmax(py / m), 3)) * 1.05))
    ax_prof.set_xlabel("distance from substrate centre (mm)")
    ax_prof.set_ylabel("dose / mean")
    ax_prof.set_title("Dose profiles")
    ax_prof.grid(True)
    ax_prof.legend(loc="lower center", fontsize=7)


def atualizar_grafico():
    result = calcular()
    if result is None:
        return
    plan, fp, dm, sub = result["plan"], result["fp"], result["dm"], result["sub"]
    tgt = plan.target
    BED_X = ler_float(bed_x_entry)
    BED_Y = ler_float(bed_y_entry)

    # --- XY path ---
    ax_xy.clear()
    ax_xy.add_patch(Rectangle(sub[:2], sub[2] - sub[0], sub[3] - sub[1], linewidth=3, edgecolor="red",
                              facecolor="none", linestyle="--", label="Substrate boundaries"))
    ax_xy.add_patch(Rectangle(tgt[:2], tgt[2] - tgt[0], tgt[3] - tgt[1], linewidth=1.2, edgecolor="black",
                              facecolor="none", label="Uniform area"))
    groups = {"pass_x": ([], [], dict(color="blue", lw=1, label="Pass ∥ X")),
              "pass_y": ([], [], dict(color="green", lw=1, label="Pass ∥ Y")),
              "aux_on": ([], [], dict(color="orange", lw=0.8, label="Spray ON (outside area)")),
              "off": ([], [], dict(color="gray", lw=0.8, ls=":", label="Travel (spray OFF)")),
              "test": ([], [], dict(color="purple", lw=2, ls="--", label="Test line"))}
    for s in plan.segments:
        if s.kind == "pass":
            key = "pass_x" if abs(s.y1 - s.y0) < 1e-9 else "pass_y"
        elif s.kind == "test":
            key = "test"
        else:
            key = "aux_on" if s.spray else "off"
        gx, gy, _ = groups[key]
        gx.extend([s.x0, s.x1, None])
        gy.extend([s.y0, s.y1, None])
    for gx, gy, style in groups.values():
        if gx:
            ax_xy.plot(gx, gy, **style)
    ax_xy.set_title("Spray Movement - Plane x-y")
    ax_xy.set_xlabel("X (mm)")
    ax_xy.set_ylabel("Y (mm)")
    bx = plan.bbox
    padv = 15
    ax_xy.set_xlim(max(0, min(bx[0], sub[0]) - padv), min(BED_X, max(bx[2], sub[2]) + padv))
    ax_xy.set_ylim(max(0, min(bx[1], sub[1]) - padv - (15 if plan.params.test_line else 0)),
                   min(BED_Y, max(bx[3], sub[3]) + padv))
    ax_xy.grid(True)
    ax_xy.set_aspect("equal", adjustable="box")
    ax_xy.legend(loc="upper left", fontsize=7)
    ax_xy.text(0.98, 0.02, f"Estimated time: {dm.total_time_s / 60:.2f} min\n"
                           f"margins: side {plan.params.edge_margin:.1f} / overrun {plan.params.overrun:.1f} mm",
               transform=ax_xy.transAxes, ha="right", va="bottom", fontsize=8,
               bbox=dict(facecolor="white", alpha=0.7))

    # --- dose ---
    ax_dose.clear()
    _desenhar_dose(dm, sub, tgt, fp, result["u_sub"],
                   f"Simulated deposition (ripple/layer {result['ripple_layer'] * 100:.1f}%)")
    ax_prof.clear()
    _desenhar_perfis(dm, sub, tgt)

    # --- side view ---
    ax_z.clear()
    SUB_W = sub[2] - sub[0]
    SUB_THICK = ler_float(substrate_thickness_entry)
    Z_HEIGHT = ler_float(z_height_spin)
    Z_SAFE = ler_float(z_safe_entry)
    if SUB_THICK > Z_HEIGHT:
        SUB_THICK = Z_HEIGHT - 1
    ax_z.add_patch(Rectangle((0, 0), SUB_W, SUB_THICK, linewidth=2, edgecolor="black",
                             facecolor="gray", alpha=0.5, label="Substrate Thickness"))
    bico_x = SUB_W / 2
    bico_size = 5
    ax_z.add_patch(plt.Polygon([[bico_x - bico_size, Z_HEIGHT + bico_size],
                                [bico_x + bico_size, Z_HEIGHT + bico_size],
                                [bico_x, Z_HEIGHT]], closed=True, color="purple", label="Nozzle"))
    r90 = fp.r90
    ax_z.add_patch(plt.Polygon([[bico_x - r90, 0], [bico_x + r90, 0], [bico_x, Z_HEIGHT]], closed=True,
                               facecolor="lightblue", edgecolor="blue", linewidth=2, alpha=0.3,
                               label=f"Spray (90% mass, Ø {2 * r90:.1f} mm)"))
    ax_z.hlines(Z_SAFE, 0, SUB_W, colors="brown", linestyles="--", linewidth=2, label="Safe height")
    ax_z.set_xlim(0, SUB_W)
    ax_z.set_ylim(0, Z_HEIGHT + 10)
    ax_z.set_xlabel("X (mm)")
    ax_z.set_ylabel("Z (mm)")
    ax_z.set_title("Side view - Plane x-z")
    ax_z.grid(True)
    ax_z.legend(loc="upper right", fontsize=7)

    fig.tight_layout()
    canvas.draw()
    status_var.set(" | ".join(plan.warnings) if plan.warnings else fp.describe().replace("\n", " | "))


# ------------------------------
# Interface Tkinter
# ------------------------------
root = tk.Tk()
root.title(f"2D SprayPath {__version__}")
root.geometry("1400x900")

menubar = tk.Menu(root)
help_menu = tk.Menu(menubar, tearoff=0)
help_menu.add_command(label="About the software", command=lambda: messagebox.showinfo(
    "About the software",
    f"2D SprayPath {__version__}\nCreated by Paulo Henrique Eleuterio Falsetti and Prof. Dr. Carlos Henrique da "
    "Silva Santos"))
menubar.add_cascade(label="Help", menu=help_menu)
root.config(menu=menubar)

param_frame = tk.Frame(root)
param_frame.pack(side=tk.LEFT, padx=8, pady=6, fill=tk.Y)

current_row = 0


def secao(titulo):
    global current_row
    tk.Label(param_frame, text=titulo, font=("Arial", 10, "bold")).grid(row=current_row, column=0, columnspan=2,
                                                                        pady=(6, 1))
    current_row += 1
    tk.Frame(param_frame, height=2, bg="black").grid(row=current_row, column=0, columnspan=2, sticky="we",
                                                    pady=(0, 2))
    current_row += 1


def criar_campo(label_text, default_value, key=None):
    global current_row
    tk.Label(param_frame, text=label_text).grid(row=current_row, column=0, sticky="w", pady=1)
    entry = tk.Entry(param_frame, width=12)
    entry.grid(row=current_row, column=1, pady=1)
    entry.insert(0, str(default_value))
    if key:
        FIELD_KEYS[key] = entry
    current_row += 1
    return entry


def criar_menu(label_text, options, var):
    global current_row
    tk.Label(param_frame, text=label_text).grid(row=current_row, column=0, sticky="w", pady=1)
    om = tk.OptionMenu(param_frame, var, *options)
    om.config(width=18)
    om.grid(row=current_row, column=1, pady=1, sticky="we")
    current_row += 1


def criar_check(text, var):
    global current_row
    tk.Checkbutton(param_frame, text=text, variable=var).grid(row=current_row, column=0, columnspan=2,
                                                              sticky="w")
    current_row += 1


# Grupo Nozzle
secao("Nozzle")
tk.Label(param_frame, text="Nozzle Height (mm)").grid(row=current_row, column=0, sticky="w", pady=1)
z_height_spin = tk.Spinbox(param_frame, from_=5, to=200, increment=1, width=10)
z_height_spin.grid(row=current_row, column=1, pady=1)
z_height_spin.delete(0, "end")
z_height_spin.insert(0, str(DEFAULTS["Z_HEIGHT"]))
FIELD_KEYS["Z_HEIGHT"] = z_height_spin
current_row += 1
z_safe_entry = criar_campo("Safety height nozzle (mm)", DEFAULTS["Z_SAFE"], "Z_SAFE")
z_height_spin.bind("<FocusOut>", corrigir_z_height)
z_safe_entry.bind("<FocusOut>", corrigir_z_height)

# Grupo Spray
secao("Spray footprint")
spray_width_entry = criar_campo("Spray Width - 90% mass (mm)", DEFAULTS["SPRAY_WIDTH"], "SPRAY_WIDTH")
tk.Button(param_frame, text="Load spray_model.json", command=carregar_modelo).grid(row=current_row, column=0,
                                                                                    sticky="we", pady=1)
tk.Button(param_frame, text="Use width", command=usar_largura).grid(row=current_row, column=1, sticky="we",
                                                                    pady=1)
current_row += 1
model_label = tk.Label(param_frame, text="(gaussian from width)", fg="gray25")
model_label.grid(row=current_row, column=0, columnspan=2)
current_row += 1

# Grupo Zigzag Pattern
secao("Raster Pattern")
area_x_entry = criar_campo("Uniform area - Width (x) (mm)", DEFAULTS["AREA_X"], "AREA_X")
area_y_entry = criar_campo("Uniform area - Length (y) (mm)", DEFAULTS["AREA_Y"], "AREA_Y")
step_entry = criar_campo("Step (mm)", DEFAULTS["STEP"], "STEP")
max_ripple_entry = criar_campo("Max ripple per layer (%)", DEFAULTS["MAX_RIPPLE"], "MAX_RIPPLE")
tk.Button(param_frame, text="Suggest step from spray", command=sugerir_passo).grid(
    row=current_row, column=0, columnspan=2, sticky="we", pady=1)
current_row += 1
zigzags_entry = criar_campo("Number of Repetitions (layers)", DEFAULTS["ZIGZAGS"], "ZIGZAGS")
speed_entry = criar_campo("Velocity (mm/min)", DEFAULTS["SPEED"], "SPEED")
accel_entry = criar_campo("Printer acceleration (mm/s²)", DEFAULTS["ACCEL"], "ACCEL")
pattern_var = tk.StringVar(value=list(PATTERNS)[0])
criar_menu("Pattern", PATTERNS, pattern_var)
interleave_var = tk.IntVar(value=1)
criar_check("Interleave layers (offset Δ/m, alternate order)", interleave_var)
auto_margin_var = tk.IntVar(value=1)
criar_check("Automatic margins / overrun (uniform edges)", auto_margin_var)

secao("Spray control")
spray_mode_var = tk.StringVar(value=list(SPRAY_MODES)[0])
criar_menu("Spray ON/OFF", SPRAY_MODES, spray_mode_var)
settle_entry = criar_campo("Settle after ON (s)", DEFAULTS["SETTLE"], "SETTLE")
test_line_var = tk.IntVar(value=1)
criar_check("Include test / purge line", test_line_var)

# Grupo Substrate
secao("Substrate")
substrate_w_entry = criar_campo("Substrate - Width (x) (mm)", DEFAULTS["SUB_W"], "SUB_W")
substrate_h_entry = criar_campo("Substrate - Length (y) (mm)", DEFAULTS["SUB_H"], "SUB_H")
substrate_thickness_entry = criar_campo("Substrate - Thickness (z) (mm)", DEFAULTS["SUB_T"], "SUB_T")
substrate_thickness_entry.bind("<FocusOut>", lambda event: atualizar_grafico())

# Grupo Bed
secao("Bed")
bed_x_entry = criar_campo("Bed - Width (x) (mm)", DEFAULTS["BED_X"], "BED_X")
bed_y_entry = criar_campo("Bed - Length (y) (mm)", DEFAULTS["BED_Y"], "BED_Y")
bed_temp_entry = criar_campo("Bed Temp. (°C)", DEFAULTS["BED_TEMP"], "BED_TEMP")

btns = tk.Frame(param_frame)
btns.grid(row=current_row, column=0, columnspan=2, pady=6, sticky="we")
current_row += 1
tk.Button(btns, text="Update Chart", command=atualizar_grafico, bg="blue", fg="white").grid(
    row=0, column=0, sticky="we", padx=2, pady=2)
tk.Button(btns, text="Generate G-code", command=gerar_gcode, bg="green", fg="white").grid(
    row=0, column=1, sticky="we", padx=2, pady=2)
tk.Button(btns, text="Save Parameters", command=salvar_padrao).grid(row=1, column=0, sticky="we", padx=2, pady=2)
tk.Button(btns, text="Load Parameters", command=carregar_padrao).grid(row=1, column=1, sticky="we", padx=2, pady=2)
tk.Button(btns, text="Analyze G-code file...", command=analisar_gcode).grid(row=2, column=0, columnspan=2,
                                                                            sticky="we", padx=2, pady=2)
btns.columnconfigure(0, weight=1)
btns.columnconfigure(1, weight=1)

status_var = tk.StringVar(value="")
tk.Label(root, textvariable=status_var, anchor="w", fg="gray20", wraplength=1000, justify="left").pack(
    side=tk.BOTTOM, fill=tk.X)

fig, ((ax_xy, ax_dose), (ax_prof, ax_z)) = plt.subplots(2, 2, figsize=(12, 8))
canvas = FigureCanvasTkAgg(fig, master=root)
canvas.get_tk_widget().pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

root.after(100, atualizar_grafico)
root.mainloop()
