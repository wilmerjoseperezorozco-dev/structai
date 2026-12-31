"""Sistema de 1 GDL (#1241 F1): m·ü + c·u̇ + k·u = p(t).

Cada respuesta se calcula en forma cerrada (soluciones clásicas de vibración libre, régimen armónico estacionario y
superposición de respuestas a escalón, rampa e impulso, que es la integral de Duhamel exacta para cargas lineales por
tramos) y se verifica por un camino independiente: la integración numérica de la ecuación de movimiento con
Runge–Kutta de 4.º orden (vibración libre y cargas generales) o la sustitución de la solución estacionaria en la
ecuación con derivadas por diferencias finitas (armónica). Si el residuo supera la tolerancia, el motor se abstiene.
"""
from __future__ import annotations

import math
from typing import Callable, List, Optional, Sequence, Tuple

from .schemas import (CICLOS_MAX, PropiedadesSistema, PuntoHistoria, Sistema1GDL, SolicitudArmonica,
                      SolicitudCargaGeneral, SolicitudVibracionLibre, ValorArmonica, ValorCargaGeneral,
                      ValorVibracionLibre, Verificacion)

PASOS_POR_PERIODO = 400   # paso de RK4: Tn/400 (ωΔt ≈ 0,016, muy dentro de la estabilidad de RK4, ωΔt < 2,8)
TOL_REL = 1e-5


def propiedades(s: Sistema1GDL) -> PropiedadesSistema:
    m, k, xi = s.masa_kg, s.rigidez_n_m, s.razon_amortiguamiento
    w = math.sqrt(k / m)
    ccr = 2.0 * math.sqrt(k * m)
    regimen = ("sin_amortiguamiento" if xi == 0 else "subamortiguado" if xi < 1 else "critico" if xi == 1
               else "sobreamortiguado")
    wd = w * math.sqrt(1 - xi * xi) if xi < 1 else None
    return PropiedadesSistema(frecuencia_natural_rad_s=w, frecuencia_natural_hz=w / (2 * math.pi),
                              periodo_natural_s=2 * math.pi / w, amortiguamiento_n_s_m=xi * ccr,
                              amortiguamiento_critico_n_s_m=ccr, regimen=regimen, frecuencia_amortiguada_rad_s=wd,
                              periodo_amortiguado_s=(2 * math.pi / wd) if wd else None)


def _tiempos(duracion: float, n: int) -> List[float]:
    return [duracion * i / (n - 1) for i in range(n)]


def _limite_duracion(duracion: float, tn: float) -> None:
    if duracion > CICLOS_MAX * tn:
        raise ValueError(f"La duración ({duracion:g} s) supera {CICLOS_MAX:g} periodos naturales ({CICLOS_MAX * tn:g} s): "
                         "acórtela o aumente el intervalo de interés")


def rk4(m: float, c: float, k: float, carga: Callable[[float, int], float], cortes: Sequence[float],
        u0: float, v0: float, saltos_v: Sequence[float], dt_max: float,
        pico: Optional[List[float]] = None) -> Tuple[List[Tuple[float, float, float]], int]:
    """Integra m·ü + c·u̇ + k·u = p(t) con RK4 entre cortes consecutivos (la carga es suave dentro de cada tramo).

    `carga(t, i)` evalúa p en el tramo i (entre cortes[i] y cortes[i+1]); `saltos_v[j]` es el Δv = I/m en el corte j
    (una entrada por corte, 0 donde no hay impulso).
    Devuelve (t, u, v) en cada corte y el número de pasos. Si se da `pico` = [t, |u|], queda ahí el máximo de TODOS los pasos, no solo
    de los cortes (#1241).
    """
    if len(saltos_v) != len(cortes):
        raise ValueError("saltos_v debe traer un valor por corte")
    u, v = u0, v0 + saltos_v[0]
    salida = [(cortes[0], u, v)]
    pasos = 0
    for i in range(len(cortes) - 1):
        a, b = cortes[i], cortes[i + 1]
        n = max(1, math.ceil((b - a) / dt_max))
        h = (b - a) / n
        f = lambda t, uu, vv: (carga(t, i) - c * vv - k * uu) / m  # noqa: E731
        t = a
        for _ in range(n):
            k1u, k1v = v, f(t, u, v)
            k2u, k2v = v + h / 2 * k1v, f(t + h / 2, u + h / 2 * k1u, v + h / 2 * k1v)
            k3u, k3v = v + h / 2 * k2v, f(t + h / 2, u + h / 2 * k2u, v + h / 2 * k2v)
            k4u, k4v = v + h * k3v, f(t + h, u + h * k3u, v + h * k3v)
            u += h / 6 * (k1u + 2 * k2u + 2 * k3u + k4u)
            v += h / 6 * (k1v + 2 * k2v + 2 * k3v + k4v)
            t += h
            if pico is not None and abs(u) > pico[1]:
                pico[0], pico[1] = t, abs(u)
        pasos += n
        v += saltos_v[i + 1]
        salida.append((b, u, v))
    return salida, pasos


# ───────── vibración libre ─────────
MAX_PERIODOS_DECREMENTO = 50.0       # Td/Tn = 50 corresponde a ξ = 0,9998


def _libre_cerrada(w: float, xi: float, u0: float, v0: float, t: float) -> float:
    if xi == 0:
        return u0 * math.cos(w * t) + v0 / w * math.sin(w * t)
    if xi < 1:
        wd = w * math.sqrt(1 - xi * xi)
        return math.exp(-xi * w * t) * (u0 * math.cos(wd * t) + (v0 + xi * w * u0) / wd * math.sin(wd * t))
    if xi == 1:
        return math.exp(-w * t) * (u0 + (v0 + w * u0) * t)
    r = math.sqrt(xi * xi - 1)
    s1, s2 = -w * (xi - r), -w * (xi + r)
    a = (v0 - s2 * u0) / (s1 - s2)
    return a * math.exp(s1 * t) + (u0 - a) * math.exp(s2 * t)


def vibracion_libre(s: SolicitudVibracionLibre) -> ValorVibracionLibre:
    sis, u0, v0 = s.sistema, s.desplazamiento_inicial_m, s.velocidad_inicial_m_s
    pr = propiedades(sis)
    w, xi, tn = pr.frecuencia_natural_rad_s, sis.razon_amortiguamiento, pr.periodo_natural_s
    _limite_duracion(s.duracion_s, tn)
    ts = _tiempos(s.duracion_s, s.puntos)
    hist = [PuntoHistoria(t_s=t, u_m=_libre_cerrada(w, xi, u0, v0, t)) for t in ts]
    pico = [0.0, abs(u0)]
    num, pasos = rk4(sis.masa_kg, pr.amortiguamiento_n_s_m, sis.rigidez_n_m, lambda t, i: 0.0, ts, u0, v0, [0.0] * len(ts),
                     tn / PASOS_POR_PERIODO, pico)
    escala = max(abs(u0), abs(v0) / w)
    residuo = max(abs(h.u_m - x[1]) for h, x in zip(hist, num))
    tol = TOL_REL * escala + 1e-300
    delta = delta_num = None
    if 0 < xi < 1:
        td = pr.periodo_amortiguado_s
        delta = 2 * math.pi * xi / math.sqrt(1 - xi * xi)
    # Cerca del crítico Td → ∞: comprobar el decremento costaría miles de millones de pasos (#1241). La respuesta sí se comprueba arriba.
    if 0 < xi < 1 and td <= MAX_PERIODOS_DECREMENTO * tn:
        un, _ = rk4(sis.masa_kg, pr.amortiguamiento_n_s_m, sis.rigidez_n_m, lambda t, i: 0.0, [0.0, td], u0, v0, [0.0, 0.0],
                    tn / PASOS_POR_PERIODO)
        (_, ua, va), (_, ub, vb) = un
        # u(t + Td) = e^{−ξωTd}·u(t) y lo mismo la velocidad: el cociente da el decremento sin la fórmula
        if abs(ua) >= abs(va) / w and ua != 0:
            delta_num = math.log(ua / ub)
        elif va != 0:
            delta_num = math.log(va / vb)
        if delta_num is not None:
            residuo = max(residuo, abs(delta - delta_num) * escala)
    if residuo > tol:
        raise ValueError(f"Abstención: la solución cerrada no coincide con la integración RK4 (residuo {residuo:g} m, "
                         f"tolerancia {tol:g} m)")
    pasos_txt = [
        f"ωn = √(k/m) = √({sis.rigidez_n_m:g}/{sis.masa_kg:g}) = {w:.6g} rad/s; Tn = 2π/ωn = {tn:.6g} s",
        f"c = ξ·2√(km) = {pr.amortiguamiento_n_s_m:.6g} N·s/m; régimen {pr.regimen.replace('_', ' ')}",
    ]
    if 0 < xi < 1:
        pasos_txt.append(f"ωd = ωn√(1−ξ²) = {pr.frecuencia_amortiguada_rad_s:.6g} rad/s; δ = 2πξ/√(1−ξ²) = {delta:.6g}")
    pasos_txt.append({"sin_amortiguamiento": "u(t) = u0·cos ωn t + (v0/ωn)·sin ωn t",
                      "subamortiguado": "u(t) = e^(−ξωn t)·[u0·cos ωd t + ((v0 + ξωn u0)/ωd)·sin ωd t]",
                      "critico": "u(t) = e^(−ωn t)·[u0 + (v0 + ωn u0)·t]",
                      "sobreamortiguado": "u(t) = A·e^(s1 t) + B·e^(s2 t), s = −ωn(ξ ∓ √(ξ²−1))"}[pr.regimen])
    pasos_txt.append(f"Verificación: RK4 con Δt ≤ Tn/{PASOS_POR_PERIODO}, residuo máximo {residuo:.3g} m")
    return ValorVibracionLibre(
        propiedades=pr, decremento_logaritmico=delta, decremento_logaritmico_integrado=delta_num, historia=hist,
        desplazamiento_max_abs_m=max(pico[1], max(abs(h.u_m) for h in hist)),
        verificacion=Verificacion(metodo="Integración Runge–Kutta 4 de m·ü + c·u̇ + k·u = 0 y decremento por u(t)/u(t+Td)",
                                  residuo_max=residuo, tolerancia=tol, pasos_integracion=pasos),
        pasos=pasos_txt)


# ───────── carga armónica ─────────
def armonica(s: SolicitudArmonica) -> ValorArmonica:
    sis = s.sistema
    pr = propiedades(sis)
    m, k, xi, w = sis.masa_kg, sis.rigidez_n_m, sis.razon_amortiguamiento, pr.frecuencia_natural_rad_s
    om = s.frecuencia_excitacion_rad_s
    r = om / w
    p0 = s.amplitud_fuerza_n if s.excitacion == "fuerza" else s.masa_excentrica_kg * s.excentricidad_m * om * om
    ust = p0 / k
    rd = 1.0 / math.sqrt((1 - r * r) ** 2 + (2 * xi * r) ** 2)
    fase = math.atan2(2 * xi * r, 1 - r * r)
    amp = ust * rd
    tr = rd * math.sqrt(1 + (2 * xi * r) ** 2)
    c = pr.amortiguamiento_n_s_m
    # Verificación: u(t) = A·sin(ωt − φ) en la ecuación, con derivadas por diferencias centrales (no usa Rd ni φ
    # para derivar), y la fuerza transmitida k·u + c·u̇ muestreada en un periodo contra p0·TR.
    u = lambda t: amp * math.sin(om * t - fase)  # noqa: E731
    h = (2 * math.pi / om) * 1e-4
    residuo = 0.0
    for j in range(32):
        t = j * (2 * math.pi / om) / 32
        ud = (u(t + h) - u(t - h)) / (2 * h)
        udd = (u(t + h) - 2 * u(t) + u(t - h)) / (h * h)
        residuo = max(residuo, abs(m * udd + c * ud + k * u(t) - p0 * math.sin(om * t)) / p0)
    ft = 0.0
    for j in range(4000):
        t = j * (2 * math.pi / om) / 4000
        ft = max(ft, abs(k * u(t) + c * (u(t + h) - u(t - h)) / (2 * h)))
    residuo = max(residuo, abs(ft - p0 * tr) / (p0 * tr))
    tol = 1e-4
    if residuo > tol:
        raise ValueError(f"Abstención: la solución estacionaria no satisface la ecuación de movimiento (residuo relativo "
                         f"{residuo:g}, tolerancia {tol:g})")
    wr = w * math.sqrt(1 - 2 * xi * xi) if xi < 1 / math.sqrt(2) else None
    pasos = [
        f"ωn = {w:.6g} rad/s; r = ω/ωn = {om:g}/{w:.6g} = {r:.6g}",
        (f"p0 = {p0:.6g} N" if s.excitacion == "fuerza" else
         f"Desbalance: p0 = me·e·ω² = {s.masa_excentrica_kg:g}·{s.excentricidad_m:g}·{om:g}² = {p0:.6g} N"),
        f"Rd = 1/√((1−r²)² + (2ξr)²) = {rd:.6g}; φ = atan(2ξr/(1−r²)) = {math.degrees(fase):.4g}°",
        f"u0 = (p0/k)·Rd = {ust:.6g}·{rd:.6g} = {amp:.6g} m",
        f"TR = Rd·√(1 + (2ξr)²) = {tr:.6g}; fuerza transmitida máxima {p0 * tr:.6g} N",
        f"Verificación: sustitución en m·ü + c·u̇ + k·u = p0·sin ωt y fuerza transmitida muestreada; residuo {residuo:.3g}",
    ]
    return ValorArmonica(
        propiedades=pr, razon_frecuencias=r, amplitud_fuerza_n=p0, desplazamiento_estatico_m=ust,
        factor_amplificacion_desplazamiento=rd, factor_amplificacion_velocidad=r * rd,
        factor_amplificacion_aceleracion=r * r * rd, angulo_fase_rad=fase, angulo_fase_grados=math.degrees(fase),
        amplitud_estacionaria_m=amp, transmisibilidad=tr, fuerza_transmitida_max_n=p0 * tr,
        frecuencia_resonancia_rad_s=wr,
        verificacion=Verificacion(metodo="Sustitución de u(t) = A·sin(ωt − φ) con diferencias centrales y fuerza "
                                         "transmitida muestreada en 4000 puntos de un periodo",
                                  residuo_max=residuo, tolerancia=tol, pasos_integracion=0),
        pasos=pasos)


# ───────── cargas generales ─────────
def _definicion(s: SolicitudCargaGeneral) -> Tuple[List[Tuple[float, float]], bool, Optional[Tuple[float, float]]]:
    """Carga lineal por tramos: puntos (t, p), si se mantiene el último valor y el impulso (t, I) si lo hay."""
    if s.tipo == "impulso":
        return [], False, (0.0, s.impulso_n_s)
    if s.tipo == "escalon":
        return [(0.0, s.amplitud_n)], True, None
    if s.tipo == "rampa_escalon":
        return [(0.0, 0.0), (s.tiempo_subida_s, s.amplitud_n)], True, None
    if s.tipo == "pulso_rectangular":
        return [(0.0, s.amplitud_n), (s.duracion_pulso_s, s.amplitud_n)], False, None
    return [(p.t_s, p.p_n) for p in s.carga_tabulada], False, None


X_SERIE, TERMINOS_SERIE = 0.1, 14


def _serie(xi: float, x: float, orden: int) -> float:
    """Solución de ü + 2ξu̇ + u = x^orden (reposo, tiempo adimensional x = ωτ) por su serie de potencias. Cerca de cero la fórmula
    cerrada resta números casi iguales y daba 0 (#1241)."""
    c = [0.0, 0.0]
    for n in range(TERMINOS_SERIE):
        c.append(((1.0 if n == orden else 0.0) - 2 * xi * (n + 1) * c[n + 1] - c[n]) / ((n + 2) * (n + 1)))
    return sum(a * x**n for n, a in enumerate(c))


def _escalon_unit(k, w, xi, tau):
    if w * tau < X_SERIE:
        return _serie(xi, w * tau, 0) / k
    wd = w * math.sqrt(1 - xi * xi)
    return (1 - math.exp(-xi * w * tau) * (math.cos(wd * tau) + xi / math.sqrt(1 - xi * xi) * math.sin(wd * tau))) / k


def _rampa_unit(k, w, xi, tau):
    if w * tau < X_SERIE:
        return _serie(xi, w * tau, 1) / (k * w)
    wd = w * math.sqrt(1 - xi * xi)
    return (tau - 2 * xi / w + math.exp(-xi * w * tau) * (2 * xi / w * math.cos(wd * tau)
                                                          + (2 * xi * xi - 1) / wd * math.sin(wd * tau))) / k


def _cerrada_general(m, k, w, xi, pts, mantener, imp, t) -> float:
    """Superposición exacta: saltos de p → escalones; cambios de pendiente → rampas; impulso → I/(m·ωd)·e·sin."""
    u = 0.0
    if imp is not None and t >= imp[0]:
        wd = w * math.sqrt(1 - xi * xi)
        tau = t - imp[0]
        u += imp[1] / (m * wd) * math.exp(-xi * w * tau) * math.sin(wd * tau)
    if not pts:
        return u
    pend = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(pts, pts[1:])]
    eventos = [(pts[0][0], pts[0][1], pend[0] if pend else 0.0)]                 # (t, salto de p, cambio de pendiente)
    for j in range(1, len(pts)):
        dp = pend[j] - pend[j - 1] if j < len(pend) else -pend[j - 1]
        eventos.append((pts[j][0], 0.0 if (mantener or j < len(pts) - 1) else -pts[j][1], dp))
    for te, salto, dpend in eventos:
        if t >= te:
            tau = t - te
            u += salto * _escalon_unit(k, w, xi, tau) + dpend * _rampa_unit(k, w, xi, tau)
    return u


def carga_general(s: SolicitudCargaGeneral) -> ValorCargaGeneral:
    sis = s.sistema
    pr = propiedades(sis)
    m, k, xi, w, tn = sis.masa_kg, sis.rigidez_n_m, sis.razon_amortiguamiento, pr.frecuencia_natural_rad_s, \
        pr.periodo_natural_s
    _limite_duracion(s.duracion_s, tn)
    pts, mantener, imp = _definicion(s)
    ts = _tiempos(s.duracion_s, s.puntos)
    hist = [PuntoHistoria(t_s=t, u_m=_cerrada_general(m, k, w, xi, pts, mantener, imp, t)) for t in ts]
    # Integración de verificación: cortes en los tiempos de salida y en los quiebres de la carga.
    cortes = sorted(set(ts) | {p[0] for p in pts if p[0] < s.duracion_s})

    def p_tramo(t: float, i: int) -> float:
        a = cortes[i]  # la carga en el tramo [a, b) sigue la pieza que empieza en a o antes
        if not pts or a < pts[0][0]:
            return 0.0
        for (t1, p1), (t2, p2) in zip(pts, pts[1:]):
            if t1 <= a < t2:
                return p1 + (p2 - p1) * (t - t1) / (t2 - t1)
        return pts[-1][1] if mantener else 0.0

    saltos = [0.0] * len(cortes)
    if imp is not None:  # el impulso del modelo actúa en t = 0, que siempre es el primer corte
        saltos[cortes.index(imp[0])] = imp[1] / m
    pico = [0.0, 0.0]
    num, pasos = rk4(m, pr.amortiguamiento_n_s_m, k, p_tramo, cortes, 0.0, 0.0, saltos, tn / PASOS_POR_PERIODO, pico)
    en_salida = {t: u for t, u, _ in num}
    pmax = max((abs(p) for _, p in pts), default=0.0)
    escala = max(max(abs(h.u_m) for h in hist), (pmax / k) if pmax else abs(imp[1]) / (m * w) if imp else 0.0)
    residuo = max(abs(h.u_m - en_salida[h.t_s]) for h in hist)
    tol = TOL_REL * escala + 1e-300
    if residuo > tol:
        raise ValueError(f"Abstención: la superposición cerrada no coincide con la integración RK4 (residuo {residuo:g} m, "
                         f"tolerancia {tol:g} m)")
    # El máximo es el de la respuesta, no el de los puntos pedidos: con 2 puntos y un impulso salía 0 (#1241)
    en_puntos = max(hist, key=lambda h: abs(h.u_m))
    t_max, u_max = (en_puntos.t_s, abs(en_puntos.u_m)) if abs(en_puntos.u_m) >= pico[1] * (1 - 1e-6) else (pico[0], pico[1])
    ust = pmax / k if pmax else None
    rd = u_max / ust if ust else None
    pasos_txt = [
        f"ωn = {w:.6g} rad/s, Tn = {tn:.6g} s, ξ = {xi:g}, ωd = {pr.frecuencia_amortiguada_rad_s:.6g} rad/s",
        "La carga se descompone en saltos (respuesta a escalón), cambios de pendiente (respuesta a rampa) e impulsos; "
        "la suma es la integral de Duhamel exacta para una carga lineal por tramos",
        "Escalón unitario: g(τ) = [1 − e^(−ξωn τ)(cos ωd τ + ξ/√(1−ξ²)·sin ωd τ)]/k",
        "Rampa unitaria: r(τ) = [τ − 2ξ/ωn + e^(−ξωn τ)((2ξ/ωn)·cos ωd τ + ((2ξ²−1)/ωd)·sin ωd τ)]/k",
        f"max|u| = {u_max:.6g} m en t = {t_max:.6g} s, buscado cada Tn/{PASOS_POR_PERIODO} o menos" + (f"; Rd = {rd:.6g}" if rd else ""),
        f"Verificación: RK4 con Δt ≤ Tn/{PASOS_POR_PERIODO} y cortes en los quiebres de la carga; residuo {residuo:.3g} m",
    ]
    return ValorCargaGeneral(
        propiedades=pr, desplazamiento_estatico_ref_m=ust, historia=hist,
        desplazamiento_max_abs_m=u_max, tiempo_desplazamiento_max_s=t_max,
        factor_respuesta_dinamica=rd,
        verificacion=Verificacion(metodo="Integración Runge–Kutta 4 de m·ü + c·u̇ + k·u = p(t) por tramos de la carga",
                                  residuo_max=residuo, tolerancia=tol, pasos_integracion=pasos),
        pasos=pasos_txt)
