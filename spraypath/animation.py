"""Quadros para a animação do percurso com a dose acumulando."""
import math

import numpy as np

from .simulate import dwell_samples, dose_from_samples


def build_frames(moves, footprint, accel, extent, n_frames=48, dx=None, progress=None):
    """
    Devolve dict com: frames = [(índice_do_último_movimento, D)], x, y (grade), path = array (N+1, 2) dos vértices,
    spray = bool por movimento, extent. Os quadros são igualmente espaçados no comprimento do percurso.
    """
    if dx is None:
        dx = max(0.4, footprint.sigma_eff / 4.0)
    px, py, pw, total, idx = dwell_samples(moves, accel=accel, ds=dx / 2, with_index=True)
    lens = np.array([math.hypot(m.x1 - m.x0, m.y1 - m.y0) for m in moves])
    cum = np.cumsum(lens)
    marks = np.linspace(0, cum[-1] if len(cum) else 1.0, n_frames + 1)[1:]
    thr = np.searchsorted(cum, marks, side="left")
    frames = []
    for k, t in enumerate(thr):
        sel = idx <= t
        D, xs, ys = dose_from_samples(px[sel], py[sel], pw[sel], footprint, extent, dx)
        frames.append((int(t), D))
        if progress:
            progress(k + 1, len(thr))
    path = np.array([(moves[0].x0, moves[0].y0)] + [(m.x1, m.y1) for m in moves]) if moves else np.zeros((1, 2))
    return {"frames": frames, "x": xs, "y": ys, "path": path, "spray": np.array([m.spray for m in moves]),
            "extent": extent, "dx": dx, "total_time_s": total}
