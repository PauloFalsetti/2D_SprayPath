"""
Calibração da pegada do spray a partir de uma linha de teste medida.

Uma passada a velocidade v produz, na direção transversal, o perfil
    P(y) = B + A / (σ√(2π)) · exp(−(y − y0)² / (2σ²)),     A = Q / v,
então o ajuste fornece σ (largura da pegada) e Q (vazão depositada) na unidade da medição.
"""
import math

import numpy as np
from scipy.optimize import curve_fit

from .footprint import R90_PER_SIGMA


def load_profile(path):
    """Lê um CSV/TXT de duas colunas (posição [mm], valor medido)."""
    import re
    num = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
    xs, ys = [], []
    with open(path, "r", errors="replace") as f:
        for line in f:
            v = [float(t) for t in num.findall(line.split("#", 1)[0])]
            if len(v) >= 2:
                xs.append(v[0])
                ys.append(v[1])
    if len(xs) < 6:
        raise ValueError("The profile needs at least 6 points (position, value).")
    order = np.argsort(xs)
    return np.asarray(xs)[order], np.asarray(ys)[order]


def _model(y, B, A, y0, sigma):
    return B + A / (sigma * math.sqrt(2 * math.pi)) * np.exp(-0.5 * ((y - y0) / sigma) ** 2)


def fit_line_profile(pos, val, speed_mm_min):
    """Ajusta o perfil transversal de uma linha. Devolve σ, Q, r90, centro, base, R² e o ajuste."""
    pos = np.asarray(pos, float)
    val = np.asarray(val, float)
    if speed_mm_min <= 0:
        raise ValueError("The speed must be positive.")
    base0 = float(np.percentile(val, 10))
    y0 = float(pos[np.argmax(val)])
    peak = float(val.max() - base0)
    above = pos[val - base0 > peak / 2]
    fwhm = float(above.max() - above.min()) if len(above) > 1 else float(np.ptp(pos)) / 4
    sigma0 = max(fwhm / 2.355, 1e-3)
    A0 = peak * sigma0 * math.sqrt(2 * math.pi)
    popt, _ = curve_fit(_model, pos, val, p0=(base0, A0, y0, sigma0), maxfev=20000,
                        bounds=([-np.inf, 0, pos.min(), 1e-4], [np.inf, np.inf, pos.max(), np.ptp(pos)]))
    B, A, y0, sigma = popt
    fit = _model(pos, *popt)
    ss_res = float(np.sum((val - fit) ** 2))
    ss_tot = float(np.sum((val - val.mean()) ** 2))
    v = speed_mm_min / 60.0
    return {"sigma": float(sigma), "Q": float(A * v), "r90": float(sigma * R90_PER_SIGMA), "center": float(y0),
            "baseline": float(B), "area": float(A), "r2": 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0,
            "fit": fit}
