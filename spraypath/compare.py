"""
Comparação entre a deposição prevista e um mapa medido (microscopia, densidade óptica etc.).

Formatos do mapa medido: matriz em CSV/TXT/NPY, imagem (PNG/JPG/TIF) ou colunas x, y, valor.
Para matrizes e imagens é preciso informar a extensão física (x0, y0, x1, y1) em mm.
"""
import os
import re

import numpy as np
from scipy.interpolate import RegularGridInterpolator, griddata

_NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def _read_table(path):
    rows = []
    with open(path, "r", errors="replace") as f:
        for line in f:
            v = [float(t) for t in _NUM.findall(line.split("#", 1)[0])]
            if v:
                rows.append(v)
    return rows


def load_measurement(path, extent=None, invert=False):
    """Devolve (x, y, V) com V[iy, ix] e o eixo Y crescente. `extent` = (x0, y0, x1, y1) em mm."""
    ext = os.path.splitext(path)[1].lower()
    scattered = None
    if ext == ".npy":
        V = np.load(path).astype(float)
    elif ext in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"):
        from PIL import Image
        V = np.asarray(Image.open(path).convert("F"), float)[::-1]       # linha 0 da imagem = topo
    else:
        rows = _read_table(path)
        if rows and all(len(r) == 3 for r in rows) and len(rows) > 3:
            scattered = np.asarray(rows)
        else:
            n = min(len(r) for r in rows)
            V = np.asarray([r[:n] for r in rows], float)
    if scattered is not None:
        x, y, z = scattered.T
        gx = np.linspace(x.min(), x.max(), int(min(400, max(20, np.sqrt(len(x)) * 2))))
        gy = np.linspace(y.min(), y.max(), len(gx))
        V = griddata((x, y), z, tuple(np.meshgrid(gx, gy)), method="linear")
        xs, ys = gx, gy
    else:
        if extent is None:
            raise ValueError("The physical extent (x0, y0, x1, y1) is required for matrices and images.")
        x0, y0, x1, y1 = extent
        ny, nx = V.shape
        xs = x0 + (np.arange(nx) + 0.5) * (x1 - x0) / nx
        ys = y0 + (np.arange(ny) + 0.5) * (y1 - y0) / ny
    if invert:
        V = np.nanmax(V) + np.nanmin(V) - V
    return xs, ys, V


def compare(dm, meas, region):
    """
    Compara a dose simulada `dm` (DepositionMap) com a medição `meas` = (x, y, V) dentro de `region`.
    Ambas são normalizadas pela média na região. Devolve mapas e métricas.
    """
    xs, ys, V = meas
    interp = RegularGridInterpolator((dm.y, dm.x), dm.D, bounds_error=False, fill_value=np.nan)
    X, Y = np.meshgrid(xs, ys)
    sim = interp(np.stack([Y.ravel(), X.ravel()], axis=1)).reshape(X.shape)
    mask = region.contains(X, Y) & np.isfinite(sim) & np.isfinite(V)
    if mask.sum() < 10:
        raise ValueError("The measurement does not overlap the region of interest.")
    sn = sim / sim[mask].mean()
    mn = V / V[mask].mean()
    diff = np.where(mask, sn - mn, np.nan)
    a, b = sn[mask], mn[mask]
    corr = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else float("nan")
    return {"x": xs, "y": ys, "sim": np.where(mask, sn, np.nan), "meas": np.where(mask, mn, np.nan),
            "diff": diff, "metrics": {
                "points": int(mask.sum()), "cv_sim": float(a.std()), "cv_meas": float(b.std()),
                "rmse": float(np.sqrt(np.mean((a - b) ** 2))), "max_abs_err": float(np.max(np.abs(a - b))),
                "corr": corr, "mean_abs_err": float(np.mean(np.abs(a - b)))}}
