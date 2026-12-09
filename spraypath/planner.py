"""
Planejamento do raster de pulverização (independente de interface e de G-code).

Princípios usados para homogeneidade:
  1. Passo Δ ligado à pegada do spray (ondulação de Gauss somada; Δ ≲ 2σ).
  2. Margem lateral: as linhas cobrem a área-alvo + `edge_margin` (≈ 3σ) de
     cada lado, para que a borda receba a mesma soma de passadas que o centro.
  3. Sobrecurso (overrun): cada passada começa e termina `overrun` mm fora do
     alvo, de modo que aceleração, desaceleração, curvas e passos laterais
     (onde o bico fica mais tempo) aconteçam fora da área útil.
  4. Entrelaçamento: camadas com a mesma orientação são deslocadas de Δ/m,
     e m camadas de passo Δ equivalem a uma de passo Δ/m.
  5. Ordem alternada: camadas sucessivas da mesma orientação percorrem as
     linhas na ordem inversa, equilibrando o tempo de secagem entre bordas.
  6. Deslocamentos entre camadas contornam o alvo (sem cruzá-lo com spray ligado).

Recursos da v15:
  * orientações: horizontal (h), vertical (v), diagonais (d1 = "/", d2 = "\\") ou qualquer
    ângulo em graus ("30", "60", ...), isoladas ou combinadas; as camadas as percorrem em ciclo;
  * retorno centralizado: ida com linhas a 2Δ e volta exatamente no centro de cada par;
  * padrões alternativos: espiral e contornos concêntricos (úteis para círculos e elipses);
  * alvo retangular, circular/elíptico ou polígono convexo;
  * várias amostras na mesma mesa (grade), percorridas em ordem serpentina;
  * zonas proibidas (grampos, sensores): o spray é desligado dentro delas.
"""
import math
from dataclasses import dataclass, field, asdict
from typing import List

from .geometry import Region, Perimeter, EPS

# orientação nomeada -> ângulo da direção das linhas (graus, X para a direita, Y para cima)
DIRECTIONS = {"h": 0.0, "v": 90.0, "d1": 45.0, "d2": 135.0}
DIRECTION_LABELS = {"h": "horizontal (∥ X)", "v": "vertical (∥ Y)",
                    "d1": "diagonal / (esq→dir, subindo)", "d2": "diagonal \\ (dir→esq, subindo)"}
DIRECTION_ORDER = ("h", "v", "d1", "d2")
PATTERNS = ("zigzag", "spiral", "concentric")
ANG_STEP = math.radians(2.0)       # passo angular máximo ao discretizar curvas
MIN_SEG = 0.5                      # comprimento mínimo de um trecho de curva [mm] (resolução do G-code)


def direction_angle(tok):
    """Ângulo [graus, 0 ≤ a < 180] de uma orientação nomeada ('h', 'v', 'd1', 'd2') ou numérica ('30')."""
    tok = str(tok).strip()
    if tok in DIRECTIONS:
        return DIRECTIONS[tok]
    try:
        return float(tok.replace(",", ".")) % 180.0
    except ValueError:
        raise ValueError(f"orientação desconhecida: {tok!r}")


def direction_label(tok):
    return DIRECTION_LABELS.get(str(tok), f"{direction_angle(tok):g}°")


def parse_directions(text):
    """Texto 'h, 30, 60' -> ('h', '30', '60')."""
    out = []
    for t in str(text).replace(";", ",").replace(" ", ",").split(","):
        t = t.strip()
        if t:
            direction_angle(t)
            out.append(t)
    return tuple(out)


@dataclass
class Segment:
    x0: float
    y0: float
    x1: float
    y1: float
    spray: bool          # spray ligado durante o movimento
    kind: str            # 'pass', 'stepover', 'travel', 'test'
    layer: int = -1

    @property
    def length(self):
        return math.hypot(self.x1 - self.x0, self.y1 - self.y0)


@dataclass
class Event:
    """Comando pontual inserido antes do segmento de índice `before`."""
    before: int
    kind: str            # 'spray_on', 'spray_off', 'dwell', 'comment'
    value: object = None


@dataclass
class RasterParams:
    cx: float                    # centro da área-alvo (coordenadas da mesa) [mm]
    cy: float
    width: float                 # área-alvo que deve ficar homogênea [mm] (diâmetro X, se elipse)
    length: float
    step: float                  # espaçamento final entre linhas Δ [mm]
    layers: int = 1
    feed: float = 5000.0         # velocidade [mm/min]
    shape: str = "rect"          # 'rect', 'ellipse' (círculo: width == length) ou 'polygon'
    pts: tuple = ()              # vértices, se shape == 'polygon'
    pattern: str = "zigzag"      # 'zigzag', 'spiral' ou 'concentric'
    directions: tuple = ("h", "v")   # orientações (zigzag), em ordem; as camadas as percorrem ciclicamente
    centered_return: bool = False    # ida em 2Δ, volta no centro das linhas já passadas
    interleave: bool = True
    alternate_order: bool = True
    edge_margin: float = 0.0     # extensão perpendicular das linhas além do alvo [mm]
    overrun: float = 0.0         # extensão ao longo das linhas além do alvo [mm]
    spray_mode: str = "continuous"  # 'continuous', 'per_pass' ou 'manual'
    settle_s: float = 0.5        # espera após ligar o spray (fora do alvo)
    test_line: bool = False
    test_gap: float = 10.0       # distância entre a linha de teste e o raster [mm]
    start: tuple = (0.0, 0.0)    # posição inicial do bico
    bed: tuple = (220.0, 220.0)
    sample_offsets: tuple = ((0.0, 0.0),)   # deslocamentos (dx, dy) de cada amostra em relação ao alvo base
    zones: tuple = ()            # `Region`s em que o spray é desligado

    def base_region(self):
        return Region(self.shape, self.cx, self.cy, self.width, self.length, tuple(self.pts))


@dataclass
class Plan:
    params: RasterParams
    segments: List[Segment] = field(default_factory=list)
    events: List[Event] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    layer_info: List[dict] = field(default_factory=list)
    bbox: tuple = (0.0, 0.0, 0.0, 0.0)     # extensão do raster (xmin, ymin, xmax, ymax)
    regions: List[Region] = field(default_factory=list)   # área-alvo de cada amostra

    @property
    def region(self):
        return self.regions[0] if self.regions else self.params.base_region()

    @property
    def target(self):
        """Retângulo envolvente da (primeira) área-alvo."""
        return self.region.bbox

    def path_length(self):
        return sum(s.length for s in self.segments)

    def time_min(self):
        """Tempo a velocidade constante (sem aceleração), como nas versões anteriores."""
        p = self.params
        dwell = sum(e.value for e in self.events if e.kind == "dwell")
        return self.path_length() / p.feed + dwell / 60.0

    def to_dict(self):
        d = asdict(self.params)
        return {"params": d, "warnings": self.warnings, "layers": self.layer_info, "bbox": self.bbox,
                "target": self.target, "samples": len(self.regions),
                "path_length_mm": self.path_length(), "time_min": self.time_min()}


def auto_margins(footprint, feed_mm_min, accel_mm_s2, k_sigma=3.0):
    """
    edge_margin = k·σ (com k = 3 a borda recebe > 99,8 % da dose do centro);
    overrun = edge_margin + v²/(2a) (distância de aceleração até a velocidade nominal).
    """
    e = k_sigma * footprint.sigma_eff
    v = feed_mm_min / 60.0
    acc = v * v / (2.0 * accel_mm_s2) if accel_mm_s2 and accel_mm_s2 > 0 else 0.0
    return e, e + acc


def grid_offsets(nx, ny, pitch_x, pitch_y):
    """Deslocamentos de uma grade nx×ny centrada na origem, em ordem serpentina (menos deslocamento)."""
    out = []
    for j in range(ny):
        cols = range(nx) if j % 2 == 0 else range(nx - 1, -1, -1)
        for i in cols:
            out.append(((i - (nx - 1) / 2.0) * pitch_x, (j - (ny - 1) / 2.0) * pitch_y))
    return tuple(out)


def _orientations(p):
    if p.pattern != "zigzag":
        return [p.pattern] * p.layers
    dirs = tuple(p.directions)
    if not dirs:
        raise ValueError("escolha ao menos uma orientação de linhas")
    for d in dirs:
        direction_angle(d)
    return [dirs[i % len(dirs)] for i in range(p.layers)]


def _line_positions(center, half_target, margin, step, phase):
    """Posições das linhas (centradas no alvo) cobrindo [c-h-margin, c+h+margin], deslocadas de `phase`."""
    span = 2.0 * (half_target + margin)
    n = int(math.ceil(span / step - EPS)) + 1
    first = center - (n - 1) * step / 2.0 + phase
    return [first + i * step for i in range(n)]


def _centered_order(n):
    """Ordem das linhas no retorno centralizado: pares na ida, ímpares (os centros) na volta."""
    return list(range(0, n, 2)) + list(range(1, n, 2))[::-1]


def _clip_to_bed(p, u, t0, t1, bed):
    """Recorta o trecho p + t·u, t∈[t0,t1], à mesa [0,bx]×[0,by]; None se vazio."""
    for k in (0, 1):
        pc, uc, hi = p[k], u[k], bed[k]
        if abs(uc) < 1e-12:
            if pc < -EPS or pc > hi + EPS:
                return None
        else:
            ta, tb = (0.0 - pc) / uc, (hi - pc) / uc
            if ta > tb:
                ta, tb = tb, ta
            t0, t1 = max(t0, ta), min(t1, tb)
    return (t0, t1) if t1 - t0 > 1e-3 else None


# ---------------------------------------------------------------- padrões de contorno
def _loop_points(region, near=None):
    """Laço fechado (último ponto = primeiro) que percorre o contorno da região."""
    if region.kind == "rect":
        x0, y0, x1, y1 = region.bbox
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    elif region.kind == "ellipse":
        rm = (region.hx + region.hy) / 2.0
        n = int(max(16, min(math.ceil(2 * math.pi / ANG_STEP), math.ceil(2 * math.pi * rm / MIN_SEG))))
        pts = [(region.cx + region.hx * math.cos(2 * math.pi * i / n),
                region.cy + region.hy * math.sin(2 * math.pi * i / n)) for i in range(n)]
    else:
        pts = list(region.pts)
    if near is not None and region.kind != "ellipse":
        i = min(range(len(pts)), key=lambda k: math.hypot(pts[k][0] - near[0], pts[k][1] - near[1]))
        pts = pts[i:] + pts[:i]
    return pts + [pts[0]]


def _shrinking_loops(region, step):
    loops, k = [], 0
    while True:
        r = region.grown(-k * step)
        if r.collapsed:
            break
        loops.append(r)
        k += 1
    return loops or [region]


def _rect_spiral(region, step):
    x0, y0, x1, y1 = region.bbox
    pts = [(x0, y0)]
    while x1 - x0 > EPS and y1 - y0 > EPS:
        pts += [(x1, y0), (x1, y1), (x0, y1)]
        y0n = y0 + step
        if y0n >= y1 - EPS or x1 - x0 <= 2 * step:
            break
        pts.append((x0, y0n))
        x0, x1, y1, y0 = x0 + step, x1 - step, y1 - step, y0n
    return pts


def _ray_spiral(region, step):
    """Espiral que encolhe Δ por volta, até o centro (elipse e polígono)."""
    loops = _shrinking_loops(region, step)
    c = region.centroid
    N = len(loops)
    th_end = 2 * math.pi * N
    pts = []
    th = 0.0
    while True:
        th = min(th, th_end)
        k = min(int(th // (2 * math.pi)), N - 1)
        f = (th - 2 * math.pi * k) / (2 * math.pi)
        a = loops[k].boundary_toward(loops[k].centroid if loops[k].kind == "polygon" else c, th)
        b = loops[k + 1].boundary_toward(loops[k + 1].centroid if loops[k + 1].kind == "polygon" else c, th) \
            if k + 1 < N else c
        pt = (a[0] * (1 - f) + b[0] * f, a[1] * (1 - f) + b[1] * f)
        pts.append(pt)
        if th >= th_end:
            break
        r = max(math.hypot(pt[0] - c[0], pt[1] - c[1]), 1e-3)
        th += min(max(MIN_SEG / r, ANG_STEP), math.radians(30.0))
    return pts


def contour_paths(region, step, pattern):
    """Polilinhas do padrão 'spiral' (uma) ou 'concentric' (uma por laço), de fora para dentro."""
    if pattern == "concentric":
        paths, prev = [], None
        for r in _shrinking_loops(region, step):
            pts = _loop_points(r, near=prev)
            paths.append(pts)
            prev = pts[-1]
        return paths
    if region.kind == "rect":
        return [_rect_spiral(region, step)]
    return [_ray_spiral(region, step)]


# ---------------------------------------------------------------- planejador
def plan_raster(p: RasterParams) -> Plan:
    if p.step <= 0 or p.feed <= 0 or p.layers <= 0:
        raise ValueError("passo, velocidade e número de camadas devem ser positivos")
    if p.width <= 0 or p.length <= 0:
        raise ValueError("área-alvo deve ter dimensões positivas")
    if p.spray_mode not in ("continuous", "per_pass", "manual"):
        raise ValueError(f"modo de spray desconhecido: {p.spray_mode}")
    if p.pattern not in PATTERNS:
        raise ValueError(f"padrão desconhecido: {p.pattern}")

    plan = Plan(params=p)
    base = p.base_region()
    offsets = tuple(p.sample_offsets) or ((0.0, 0.0),)
    plan.regions = [base.translated(dx, dy) for dx, dy in offsets]
    orient = _orientations(p)
    bx, by = p.bed
    zones = list(p.zones)
    manual = p.spray_mode == "manual"
    zigzag = p.pattern == "zigzag"
    clipped = [False]

    def clamp(pt):
        c = (min(max(pt[0], 0.0), bx), min(max(pt[1], 0.0), by))
        if abs(c[0] - pt[0]) > 1e-3 or abs(c[1] - pt[1]) > 1e-3:
            clipped[0] = True
        return c

    # ---- passadas de cada camada de uma amostra ----
    def build_layers(target):
        run_region = target.grown(p.overrun)
        count = {o: orient.count(o) for o in set(orient)}
        seen = {o: 0 for o in count}
        layers, infos = [], []
        for o in orient:
            k = seen[o]
            seen[o] += 1
            m = count[o]
            phase = ((k / m) - (m - 1) / (2.0 * m)) * p.step if (p.interleave and m > 1) else 0.0
            reverse = p.alternate_order and (k % 2 == 1)
            if zigzag:
                ang = math.radians(direction_angle(o))
                u = (round(math.cos(ang), 12), round(math.sin(ang), 12))
                n = (-u[1], u[0])
                lo, hi = target.extent(*n)
                pos = _line_positions((lo + hi) / 2, (hi - lo) / 2, p.edge_margin, p.step, phase)
                order = _centered_order(len(pos)) if p.centered_return else list(range(len(pos)))
                pos = [pos[i] for i in order]
                if reverse:
                    pos = pos[::-1]
                passes = []
                fwd = not reverse
                for s in pos:
                    base_pt = (n[0] * s, n[1] * s)
                    ch = run_region.chord(base_pt, u)
                    if ch is None:
                        continue
                    c2 = _clip_to_bed(base_pt, u, ch[0], ch[1], p.bed)
                    if c2 is None:
                        clipped[0] = True
                        continue
                    if c2[0] > ch[0] + EPS or c2[1] < ch[1] - EPS:
                        clipped[0] = True
                    a = (min(max(base_pt[0] + c2[0] * u[0], 0.0), bx), min(max(base_pt[1] + c2[0] * u[1], 0.0), by))
                    b = (min(max(base_pt[0] + c2[1] * u[0], 0.0), bx), min(max(base_pt[1] + c2[1] * u[1], 0.0), by))
                    passes.append([a, b] if fwd else [b, a])
                    fwd = not fwd
            else:
                r0 = target.grown(p.edge_margin + p.step / 2.0 + phase)
                passes = [[clamp(pt) for pt in poly] for poly in contour_paths(r0, p.step, p.pattern)]
                if reverse:
                    passes = [poly[::-1] for poly in passes[::-1]]
            if not passes:
                raise ValueError("nenhuma passada cabe na mesa; verifique a posição e o tamanho da área")
            layers.append(passes)
            infos.append({"orientation": o, "lines": len(passes), "phase_mm": round(phase, 4),
                          "reverse": reverse})
        return layers, infos

    samples = []
    for t in plan.regions:
        layers, infos = build_layers(t)
        pts = [pt for L in layers for poly in L for pt in poly]
        box = (min(x for x, _ in pts), min(y for _, y in pts), max(x for x, _ in pts), max(y for _, y in pts))
        samples.append(dict(target=t, layers=layers, infos=infos, box=box,
                            avoid=t.grown(p.edge_margin),
                            perim=Perimeter([clamp(v) for v in t.grown(p.overrun + (p.step if not zigzag else 0)
                                                                      ).polygon_points()])))

    if clipped[0]:
        plan.warnings.append("O raster com margens ultrapassa a mesa e foi recortado: "
                             "a homogeneidade nas bordas recortadas fica reduzida.")
    if zigzag and p.overrun + EPS < p.edge_margin:
        plan.warnings.append("Sobrecurso menor que a margem lateral: as curvas ficam perto do alvo.")
    if zones and manual:
        plan.warnings.append("Zonas proibidas são ignoradas no modo de spray manual.")
    if manual and len(samples) > 1:
        plan.warnings.append("No modo manual o spray fica ligado também entre as amostras.")
    allbox = (min(s["box"][0] for s in samples), min(s["box"][1] for s in samples),
              max(s["box"][2] for s in samples), max(s["box"][3] for s in samples))
    plan.bbox = allbox

    # ---- construção do caminho ----
    cur = [float(p.start[0]), float(p.start[1])]
    spray_state = [False]

    def split_by_zones(a, b):
        """[(ponto_ini, ponto_fim, dentro_de_zona)] do segmento a→b."""
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < EPS or not zones:
            return [(a, b, False)]
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        cuts = []
        for z in zones:
            c = z.chord(a, u)
            if c and min(c[1], L) - max(c[0], 0.0) > EPS:
                cuts.append((max(c[0], 0.0), min(c[1], L)))
        if not cuts:
            return [(a, b, False)]
        cuts.sort()
        merged = [list(cuts[0])]
        for s, e in cuts[1:]:
            if s <= merged[-1][1] + EPS:
                merged[-1][1] = max(merged[-1][1], e)
            else:
                merged.append([s, e])
        out, t = [], 0.0
        pt = lambda s: (a[0] + s * u[0], a[1] + s * u[1])
        for s, e in merged:
            if s > t + EPS:
                out.append((pt(t), pt(s), False))
            out.append((pt(s), pt(e), True))
            t = e
        if t < L - EPS:
            out.append((pt(t), b, False))
        return out

    def event(kind, value=None):
        plan.events.append(Event(len(plan.segments), kind, value))

    def add(x, y, kind, layer=-1):
        if abs(x - cur[0]) < EPS and abs(y - cur[1]) < EPS:
            return
        a, b = (cur[0], cur[1]), (x, y)
        for pa, pb, inside in split_by_zones(a, b) if (zones and not manual and spray_state[0]) else [(a, b, False)]:
            if inside:
                event("spray_off")
                plan.segments.append(Segment(pa[0], pa[1], pb[0], pb[1], False, kind, layer))
                event("spray_on")
            else:
                plan.segments.append(Segment(pa[0], pa[1], pb[0], pb[1], spray_state[0] or manual, kind, layer))
        cur[0], cur[1] = x, y

    def spray_on():
        if not manual and not spray_state[0]:
            event("spray_on")
            spray_state[0] = True
            if p.settle_s > 0:
                event("dwell", p.settle_s)

    def spray_off():
        if not manual and spray_state[0]:
            event("spray_off")
            spray_state[0] = False

    def route(sm, dst, kind="travel", cross_ok=False):
        """Leva o bico de `cur` até `dst`; se a reta atravessa a zona do alvo, contorna-a
        (ou, com `cross_ok`, desliga o spray e a atravessa)."""
        src = (cur[0], cur[1])
        if not sm["avoid"].crosses_segment(src, dst):
            add(dst[0], dst[1], kind)
            return
        if cross_ok and not manual:
            spray_off()
            add(dst[0], dst[1], kind)
            return
        sa, a = sm["perim"].nearest(src)
        sb, b = sm["perim"].nearest(dst)
        add(a[0], a[1], kind)
        for v in sm["perim"].walk(sa, sb):
            add(v[0], v[1], kind)
        add(b[0], b[1], kind)
        add(dst[0], dst[1], kind)

    def corner_near(box, pt):
        return min([(box[0], box[1]), (box[2], box[1]), (box[0], box[3]), (box[2], box[3])],
                   key=lambda c: abs(c[0] - pt[0]) + abs(c[1] - pt[1]))

    if p.test_line:
        box = samples[0]["box"]
        ty = max(allbox[1] - p.test_gap, 0.0)
        if ty >= min(s["target"].bbox[1] for s in samples) - EPS:
            plan.warnings.append("Sem espaço na mesa para a linha de teste abaixo do raster.")
        event("comment", "Linha de teste / purga")
        add(allbox[0], cur[1], "travel")
        add(allbox[0], ty, "travel")
        spray_on()
        add(allbox[2], ty, "test")
        if p.spray_mode == "per_pass":
            spray_off()

    gl = 0   # índice global de camada
    for si, sm in enumerate(samples):
        if len(samples) > 1:
            event("comment", f"Amostra {si + 1}/{len(samples)} - centro "
                             f"({sm['target'].cx:.1f}, {sm['target'].cy:.1f})")
            spray_off()
        for li, (o, passes) in enumerate(zip(orient, sm["layers"])):
            info = dict(sm["infos"][li], layer=li + 1, sample=si + 1)
            plan.layer_info.append(info)
            label = direction_label(o) if zigzag else {"spiral": "espiral", "concentric": "contornos concêntricos"}[o]
            event("comment", f"Camada {li + 1}/{len(orient)} - {label}, {len(passes)} passadas, "
                             f"fase {info['phase_mm']:+.3f} mm")
            start = passes[0][0]
            far = math.hypot(start[0] - cur[0], start[1] - cur[1]) > 1.5 * p.step
            if zigzag or not far or manual:
                route(sm, start, cross_ok=(not zigzag) or si > 0)
                if p.spray_mode == "continuous":
                    spray_on()
            else:
                # curvas: liga o spray (com a espera) num ponto afastado, fora da zona do alvo
                c = sm["target"].centroid
                d = math.hypot(start[0] - c[0], start[1] - c[1]) or 1.0
                k = (d + p.overrun + p.step) / d
                stage = clamp((c[0] + (start[0] - c[0]) * k, c[1] + (start[1] - c[1]) * k))
                route(sm, stage, cross_ok=True)
                if p.spray_mode in ("continuous", "per_pass"):
                    spray_on()
                add(start[0], start[1], "travel")
            for j, poly in enumerate(passes):
                if j > 0:
                    add(poly[0][0], poly[0][1], "stepover", gl)      # passo lateral fora do alvo
                if p.spray_mode == "per_pass" and zigzag:
                    spray_on()
                for pt in poly[1:]:
                    add(pt[0], pt[1], "pass", gl)
                if p.spray_mode == "per_pass" and zigzag:
                    spray_off()
            if p.spray_mode == "per_pass" and not zigzag:
                spray_off()
            gl += 1
        spray_off()

    # termina no canto do contorno mais próximo do início, para que o retorno
    # à origem (feito pelo G-code) não cruze a área-alvo
    last = samples[-1]
    route(last, corner_near(allbox, p.start), cross_ok=not zigzag)

    if zigzag and any(
            s.kind == "stepover" and s.spray and any(r.crosses_segment((s.x0, s.y0), (s.x1, s.y1))
                                                     for r in plan.regions) for s in plan.segments):
        plan.warnings.append("Algum passo lateral atravessa a área-alvo com spray ligado: "
                             "aumente o sobrecurso (ou ative as margens automáticas).")
    return plan


def _crosses(a, b, rect):
    """Segmento a→b intersecta o interior do retângulo (x0, y0, x1, y1)?"""
    x0, y0, x1, y1 = rect
    return Region("rect", (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0).crosses_segment(a, b)
