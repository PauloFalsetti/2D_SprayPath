"""
Otimização automática dos parâmetros do raster.

Varre passo, número de camadas, retorno centralizado e (quando há um alvo de dose/espessura) a velocidade,
simulando cada combinação em grade grossa, e devolve as melhores por homogeneidade (CV) respeitando o
tempo máximo. A dose média por camada é Q/(v·Δ); logo, para um alvo, v = camadas·Q/(Δ·alvo).
"""
import dataclasses
from dataclasses import dataclass

from .session import Settings, compute, make_footprint


@dataclass
class Candidate:
    step: float
    layers: int
    speed: float                 # mm/min
    centered_return: bool
    cv: float
    mean_dose: float
    thickness_um: object
    time_min: float
    dose_error: float            # (dose obtida - alvo)/alvo, se houver alvo
    settings: Settings = None

    @property
    def score(self):
        return self.cv + 0.0002 * self.time_min


def target_dose(fp, target_dose=None, target_um=None):
    """Alvo de dose na unidade do modelo (a partir da dose ou da espessura em µm)."""
    if target_dose:
        return float(target_dose)
    if target_um:
        one = fp.thickness_um(1.0)
        if not one:
            raise ValueError("A thickness target needs a calibrated spray model (k and film density). "
                             "Use a target dose instead.")
        return float(target_um) / one
    return None


def optimize(s: Settings, target_dose_value=None, target_um=None, max_time_min=None, vmin=300.0, vmax=12000.0,
             max_layers=6, top=10, progress=None, cancel=None):
    fp, fp_warn = make_footprint(s)
    target = target_dose(fp, target_dose_value, target_um)
    steps = {round(fp.suggest_pitch(r), 2) for r in (0.005, 0.01, 0.02, 0.04)}
    steps.add(round(s.step, 2))
    steps = sorted(x for x in steps if x >= 0.3)
    layer_opts = list(range(1, max_layers + 1)) if target else [int(s.layers)]
    cr_opts = (False, True) if s.pattern == "zigzag" else (False,)
    dx = max(0.4, fp.sigma_eff / 4.0)
    combos = [(st, L, cr) for st in steps for L in layer_opts for cr in cr_opts]
    out = []
    for n, (st, L, cr) in enumerate(combos):
        if cancel and cancel():
            break
        if progress:
            progress(n, len(combos))
        speed = s.speed
        if target:
            v = L * fp.Q / (st * target)                   # mm/s
            speed = min(max(v * 60.0, vmin), vmax)
            real = L * fp.Q / (st * speed / 60.0)
            err = (real - target) / target
            if abs(err) > 0.05:
                continue
        else:
            err = 0.0
        cand = dataclasses.replace(s, step=st, layers=L, speed=speed, centered_return=cr)
        try:
            r = compute(cand, fp, fp_warn, dx=dx, check=False)
        except ValueError:
            continue
        t = r["dm"].total_time_s / 60.0
        if max_time_min and t > max_time_min:
            continue
        u = r["u_area"]
        out.append(Candidate(st, L, speed, cr, u["cv"], u["mean"], fp.thickness_um(u["mean"]), t, err, cand))
    out.sort(key=lambda c: c.score)
    if progress:
        progress(len(combos), len(combos))
    return out[:top]
