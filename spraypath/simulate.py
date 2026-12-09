"""
Simulação da deposição a partir de G-code.

D(x, y) = ∫ phi(|(x, y) - p(t)|) dt   sobre os instantes com spray ligado,

onde p(t) é a trajetória do bico com perfil de velocidade trapezoidal
(aceleração `accel` em mm/s²; o bico para nas mudanças de direção) e phi
é a pegada do spray. O tempo de permanência é acumulado numa grade e
convoluído (FFT) com o núcleo da pegada.

O parser entende G0/G1 X Y Z F, G4 P/S, G90/G91, G92 e os comandos de spray
(M106/M107 por padrão), então serve para o G-code novo, para o das versões
anteriores e para o das folhas de calibração do SprayCoater Precision.
"""
import math
import re
from dataclasses import dataclass

import numpy as np
from scipy.signal import fftconvolve

from .speedplan import JUNCTION_DEVIATION, plan_run, time_at, total_time

_WORD = re.compile(r"([A-Za-z])\s*([-+]?\d*\.?\d+)")


@dataclass
class Move:
    x0: float
    y0: float
    x1: float
    y1: float
    feed: float          # mm/min
    spray: bool
    dwell: float = 0.0   # s parado em (x0, y0) (G4 ou movimento só em Z)
    flow: float = 1.0    # fração da vazão (M106 S/255); 1 = vazão total


def parse_gcode(lines, spray_on=("M106",), spray_off=("M107",), spray_initially_on=False,
                feed_default=3000.0, xy_offset=(0.0, 0.0)):
    """Converte G-code em lista de Move (XY). Movimentos em Z viram permanência.

    `M106 S<n>` define a vazão n/255 (PWM); `xy_offset` é somado às coordenadas do G-code
    (deslocamento entre a ponta do bico e a referência da ferramenta)."""
    ox, oy = xy_offset
    if isinstance(lines, str):
        lines = lines.splitlines()
    x = y = z = 0.0
    feed = feed_default
    absolute = True
    spray = spray_initially_on
    flow = 1.0
    moves = []
    for raw in lines:
        line = raw.split(";", 1)[0].strip()
        if not line:
            continue
        words = [(k.upper(), float(v)) for k, v in _WORD.findall(line)]
        if not words:
            continue
        head = f"{words[0][0]}{int(words[0][1])}"
        args = dict(words[1:])
        if any(line.upper().startswith(c.upper()) for c in spray_on) and not (
                head == "M106" and args.get("S", 255) == 0):
            spray = True
            flow = min(max(args.get("S", 255.0), 0.0), 255.0) / 255.0 if head == "M106" else 1.0
            continue
        if any(line.upper().startswith(c.upper()) for c in spray_off) or (
                head == "M106" and args.get("S", 255) == 0):
            spray = False
            flow = 1.0
            continue
        if head == "G90":
            absolute = True
        elif head == "G91":
            absolute = False
        elif head == "G92":
            if not args:
                x = y = z = 0.0
            else:
                x, y, z = args.get("X", x), args.get("Y", y), args.get("Z", z)
        elif head == "G4":
            t = args.get("P", 0.0) / 1000.0 + args.get("S", 0.0)
            if t > 0:
                moves.append(Move(x + ox, y + oy, x + ox, y + oy, feed, spray, dwell=t, flow=flow))
        elif head in ("G0", "G1"):
            if "F" in args:
                feed = args["F"]
            nx = args.get("X", x if absolute else 0.0)
            ny = args.get("Y", y if absolute else 0.0)
            nz = args.get("Z", z if absolute else 0.0)
            if not absolute:
                nx, ny, nz = x + nx, y + ny, z + nz
            dxy = math.hypot(nx - x, ny - y)
            if dxy > 1e-9:
                moves.append(Move(x + ox, y + oy, nx + ox, ny + oy, feed, spray, flow=flow))
            elif abs(nz - z) > 1e-9:
                moves.append(Move(x + ox, y + oy, x + ox, y + oy, feed, spray, dwell=abs(nz - z) / (feed / 60.0),
                                  flow=flow))
            x, y, z = nx, ny, nz
    return moves


def _split_runs(moves):
    """Trechos de movimento contínuo (sem permanência), em ordem; permanências viram trechos isolados."""
    runs, cur = [], []
    for m in moves:
        if m.dwell > 0:
            if cur:
                runs.append(cur)
                cur = []
            runs.append([m])
        else:
            cur.append(m)
    if cur:
        runs.append(cur)
    return runs


def dwell_samples(moves, accel=500.0, ds=0.1, with_index=False, jd=JUNCTION_DEVIATION):
    """Amostras (x, y, dt) do tempo de permanência com spray ligado (dt já multiplicado pela vazão),
    e o tempo total do programa. Com `with_index`, devolve também o índice do movimento de cada amostra.

    A velocidade segue um planejador tipo firmware (aceleração `accel`, desvio de junção `jd`,
    look-ahead): paradas nas inversões, curvas suaves sem parar."""
    xs, ys, ws, ix = [], [], [], []
    index_of = {id(m): i for i, m in enumerate(moves)} if with_index else {}
    total = 0.0
    for run in _split_runs(moves):
        if run[0].dwell > 0:
            m = run[0]
            total += m.dwell
            if m.spray:
                xs.append([m.x0]); ys.append([m.y0]); ws.append([m.dwell * m.flow])
                if with_index:
                    ix.append(np.array([index_of[id(m)]]))
            continue
        pts = [(run[0].x0, run[0].y0)] + [(m.x1, m.y1) for m in run]
        vm = [m.feed / 60.0 for m in run]
        speeds = plan_run(pts, vm, accel, jd)
        for m, (v0, v1), vmax in zip(run, speeds, vm):
            lm = math.hypot(m.x1 - m.x0, m.y1 - m.y0)
            total += total_time(lm, v0, v1, vmax, accel)
            if m.spray:
                n = max(1, int(math.ceil(lm / ds)))
                t = time_at(np.linspace(0.0, lm, n + 1), lm, v0, v1, vmax, accel)
                f = (np.arange(n) + 0.5) / n
                xs.append(m.x0 + f * (m.x1 - m.x0))
                ys.append(m.y0 + f * (m.y1 - m.y0))
                ws.append(np.diff(t) * m.flow)
                if with_index:
                    ix.append(np.full(n, index_of[id(m)]))
    if not xs:
        z = np.zeros(0)
        return (z, z, z, total, np.zeros(0, int)) if with_index else (z, z, z, total)
    out = (np.concatenate(xs), np.concatenate(ys), np.concatenate(ws), total)
    return out + (np.concatenate(ix),) if with_index else out


@dataclass
class DepositionMap:
    D: np.ndarray        # dose [unidade do modelo] na grade
    x: np.ndarray        # centros das colunas [mm]
    y: np.ndarray        # centros das linhas [mm]
    dx: float
    total_time_s: float

    def roi(self, rect):
        x0, y0, x1, y1 = rect
        ix = (self.x >= x0 - 1e-9) & (self.x <= x1 + 1e-9)
        iy = (self.y >= y0 - 1e-9) & (self.y <= y1 + 1e-9)
        return self.D[np.ix_(iy, ix)]

    def roi_region(self, region, tol=1e-9):
        """Valores da dose dentro de uma `Region` (retângulo ou elipse), como vetor 1D."""
        X, Y = np.meshgrid(self.x, self.y)
        return self.D[region.contains(X, Y, tol)]

    def profile(self, axis, at):
        """Perfil ao longo de X (axis='x', em y=at) ou de Y (axis='y', em x=at)."""
        if axis == "x":
            return self.x, self.D[int(np.argmin(np.abs(self.y - at))), :]
        return self.y, self.D[:, int(np.argmin(np.abs(self.x - at)))]


def _grid(extent, dx):
    x0, y0, x1, y1 = extent
    nx = int(math.ceil((x1 - x0) / dx)) + 1
    ny = int(math.ceil((y1 - y0) / dx)) + 1
    if nx * ny > 25e6:
        raise ValueError("grade grande demais; aumente dx ou reduza a área")
    return x0 + np.arange(nx) * dx, y0 + np.arange(ny) * dx


def dose_from_samples(px, py, pw, footprint, extent, dx, kernel=None):
    """Dose na grade `extent` (passo dx) a partir das amostras de permanência (x, y, dt)."""
    R = footprint.r_max
    x0, y0 = extent[0], extent[1]
    xs, ys = _grid(extent, dx)
    nx, ny = len(xs), len(ys)
    # tempo de permanência numa grade estendida (o núcleo alcança R além da grade)
    pad = int(math.ceil(R / dx)) + 1
    T = np.zeros((ny + 2 * pad, nx + 2 * pad))
    fx = (px - x0) / dx + pad
    fy = (py - y0) / dx + pad
    keep = (fx >= 0) & (fy >= 0) & (fx < T.shape[1] - 1) & (fy < T.shape[0] - 1)
    fx, fy, w = fx[keep], fy[keep], pw[keep]
    ix, iy = np.floor(fx).astype(int), np.floor(fy).astype(int)
    ax, ay = fx - ix, fy - iy
    np.add.at(T, (iy, ix), w * (1 - ax) * (1 - ay))
    np.add.at(T, (iy, ix + 1), w * ax * (1 - ay))
    np.add.at(T, (iy + 1, ix), w * (1 - ax) * ay)
    np.add.at(T, (iy + 1, ix + 1), w * ax * ay)
    K = (footprint.kernel(dx) if kernel is None else kernel) * dx * dx      # massa por célula por segundo
    D = fftconvolve(T, K, mode="same")[pad:pad + ny, pad:pad + nx] / (dx * dx)
    return np.clip(D, 0, None), xs, ys


def deposition_map(moves, footprint, accel=500.0, dx=None, extent=None):
    """Mapa de deposição. `extent` = (xmin, ymin, xmax, ymax) da grade; padrão = trajetória com spray."""
    if dx is None:
        dx = min(0.25, footprint.sigma_eff / 6.0)
    px, py, pw, total = dwell_samples(moves, accel=accel, ds=dx / 2)
    R = footprint.r_max
    if extent is None:
        if len(px) == 0:
            raise ValueError("nenhum trecho com spray ligado")
        extent = (px.min() - R, py.min() - R, px.max() + R, py.max() + R)
    D, xs, ys = dose_from_samples(px, py, pw, footprint, extent, dx)
    return DepositionMap(D=D, x=xs, y=ys, dx=dx, total_time_s=total)


def uniformity(values):
    """Métricas de homogeneidade de uma região (array 2D)."""
    v = np.asarray(values, float).ravel()
    m = float(v.mean())
    if m <= 0:
        return {"mean": 0.0, "cv": float("nan"), "min_rel": float("nan"), "max_rel": float("nan"),
                "range_rel": float("nan"), "p5_p95_rel": float("nan")}
    p5, p95 = np.percentile(v, [5, 95])
    return {"mean": m, "cv": float(v.std() / m), "min_rel": float(v.min() / m),
            "max_rel": float(v.max() / m), "range_rel": float((v.max() - v.min()) / m),
            "p5_p95_rel": float((p95 - p5) / m)}
