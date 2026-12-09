"""
Planejamento de velocidade ao longo de uma sequência de movimentos (como um firmware de impressora 3D):
aceleração constante, velocidade nas junções limitada pelo "junction deviation" e pelo comprimento
dos trechos, com passagens para frente e para trás (look-ahead). Usado pelo simulador de deposição e
pela compensação de vazão do G-code, para que os dois concordem.
"""
import math

JUNCTION_DEVIATION = 0.013      # mm (padrão do Marlin)


def junction_speed(d_in, d_out, l_in, l_out, vmax, a, jd=JUNCTION_DEVIATION):
    """Velocidade máxima na junção entre dois trechos (vetores de direção unitários d_in, d_out)."""
    dot = max(-1.0, min(1.0, d_in[0] * d_out[0] + d_in[1] * d_out[1]))
    if dot > 0.999999:
        return vmax
    sin_half = math.sqrt(max(0.0, 0.5 * (1.0 + dot)))         # sen(θ/2), θ = ângulo interno
    if sin_half >= 1.0 - 1e-9:
        return 0.0                                              # inversão total
    v_jd = math.sqrt(a * jd * sin_half / (1.0 - sin_half))
    turn = math.acos(dot)
    v_seg = math.sqrt(a * min(l_in, l_out) / math.tan(turn / 2.0)) if turn < math.pi - 1e-9 else 0.0
    return min(vmax, v_jd, v_seg)


def plan_run(points, feeds, a, jd=JUNCTION_DEVIATION):
    """
    points: [(x, y)] de n+1 vértices; feeds: velocidades máximas [mm/s] dos n trechos.
    Devolve [(v_entrada, v_saída)] de cada trecho. Repouso no início e no fim.
    """
    n = len(feeds)
    L = [math.hypot(points[i + 1][0] - points[i][0], points[i + 1][1] - points[i][1]) for i in range(n)]
    if a is None or a <= 0 or math.isinf(a):
        return [(feeds[i], feeds[i]) for i in range(n)]
    d = [((points[i + 1][0] - points[i][0]) / L[i], (points[i + 1][1] - points[i][1]) / L[i]) if L[i] > 0
         else (1.0, 0.0) for i in range(n)]
    vj = [0.0] * (n + 1)
    for i in range(1, n):
        vj[i] = junction_speed(d[i - 1], d[i], L[i - 1], L[i], min(feeds[i - 1], feeds[i]), a, jd)
    for i in range(n):                         # para frente
        vj[i + 1] = min(vj[i + 1], math.sqrt(vj[i] ** 2 + 2 * a * L[i]))
    for i in range(n - 1, -1, -1):             # para trás
        vj[i] = min(vj[i], math.sqrt(vj[i + 1] ** 2 + 2 * a * L[i]))
    return [(vj[i], vj[i + 1]) for i in range(n)]


def profile(L, v0, v1, vmax, a):
    """Fases de um trecho de comprimento L: (s_acel, s_cruzeiro, s_freio, v_pico)."""
    if a is None or a <= 0 or math.isinf(a):
        return 0.0, L, 0.0, vmax
    vpk2 = min(vmax * vmax, (2 * a * L + v0 * v0 + v1 * v1) / 2.0)
    vpk = math.sqrt(max(vpk2, 0.0))
    s_acc = max((vpk2 - v0 * v0) / (2 * a), 0.0)
    s_dec = max((vpk2 - v1 * v1) / (2 * a), 0.0)
    s_cr = max(L - s_acc - s_dec, 0.0)
    return s_acc, s_cr, s_dec, vpk


def time_at(s, L, v0, v1, vmax, a):
    """Tempo [s] para percorrer a distância s (escalar ou array) de um trecho de comprimento L."""
    import numpy as np
    s = np.asarray(s, float)
    s_acc, s_cr, s_dec, vpk = profile(L, v0, v1, vmax, a)
    if a is None or a <= 0 or math.isinf(a):
        return s / vmax
    t_acc = (vpk - v0) / a
    t_cr = s_cr / vpk if vpk > 0 else 0.0
    sa = np.clip(s, 0, s_acc)
    ta = (np.sqrt(v0 * v0 + 2 * a * sa) - v0) / a
    sc = np.clip(s - s_acc, 0, s_cr)
    tc = sc / vpk if vpk > 0 else 0.0 * sc
    sd = np.clip(s - s_acc - s_cr, 0, s_dec)
    td = (vpk - np.sqrt(np.maximum(vpk * vpk - 2 * a * sd, 0.0))) / a
    return np.where(s <= s_acc, ta, np.where(s <= s_acc + s_cr, t_acc + tc, t_acc + t_cr + td))


def total_time(L, v0, v1, vmax, a):
    return float(time_at(L, L, v0, v1, vmax, a))
