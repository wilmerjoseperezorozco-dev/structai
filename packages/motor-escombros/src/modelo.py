"""Estimación por edificación y localización de plantas de trituración (#391).

Estrategias:
- convencional: demolición convencional y todo el escombro, sin separar, a escombrera (el acero va mezclado y no se vende);
- mina urbana: demolición selectiva; el acero se vende como chatarra; el pétreo va a escombrera o a una planta de
  trituración que el modelo decide abrir (localización de instalaciones con capacidad); el rechazo de la planta va a
  escombrera.
En las dos, el fibrocemento sospechoso va aparte a celda de seguridad y nunca entra a una planta (Ley 1968 de 2019). Sale como
un flujo propio y pesa en el total de RCD con el que se mide la meta (#707).

Programa entero mixto (scipy.optimize.milp / HiGHS): y_p binaria (abrir planta p) y flujos continuos en toneladas.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix

from .schemas import AÑO_PROHIBICION_ASBESTO, EscombrosRequest

MASA_MINIMA_T = 1e-4                  # 100 g por edificación
CELDA = "celda de seguridad"          # destino del asbesto en los flujos; no es una escombrera ni una planta de la solicitud


@dataclass
class Masa:
    id: str
    zona: str
    x: float
    y: float
    area: float
    toneladas: float
    volumen_m3: float
    petreo_t: float
    acero_t: float
    resto_t: float
    asbesto_t: float
    sospecha_asbesto: bool


class SinResolver(ValueError):
    """El optimizador terminó sin óptimo y sin demostrar inviabilidad (límite de tiempo o fallo numérico)."""


@dataclass
class ResultadoEstrategia:
    nombre: str
    factible: bool
    costo_total: float | None = None
    desglose: dict[str, float] = field(default_factory=dict)
    aprovechamiento: float | None = None
    aprovechamiento_sin_asbesto: float | None = None
    cumple_meta: bool | None = None
    plantas_abiertas: list[str] = field(default_factory=list)
    flujos: list[dict] = field(default_factory=list)


def estimar(req: EscombrosRequest, escala_generacion: float = 1.0) -> list[Masa]:
    coef = {c.tipologia: c for c in req.coeficientes}
    kg = req.costos.kg_fibrocemento_m2 or 0.0
    out = []
    for e in req.edificaciones:
        c = coef[e.tipologia]
        t = c.t_por_m2 * e.area_m2 * escala_generacion
        # #990: el contrato acepta fracciones que suman 1 ± 0,01 (redondeo del estudio); se normalizan para que las masas
        # repartidas sumen exactamente el escombro generado.
        fs = t / (c.fraccion_petreo + c.fraccion_acero + c.fraccion_resto)
        sospecha = e.anio_construccion is None or e.anio_construccion < AÑO_PROHIBICION_ASBESTO
        # #707: el fibrocemento es adicional a los coeficientes. Sin sospecha de asbesto va con el resto, a escombrera; antes
        # esa masa desaparecía del balance.
        fibro = e.fibrocemento_m2 * kg / 1000.0
        comun = 0.0 if sospecha else fibro
        if t < MASA_MINIMA_T:                                       # por debajo, el optimizador la perdería del balance (#391)
            raise ValueError(f"{e.id}: genera {t:.2g} t de escombro, menos de {MASA_MINIMA_T:g} t. Revise el área y el coeficiente.")
        out.append(Masa(e.id, e.zona, e.x_km, e.y_km, e.area_m2, t + comun, c.m3_por_m2 * e.area_m2 * escala_generacion,
                        fs * c.fraccion_petreo, fs * c.fraccion_acero, fs * c.fraccion_resto + comun,
                        fibro if sospecha else 0.0, sospecha))
    return out


def _d(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def resolver_estrategia(req: EscombrosRequest, masas: list[Masa], mina: bool, factor_transporte: float = 1.0) -> ResultadoEstrategia:
    c = req.costos
    tau = c.costo_transporte_tkm * c.factor_ruta * factor_transporte
    E = req.escombreras
    P = req.plantas if mina else []
    pe = [(e.x_km, e.y_km) for e in E]
    pp = [(p.x_km, p.y_km) for p in P]

    var, costo = [], []  # var: (tipo, i, j)
    for b, m in enumerate(masas):
        pet = m.petreo_t if mina else m.petreo_t + m.acero_t + m.resto_t
        res = m.resto_t if mina else 0.0
        if pet > 0:
            for j, p in enumerate(P):
                var.append(("f_p", b, j)); costo.append(tau * _d((m.x, m.y), pp[j]) + p.costo_proceso_t - p.rendimiento * p.valor_agregado_t)
            for j, e in enumerate(E):
                var.append(("f_e", b, j)); costo.append(tau * _d((m.x, m.y), pe[j]) + e.costo_disposicion_t)
        if res > 0:
            for j, e in enumerate(E):
                var.append(("r", b, j)); costo.append(tau * _d((m.x, m.y), pe[j]) + e.costo_disposicion_t)
    for i, p in enumerate(P):
        for j, e in enumerate(E):
            var.append(("g", i, j)); costo.append(tau * _d(pp[i], pe[j]) + e.costo_disposicion_t)
    for i, p in enumerate(P):
        var.append(("y", i, 0)); costo.append(p.costo_fijo)

    n = len(var)
    if n == 0:                         # todo es acero o asbesto y no hay plantas: nada que asignar a una escombrera
        var.append(("nulo", 0, 0)); costo.append(0.0); n = 1
    idx = {v: k for k, v in enumerate(var)}
    filas, cols, vals, lo, hi = [], [], [], [], []

    def fila(coefs: dict[int, float], a: float, b_: float):
        r = len(lo)
        for k, v in coefs.items():
            filas.append(r); cols.append(k); vals.append(v)
        lo.append(a); hi.append(b_)

    for b, m in enumerate(masas):
        pet = m.petreo_t if mina else m.petreo_t + m.acero_t + m.resto_t
        if pet > 0:
            ks = [k for k, v in enumerate(var) if v[0] in ("f_p", "f_e") and v[1] == b]
            fila({k: 1.0 for k in ks}, pet, pet)
        if mina and m.resto_t > 0:
            ks = [k for k, v in enumerate(var) if v[0] == "r" and v[1] == b]
            fila({k: 1.0 for k in ks}, m.resto_t, m.resto_t)
    petreo_total = sum(m.petreo_t for m in masas)
    for i, p in enumerate(P):
        entra = {k: 1.0 for k, v in enumerate(var) if v[0] == "f_p" and v[2] == i}
        # rechazo: Σ_e g[i,e] = (1 − ρ) Σ_b f[b,i]
        rech = {k: -(1 - p.rendimiento) for k in entra}
        rech.update({idx[("g", i, j)]: 1.0 for j in range(len(E))})
        fila(rech, 0.0, 0.0)
        # La capacidad efectiva nunca supera el pétreo disponible: misma solución y una big-M acotada (estabilidad de HiGHS).
        cap = dict(entra); cap[idx[("y", i, 0)]] = -min(p.capacidad_t, petreo_total)
        fila(cap, -np.inf, 0.0)
    for j, e in enumerate(E):
        if e.capacidad_t is not None:
            ks = {k: 1.0 for k, v in enumerate(var) if v[0] in ("f_e", "r", "g") and v[2] == j}
            fila(ks, -np.inf, e.capacidad_t)
    # Total de RCD generados (Res. 0472 de 2017, arts. 2 y 19): la definición incluye los no aprovechables contaminados con
    # residuos peligrosos y la meta solo descuenta la excavación. El asbesto cuenta en el divisor (#707).
    comunes = sum(m.petreo_t + m.acero_t + m.resto_t for m in masas)
    total = comunes + sum(m.asbesto_t for m in masas)
    if mina and req.exigir_meta:
        acero = sum(m.acero_t for m in masas)
        ks = {k: P[v[2]].rendimiento for k, v in enumerate(var) if v[0] == "f_p"}
        fila(ks, req.meta_aprovechamiento * total - acero, np.inf)

    integ = np.array([1 if v[0] == "y" else 0 for v in var])
    ub = np.array([1.0 if v[0] == "y" else np.inf for v in var])
    cons = [LinearConstraint(coo_matrix((vals, (filas, cols)), shape=(len(lo), n)).tocsr(), lo, hi)] if lo else []
    args = dict(constraints=cons, integrality=integ, bounds=Bounds(np.zeros(n), ub))
    r = milp(np.array(costo), **args, options={"mip_rel_gap": 1e-9, "time_limit": 30})
    if r.status == 2:
        # El presolve de HiGHS declaró infactibles casos factibles (encontrado en las pruebas contra enumeración):
        # antes de aceptar la infactibilidad se repite sin presolve.
        r = milp(np.array(costo), **args, options={"mip_rel_gap": 1e-9, "time_limit": 30, "presolve": False})
    nombre = "mina urbana" if mina else "convencional"
    if r.status == 2:
        return ResultadoEstrategia(nombre, False)
    if r.x is None or r.status != 0:                             # #739: agotar el tiempo no demuestra que sea inviable
        raise SinResolver(f"el optimizador no resolvió la estrategia «{nombre}» ({r.message}). No significa que sea inviable: "
                          "reduzca el número de edificaciones, plantas o escombreras")
    x = _conservar(r.x, var, costo, masas, P, mina)
    y_abierta = [i for i in range(len(P)) if x[idx[("y", i, 0)]] > 0.5]

    area = sum(m.area for m in masas)
    asbesto = sum(m.asbesto_t for m in masas)
    acero = sum(m.acero_t for m in masas)
    des = {"demolicion": area * (c.costo_demolicion_m2 + (c.sobrecosto_selectiva_m2 if mina else 0.0)),
           "asbesto": asbesto * c.costo_celda_asbesto_t, "transporte": 0.0, "disposicion": 0.0, "proceso": 0.0,
           "credito_agregado": 0.0, "credito_chatarra": -acero * c.precio_chatarra_t if mina else 0.0,
           "plantas_fijo": sum(P[i].costo_fijo for i in y_abierta)}
    agregado = 0.0
    flujos: defaultdict[tuple, float] = defaultdict(float)
    for k, (tipo, i, j) in enumerate(var):
        t = x[k]
        if tipo in ("y", "nulo") or t <= 0:
            continue
        if tipo == "f_p":
            p = P[j]; o = masas[i]
            des["transporte"] += t * tau * _d((o.x, o.y), pp[j]); des["proceso"] += t * p.costo_proceso_t
            des["credito_agregado"] -= t * p.rendimiento * p.valor_agregado_t; agregado += t * p.rendimiento
            clave = (o.id, p.id, "pétreo a planta")
        elif tipo in ("f_e", "r"):
            o = masas[i]; e = E[j]
            des["transporte"] += t * tau * _d((o.x, o.y), pe[j]); des["disposicion"] += t * e.costo_disposicion_t
            clave = (o.id, e.id, ("pétreo" if mina else "mezclado") + " a escombrera" if tipo == "f_e" else "resto a escombrera")
        else:
            e = E[j]
            des["transporte"] += t * tau * _d(pp[i], pe[j]); des["disposicion"] += t * e.costo_disposicion_t
            clave = (P[i].id, e.id, "rechazo de planta")
        flujos[clave] += t
    for m in masas:
        if m.asbesto_t > 0:
            flujos[(m.id, CELDA, "asbesto a celda de seguridad")] += m.asbesto_t
    util = agregado + (acero if mina else 0.0)
    aprov = float(util / total) if total > 0 else 0.0
    meta = req.meta_aprovechamiento
    des = {k: float(v) for k, v in des.items()}
    return ResultadoEstrategia(
        nombre, True, float(sum(des.values())), des, aprov, float(util / comunes) if comunes > 0 else 0.0,
        None if meta is None else bool(aprov + 1e-9 >= meta),
        [P[i].id for i in y_abierta],
        [{"origen": a, "destino": b, "material": m_, "toneladas": float(t)} for (a, b, m_), t in sorted(flujos.items())])


def _conservar(x: np.ndarray, var: list[tuple], costo: list[float], masas: list[Masa], P: list, mina: bool) -> np.ndarray:
    """Flujos que suman exactamente la masa de su origen (#391). El optimizador trabaja con tolerancia absoluta: sin esto un material
    de menos de 1 g desaparecía del balance, y los demás quedaban con un residuo. Lo que no asignó va al destino más barato."""
    x = np.array(x, float)
    cerradas = {i for k, (tipo, i, _) in enumerate(var) if tipo == "y" and x[k] <= 0.5}
    for k, (tipo, _, j) in enumerate(var):
        if tipo == "f_p" and j in cerradas:
            x[k] = 0.0
    grupos: defaultdict[tuple, list[int]] = defaultdict(list)
    for k, (tipo, i, _) in enumerate(var):
        if tipo not in ("y", "nulo"):
            grupos[("f" if tipo in ("f_p", "f_e") else tipo, i)].append(k)

    def ajustar(ks: list[int], total: float) -> None:
        v = np.where(x[ks] > 1e-9 * total, x[ks], 0.0)
        if v.sum() <= 0 and total > 0:                                      # una planta sin abrir no recibe nada
            v[min((n for n, k in enumerate(ks) if var[k][0] != "f_p"), key=lambda n: costo[ks[n]])] = total
        x[ks] = v * (total / v.sum()) if total > 0 else 0.0

    for (clase, i), ks in grupos.items():
        if clase == "f":
            m = masas[i]
            ajustar(ks, m.petreo_t if mina else m.petreo_t + m.acero_t + m.resto_t)
        elif clase == "r":
            ajustar(ks, masas[i].resto_t)
    for (clase, i), ks in grupos.items():                                   # el rechazo depende de lo que entró a la planta
        if clase == "g":
            entra = sum(x[k] for k, v in enumerate(var) if v[0] == "f_p" and v[2] == i)
            ajustar(ks, (1 - P[i].rendimiento) * entra)
    return x


def sensibilidad(req: EscombrosRequest) -> dict[str, dict]:
    escenarios = {"generacion_mas_20": ("generación de escombro +20 %", 1.2, 1.0),
                  "generacion_menos_20": ("generación de escombro −20 %", 0.8, 1.0),
                  "transporte_mas_20": ("costo de transporte +20 %", 1.0, 1.2)}
    out = {}
    for k, (desc, g, t) in escenarios.items():
        m = estimar(req, g)
        conv, mina = resolver_estrategia(req, m, False, t), resolver_estrategia(req, m, True, t)
        out[k] = {"descripcion": desc, "costo_convencional": conv.costo_total, "costo_mina_urbana": mina.costo_total,
                  "gana": _ganadora(conv, mina)}
    return out


def _ganadora(conv: ResultadoEstrategia, mina: ResultadoEstrategia) -> str | None:
    if conv.factible and mina.factible:
        return "mina urbana" if mina.costo_total < conv.costo_total else "convencional"
    return "mina urbana" if mina.factible else ("convencional" if conv.factible else None)
