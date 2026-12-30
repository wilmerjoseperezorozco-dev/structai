"""1 GDL elastoplástico bilineal ante un acelerograma (#1241 F3): ductilidad demandada y relación R–μ–T.

Integración: Newmark de aceleración promedio con Newton–Raphson en cada paso (Δt ≤ T/100) y fuerza resistente por
retorno a la envolvente bilineal con endurecimiento cinemático (rigidez α·k tras la fluencia). Verificación
independiente (#1245): balance de energía E_K + E_D + E_S = E_I en todo el registro, y el desplazamiento máximo
contra una diferencia central explícita con Δt ≤ T/400 y la misma ley histerética. Si no cierra, el motor se abstiene.
"""
from __future__ import annotations

import math
from typing import List, Tuple

from .espectro import sd_exacto
from .schemas import Verificacion
from .schemas_f3 import (PUNTOS_HISTORIA_MAX, BalanceEnergia, PuntoHistoriaInelastica, SolicitudElastoplastico,
                         ValorElastoplastico)

PASOS_POR_PERIODO = 100
PASOS_REF_POR_PERIODO = 400
PASOS_MAX = 600_000
PERIODOS_LIBRES = 2             # tras el registro; se duplica hasta ver dos cambios de sentido (#1357)
AMPLIACIONES_MAX = 6
TOL_ENERGIA = 1e-6
TOL_REFERENCIA = 0.02


def _fs(u: float, u_prev: float, f_prev: float, k: float, alfa: float, fy: float) -> Tuple[float, float]:
    """Fuerza resistente y rigidez tangente por retorno a las ramas α·k·u ± (1 − α)·fy."""
    f = f_prev + k * (u - u_prev)
    sup = alfa * k * u + (1 - alfa) * fy
    inf = alfa * k * u - (1 - alfa) * fy
    if f > sup:
        return sup, alfa * k
    if f < inf:
        return inf, alfa * k
    return f, k


def _interp(ag: List[float], dt: float, t: float) -> float:
    i = min(int(t / dt), len(ag) - 2)
    return ag[i] + (ag[i + 1] - ag[i]) * (t / dt - i)


def _con_vibracion_libre(m, c, k, alfa, fy, ag, dt, sub, T):
    """El registro con ceros al final hasta que la oscilación haya cambiado de sentido dos veces (#1357). El pico puede venir
    después de la última muestra, y el elástico de referencia ya lo incluye: μ comparaba dos horizontes distintos."""
    n0, cola = len(ag), max(1, math.ceil(PERIODOS_LIBRES * T / dt))
    for _ in range(AMPLIACIONES_MAX):
        largo = list(ag) + [0.0] * cola
        if (len(largo) - 1) * dt / (T / PASOS_REF_POR_PERIODO) > PASOS_MAX:
            raise ValueError("Registro demasiado largo para este periodo: la verificación pasaría de " f"{PASOS_MAX} pasos")
        r = _newmark_np(m, c, k, alfa, fy, largo, dt, sub)
        if r[6](n0 * dt) >= 2:
            return largo, r[:6]
        cola *= 2
    raise ValueError("Abstención: tras el registro el sistema sigue moviéndose en un solo sentido; la fluencia es demasiado baja "
                     "para dar un desplazamiento máximo")


def _newmark_np(m, c, k, alfa, fy, ag, dt, sub):
    h = dt / sub
    a1 = 4 * m / (h * h) + 2 * c / h
    a2 = 4 * m / h + c
    a3 = m
    u = v = f = 0.0
    a = -ag[0]                                   # (p0 − c·v0 − fs0)/m con p = −m·ag
    t_hist, u_hist, f_hist = [0.0], [0.0], [0.0]
    ek = ed = es = ei = 0.0
    incursiones, en_fluencia = 0, False
    cambios: List[float] = []                    # instantes en que la velocidad cambia de signo
    umax = 0.0                                   # en todos los pasos, no solo en las muestras (#1357)
    n = (len(ag) - 1) * sub
    for i in range(1, n + 1):
        t = i * h
        p_new = -m * _interp(ag, dt, t)
        p_old = -m * _interp(ag, dt, t - h)
        ph = p_new + a1 * u + a2 * v + a3 * a
        x, fx, kt = u, f, k
        for _ in range(60):
            fx, kt = _fs(x, u, f, k, alfa, fy)
            r = ph - fx - a1 * x
            if abs(r) <= 1e-12 * max(abs(ph), fy):
                break
            x += r / (kt + a1)
        else:
            raise ValueError("Abstención: Newton–Raphson no convergió en un paso de la integración elastoplástica")
        vn = 2 * (x - u) / h - v
        an = 4 * (x - u) / (h * h) - 4 * v / h - a
        du = x - u
        ed += c * 0.5 * (v + vn) * du
        es += 0.5 * (f + fx) * du
        ei += 0.5 * (p_old + p_new) * du
        fluye = kt != k
        if fluye and not en_fluencia:
            incursiones += 1
        en_fluencia = fluye
        if v * vn < 0:
            cambios.append(t)
        u, v, a, f = x, vn, an, fx
        umax = max(umax, abs(u))
        if i % sub == 0:
            t_hist.append(t); u_hist.append(u); f_hist.append(f)
    ek = 0.5 * m * v * v
    return t_hist, u_hist, f_hist, (ei, ek, ed, es), incursiones, umax, lambda t0: sum(x > t0 for x in cambios)


def _diferencia_central(m, c, k, alfa, fy, ag, dt, h) -> float:
    n = math.ceil((len(ag) - 1) * dt / h)
    h = (len(ag) - 1) * dt / n
    kh = m / (h * h) + c / (2 * h)
    u_prev, u, f = 0.0, 0.0, 0.0
    umax = 0.0
    a0 = -ag[0]
    u_prev = h * h / 2 * a0
    for i in range(n):
        p = -m * _interp(ag, dt, i * h)
        u_new = (p - (m / (h * h) - c / (2 * h)) * u_prev - (f - 2 * m / (h * h) * u)) / kh
        f, _ = _fs(u_new, u, f, k, alfa, fy)
        u_prev, u = u, u_new
        umax = max(umax, abs(u))
    return umax


def elastoplastico(s: SolicitudElastoplastico) -> ValorElastoplastico:
    sis = s.sistema
    m, k, xi = sis.masa_kg, sis.rigidez_n_m, sis.razon_amortiguamiento
    w = math.sqrt(k / m)
    T = 2 * math.pi / w
    c = 2 * xi * math.sqrt(k * m)
    ag = s.acelerograma.en_m_s2()
    dt = s.acelerograma.paso_s
    if not 0.02 <= T <= 20:
        raise ValueError(f"T = {T:.4g} s fuera de 0,02–20 s")
    u0 = sd_exacto(ag, dt, T, xi)
    f0 = k * u0
    if u0 == 0:
        raise ValueError("El registro no produce respuesta (acelerograma nulo)")
    fy = s.fuerza_fluencia_n if s.resistencia == "fuerza_fluencia" else f0 / s.factor_reduccion
    R = f0 / fy
    uy = fy / k
    alfa = s.rigidez_post_fluencia_relativa
    sub = max(1, math.ceil(dt / (T / PASOS_POR_PERIODO)))
    sub_ref = (T / PASOS_REF_POR_PERIODO)
    ag, (th, uh, fh, (ei, ek, ed, es), inc, umax) = _con_vibracion_libre(m, c, k, alfa, fy, ag, dt, sub, T)
    # Al descargar con la rigidez elástica no vuelve es − f²/2k. De eso, el endurecimiento cinemático guarda ½·H·p² con
    # H = α·k/(1 − α) y p = u − f/k; solo el resto se disipó: es el ∫ fy·|dp| del deslizador (#1241).
    p_final = uh[-1] - fh[-1] / k
    e_end = 0.5 * alfa * k / (1 - alfa) * p_final ** 2
    eh = es - fh[-1] ** 2 / (2 * k) - e_end
    escala_e = max(abs(ei), ek + ed + abs(es), 1e-300)
    res_e = abs(ek + ed + es - ei) / escala_e
    uref = _diferencia_central(m, c, k, alfa, fy, ag, dt, sub_ref)
    res_u = abs(uref - umax) / max(umax, 1e-300)
    if res_e > TOL_ENERGIA:
        raise ValueError(f"Abstención: el balance de energía no cierra (residuo relativo {res_e:g})")
    if res_u > TOL_REFERENCIA:
        raise ValueError(f"Abstención: el desplazamiento máximo difiere {100 * res_u:.3g} % de la diferencia central "
                         f"de referencia (tolerancia {100 * TOL_REFERENCIA:g} %)")
    mu = umax / uy
    paso_h = max(1, math.ceil(len(th) / PUNTOS_HISTORIA_MAX))
    pasos = [
        f"T = 2π√(m/k) = {T:.4g} s; sistema lineal con la misma k: u0 = {u0:.6g} m, f0 = k·u0 = {f0:.6g} N",
        f"fy = {fy:.6g} N (R = f0/fy = {R:.4g}); uy = fy/k = {uy:.6g} m; rigidez tras la fluencia α·k con α = {alfa:g}",
        f"Newmark de aceleración promedio con Newton–Raphson, Δt = {dt / sub:.4g} s; fuerza por retorno a las ramas "
        "α·k·u ± (1 − α)·fy",
        f"El registro se prolonga con ag = 0 hasta t = {th[-1]:.4g} s para incluir la vibración libre",
        f"max|u| = {umax:.6g} m → μ = {mu:.4g}; igual desplazamiento μ = R = {R:.4g}; igual energía μ = (R² + 1)/2 = "
        f"{(R * R + 1) / 2:.4g}",
        f"Verificación: balance de energía (residuo {res_e:.2g}) y diferencia central con Δt ≤ T/{PASOS_REF_POR_PERIODO} "
        f"(max|u| = {uref:.6g} m, diferencia {100 * res_u:.3g} %)",
    ]
    return ValorElastoplastico(
        periodo_s=T, desplazamiento_elastico_max_m=u0, fuerza_elastica_max_n=f0, fuerza_fluencia_n=fy,
        desplazamiento_fluencia_m=uy, factor_reduccion=R, desplazamiento_max_m=umax, ductilidad=mu,
        desplazamiento_residual_m=uh[-1] - fh[-1] / k, incursiones_fluencia=inc,
        ductilidad_igual_desplazamiento=R, ductilidad_igual_energia=(R * R + 1) / 2,
        energia=BalanceEnergia(entrada_j=ei, cinetica_j=ek, amortiguamiento_j=ed, deformacion_j=es, histeretica_j=eh,
                               almacenada_endurecimiento_j=e_end,
                               residuo_relativo=res_e),
        historia=[PuntoHistoriaInelastica(t_s=th[i], u_m=uh[i], fuerza_resistente_n=fh[i])
                  for i in range(0, len(th), paso_h)],
        desplazamiento_max_referencia_m=uref,
        verificacion=Verificacion(metodo="Balance de energía y diferencia central explícita con la misma ley histerética",
                                  residuo_max=max(res_e, res_u), tolerancia=TOL_REFERENCIA,
                                  pasos_integracion=(len(ag) - 1) * sub),
        pasos=pasos)
