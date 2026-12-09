"""
Gera os presets de exemplo (examples/), os dados de exemplo e as figuras do manual (docs/img/).

    python tools/make_manual_assets.py

Usa o próprio software (a interface é aberta e fechada em segundo plano; precisa de display ou xvfb), então
os números e as figuras do manual refletem exatamente o que o programa calcula.
"""
import json
import math
import os
import sys
import tkinter as tk

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
os.environ.setdefault("SPRAYPATH_HOME", os.path.join(ROOT, "build", "_manual_home"))

import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Ellipse, Polygon, Rectangle

from spraypath import i18n
from spraypath.gui import App, DIR_COLORS
from spraypath.session import compute

EX = os.path.join(ROOT, "examples")
IMG = os.path.join(ROOT, "docs", "img")
os.makedirs(EX, exist_ok=True)
os.makedirs(IMG, exist_ok=True)

HEX = [(25 * math.cos(math.radians(a)), 25 * math.sin(math.radians(a))) for a in range(0, 360, 60)]

PRESETS = {
    "01_retangular_basico": ({}, "Retângulo 50 × 20 mm, zigue-zague horizontal + vertical, 4 camadas"),
    "02_area_por_offset": (dict(OFF_X=3, OFF_Y=3), "Área de deposição 3 mm maior que o substrato em cada lado"),
    "03_area_digitada": (dict(AREA_MODE="typed", AREA_X=60, AREA_Y=30, AREA_DX=5, AREA_DY=0),
                         "Área digitada 60 × 30 mm, deslocada 5 mm em X"),
    "04_diagonais": (dict(DIR_H=0, DIR_V=0, DIR_D1=1, DIR_D2=1), "Só as duas diagonais (/ e \\), 4 camadas"),
    "05_angulos_livres": (dict(DIR_H=0, DIR_V=0, ANGLES="0, 60, 120", ZIGZAGS=3),
                          "Linhas a 0°, 60° e 120°, 3 camadas"),
    "06_retorno_centralizado": (dict(DIR_V=0, STEP=2.5, ZIGZAGS=2, CENTERED_RETURN=1),
                                "Linhas horizontais com retorno centralizado (ida a 5 mm, volta no centro)"),
    "07_circular": (dict(SUB_SHAPE="circle", SUB_W=30, OFF_X=2, DIR_D1=1, DIR_D2=1),
                    "Substrato circular Ø 30 mm, offset de 2 mm, quatro direções"),
    "08_elipse": (dict(SUB_SHAPE="ellipse", SUB_W=50, SUB_H=25, OFF_X=2, OFF_Y=2, DIR_D1=1, DIR_D2=1),
                  "Substrato elíptico 50 × 25 mm, offset de 2 mm, quatro direções"),
    "09_espiral_circulo": (dict(SUB_SHAPE="circle", SUB_W=40, PATTERN="spiral", SPEED=1500, ZIGZAGS=2, FLOW_COMP=1),
                           "Substrato circular Ø 40 mm, espiral a 1500 mm/min com compensação de vazão"),
    "10_poligono_hexagono": (dict(SUB_SHAPE="polygon", SUB_POLY=[list(p) for p in HEX], OFF_X=2),
                             "Substrato hexagonal (contorno em hexagono.csv), offset de 2 mm"),
    "11_grade_2x2": (dict(GRID_NX=2, GRID_NY=2, GRID_PX=80, GRID_PY=50, ZIGZAGS=2),
                     "Quatro amostras 50 × 20 mm numa só execução"),
    "12_zona_proibida": (dict(ZONES="rect 138 100 150 120 h=3"),
                         "Grampo de 3 mm de altura ao lado do substrato: o spray é desligado sobre ele"),
}


DEFAULTS = {}


def preset_dict(over):
    """Preset completo: estado padrão do programa + as mudanças do exemplo."""
    d = dict(DEFAULTS)
    d.update(over)
    return d


def patch(region, **kw):
    if region.kind == "ellipse":
        return Ellipse((region.cx, region.cy), region.width, region.length, fill=False, **kw)
    if region.kind == "polygon":
        return Polygon(list(region.pts), closed=True, fill=False, **kw)
    x0, y0, x1, y1 = region.bbox
    return Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, **kw)


def color(tok):
    extra = ["#e377c2", "#8c564b", "#bcbd22", "#ff7f0e", "#7f7f7f"]
    return DIR_COLORS.get(tok) or ("#1f77b4" if tok in ("spiral", "concentric") else extra[sum(map(ord, tok)) % 5])


def draw_example(r, path, title):
    plan = r["plan"]
    fig = Figure(figsize=(10, 4.3), dpi=110)
    ax1, ax2 = fig.subplots(1, 2)
    for ax in (ax1, ax2):
        for sub, area in zip(r["subs"], r["areas"]):
            ax.add_patch(patch(sub, lw=2.2, ec="red", ls="--"))
            ax.add_patch(patch(area, lw=1.2, ec="black" if ax is ax1 else "white"))
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlabel("X (mm)")
        ax.set_ylabel("Y (mm)")
    groups = {}
    for s in plan.segments:
        if s.kind == "pass":
            key, st = plan.layer_info[s.layer]["orientation"], None
            st = dict(color=color(key), lw=0.8)
        elif s.kind == "test":
            key, st = "test", dict(color="purple", lw=1.6, ls="--")
        elif s.spray:
            key, st = "aux", dict(color="orange", lw=0.7)
        else:
            key, st = "off", dict(color="gray", lw=0.6, ls=":")
        g = groups.setdefault(key, ([], [], st))
        g[0].extend([s.x0, s.x1, None])
        g[1].extend([s.y0, s.y1, None])
    for gx, gy, st in groups.values():
        ax1.plot(gx, gy, **st)
    bx0, by0, bx1, by1 = plan.bbox
    pad = 8
    ax1.set_xlim(bx0 - pad, bx1 + pad)
    ax1.set_ylim(by0 - pad - (14 if plan.params.test_line else 0), by1 + pad)
    ax1.set_title("Percurso (azul/verde/lilás/ciano = direções; laranja = spray ligado fora da área)", fontsize=7)
    dm = r["dm"]
    ref = dm.roi_region(r["areas"][0])
    vmax = float(np.percentile(ref, 99.5)) * 1.15
    im = ax2.imshow(dm.D, origin="lower", extent=[dm.x[0], dm.x[-1], dm.y[0], dm.y[-1]], cmap="viridis", vmin=0,
                    vmax=vmax)
    fig.colorbar(im, ax=ax2, fraction=0.046)
    ax2.set_xlim(bx0 - pad, bx1 + pad)
    ax2.set_ylim(by0 - pad, by1 + pad)
    ax2.set_title(f"Dose simulada — CV = {r['u_area']['cv'] * 100:.2f}% na área", fontsize=9)
    fig.suptitle(title, fontsize=10, fontweight="bold")
    fig.tight_layout()
    fig.savefig(path)


def draw_order(app, path):
    """Ordem das passadas: zigue-zague normal x retorno centralizado."""
    fig = Figure(figsize=(10, 4.2), dpi=110)
    axes = fig.subplots(1, 2)
    for ax, cr, name in ((axes[0], 0, "Normal: linhas na ordem 1, 2, 3, ..."),
                         (axes[1], 1, "Retorno centralizado: ida a 2×Passo, volta nos centros")):
        app.apply_state(preset_dict(dict(DIR_V=0, STEP=5, ZIGZAGS=1, CENTERED_RETURN=cr, TEST_LINE=0, AUTO_MARGIN=1)),
                        update=False)
        r = compute(app.read_settings())
        passes = [s for s in r["plan"].segments if s.kind == "pass"]
        n = len(passes)
        cm = __import__("matplotlib").colormaps["viridis"]
        for k, s in enumerate(passes):
            ax.plot([s.x0, s.x1], [s.y0, s.y1], color=cm(k / max(n - 1, 1)), lw=1.6)
            ax.text(s.x1 + (1.5 if s.x1 > s.x0 else -1.5), s.y1, str(k + 1), fontsize=6, va="center",
                    ha="left" if s.x1 > s.x0 else "right")
        ax.add_patch(patch(r["subs"][0], lw=2, ec="red", ls="--"))
        ax.set_aspect("equal", adjustable="box")
        ax.set_title(name, fontsize=9)
        ax.set_xlabel("X (mm)")
        ax.set_ylabel("Y (mm)")
    fig.suptitle("Ordem das passadas (Passo = 5 mm; a cor vai do roxo, primeira, ao amarelo, última)", fontsize=10,
                 fontweight="bold")
    fig.tight_layout()
    fig.savefig(path)


def main():
    i18n.set_language("pt")
    root = tk.Tk()
    app = App(root, restore=False)
    DEFAULTS.update(app.collect_state())
    metrics = {}
    # contorno do hexágono
    with open(os.path.join(EX, "hexagono.csv"), "w") as f:
        f.write("# contorno hexagonal (mm): x, y\n" + "\n".join(f"{x:.3f}, {y:.3f}" for x, y in HEX) + "\n")
    for name, (over, desc) in PRESETS.items():
        with open(os.path.join(EX, name + ".json"), "w") as f:
            json.dump(preset_dict(over), f, indent=2)
        app.apply_state(preset_dict(over), update=False)
        s = app.read_settings()
        r = compute(s)
        draw_example(r, os.path.join(IMG, name + ".png"), desc)
        a = r["area"]
        metrics[name] = dict(desc=desc, cv=r["u_area"]["cv"], time_min=r["dm"].total_time_s / 60,
                             lines=len(r["gcode"]), area=(a.kind, round(a.width, 2), round(a.length, 2)),
                             samples=len(r["areas"]), checks=[(l, m) for l, m in r["checks"] if l != "info"],
                             mean=r["u_area"]["mean"])
        print(f"{name}: CV={r['u_area']['cv'] * 100:.2f}%  t={metrics[name]['time_min']:.2f} min  "
              f"linhas={len(r['gcode'])}  checks={metrics[name]['checks']}")
    draw_order(app, os.path.join(IMG, "ordem_retorno_centralizado.png"))

    # --- dados de exemplo: calibração e comparação com medição ---
    rng = np.random.default_rng(7)
    y = np.linspace(-9, 9, 91)
    sigma, speed = 1.6, 3000.0
    A = 100.0 * 0.0 + 0.18
    prof = 0.02 + A / (sigma * math.sqrt(2 * math.pi)) * np.exp(-y ** 2 / (2 * sigma ** 2))
    prof += rng.normal(0, 0.002, y.size)
    np.savetxt(os.path.join(EX, "perfil_linha_teste.csv"), np.c_[y, prof], delimiter=",", fmt="%.5f",
               header="posicao_mm, valor_medido  (dados sinteticos: linha a 3000 mm/min)", comments="# ")
    app.apply_state(preset_dict({}), update=False)
    r = compute(app.read_settings())
    dm = r["dm"]
    xs = np.arange(80.0, 140.0, 0.5) + 0.25
    ys = np.arange(95.0, 125.0, 0.5) + 0.25
    from scipy.interpolate import RegularGridInterpolator
    f = RegularGridInterpolator((dm.y, dm.x), dm.D, bounds_error=False, fill_value=0)
    X, Y = np.meshgrid(xs, ys)
    sim = f(np.stack([Y.ravel(), X.ravel()], 1)).reshape(X.shape)
    meas = sim * (1 + 0.04 * (X - 110) / 25) * (1 + rng.normal(0, 0.015, X.shape))
    np.savetxt(os.path.join(EX, "mapa_medido.csv"), meas, delimiter=",", fmt="%.6g")
    metrics["_extent_mapa"] = (80.0, 95.0, 140.0, 125.0)
    with open(os.path.join(ROOT, "build", "manual_metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2, ensure_ascii=False)
    app.shutdown()
    root.destroy()


if __name__ == "__main__":
    os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
    main()
