"""
Geração de G-code a partir de um Plan.

Mantém as convenções das versões 10–13 do 2D SprayPath:
  * G92 X0 Y0 Z0 zera a posição em que o operador deixou o bico
    (na origem da mesa, na altura de segurança);
  * o bico desce/sobe em Z relativo a essa referência;
  * todos os movimentos são G1 (as passadas podem ser horizontais, verticais, diagonais ou curvas).

Perfil de máquina (`MachineParams`): comandos de spray, offset entre a ponta do bico e a
referência da ferramenta, G-code inicial/final, mesa sem aquecimento (bed_temp = 0) etc.

Compensação de aceleração (`flow_comp`): nos trechos em que o bico ainda está acelerando/freando
sobre a área útil (por exemplo, quando a mesa limita o sobrecurso), a vazão é reduzida
proporcionalmente à velocidade com `M106 S<pwm>`, para manter a dose por área constante.
"""
import math
from dataclasses import dataclass, field, asdict

from .speedplan import profile, plan_run, total_time


@dataclass
class MachineParams:
    z_height: float = 10.0        # altura bico-substrato durante a pulverização [mm]
    z_safe: float = 5.0           # altura de segurança (posição inicial) [mm]
    bed_temp: int = 35            # 0 = sem aquecimento (não emite M140/M190)
    feed_z: float = 600.0
    spray_on_cmd: str = "M106 S255"
    spray_off_cmd: str = "M107"
    spray_pwm_cmd: str = "M106 S{pwm}"   # vazão parcial; vazio = sem compensação
    offset_x: float = 0.0         # posição da ponta do spray em relação à referência da ferramenta [mm]
    offset_y: float = 0.0
    start_gcode: str = ""         # linhas extras após o G92
    end_gcode: str = ""           # linhas extras antes do M84
    return_to_origin: bool = True
    name: str = "default"

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        known = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        return cls(**known)


def _speed_pieces(L, v0, v1, vnom, a, n=8):
    """Pedaços [(s_ini, s_fim, fração_de_vazão)] de um trecho, com vazão proporcional à velocidade."""
    s_acc, s_cr, s_dec, vpk = profile(L, v0, v1, vnom, a)
    if L < 1.0:                                   # trecho curto (curva): um pedaço com a velocidade média
        t = total_time(L, v0, v1, vnom, a)
        return [(0.0, L, (L / t) / vnom if t > 0 else 1.0)]
    pieces = []
    for i in range(n):
        s0, s1 = s_acc * i / n, s_acc * (i + 1) / n
        if s1 - s0 > 0.05:
            pieces.append((s0, s1, math.sqrt(v0 * v0 + 2 * a * (s0 + s1) / 2) / vnom))
    if s_cr > 0.05:
        pieces.append((s_acc, s_acc + s_cr, vpk / vnom))
    for i in range(n):
        s0, s1 = s_acc + s_cr + s_dec * i / n, s_acc + s_cr + s_dec * (i + 1) / n
        if s1 - s0 > 0.05:
            pieces.append((s0, s1, math.sqrt(v1 * v1 + 2 * a * max(L - (s0 + s1) / 2, 0.0)) / vnom))
    if not pieces:
        pieces = [(0.0, L, 1.0)]
    pieces[-1] = (pieces[-1][0], L, pieces[-1][2])
    return pieces


def plan_to_gcode(plan, machine: MachineParams, header_note="", accel=None, flow_comp=False, pwm_min=40,
                  margin=0.0):
    p = plan.params
    z_work = machine.z_height - machine.z_safe
    ox, oy = machine.offset_x, machine.offset_y
    g = []
    g.append("; 2D SprayPath - raster homogêneo")
    if header_note:
        for line in header_note.splitlines():
            g.append(f"; {line}")
    g.append(f"; Alvo homogêneo: {p.width:g} x {p.length:g} mm centrado em X{p.cx:.2f} Y{p.cy:.2f} "
             f"({len(plan.regions)} amostra(s))")
    g.append(f"; Passo={p.step:g} mm  Camadas={p.layers}  Forma={p.shape}  Padrão={p.pattern}  "
             f"Direções={','.join(map(str, p.directions))}  Retorno centralizado={p.centered_return}  "
             f"Entrelaçado={p.interleave}  Velocidade={p.feed:g} mm/min")
    g.append(f"; Margem lateral={p.edge_margin:.2f} mm  Sobrecurso={p.overrun:.2f} mm  Spray={p.spray_mode}")
    g.append(f"; Z_HEIGHT={machine.z_height:g} mm  Z_SAFE={machine.z_safe:g} mm  BED_TEMP={machine.bed_temp} C")
    if ox or oy:
        g.append(f"; Offset da ponta do bico: X{ox:+g} Y{oy:+g} mm")
    for w in plan.warnings:
        g.append(f"; AVISO: {w}")
    g.append("G90 ; Absolute coordinates")
    g.append("G92 X0 Y0 Z0 ; Reset safe starting position")
    for line in machine.start_gcode.splitlines():
        if line.strip():
            g.append(line.strip())
    if machine.bed_temp > 0:
        g.append(f"M140 S{machine.bed_temp}")
        g.append(f"M190 S{machine.bed_temp}")
    g.append("M302 S0")
    if p.spray_mode != "manual":
        g.append(f"{machine.spray_off_cmd} ; spray OFF")
    g.append(f"G1 Z{z_work:.2f} F{machine.feed_z:g}")

    events = {}
    for e in plan.events:
        events.setdefault(e.before, []).append(e)
    spray = [False]

    def emit_events(i):
        for e in events.get(i, []):
            if e.kind == "spray_on":
                g.append(f"{machine.spray_on_cmd} ; spray ON")
                spray[0] = True
            elif e.kind == "spray_off":
                g.append(f"{machine.spray_off_cmd} ; spray OFF")
                spray[0] = False
            elif e.kind == "dwell":
                g.append("M400 ; espera o fim dos movimentos")
                g.append(f"G4 P{int(round(e.value * 1000))} ; estabiliza o spray")
            elif e.kind == "comment":
                g.append(f"; --- {e.value} ---")

    feed = int(round(p.feed))
    v = p.feed / 60.0
    comp_zone = None
    seg_speed = None
    if flow_comp and accel and accel > 0 and machine.spray_pwm_cmd and p.spray_mode != "manual":
        # só compensa onde a aceleração acontece sobre a área útil (+ margem lateral)
        comp_zone = [r.grown(margin) for r in plan.regions]
        g.append(f"; Compensação de velocidade: PWM mínimo {pwm_min}/255")
        breaks = {e.before for e in plan.events if e.kind == "dwell"}
        seg_speed = [None] * len(plan.segments)
        start = 0
        for i in range(len(plan.segments) + 1):
            if i == len(plan.segments) or (i in breaks and i > start):
                run = plan.segments[start:i]
                if run:
                    pts = [(run[0].x0, run[0].y0)] + [(q.x1, q.y1) for q in run]
                    sp = plan_run(pts, [v] * len(run), accel)
                    seg_speed[start:i] = sp
                start = i

    full = machine.spray_on_cmd
    code = [None]

    def power(c):
        if c != code[0]:
            g.append(c)
            code[0] = c

    def move(x, y):
        g.append(f"G1 X{x - ox:.3f} Y{y - oy:.3f} F{feed}")

    for i, s in enumerate(plan.segments):
        emit_events(i)
        # após um evento, o estado de potência é conhecido
        for e in events.get(i, []):
            if e.kind == "spray_on":
                code[0] = full
            elif e.kind == "spray_off":
                code[0] = None
        L = s.length
        if comp_zone and seg_speed[i] and s.spray and spray[0] and L > 1e-6:
            v0, v1 = seg_speed[i]
            pieces = _speed_pieces(L, v0, v1, v, accel)
            ux, uy = (s.x1 - s.x0) / L, (s.y1 - s.y0) / L

            def at(t, s=s, ux=ux, uy=uy):
                return s.x0 + ux * t, s.y0 + uy * t

            if any(f < 0.999 and any(r.contains(*at((a0 + b0) / 2)) for r in comp_zone) for a0, b0, f in pieces):
                for a0, b0, f in pieces:
                    inside = any(r.contains(*at((a0 + b0) / 2)) for r in comp_zone)
                    f = max(f, pwm_min / 255.0) if inside else 1.0
                    power(full if f >= 0.999 else machine.spray_pwm_cmd.format(pwm=int(round(255 * f))))
                    x, y = at(b0)
                    move(x, y)
                continue
        if comp_zone and s.spray and spray[0]:
            power(full)
        move(s.x1, s.y1)
    emit_events(len(plan.segments))

    g.append(f"G1 Z0.0 F{machine.feed_z:g} ; volta à altura inicial")
    g.append(f"G1 Z{machine.z_safe:.2f} F{machine.feed_z:g} ; Raise to safe height")
    if machine.return_to_origin:
        # retorno à origem: primeiro Y, depois X (como mover_seguro)
        x, y = (plan.segments[-1].x1 - ox, plan.segments[-1].y1 - oy) if plan.segments else (0.0, 0.0)
        if abs(y) > 1e-6:
            g.append(f"G1 X{x:.3f} Y0.000 F{feed}")
        if abs(x) > 1e-6:
            g.append(f"G1 X0.000 Y0.000 F{feed}")
    for line in machine.end_gcode.splitlines():
        if line.strip():
            g.append(line.strip())
    g.append("M84 ; motores off")
    return g
