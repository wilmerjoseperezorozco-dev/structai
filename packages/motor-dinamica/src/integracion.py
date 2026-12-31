"""Integración numérica paso a paso de 1 GDL (#1241 F2): Newmark (aceleración promedio y lineal) y diferencia central.

Cada método declara su criterio de estabilidad y el motor se abstiene si Δt lo viola. Verificación independiente
(#1245): el equilibrio dinámico m·ü + c·u̇ + k·u = p se comprueba en cada paso con los valores entregados, y la
historia se compara con una referencia Runge–Kutta 4 de paso fino (Δt ≤ Tn/400); esa diferencia es el error de
discretización del método y se informa.
"""
from __future__ import annotations

import math
from typing import Callable, List, Tuple

from .schemas import Verificacion
from .schemas_f2 import Estabilidad, PuntoIntegracion, SolicitudIntegracion, ValorIntegracion
from .un_gdl import PASOS_POR_PERIODO, propiedades, rk4

LIMITES = {"diferencia_central": 1 / math.pi, "newmark_lineal": math.sqrt(3) / math.pi, "newmark_promedio": None}
NEWMARK = {"newmark_promedio": (0.5, 0.25), "newmark_lineal": (0.5, 1 / 6)}


def _carga(s: SolicitudIntegracion) -> Tuple[Callable[[float], float], List[float]]:
    """p(t) lineal por tramos y sus quiebres (para que la referencia RK4 corte en ellos)."""
    if s.excitacion == "fuerza":
        pts = [(p.t_s, p.p_n) for p in s.carga_tabulada]
    else:
        ac = s.acelerograma
        m = s.sistema.masa_kg
        pts = [(i * ac.paso_s, -m * a) for i, a in enumerate(ac.en_m_s2())]

    def tramo(t: float) -> int:
        """Índice j del tramo [t_j, t_j+1] que contiene t; −1 fuera de la carga."""
        if t < pts[0][0] or t > pts[-1][0]:
            return -1
        lo, hi = 0, len(pts) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if pts[mid][0] <= t:
                lo = mid
            else:
                hi = mid
        return lo

    def p(t: float, j: int = None) -> float:
        j = tramo(t) if j is None else j
        if j < 0:
            return 0.0
        (t1, p1), (t2, p2) = pts[j], pts[j + 1]
        return p1 + (p2 - p1) * (t - t1) / (t2 - t1)

    p.tramo = tramo
    return p, [q[0] for q in pts]


def _newmark(m, c, k, ps, dt, u0, v0, gamma, beta):
    a0 = (ps[0] - c * v0 - k * u0) / m
    kh = k + gamma / (beta * dt) * c + m / (beta * dt * dt)
    aa = m / (beta * dt) + gamma / beta * c
    bb = m / (2 * beta) + dt * (gamma / (2 * beta) - 1) * c
    u, v, a = [u0], [v0], [a0]
    for i in range(len(ps) - 1):
        dph = ps[i + 1] - ps[i] + aa * v[i] + bb * a[i]
        du = dph / kh
        dv = gamma / (beta * dt) * du - gamma / beta * v[i] + dt * (1 - gamma / (2 * beta)) * a[i]
        da = du / (beta * dt * dt) - v[i] / (beta * dt) - a[i] / (2 * beta)
        u.append(u[i] + du); v.append(v[i] + dv); a.append(a[i] + da)
    return u, v, a


def _diferencia_central(m, c, k, ps, dt, u0, v0, p_extra):
    a0 = (ps[0] - c * v0 - k * u0) / m
    u_prev = u0 - dt * v0 + dt * dt / 2 * a0
    kh = m / (dt * dt) + c / (2 * dt)
    aa = m / (dt * dt) - c / (2 * dt)
    bb = k - 2 * m / (dt * dt)
    us = [u_prev, u0]
    for i, p in enumerate(ps + [p_extra]):
        if i == len(ps):
            break
        us.append((p - aa * us[-2] - bb * us[-1]) / kh)
    # us[j + 1] = u_j; v_j y a_j por diferencias centrales
    u = us[1:-1]
    v = [(us[j + 2] - us[j]) / (2 * dt) for j in range(len(u))]
    a = [(us[j + 2] - 2 * us[j + 1] + us[j]) / (dt * dt) for j in range(len(u))]
    return u, v, a


def integrar(s: SolicitudIntegracion) -> ValorIntegracion:
    sis = s.sistema
    pr = propiedades(sis)
    m, k, c, tn = sis.masa_kg, sis.rigidez_n_m, pr.amortiguamiento_n_s_m, pr.periodo_natural_s
    dt = s.paso_s
    rel = dt / tn
    lim = LIMITES[s.metodo]
    if lim is not None and rel >= lim:
        raise ValueError(f"Abstención (estabilidad): {s.metodo.replace('_', ' ')} es condicionalmente estable y exige "
                         f"Δt/Tn < {lim:.4f}; con Δt = {dt:g} s y Tn = {tn:.4g} s es {rel:.4f}")
    n = round(s.duracion_s / dt)
    ts = [i * dt for i in range(n + 1)]
    p, quiebres = _carga(s)
    ps = [p(t) for t in ts]
    # #1241: la carga entra al método solo en los instantes de la malla. Un pulso entre dos pasos desaparecía y el equilibrio cerraba en 0.
    en_malla = max(abs(x) for x in ps)
    real = max([abs(p(q)) for q in quiebres if q <= ts[-1] * (1 + 1e-12)] + [en_malla])
    if en_malla < 0.5 * real:
        raise ValueError(f"Abstención (resolución de la carga): el pico de la carga es {real:.4g} N y con Δt = {dt:g} s el método solo ve "
                         f"{en_malla:.4g} N. Use un Δt que caiga en los quiebres de la carga")
    u0, v0 = s.desplazamiento_inicial_m, s.velocidad_inicial_m_s
    if s.metodo == "diferencia_central":
        u, v, a = _diferencia_central(m, c, k, ps, dt, u0, v0, p(ts[-1] + dt))
    else:
        g, b = NEWMARK[s.metodo]
        u, v, a = _newmark(m, c, k, ps, dt, u0, v0, g, b)
    # Verificación 1: equilibrio dinámico en cada paso con los valores entregados.
    escala_f = max(max(abs(x) for x in ps), k * max(abs(x) for x in u), 1e-300)
    res_eq = max(abs(m * a[i] + c * v[i] + k * u[i] - ps[i]) for i in range(len(ts))) / escala_f
    tol_eq = 1e-8
    if res_eq > tol_eq:
        raise ValueError(f"Abstención: el equilibrio dinámico no cierra (residuo relativo {res_eq:g})")
    # Verificación 2: referencia RK4 fina, cortando en los quiebres de la carga.
    cortes = sorted(set(ts) | {q for q in quiebres if q < ts[-1]})

    def p_tramo(t, i):  # la pieza lineal se elige por el punto medio del tramo, así un salto en el borde no la cruza
        return p(t, p.tramo(0.5 * (cortes[i] + cortes[i + 1])))
    ref, pasos_ref = rk4(m, c, k, p_tramo, cortes, u0, v0, [0.0] * len(cortes), tn / PASOS_POR_PERIODO)
    en = {t: uu for t, uu, _ in ref}
    err = max(abs(u[i] - en[ts[i]]) for i in range(len(ts)))
    umax_ref = max(abs(x[1]) for x in ref) or 1e-300
    err_rel = err / umax_ref
    imax = max(range(len(u)), key=lambda i: abs(u[i]))
    nombre = {"newmark_promedio": "Newmark, aceleración promedio (γ = 1/2, β = 1/4)",
              "newmark_lineal": "Newmark, aceleración lineal (γ = 1/2, β = 1/6)",
              "diferencia_central": "Diferencia central (explícito)"}[s.metodo]
    alarg = math.pi * rel / math.atan(math.pi * rel) - 1.0 if s.metodo == "newmark_promedio" else None
    pasos = [
        f"ωn = {pr.frecuencia_natural_rad_s:.6g} rad/s, Tn = {tn:.6g} s; Δt/Tn = {rel:.4g}",
        f"Método: {nombre}; " + (f"estable si Δt/Tn < {lim:.4f}" if lim else "incondicionalmente estable"),
        "ü0 = (p0 − c·u̇0 − k·u0)/m",
        ("k̂ = k + γc/(βΔt) + m/(βΔt²); Δp̂ = Δp + (m/(βΔt) + γc/β)·u̇ᵢ + (m/(2β) + Δt(γ/(2β) − 1)c)·üᵢ; Δu = Δp̂/k̂"
         if s.metodo != "diferencia_central" else
         "k̂ = m/Δt² + c/(2Δt); uᵢ₊₁ = [pᵢ − (m/Δt² − c/(2Δt))·uᵢ₋₁ − (k − 2m/Δt²)·uᵢ]/k̂"),
        f"max|u| = {abs(u[imax]):.6g} m en t = {ts[imax]:.6g} s",
        f"Verificación: equilibrio en cada paso (residuo {res_eq:.2g}); error contra RK4 fino {err:.3g} m "
        f"({100 * err_rel:.3g} % del máximo)",
    ]
    return ValorIntegracion(
        propiedades=pr, metodo=nombre,
        estabilidad=Estabilidad(condicional=lim is not None, limite_paso_sobre_tn=lim, paso_sobre_tn=rel,
                                alargamiento_periodo_estimado=alarg),
        historia=[PuntoIntegracion(t_s=ts[i], u_m=u[i], v_m_s=v[i], a_m_s2=a[i]) for i in range(len(ts))],
        desplazamiento_max_abs_m=abs(u[imax]), tiempo_desplazamiento_max_s=ts[imax],
        error_max_contra_referencia_m=err, error_relativo_contra_referencia=err_rel,
        verificacion=Verificacion(metodo="Equilibrio dinámico en cada paso y referencia Runge–Kutta 4 con Δt ≤ Tn/400",
                                  residuo_max=res_eq, tolerancia=tol_eq, pasos_integracion=pasos_ref),
        pasos=pasos)
