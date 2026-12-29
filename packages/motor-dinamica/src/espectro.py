"""Espectro de respuesta elástico desde un acelerograma declarado (#1241 F2) y comparación con NSR-10 A.2.6.

Para cada periodo se integra ü + 2ξωn·u̇ + ωn²·u = −ag(t) con la solución exacta para una excitación lineal entre
muestras (recurrencia por interpolación de la excitación, coeficientes A–D y A′–D′). Sd = max|u|, PSv = ωn·Sd y
PSa = ωn²·Sd. Verificación independiente (#1245): en tres periodos (el del máximo de PSa, el menor y el mayor) se
repite la integración con Runge–Kutta 4 de paso fino y se compara Sd; si no cierra, el motor se abstiene.

El máximo se busca también entre muestras (#1357), en instantes separados a lo sumo T/100: con solo las muestras del
registro, en periodos cortos se perdía hasta el 15 % del pico (registro a 0,02 s).

El máximo puede llegar después de la última muestra (#1241): un pulso corto deja al sistema oscilando. Terminado el registro
se toma ag = 0 y se incluye el primer extremo de la vibración libre, que con amortiguamiento es el mayor.
"""
from __future__ import annotations

import math
from typing import List, Optional

import numpy as np

from .schemas import Verificacion
from .schemas_f2 import (G_ESTANDAR, EspectroNSR10, PeriodosNSR10, PuntoEspectral, SolicitudEspectro,
                         ValorEspectro)
from .un_gdl import rk4

TOL_REL = 1e-4
PASOS_RK4_POR_PERIODO = 200
PUNTOS_POR_PERIODO = 100   # instantes en que se busca el máximo: el error del pico queda por debajo de 0,05 %


def subdivisiones(dt: float, periodo: float, por_periodo: int = PUNTOS_POR_PERIODO) -> int:
    """Partes en que se divide cada intervalo del registro para no saltarse el pico."""
    return max(1, math.ceil(dt * por_periodo / periodo - 1e-9))


def _coeficientes(w: float, xi: float, dt: float):
    """Coeficientes de la recurrencia exacta para excitación lineal por tramos (sistema con m = 1, k = ωn²)."""
    k = w * w
    raiz = math.sqrt(1 - xi * xi)
    wd = w * raiz
    e = math.exp(-xi * w * dt)
    s, c = math.sin(wd * dt), math.cos(wd * dt)
    r = xi / raiz
    A = e * (r * s + c)
    B = e * s / wd
    C = (2 * xi / (w * dt) + e * (((1 - 2 * xi * xi) / (wd * dt) - r) * s - (1 + 2 * xi / (w * dt)) * c)) / k
    D = (1 - 2 * xi / (w * dt) + e * ((2 * xi * xi - 1) / (wd * dt) * s + 2 * xi / (w * dt) * c)) / k
    A1 = -e * (w / raiz) * s
    B1 = e * (c - r * s)
    C1 = (-1 / dt + e * ((w / raiz + r / dt) * s + c / dt)) / k
    D1 = (1 - e * (r * s + c)) / (k * dt)
    return A, B, C, D, A1, B1, C1, D1


def sd_exacto(ag: List[float], dt: float, periodo: float, xi: float) -> float:
    w = 2 * math.pi / periodo
    A, B, C, D, A1, B1, C1, D1 = _coeficientes(w, xi, dt)
    u = v = 0.0
    p = [-a for a in ag]
    us, vs = [0.0], [0.0]
    for i in range(len(p) - 1):
        u, v = A * u + B * v + C * p[i] + D * p[i + 1], A1 * u + B1 * v + C1 * p[i] + D1 * p[i + 1]
        us.append(u)
        vs.append(v)
    ua, va, pa = np.array(us), np.array(vs), np.array(p)
    umax = float(np.max(np.abs(ua)))
    sub = subdivisiones(dt, periodo)
    for j in range(1, sub):                 # misma solución exacta, evaluada dentro de cada intervalo
        A, B, C, D, *_ = _coeficientes(w, xi, dt * j / sub)
        pj = pa[:-1] + (pa[1:] - pa[:-1]) * (j / sub)
        umax = max(umax, float(np.max(np.abs(A * ua[:-1] + B * va[:-1] + C * pa[:-1] + D * pj))))
    return max(umax, pico_libre(u, v, w, xi))


def pico_libre(u: float, v: float, w: float, xi: float) -> float:
    """|u| en el primer extremo de la vibración libre que arranca con (u, v)."""
    wd = w * math.sqrt(1 - xi * xi)
    t = math.atan2(v * wd, xi * w * v + w * w * u) / wd
    if t < 0:
        t += math.pi / wd
    return abs(math.exp(-xi * w * t) * (u * math.cos(wd * t) + (v + xi * w * u) / wd * math.sin(wd * t)))


def sd_rk4(ag: List[float], dt: float, periodo: float, xi: float) -> float:
    w = 2 * math.pi / periodo
    sub = subdivisiones(dt, periodo)
    ts = [i * dt / sub for i in range((len(ag) - 1) * sub + 1)]

    def carga(t, i):
        j = i // sub
        return -(ag[j] + (ag[j + 1] - ag[j]) * (t - j * dt) / dt)
    out, _ = rk4(1.0, 2 * xi * w, w * w, carga, ts, 0.0, 0.0, [0.0] * len(ts), periodo / PASOS_RK4_POR_PERIODO)
    # Un periodo de vibración libre, con cortes cada T/1000 para que el muestreo no recorte el pico.
    cola = [i * periodo / 1000 for i in range(1001)]
    libre, _ = rk4(1.0, 2 * xi * w, w * w, lambda t, i: 0.0, cola, out[-1][1], out[-1][2], [0.0] * len(cola), periodo)
    return max(abs(x[1]) for x in [*out, *libre])


def sa_nsr10(t: float, e: EspectroNSR10) -> float:
    """Sa/g de A.2.6: meseta 2,5·Aa·Fa·I hasta TC (A.2.6-3), 1,2·Av·Fv·I/T hasta TL (A.2.6-1) y
    1,2·Av·Fv·TL·I/T² después (A.2.6-5, rama de la figura A.2.6-1). Sin la rama de A.2.6-7 (solo para modos no
    fundamentales en análisis dinámico)."""
    tc = 0.48 * e.av * e.fv / (e.aa * e.fa)
    tl = 2.4 * e.fv
    if t <= tc:
        return 2.5 * e.aa * e.fa * e.coef_importancia
    if t <= tl:
        return 1.2 * e.av * e.fv * e.coef_importancia / t
    return 1.2 * e.av * e.fv * tl * e.coef_importancia / (t * t)


def espectro(s: SolicitudEspectro) -> ValorEspectro:
    ac = s.acelerograma
    ag = ac.en_m_s2()
    dt, xi = ac.paso_s, s.razon_amortiguamiento
    pga = max(abs(a) for a in ag)
    comparar = s.nsr10 is not None and abs(xi - 0.05) < 1e-12
    puntos: List[PuntoEspectral] = []
    for t in s.periodos_s:
        w = 2 * math.pi / t
        sd = sd_exacto(ag, dt, t, xi)
        psa = w * w * sd
        sa_d = sa_nsr10(t, s.nsr10) if comparar else None
        puntos.append(PuntoEspectral(periodo_s=t, sd_m=sd, psv_m_s=w * sd, psa_m_s2=psa, psa_g=psa / G_ESTANDAR,
                                     sa_diseno_nsr10_g=sa_d,
                                     relacion_registro_diseno=(psa / G_ESTANDAR) / sa_d if sa_d else None))
    jmax = max(range(len(puntos)), key=lambda j: puntos[j].psa_m_s2)
    verificar = sorted({0, jmax, len(puntos) - 1})
    residuo, pasos_v = 0.0, 0
    for j in verificar:
        t = puntos[j].periodo_s
        ref = sd_rk4(ag, dt, t, xi)
        pasos_v += round(len(ag) * dt / (t / PASOS_RK4_POR_PERIODO))
        escala = max(ref, puntos[j].sd_m, 1e-300)
        residuo = max(residuo, abs(ref - puntos[j].sd_m) / escala)
    if residuo > TOL_REL:
        raise ValueError(f"Abstención: la recurrencia exacta no coincide con la integración RK4 (residuo relativo "
                         f"{residuo:g}, tolerancia {TOL_REL:g})")
    per: Optional[PeriodosNSR10] = None
    comp = None
    if s.nsr10 is not None:
        e = s.nsr10
        per = PeriodosNSR10(t0_s=0.1 * e.av * e.fv / (e.aa * e.fa), tc_s=0.48 * e.av * e.fv / (e.aa * e.fa),
                            tl_s=2.4 * e.fv)
        if comparar:
            rmax = max(puntos, key=lambda q: q.relacion_registro_diseno)
            comp = (f"El registro supera el espectro de diseño en {sum(q.relacion_registro_diseno > 1 for q in puntos)} de "
                    f"{len(puntos)} periodos; la mayor relación es {rmax.relacion_registro_diseno:.3g} en T = "
                    f"{rmax.periodo_s:g} s. Un registro sin escalar no es un sismo de diseño: esto describe el registro, "
                    "no la seguridad de una estructura.")
        else:
            comp = ("No se compara: el espectro de diseño de A.2.6 está definido para ξ = 5 % y el registro se procesó "
                    f"con ξ = {100 * xi:g} %.")
    pasos = [
        f"Registro: {len(ag)} muestras cada {dt:g} s ({(len(ag) - 1) * dt:g} s), fuente «{ac.fuente}»; PGA = {pga:.4g} m/s² "
        f"= {pga / G_ESTANDAR:.4g} g",
        f"Para cada T: ωn = 2π/T, ü + 2ξωn·u̇ + ωn²·u = −ag(t) con ξ = {xi:g}, resuelto exacto entre muestras",
        "Sd = max|u|, buscado también entre muestras cada T/100 o menos y en la vibración libre tras el registro; PSv = ωn·Sd; PSa = ωn²·Sd",
        f"PSa máxima {puntos[jmax].psa_m_s2 / G_ESTANDAR:.4g} g en T = {puntos[jmax].periodo_s:g} s",
    ]
    if per:
        pasos.append(f"NSR-10 A.2.6: T0 = {per.t0_s:.4g} s, TC = {per.tc_s:.4g} s, TL = {per.tl_s:.4g} s")
    pasos.append(f"Verificación: RK4 con Δt ≤ T/{PASOS_RK4_POR_PERIODO} en T = "
                 f"{', '.join(f'{puntos[j].periodo_s:g}' for j in verificar)} s; residuo {residuo:.2g}")
    return ValorEspectro(
        puntos=puntos, aceleracion_maxima_terreno_m_s2=pga, aceleracion_maxima_terreno_g=pga / G_ESTANDAR,
        periodo_psa_max_s=puntos[jmax].periodo_s, psa_max_g=puntos[jmax].psa_m_s2 / G_ESTANDAR,
        periodos_nsr10=per, comparacion_nsr10=comp,
        verificacion=Verificacion(metodo="Runge–Kutta 4 de paso fino en los periodos del máximo y de los extremos",
                                  residuo_max=residuo, tolerancia=TOL_REL, pasos_integracion=pasos_v),
        pasos=pasos)
