"""
Leitura de contornos de substrato: CSV/TXT (pares x,y), SVG e DXF (ASCII).

Devolve os vértices do contorno (mm). O planejador trabalha com polígonos convexos; contornos
côncavos são substituídos pela envoltória convexa (com aviso).
"""
import math
import os
import re
import xml.etree.ElementTree as ET

from .geometry import Region, convex_hull, polygon_area

_NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def _bbox_area(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (max(xs) - min(xs)) * (max(ys) - min(ys))


def _circle(cx, cy, rx, ry=None, n=128):
    ry = rx if ry is None else ry
    return [(cx + rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]


def read_csv(path):
    pts = []
    with open(path, "r", errors="replace") as f:
        for line in f:
            line = line.split("#", 1)[0]
            nums = [float(x) for x in _NUM.findall(line)]
            if len(nums) >= 2:
                pts.append((nums[0], nums[1]))
    return pts


def _bezier(p0, p1, p2, p3=None, n=12):
    out = []
    for i in range(1, n + 1):
        t = i / n
        if p3 is None:
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        else:
            x = (1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t * t * p2[0] + t ** 3 * p3[0]
            y = (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t * t * p2[1] + t ** 3 * p3[1]
        out.append((x, y))
    return out


def _svg_path(d):
    """Pontos de um atributo `d` (M L H V C Q A Z, absolutos e relativos; arcos viram o ponto final)."""
    toks = re.findall(r"[MmLlHhVvCcQqAaZzSsTt]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", d)
    pts, i, cmd = [], 0, None
    cur = start = (0.0, 0.0)
    nargs = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "Q": 4, "A": 7, "S": 4, "T": 2, "Z": 0}
    while i < len(toks):
        if toks[i].isalpha():
            cmd = toks[i]
            i += 1
            if cmd in "Zz":
                cur = start
                continue
        n = nargs[cmd.upper()]
        a = [float(t) for t in toks[i:i + n]]
        i += n
        rel = cmd.islower()
        C = cmd.upper()
        ox, oy = cur if rel else (0.0, 0.0)
        if C == "M":
            cur = start = (a[0] + ox, a[1] + oy)
            pts.append(cur)
            cmd = "l" if rel else "L"
        elif C == "L":
            cur = (a[0] + ox, a[1] + oy)
            pts.append(cur)
        elif C == "H":
            cur = (a[0] + ox, cur[1])
            pts.append(cur)
        elif C == "V":
            cur = (cur[0], a[0] + oy)
            pts.append(cur)
        elif C == "C":
            pts += _bezier(cur, (a[0] + ox, a[1] + oy), (a[2] + ox, a[3] + oy), (a[4] + ox, a[5] + oy))
            cur = (a[4] + ox, a[5] + oy)
        elif C in "QS":
            pts += _bezier(cur, (a[0] + ox, a[1] + oy), (a[2] + ox, a[3] + oy))
            cur = (a[2] + ox, a[3] + oy)
        elif C == "A":
            cur = (a[5] + ox, a[6] + oy)
            pts.append(cur)
        elif C == "T":
            cur = (a[0] + ox, a[1] + oy)
            pts.append(cur)
    return pts


def read_svg(path):
    root = ET.parse(path).getroot()
    shapes = []
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        try:
            if tag in ("polygon", "polyline"):
                v = [float(x) for x in _NUM.findall(el.get("points", ""))]
                shapes.append(list(zip(v[0::2], v[1::2])))
            elif tag == "path":
                shapes.append(_svg_path(el.get("d", "")))
            elif tag == "rect":
                x, y, w, h = (float(el.get(k, 0)) for k in ("x", "y", "width", "height"))
                shapes.append([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])
            elif tag == "circle":
                shapes.append(_circle(float(el.get("cx", 0)), float(el.get("cy", 0)), float(el.get("r", 0))))
            elif tag == "ellipse":
                shapes.append(_circle(float(el.get("cx", 0)), float(el.get("cy", 0)),
                                      float(el.get("rx", 0)), float(el.get("ry", 0))))
        except (ValueError, IndexError):
            continue
    shapes = [s for s in shapes if len(s) >= 3]
    if not shapes:
        raise ValueError("nenhum contorno encontrado no SVG")
    best = max(shapes, key=_bbox_area)
    return [(x, -y) for x, y in best]          # o eixo Y do SVG aponta para baixo


def read_dxf(path):
    with open(path, "r", errors="replace") as f:
        lines = [ln.strip() for ln in f.read().splitlines()]
    pairs = [(lines[i], lines[i + 1]) for i in range(0, len(lines) - 1, 2)]
    shapes, i = [], 0
    while i < len(pairs):
        code, val = pairs[i]
        if code == "0" and val == "LWPOLYLINE":
            xs, pts = None, []
            i += 1
            while i < len(pairs) and pairs[i][0] != "0":
                c, v = pairs[i]
                if c == "10":
                    xs = float(v)
                elif c == "20" and xs is not None:
                    pts.append((xs, float(v)))
                    xs = None
                i += 1
            shapes.append(pts)
            continue
        if code == "0" and val == "POLYLINE":
            pts = []
            i += 1
            while i < len(pairs) and not (pairs[i][0] == "0" and pairs[i][1] == "SEQEND"):
                if pairs[i] == ("0", "VERTEX"):
                    x = y = None
                    i += 1
                    while i < len(pairs) and pairs[i][0] != "0":
                        if pairs[i][0] == "10":
                            x = float(pairs[i][1])
                        elif pairs[i][0] == "20":
                            y = float(pairs[i][1])
                        i += 1
                    if x is not None and y is not None:
                        pts.append((x, y))
                    continue
                i += 1
            shapes.append(pts)
            continue
        if code == "0" and val == "CIRCLE":
            d = {}
            i += 1
            while i < len(pairs) and pairs[i][0] != "0":
                d[pairs[i][0]] = pairs[i][1]
                i += 1
            shapes.append(_circle(float(d.get("10", 0)), float(d.get("20", 0)), float(d.get("40", 0))))
            continue
        i += 1
    # LINEs soltas formam um contorno se encadeadas
    lines_ = []
    i = 0
    while i < len(pairs):
        if pairs[i] == ("0", "LINE"):
            d = {}
            i += 1
            while i < len(pairs) and pairs[i][0] != "0":
                d[pairs[i][0]] = pairs[i][1]
                i += 1
            try:
                lines_.append(((float(d["10"]), float(d["20"])), (float(d["11"]), float(d["21"]))))
            except KeyError:
                pass
            continue
        i += 1
    if len(lines_) >= 3:
        shapes.append([p for a, b in lines_ for p in (a, b)])
    shapes = [s for s in shapes if len(s) >= 3]
    if not shapes:
        raise ValueError("nenhum contorno (LWPOLYLINE, POLYLINE, CIRCLE ou LINEs) encontrado no DXF")
    return max(shapes, key=_bbox_area)


def load_shape(path):
    """(vértices centrados na origem, avisos). Os vértices formam um polígono convexo anti-horário."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".svg":
        pts = read_svg(path)
    elif ext == ".dxf":
        pts = read_dxf(path)
    else:
        pts = read_csv(path)
    if len(pts) < 3:
        raise ValueError("o arquivo precisa de ao menos 3 pontos")
    warns = []
    hull = convex_hull(pts)
    if len(hull) < 3:
        raise ValueError("os pontos são colineares")
    ratio = abs(polygon_area(pts)) / max(abs(polygon_area(hull)), 1e-12) if len(pts) > 3 else 1.0
    if ratio < 0.99:
        warns.append("O contorno não é convexo: foi substituído pela sua envoltória convexa.")
    reg = Region.polygon(hull)
    return [(x - reg.cx, y - reg.cy) for x, y in reg.pts], warns
