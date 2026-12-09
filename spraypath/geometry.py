"""
Geometria das regiões (retângulo, elipse/círculo, polígono convexo) usadas pelo planejador e pela simulação.

Uma `Region` é convexa e definida por centro (centro do retângulo envolvente) e dimensões totais
(largura em X, comprimento em Y). O círculo é uma elipse com largura = comprimento.
Um polígono guarda também os vértices (`pts`, anti-horário, coordenadas absolutas da mesa).
"""
import math
from dataclasses import dataclass

import numpy as np

EPS = 1e-6

SHAPES = ("rect", "ellipse", "polygon")


def convex_hull(points):
    """Envoltória convexa (anti-horária) pelo algoritmo da cadeia monótona."""
    pts = sorted(set((float(x), float(y)) for x, y in points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def polygon_area(pts):
    a = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        a += x0 * y1 - x1 * y0
    return a / 2.0


@dataclass(frozen=True)
class Region:
    kind: str            # 'rect', 'ellipse' ou 'polygon'
    cx: float
    cy: float
    width: float         # dimensão total em X (diâmetro, para o círculo)
    length: float        # dimensão total em Y
    pts: tuple = ()      # vértices (só para 'polygon')

    def __post_init__(self):
        if self.kind not in SHAPES:
            raise ValueError(f"forma desconhecida: {self.kind}")

    @classmethod
    def polygon(cls, points):
        """Polígono convexo a partir de pontos (a envoltória convexa é usada)."""
        hull = convex_hull(points)
        if len(hull) < 3 or abs(polygon_area(hull)) < EPS:
            raise ValueError("o polígono precisa de ao menos 3 vértices não colineares")
        xs, ys = [p[0] for p in hull], [p[1] for p in hull]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        return cls("polygon", (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, tuple(hull))

    # ---------- propriedades básicas ----------
    @property
    def hx(self):
        return self.width / 2.0

    @property
    def hy(self):
        return self.length / 2.0

    @property
    def bbox(self):
        return (self.cx - self.hx, self.cy - self.hy, self.cx + self.hx, self.cy + self.hy)

    @property
    def collapsed(self):
        return self.width <= EPS or self.length <= EPS or (self.kind == "polygon" and len(self.pts) < 3)

    @property
    def centroid(self):
        if self.kind != "polygon":
            return (self.cx, self.cy)
        a = polygon_area(self.pts)
        cx = cy = 0.0
        for i in range(len(self.pts)):
            x0, y0 = self.pts[i]
            x1, y1 = self.pts[(i + 1) % len(self.pts)]
            f = x0 * y1 - x1 * y0
            cx += (x0 + x1) * f
            cy += (y0 + y1) * f
        return (cx / (6 * a), cy / (6 * a))

    def translated(self, dx, dy):
        return Region(self.kind, self.cx + dx, self.cy + dy, self.width, self.length,
                      tuple((x + dx, y + dy) for x, y in self.pts))

    def scaled(self, sx, sy):
        """Escala em torno do centro do retângulo envolvente."""
        return Region(self.kind, self.cx, self.cy, self.width * sx, self.length * sy,
                      tuple((self.cx + (x - self.cx) * sx, self.cy + (y - self.cy) * sy) for x, y in self.pts))

    def grown(self, g):
        """Região com o contorno afastado de `g` mm (g < 0 encolhe; pode colapsar)."""
        if self.kind == "polygon":
            return self._grown_polygon(g)
        return Region(self.kind, self.cx, self.cy, max(self.width + 2 * g, 0.0), max(self.length + 2 * g, 0.0))

    def _grown_polygon(self, g):
        n = len(self.pts)
        normals, dirs = [], []
        for i in range(n):
            x0, y0 = self.pts[i]
            x1, y1 = self.pts[(i + 1) % n]
            dx, dy = x1 - x0, y1 - y0
            L = math.hypot(dx, dy)
            dirs.append((dx / L, dy / L))
            normals.append((dy / L, -dx / L))        # normal externa (polígono anti-horário)
        out = []
        for i in range(n):
            n0, n1 = normals[i - 1], normals[i]
            denom = 1.0 + n0[0] * n1[0] + n0[1] * n1[1]
            k = g / max(denom, 0.25)                  # limita a ponta em cantos muito agudos
            x, y = self.pts[i]
            out.append((x + (n0[0] + n1[0]) * k, y + (n0[1] + n1[1]) * k))
        if g < 0:
            # colapso: arestas que invertem de sentido ou área não positiva
            for i in range(n):
                a, b = out[i], out[(i + 1) % n]
                if (b[0] - a[0]) * dirs[i][0] + (b[1] - a[1]) * dirs[i][1] <= EPS:
                    return Region("polygon", self.cx, self.cy, 0.0, 0.0)
            if polygon_area(out) <= EPS:
                return Region("polygon", self.cx, self.cy, 0.0, 0.0)
        xs, ys = [p[0] for p in out], [p[1] for p in out]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        return Region("polygon", (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, tuple(out))

    def support(self, nx, ny):
        """Meia-extensão da região ao longo da direção unitária (nx, ny)."""
        if self.kind == "rect":
            return self.hx * abs(nx) + self.hy * abs(ny)
        if self.kind == "ellipse":
            return math.hypot(self.hx * nx, self.hy * ny)
        lo, hi = self.extent(nx, ny)
        return (hi - lo) / 2.0

    def extent(self, nx, ny):
        """(mín, máx) da projeção da região sobre a direção unitária (nx, ny)."""
        if self.kind == "polygon":
            v = [nx * x + ny * y for x, y in self.pts]
            return min(v), max(v)
        c = self.cx * nx + self.cy * ny
        h = self.support(nx, ny)
        return c - h, c + h

    def area(self):
        if self.kind == "polygon":
            return abs(polygon_area(self.pts))
        return self.width * self.length * (math.pi / 4 if self.kind == "ellipse" else 1.0)

    # ---------- pertinência ----------
    def contains(self, x, y, tol=0.0):
        """Pertinência (aceita arrays). `tol` > 0 aceita pontos ligeiramente fora."""
        x = np.asarray(x, float)
        y = np.asarray(y, float)
        if self.kind == "rect":
            return (np.abs(x - self.cx) <= self.hx + tol) & (np.abs(y - self.cy) <= self.hy + tol)
        if self.kind == "ellipse":
            a, b = self.hx + tol, self.hy + tol
            if a <= 0 or b <= 0:
                return np.zeros(np.broadcast(x, y).shape, bool)
            return ((x - self.cx) / a) ** 2 + ((y - self.cy) / b) ** 2 <= 1.0
        ok = np.ones(np.broadcast(x, y).shape, bool)
        n = len(self.pts)
        for i in range(n):
            x0, y0 = self.pts[i]
            x1, y1 = self.pts[(i + 1) % n]
            L = math.hypot(x1 - x0, y1 - y0)
            ok &= ((x1 - x0) * (y - y0) - (y1 - y0) * (x - x0)) / L >= -tol
        return ok

    # ---------- interseção com retas ----------
    def chord(self, p, u):
        """Intervalo (t0, t1) da reta p + t·u (u unitário) dentro do INTERIOR da região, ou None."""
        px, py = p
        ux, uy = u
        if self.kind == "rect":
            t0, t1 = -math.inf, math.inf
            for pc, uc, lo, hi in ((px, ux, self.cx - self.hx, self.cx + self.hx),
                                   (py, uy, self.cy - self.hy, self.cy + self.hy)):
                if abs(uc) < 1e-12:
                    if not (lo + EPS < pc < hi - EPS):
                        return None
                else:
                    ta, tb = (lo - pc) / uc, (hi - pc) / uc
                    if ta > tb:
                        ta, tb = tb, ta
                    t0, t1 = max(t0, ta), min(t1, tb)
            return (t0, t1) if t1 - t0 > EPS else None
        if self.kind == "polygon":
            t0, t1 = -math.inf, math.inf
            n = len(self.pts)
            for i in range(n):
                x0, y0 = self.pts[i]
                x1, y1 = self.pts[(i + 1) % n]
                L = math.hypot(x1 - x0, y1 - y0)
                ex, ey = (x1 - x0) / L, (y1 - y0) / L
                c0 = ex * (py - y0) - ey * (px - x0)       # distância assinada (positiva = dentro)
                c1 = ex * uy - ey * ux
                if abs(c1) < 1e-12:
                    if c0 <= EPS:
                        return None
                else:
                    t = (EPS - c0) / c1
                    if c1 > 0:
                        t0 = max(t0, t)
                    else:
                        t1 = min(t1, t)
            return (t0, t1) if t1 - t0 > EPS else None
        a, b = self.hx, self.hy
        if a <= 0 or b <= 0:
            return None
        qx, qy = (px - self.cx) / a, (py - self.cy) / b
        vx, vy = ux / a, uy / b
        A = vx * vx + vy * vy
        B = qx * vx + qy * vy
        C = qx * qx + qy * qy - 1.0
        disc = B * B - A * C
        if disc <= 0:
            return None
        s = math.sqrt(disc)
        t0, t1 = (-B - s) / A, (-B + s) / A
        return (t0, t1) if t1 - t0 > EPS else None

    def crosses_segment(self, a, b):
        """O segmento a→b atravessa o interior da região?"""
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < EPS:
            return False
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        c = self.chord(a, u)
        if c is None:
            return False
        return min(c[1], L) - max(c[0], 0.0) > EPS

    def boundary_toward(self, center, ang):
        """Ponto do contorno atingido por um raio que sai de `center` (interno) na direção `ang` [rad]."""
        u = (math.cos(ang), math.sin(ang))
        c = self.chord(center, u)
        t = c[1] if c else 0.0
        return (center[0] + t * u[0], center[1] + t * u[1])

    # ---------- contorno ----------
    def polygon_points(self, n=96):
        """Polígono (anti-horário) que circunscreve a região."""
        x0, y0, x1, y1 = self.bbox
        if self.kind == "rect":
            return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        if self.kind == "polygon":
            return list(self.pts)
        k = 1.0 / math.cos(math.pi / n)
        return [(self.cx + self.hx * k * math.cos(2 * math.pi * i / n),
                 self.cy + self.hy * k * math.sin(2 * math.pi * i / n)) for i in range(n)]

    polygon_outline = polygon_points


class Perimeter:
    """Contorno poligonal fechado, para contornar a região entre duas posições."""

    def __init__(self, poly):
        self.v = list(poly)
        m = len(self.v)
        self.cum = [0.0]
        for i in range(m):
            a, b = self.v[i], self.v[(i + 1) % m]
            self.cum.append(self.cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        self.total = self.cum[-1]

    def nearest(self, pt):
        """(s, ponto) do ponto do contorno mais próximo de `pt`; s = coordenada ao longo do contorno."""
        best = None
        m = len(self.v)
        for i in range(m):
            a, b = self.v[i], self.v[(i + 1) % m]
            dx, dy = b[0] - a[0], b[1] - a[1]
            l2 = dx * dx + dy * dy
            t = 0.0 if l2 < 1e-18 else min(max(((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / l2, 0.0), 1.0)
            q = (a[0] + t * dx, a[1] + t * dy)
            d = math.hypot(pt[0] - q[0], pt[1] - q[1])
            if best is None or d < best[0] - 1e-12:
                best = (d, self.cum[i] + t * math.sqrt(l2), q)
        return best[1], best[2]

    def walk(self, s0, s1):
        """Vértices atravessados indo de s0 a s1 pelo lado mais curto."""
        P = self.total
        df = (s1 - s0) % P
        forward = df <= P - df
        span = df if forward else P - df
        out = []
        for i, s in enumerate(self.cum[:-1]):
            ds = (s - s0) % P if forward else (s0 - s) % P
            if EPS < ds < span - EPS:
                out.append((ds, self.v[i]))
        return [v for _, v in sorted(out)]
