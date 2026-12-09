"""
Verificação pré-voo: limites da mesa, folga do bico, colisões com grampos, sobreposição de amostras
e qualidade prevista. Devolve [(nível, mensagem)] com nível 'error', 'warning' ou 'info'.
"""
ERROR, WARNING, INFO = "error", "warning", "info"


def _bbox_gap(a, b):
    dx = max(a[0] - b[2], b[0] - a[2], 0.0)
    dy = max(a[1] - b[3], b[1] - a[3], 0.0)
    return (dx * dx + dy * dy) ** 0.5, (a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3])


def preflight(s, result):
    out = []
    plan, machine = result["plan"], result["machine"]
    ox, oy = machine.offset_x, machine.offset_y

    # 1. curso da máquina (coordenadas do G-code = alvo - offset do bico)
    bad = [sg for sg in plan.segments
           if min(sg.x0 - ox, sg.x1 - ox) < -1e-6 or max(sg.x0 - ox, sg.x1 - ox) > s.bed_x + 1e-6
           or min(sg.y0 - oy, sg.y1 - oy) < -1e-6 or max(sg.y0 - oy, sg.y1 - oy) > s.bed_y + 1e-6]
    if bad:
        out.append((ERROR, f"{len(bad)} move(s) leave the machine travel range (0–{s.bed_x:g} × 0–{s.bed_y:g} mm) "
                           "after the nozzle offset. Move the substrate or reduce the area."))

    # 2. folga do bico
    clearance = s.z_height - s.sub_t
    if clearance <= 0:
        out.append((ERROR, f"Nozzle height ({s.z_height:g} mm) is not above the substrate top ({s.sub_t:g} mm): "
                           "the nozzle would hit the substrate."))
    elif clearance < 1.0:
        out.append((WARNING, f"Only {clearance:.2f} mm between nozzle and substrate top."))
    if s.z_safe < s.sub_t:
        out.append((WARNING, f"Safety height ({s.z_safe:g} mm) is below the substrate top ({s.sub_t:g} mm)."))

    # 3. grampos / zonas proibidas
    for k, (zone, h) in enumerate(s.zones(), 1):
        hit_area = any(zone.crosses_segment((a.bbox[0], a.cy), (a.bbox[2], a.cy)) or zone.contains(a.cx, a.cy)
                       for a in result["areas"])
        if hit_area:
            out.append((INFO, f"Keep-out zone {k} overlaps a deposition area: that part stays uncoated."))
        if h is not None and h >= s.z_height - 0.5:
            hits = sum(1 for sg in plan.segments if zone.crosses_segment((sg.x0, sg.y0), (sg.x1, sg.y1)))
            if hits:
                out.append((ERROR, f"Obstacle {k} (height {h:g} mm) is crossed by {hits} move(s) "
                                   f"at nozzle height {s.z_height:g} mm: collision."))
    if s.zones() and s.spray_mode == "manual":
        out.append((WARNING, "Keep-out zones need automatic spray control (M106/M107)."))

    # 4. amostras vizinhas
    areas = result["areas"]
    for i in range(len(areas)):
        for j in range(i + 1, len(areas)):
            gap, overlap = _bbox_gap(areas[i].bbox, areas[j].bbox)
            if overlap or gap < result["edge_margin"]:
                out.append((WARNING, f"Samples {i + 1} and {j + 1} are closer than the spray margin "
                                     f"({result['edge_margin']:.1f} mm): overspray between them."))
                break

    # 5. área x substrato
    for a, sub in zip(areas, result["subs"]):
        ab, sb = a.bbox, sub.bbox
        if ab[0] > sb[0] + 1e-6 or ab[1] > sb[1] + 1e-6 or ab[2] < sb[2] - 1e-6 or ab[3] < sb[3] - 1e-6:
            out.append((WARNING, "The deposition area is smaller than the substrate: its edges get less coating."))
            break

    # 6. qualidade prevista
    cv = result["u_area"]["cv"]
    if cv > 0.05:
        out.append((WARNING, f"Predicted non-uniformity is high (CV = {cv * 100:.1f}%). "
                             "Reduce the step, add layers or enable interleaving."))
    elif cv > 0.02:
        out.append((INFO, f"Predicted CV = {cv * 100:.1f}% (above 2%)."))

    # 7. recursos que não se aplicam
    if s.flow_comp and (s.pattern != "zigzag" or s.zones_text.strip() or not s.spray_pwm_cmd):
        out.append((INFO, "Acceleration compensation only applies to zigzag without keep-out zones "
                          "and needs a PWM command."))
    if s.pattern != "zigzag" and s.sub_shape == "rectangle":
        out.append((INFO, "Spiral/concentric on rectangles slow down in the corners (extra dose there); "
                          "they work best on circles and ellipses."))
    if s.pattern != "zigzag":
        v = s.speed / 60.0
        r_core = v * v / s.accel if s.accel > 0 else 0.0
        if r_core > s.step:
            out.append((WARNING, f"Spiral/concentric: at {s.speed:g} mm/min and {s.accel:g} mm/s² the nozzle cannot "
                                 f"follow curves tighter than R ≈ {r_core:.1f} mm at full speed, so the centre is "
                                 f"over-sprayed. Use ≤ {60 * (s.accel * s.step) ** 0.5:.0f} mm/min or a larger area."))
    if len(result["gcode"]) > 100000:
        out.append((WARNING, f"The G-code has {len(result['gcode'])} lines; some firmwares struggle with that."))
    t = result["dm"].total_time_s / 60
    if t > 120:
        out.append((INFO, f"Estimated time is {t:.0f} min."))
    return out


def summarize(checks):
    """(erros, avisos, infos) como listas de texto."""
    return ([m for l, m in checks if l == ERROR], [m for l, m in checks if l == WARNING],
            [m for l, m in checks if l == INFO])
