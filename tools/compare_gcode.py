"""
Simula e compara a homogeneidade de um ou mais G-codes de pulverização.

Exemplos:
  python3 tools/compare_gcode.py antigo.gcode novo.gcode --width 5 --roi 85 100 135 120
  python3 tools/compare_gcode.py *.gcode --model spray_model.json --height 20 --roi 85 100 135 120 \
          --manual antigo.gcode --png comparacao.png --csv comparacao.csv

--manual FILE: considera o spray ligado o tempo todo nesse arquivo (versões que não emitem M106/M107).
"""
import argparse
import csv
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np

from spraypath import SprayFootprint, parse_gcode, deposition_map, uniformity


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("gcode", nargs="+")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--width", type=float, help="largura do spray (2·r90) em mm, pegada gaussiana")
    g.add_argument("--model", help="spray_model.json do SprayCoater Precision")
    ap.add_argument("--height", type=float, default=20.0, help="altura bico-substrato p/ o modelo [mm]")
    ap.add_argument("--roi", type=float, nargs=4, required=True, metavar=("X0", "Y0", "X1", "Y1"))
    ap.add_argument("--accel", type=float, default=500.0, help="aceleração da impressora [mm/s²] (0 = ideal)")
    ap.add_argument("--manual", action="append", default=[], help="arquivo com spray sempre ligado")
    ap.add_argument("--png", help="salva figura com os mapas de dose")
    ap.add_argument("--csv", help="salva as métricas em CSV")
    a = ap.parse_args(argv)

    fp = (SprayFootprint.from_width(a.width) if a.width
          else SprayFootprint.from_model_json(a.model, a.height))
    accel = a.accel if a.accel > 0 else float("inf")
    manual = {os.path.abspath(m) for m in a.manual}
    pad = fp.r_max + 2
    ext = (a.roi[0] - pad, a.roi[1] - pad, a.roi[2] + pad, a.roi[3] + pad)

    rows, maps = [], []
    for path in a.gcode:
        with open(path, errors="replace") as f:
            moves = parse_gcode(f.read(), spray_initially_on=os.path.abspath(path) in manual)
        if os.path.abspath(path) in manual:
            for m in moves:
                m.spray = True
        dm = deposition_map(moves, fp, accel=accel, extent=ext)
        u = uniformity(dm.roi(a.roi))
        u.update(file=os.path.basename(path), time_min=dm.total_time_s / 60)
        rows.append(u)
        maps.append((os.path.basename(path), dm, u))

    print(fp.describe())
    print(f"{'arquivo':30s} {'CV %':>8s} {'min/méd':>8s} {'máx/méd':>8s} {'P5–P95 %':>9s} {'tempo min':>9s}")
    for u in rows:
        print(f"{u['file'][:30]:30s} {u['cv'] * 100:8.2f} {u['min_rel']:8.3f} {u['max_rel']:8.3f} "
              f"{u['p5_p95_rel'] * 100:9.2f} {u['time_min']:9.2f}")

    if a.csv:
        with open(a.csv, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), delimiter=";")
            w.writeheader()
            w.writerows(rows)

    if a.png:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Rectangle
        n = len(maps)
        fig, axes = plt.subplots(2, n, figsize=(4.6 * n, 7), squeeze=False)
        for i, (name, dm, u) in enumerate(maps):
            ax = axes[0, i]
            Dn = dm.D / u["mean"]
            e = [dm.x[0], dm.x[-1], dm.y[0], dm.y[-1]]
            im = ax.imshow(Dn, origin="lower", extent=e, cmap="viridis", vmin=0, vmax=2)
            ax.add_patch(Rectangle(a.roi[:2], a.roi[2] - a.roi[0], a.roi[3] - a.roi[1], ec="red", fc="none",
                                   ls="--", lw=1.5))
            ax.set_title(f"{name}\nCV = {u['cv'] * 100:.2f}%   máx/méd = {u['max_rel']:.2f}", fontsize=9)
            ax.set_xlabel("X (mm)")
            ax.set_ylabel("Y (mm)")
            fig.colorbar(im, ax=ax, fraction=0.046, label="dose / média no ROI")
            ax2 = axes[1, i]
            cy = (a.roi[1] + a.roi[3]) / 2
            cx = (a.roi[0] + a.roi[2]) / 2
            x, px = dm.profile("x", cy)
            y, py = dm.profile("y", cx)
            ax2.plot(x - cx, px / u["mean"], label="ao longo de X")
            ax2.plot(y - cy, py / u["mean"], label="ao longo de Y")
            for v in (a.roi[0] - cx, a.roi[2] - cx, a.roi[1] - cy, a.roi[3] - cy):
                ax2.axvline(v, color="red", ls="--", lw=0.7)
            ax2.set_ylim(0, 2.5)
            ax2.set_xlabel("distância ao centro do ROI (mm)")
            ax2.set_ylabel("dose / média")
            ax2.grid(True)
            ax2.legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(a.png, dpi=150)
        print(f"figura: {a.png}")
    return rows


if __name__ == "__main__":
    main()
