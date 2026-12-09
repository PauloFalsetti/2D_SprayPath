"""
Pegada (footprint) do spray: taxa de deposição radial phi(r) do bico parado.

phi(r) tem unidade [massa]/(s·mm²) -- a "massa" é a do modelo (OD relativa no
SprayCoater Precision sem calibração, ou g/m² quando calibrado). A integral
2π∫ r·phi(r) dr é a vazão depositada Q [massa·mm²/s].

Duas origens possíveis:
  * from_width(): gaussiana definida pela largura visível do spray (2·r90),
    compatível com o campo "Spray Width" das versões anteriores;
  * from_model_json(): perfil medido pelo SprayCoater Precision
    (formato "spraycoater-model"), reescalado para a altura pedida.
"""
import json
import math
import warnings

import numpy as np

# numpy < 2.0 não tem np.trapezoid (só np.trapz); numpy >= 2.0 removeu np.trapz
_trapz = getattr(np, "trapezoid", None) or np.trapz

# Para uma gaussiana 2D, 90 % da massa fica dentro de r90 = σ·sqrt(2·ln 10)
R90_PER_SIGMA = math.sqrt(2.0 * math.log(10.0))


class SprayFootprint:
    def __init__(self, r, phi, height=None, source="", k=0.0, film_density=0.0, unit="rel"):
        r = np.asarray(r, dtype=float)
        phi = np.clip(np.asarray(phi, dtype=float), 0.0, None)
        if r.ndim != 1 or r.shape != phi.shape or len(r) < 3:
            raise ValueError("perfil radial inválido")
        self.r = r
        self.phi = phi
        self.height = height
        self.source = source
        self.k = float(k or 0.0)                  # OD por g/m² (0 = sem calibração)
        self.film_density = float(film_density or 0.0)  # g/cm³ do filme seco
        self.unit = unit

    # ---------------- construtores ----------------
    @classmethod
    def gaussian(cls, sigma, Q=1.0, height=None, source="gaussiana"):
        r = np.linspace(0.0, 4.0 * sigma, 400)
        phi = Q / (2.0 * math.pi * sigma ** 2) * np.exp(-0.5 * (r / sigma) ** 2)
        return cls(r, phi, height=height, source=source)

    @classmethod
    def from_width(cls, width_mm, Q=1.0, height=None):
        """Largura do spray interpretada como o diâmetro que contém 90 % da massa."""
        if width_mm <= 0:
            raise ValueError("largura do spray deve ser positiva")
        sigma = (width_mm / 2.0) / R90_PER_SIGMA
        return cls.gaussian(sigma, Q=Q, height=height,
                            source=f"gaussiana, largura (2·r90) = {width_mm:g} mm")

    @classmethod
    def from_model_json(cls, path_or_dict, height):
        """
        Perfil medido pelo SprayCoater Precision, na altura bico-substrato `height`.

        Os perfis medidos são auto-semelhantes (colapsam quando r é dividido
        por σ_eff), então a forma vem do ponto medido mais próximo e a escala
        das regressões σ_eff(h) = a + b·h e ln Q(h) = c0 + c1·h do próprio modelo.
        """
        if isinstance(path_or_dict, dict):
            d = path_or_dict
            src = "spray_model (dict)"
        else:
            with open(path_or_dict, "r", encoding="utf-8") as f:
                d = json.load(f)
            src = str(path_or_dict)
        if d.get("format") != "spraycoater-model":
            raise ValueError("arquivo não é um modelo do SprayCoater Precision (spraycoater-model)")
        pts = [p for p in d.get("points", []) if p.get("r") and p.get("phi")]
        if not pts:
            raise ValueError("modelo sem perfis radiais")

        hs = [p["h"] for p in pts]
        if not (min(hs) - 1e-9 <= height <= max(hs) + 1e-9):
            warnings.warn(f"altura {height} mm fora da faixa medida "
                          f"({min(hs):g}–{max(hs):g} mm): extrapolando o modelo")
        ref = min(pts, key=lambda p: abs(p["h"] - height))
        r_ref = np.asarray(ref["r"], float)
        phi_ref = np.asarray(ref["phi"], float)

        coef = d.get("coef", {})
        sig_ref = ref.get("sigma_eff")
        if "sigma_eff" in coef and sig_ref:
            a, b = coef["sigma_eff"][:2]
            sig_h = a + b * height
        else:
            sig_h = sig_ref = 1.0
        if "lnQ" in coef:
            c0, c1 = coef["lnQ"][:2]
            Q_h = math.exp(c0 + c1 * height)
        else:
            Q_h = ref["Q"]

        s = sig_h / sig_ref
        r = r_ref * s
        fp = cls(r, phi_ref, height=height,
                 source=f"SprayCoater: {src} (perfil h={ref['h']:g} mm reescalado p/ {height:g} mm)",
                 k=d.get("k", 0.0), film_density=d.get("film_density", 0.0),
                 unit=d.get("unit", "OD"))
        fp.phi *= Q_h / fp.Q          # normaliza a integral para Q(h)
        return fp

    # ---------------- grandezas derivadas ----------------
    @property
    def Q(self):
        return float(_trapz(2.0 * math.pi * self.r * self.phi, self.r))

    def _cum_mass(self):
        m = np.concatenate([[0.0], np.cumsum(
            0.5 * (self.phi[1:] * self.r[1:] + self.phi[:-1] * self.r[:-1]) * np.diff(self.r))])
        return 2.0 * math.pi * m

    def radius_fraction(self, frac):
        m = self._cum_mass()
        return float(np.interp(frac * m[-1], m, self.r))

    @property
    def r90(self):
        return self.radius_fraction(0.9)

    @property
    def sigma_eff(self):
        """σ equivalente pelo 2º momento radial: <r²> = 2σ²."""
        m2 = _trapz(2.0 * math.pi * self.r ** 3 * self.phi, self.r)
        return float(math.sqrt(m2 / (2.0 * self.Q)))

    @property
    def r_max(self):
        return float(self.r[-1])

    def value(self, rr):
        return np.interp(rr, self.r, self.phi, right=0.0)

    def kernel(self, dx):
        """Núcleo 2D amostrado em grade de passo dx [mm] (média por célula)."""
        n = int(math.ceil(self.r_max / dx))
        sub = 3                                     # supersampling 3x3 por célula
        off = (np.arange(sub) + 0.5) / sub - 0.5
        c = np.arange(-n, n + 1) * dx
        X, Y = np.meshgrid(c, c, indexing="xy")
        K = np.zeros_like(X)
        for ox in off:
            for oy in off:
                K += self.value(np.hypot(X + ox * dx, Y + oy * dx))
        return K / sub ** 2

    def line_profile(self, rho):
        """Perfil transversal de uma passada (integral de phi ao longo da linha) por unidade de 1/v."""
        rho = np.atleast_1d(np.abs(np.asarray(rho, float)))
        y = np.linspace(0.0, self.r_max, 600)
        vals = self.value(np.hypot(rho[:, None], y[None, :]))
        return 2.0 * _trapz(vals, y, axis=1)

    # ---------------- planejamento ----------------
    def ripple(self, pitch):
        """
        Ondulação (max-min)/média de um raster infinito de linhas paralelas
        espaçadas de `pitch` mm, pela soma das passadas vizinhas.
        """
        if pitch <= 0:
            raise ValueError("passo deve ser positivo")
        u = np.linspace(0.0, pitch, 65)
        k = np.arange(-int(self.r_max / pitch) - 2, int(self.r_max / pitch) + 3)
        prof = self.line_profile((u[:, None] - k[None, :] * pitch).ravel()).reshape(len(u), len(k)).sum(1)
        return float((prof.max() - prof.min()) / prof.mean())

    def suggest_pitch(self, max_ripple):
        """Maior espaçamento entre linhas com ondulação <= max_ripple (fração, ex. 0.02)."""
        lo, hi = self.sigma_eff * 0.05, self.r_max * 2.0
        if self.ripple(lo) > max_ripple:
            return lo
        for _ in range(50):
            mid = 0.5 * (lo + hi)
            if self.ripple(mid) <= max_ripple:
                lo = mid
            else:
                hi = mid
        return lo

    def dose_per_layer(self, speed_mm_s, pitch):
        """Massa média depositada por camada de raster: Q / (v·Δ)."""
        return self.Q / (speed_mm_s * pitch)

    def thickness_um(self, dose):
        """Espessura média [µm] para uma dose na unidade do modelo, se calibrado."""
        if self.k > 0 and self.film_density > 0:
            return dose / self.k / self.film_density     # (g/m²)/(g/cm³) = µm
        return None

    def describe(self):
        return (f"{self.source}\nQ = {self.Q:.4g} {self.unit}·mm²/s   σ_eff = {self.sigma_eff:.2f} mm   "
                f"r90 = {self.r90:.2f} mm")
