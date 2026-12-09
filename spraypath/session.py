"""
Configurações do usuário e cálculo completo (plano + G-code + deposição simulada).

Fica separado da interface para poder ser testado e usado sem Tkinter.
"""
import re
from dataclasses import dataclass, field
from typing import Optional

from .footprint import SprayFootprint
from .gcode import MachineParams, plan_to_gcode
from .geometry import Region
from .planner import (RasterParams, plan_raster, auto_margins, grid_offsets, direction_angle, PATTERNS)
from .simulate import parse_gcode, deposition_map, uniformity
from . import __version__

SUBSTRATE_SHAPES = ("rectangle", "circle", "ellipse", "polygon")
AREA_MODES = ("offset", "typed")
SPRAY_MODES = ("continuous", "per_pass", "manual")


def parse_zones(text):
    """
    Zonas proibidas (o spray é desligado dentro delas), uma por linha:
        rect x0 y0 x1 y1 [h=altura]
        circle cx cy diâmetro [h=altura]
        ellipse cx cy largura comprimento [h=altura]
    `h` (opcional) é a altura do obstáculo (grampo) para a verificação de colisão. '#' inicia comentário.
    Devolve [(Region, altura_ou_None)].
    """
    out = []
    for n, raw in enumerate(str(text or "").splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        toks = line.replace(",", " ").split()
        kind, rest = toks[0].lower(), toks[1:]
        h = None
        nums = []
        for t in rest:
            if t.lower().startswith("h="):
                h = float(t[2:])
            else:
                nums.append(float(t))
        try:
            if kind == "rect" and len(nums) == 4:
                x0, y0, x1, y1 = nums
                reg = Region("rect", (x0 + x1) / 2, (y0 + y1) / 2, abs(x1 - x0), abs(y1 - y0))
            elif kind == "circle" and len(nums) == 3:
                reg = Region("ellipse", nums[0], nums[1], nums[2], nums[2])
            elif kind == "ellipse" and len(nums) == 4:
                reg = Region("ellipse", *nums)
            else:
                raise ValueError
        except ValueError:
            raise ValueError(f"Keep-out zone, line {n}: could not understand '{raw.strip()}'.")
        out.append((reg, h))
    return out


@dataclass
class Settings:
    # bico / spray
    z_height: float = 10.0
    z_safe: float = 5.0
    spray_width: float = 5.0
    spray_model: Optional[str] = None
    cal_sigma: Optional[float] = None     # pegada gaussiana calibrada (sobrepõe a largura)
    cal_Q: Optional[float] = None
    # substrato
    sub_shape: str = "rectangle"          # 'rectangle', 'circle' (usa sub_w como diâmetro), 'ellipse', 'polygon'
    sub_w: float = 50.0
    sub_h: float = 20.0
    sub_t: float = 2.0
    sub_cx: Optional[float] = None        # None = centro da mesa
    sub_cy: Optional[float] = None
    sub_poly: tuple = ()                  # vértices centrados na origem (sub_shape == 'polygon')
    # várias amostras
    grid_nx: int = 1
    grid_ny: int = 1
    grid_px: float = 70.0                 # distância entre centros [mm]
    grid_py: float = 40.0
    # área de deposição (homogênea)
    area_mode: str = "offset"             # 'offset': substrato ± offset; 'typed': dimensões digitadas
    off_x: float = 0.0                    # offset por lado em X (círculo/polígono: radial) [mm]; pode ser negativo
    off_y: float = 0.0
    area_w: float = 50.0                  # modo 'typed'
    area_h: float = 20.0
    area_dx: float = 0.0                  # deslocamento do centro da área em relação ao do substrato
    area_dy: float = 0.0
    # raster
    pattern: str = "zigzag"
    step: float = 2.25
    layers: int = 4
    speed: float = 5000.0
    accel: float = 500.0
    settle: float = 0.5
    directions: tuple = ("h", "v")
    centered_return: bool = False
    interleave: bool = True
    auto_margin: bool = True
    flow_comp: bool = False
    pwm_min: int = 40
    test_line: bool = True
    spray_mode: str = "continuous"
    zones_text: str = ""
    # mesa e máquina
    bed_x: float = 220.0
    bed_y: float = 220.0
    bed_temp: int = 35
    feed_z: float = 600.0
    spray_on_cmd: str = "M106 S255"
    spray_off_cmd: str = "M107"
    spray_pwm_cmd: str = "M106 S{pwm}"
    nozzle_off_x: float = 0.0
    nozzle_off_y: float = 0.0
    start_gcode: str = ""
    end_gcode: str = ""

    # ---------- geometria derivada ----------
    def sub_center(self):
        return (self.bed_x / 2 if self.sub_cx is None else self.sub_cx,
                self.bed_y / 2 if self.sub_cy is None else self.sub_cy)

    def base_substrate(self):
        """Substrato da primeira posição (amostra central da grade)."""
        cx, cy = self.sub_center()
        if self.sub_shape == "rectangle":
            return Region("rect", cx, cy, self.sub_w, self.sub_h)
        if self.sub_shape == "circle":
            return Region("ellipse", cx, cy, self.sub_w, self.sub_w)
        if self.sub_shape == "ellipse":
            return Region("ellipse", cx, cy, self.sub_w, self.sub_h)
        if self.sub_shape == "polygon":
            if len(self.sub_poly) < 3:
                raise ValueError("Load a shape file (DXF, SVG or CSV) for the polygon substrate.")
            return Region.polygon([(cx + x, cy + y) for x, y in self.sub_poly])
        raise ValueError(f"unknown substrate shape: {self.sub_shape}")

    substrate_region = base_substrate

    def offsets(self):
        return grid_offsets(max(int(self.grid_nx), 1), max(int(self.grid_ny), 1), self.grid_px, self.grid_py)

    def base_area(self):
        """Região homogênea da primeira posição."""
        sub = self.base_substrate()
        circle = self.sub_shape == "circle"
        if self.area_mode == "offset":
            ox = self.off_x
            oy = self.off_x if circle else self.off_y
            if sub.kind == "polygon":
                area = sub.grown(self.off_x)
            else:
                area = Region(sub.kind, sub.cx, sub.cy, sub.width + 2 * ox, sub.length + 2 * oy)
        elif self.area_mode == "typed":
            w = self.area_w
            l = self.area_w if circle else self.area_h
            if w <= 0 or l <= 0:
                raise ValueError("The deposition area has zero or negative size (check the offsets).")
            cx, cy = sub.cx + self.area_dx, sub.cy + self.area_dy
            if sub.kind == "polygon":
                area = sub.scaled(w / sub.width, l / sub.length).translated(self.area_dx, self.area_dy)
            else:
                area = Region(sub.kind, cx, cy, w, l)
        else:
            raise ValueError(f"unknown area mode: {self.area_mode}")
        if area.collapsed:
            raise ValueError("The deposition area has zero or negative size (check the offsets).")
        return area

    area_region = base_area

    def substrates(self):
        return [self.base_substrate().translated(dx, dy) for dx, dy in self.offsets()]

    def areas(self):
        a = self.base_area()
        return [a.translated(dx, dy) for dx, dy in self.offsets()]

    def zones(self):
        return parse_zones(self.zones_text)

    def machine(self):
        return MachineParams(z_height=self.z_height, z_safe=self.z_safe, bed_temp=int(self.bed_temp),
                             feed_z=self.feed_z, spray_on_cmd=self.spray_on_cmd, spray_off_cmd=self.spray_off_cmd,
                             spray_pwm_cmd=self.spray_pwm_cmd, offset_x=self.nozzle_off_x,
                             offset_y=self.nozzle_off_y, start_gcode=self.start_gcode, end_gcode=self.end_gcode)

    def validate(self):
        if self.step <= 0 or self.speed <= 0 or self.layers <= 0:
            raise ValueError("Step, velocity and number of layers must be positive.")
        if self.z_height < self.z_safe:
            raise ValueError("Nozzle height must be greater than or equal to the safety height.")
        if self.sub_shape not in SUBSTRATE_SHAPES:
            raise ValueError(f"unknown substrate shape: {self.sub_shape}")
        if self.sub_shape != "polygon" and min(self.sub_w, self.sub_h) <= 0:
            raise ValueError("The substrate dimensions must be positive.")
        if self.pattern not in PATTERNS:
            raise ValueError(f"unknown pattern: {self.pattern}")
        if self.pattern == "zigzag":
            if not self.directions:
                raise ValueError("Select at least one line direction.")
            for d in self.directions:
                direction_angle(d)
        if self.spray_mode not in SPRAY_MODES:
            raise ValueError(f"unknown spray mode: {self.spray_mode}")
        if self.grid_nx < 1 or self.grid_ny < 1:
            raise ValueError("The sample grid needs at least 1 × 1 samples.")
        a = self.base_area()
        if a.width > self.bed_x or a.length > self.bed_y:
            raise ValueError("The deposition area is larger than the available bed.")
        self.zones()


def make_footprint(s: Settings):
    """(pegada, avisos): calibração, spray_model.json ou largura do spray (nessa ordem)."""
    import warnings
    if s.cal_sigma and s.cal_Q:
        return (SprayFootprint.gaussian(s.cal_sigma, Q=s.cal_Q, height=s.z_height,
                                        source=f"gaussiana calibrada, σ = {s.cal_sigma:.3g} mm"), [])
    if s.spray_model:
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            fp = SprayFootprint.from_model_json(s.spray_model, s.z_height)
        return fp, [str(x.message) for x in w]
    return SprayFootprint.from_width(s.spray_width, height=s.z_height), []


def build_plan(s: Settings, fp):
    """Plano de movimento (sem G-code)."""
    area = s.base_area()
    if s.auto_margin:
        edge, over = auto_margins(fp, s.speed, s.accel)
    else:
        edge = over = 0.0
    zones = tuple(z for z, _ in s.zones())
    p = RasterParams(cx=area.cx, cy=area.cy, width=area.width, length=area.length, shape=area.kind,
                     pts=area.pts, step=s.step, layers=int(s.layers), feed=s.speed, pattern=s.pattern,
                     directions=tuple(s.directions), centered_return=s.centered_return,
                     interleave=s.interleave, alternate_order=s.interleave, edge_margin=edge, overrun=over,
                     spray_mode=s.spray_mode, settle_s=s.settle, test_line=s.test_line,
                     bed=(s.bed_x, s.bed_y), sample_offsets=s.offsets(), zones=zones)
    return plan_raster(p), edge


def compute(s: Settings, fp=None, fp_warn=(), dx=None, check=True):
    """Planeja o raster, gera o G-code e simula a deposição (de todas as amostras)."""
    from .preflight import preflight
    s.validate()
    if fp is None:
        fp, fp_warn = make_footprint(s)
    plan, edge = build_plan(s, fp)
    plan.warnings[:0] = list(fp_warn)
    machine = s.machine()
    gcode = plan_to_gcode(plan, machine, header_note=f"2D SprayPath v{__version__}\nSpray: {fp.source}",
                          accel=s.accel, flow_comp=s.flow_comp, pwm_min=int(s.pwm_min), margin=edge)
    moves = parse_gcode(gcode, spray_initially_on=(plan.params.spray_mode == "manual"),
                        xy_offset=(machine.offset_x, machine.offset_y))
    subs, areas = s.substrates(), s.areas()
    boxes = [r.bbox for r in subs + areas]
    pad = fp.r_max + 2
    ext = (min(b[0] for b in boxes) - pad, min(b[1] for b in boxes) - pad,
           max(b[2] for b in boxes) + pad, max(b[3] for b in boxes) + pad)
    dm = deposition_map(moves, fp, accel=s.accel, extent=ext, dx=dx)
    u_areas = [uniformity(dm.roi_region(a)) for a in areas]
    u_subs = [uniformity(dm.roi_region(b)) for b in subs]
    worst = max(range(len(u_areas)), key=lambda i: u_areas[i]["cv"])
    result = dict(plan=plan, gcode=gcode, fp=fp, dm=dm, moves=moves, areas=areas, subs=subs,
                  area=areas[0], sub=subs[0], machine=machine, edge_margin=edge,
                  u_areas=u_areas, u_subs=u_subs, u_area=u_areas[worst], u_sub=u_subs[worst],
                  ripple_layer=fp.ripple(s.step))
    result["checks"] = preflight(s, result) if check else []
    return result
