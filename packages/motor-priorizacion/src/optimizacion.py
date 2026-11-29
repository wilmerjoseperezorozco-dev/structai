"""Priorización del mejoramiento de vivienda con presupuesto limitado (#378).

Problema (programación lineal entera):
    variables  x[g,o] ∈ {0, 1, …, n_g}: cuántas viviendas del grupo g reciben la opción o
    máximo     Σ x[g,o] · ocup_g · (r_g − r_go)                      riesgo reducido («ocupantes-riesgo»)
    sujeto a   Σ x[g,o] · c_go ≤ B                                    presupuesto
               Σ_o x[g,o] ≤ n_g                                        cada vivienda recibe a lo sumo una opción
               Σ_{g∈z} Σ_o x[g,o]·ocup_g·(r_g − r_go) ≥ α · Σ_{g∈z} n_g·ocup_g·r_g     equidad por zona z

Es la formulación de la literatura de carteras de reforzamiento (ver docs/investigacion/VIVIENDA_PRIORIZACION_2026-11.md §1).
Se resuelve con scipy.optimize.milp (HiGHS) con brecha de optimalidad 0, así que el resultado es el óptimo exacto.

El motor NO calcula el índice de riesgo: lo recibe y lo optimiza. Tampoco dice que una vivienda quede «segura».
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from .schemas import GrupoVivienda

ESCENARIOS_SENSIBILIDAD = {
    "elegidas_menos_efectivas_20": "las intervenciones elegidas reducen 20 % menos riesgo del declarado (las demás no cambian)",
    "costos_mas_20": "los costos de intervención suben 20 %",
}


# Tiempo máximo por resolución. Con carteras grandes HiGHS puede no demostrar el óptimo a tiempo: entonces se entrega la
# mejor solución encontrada con su brecha de optimalidad y una advertencia (nunca se presenta como exacta).
LIMITE_SEGUNDOS = 1.0


class SinSolucion(ValueError):
    """No existe asignación que cumpla las restricciones (p. ej. equidad imposible con ese presupuesto)."""


@dataclass
class Asignacion:
    grupo: str
    zona: str
    opcion: str
    viviendas: int
    costo: float
    riesgo_reducido: float
    eficiencia: float  # riesgo reducido por millón de pesos


@dataclass
class Solucion:
    asignaciones: list[Asignacion]
    costo_total: float
    riesgo_base_total: float
    riesgo_reducido_total: float
    por_zona: dict[str, dict] = field(default_factory=dict)
    exacta: bool = True
    brecha: float = 0.0


def _variables(grupos: list[GrupoVivienda], efectividad: dict[tuple[str, str], float], factor_costo: float):
    idx, costo, beneficio, cota = [], [], [], []
    for gi, g in enumerate(grupos):
        for oi, o in enumerate(g.opciones):
            idx.append((gi, oi))
            costo.append(o.costo_por_vivienda * factor_costo)
            beneficio.append(g.ocupantes_por_vivienda * (g.riesgo_base - o.riesgo_residual) * (efectividad[(g.id, o.nombre)] if (g.id, o.nombre) in efectividad else 1.0))
            cota.append(g.viviendas)
    return idx, np.array(costo, float), np.array(beneficio, float), np.array(cota, float)


def _heuristica(costo, beneficio, cota, grupo_de, A, lb, ub, presupuesto):
    """Relajación lineal redondeada hacia abajo y completada por eficiencia. Devuelve (x, cota_superior) o (None, cota).

    La relajación lineal da una COTA SUPERIOR del óptimo entero: la brecha que se reporta contra ella es honesta.
    """
    n = len(costo)
    lp = milp(-beneficio, integrality=np.zeros(n), bounds=Bounds(np.zeros(n), cota), constraints=LinearConstraint(A, lb, ub))
    if lp.status != 0 or lp.x is None:
        return None, None
    x = np.floor(lp.x + 1e-9)
    usadas = np.bincount(grupo_de, weights=x, minlength=grupo_de.max() + 1)
    restante = presupuesto - float(costo @ x)
    for k in np.argsort(-beneficio / costo, kind="stable"):
        m = min(cota[k] - usadas[grupo_de[k]], np.floor(restante / costo[k] + 1e-12))
        if m > 0:
            x[k] += m; usadas[grupo_de[k]] += m; restante -= m * costo[k]
    ax = A @ x
    if np.any(ax < np.asarray(lb) - 1e-6 * np.maximum(1.0, np.abs(lb))) or np.any(ax > np.asarray(ub) + 1e-6 * np.maximum(1.0, np.abs(ub))):
        return None, -lp.fun
    return x, -lp.fun


def resolver(grupos: list[GrupoVivienda], presupuesto: float, reduccion_minima_por_zona: float = 0.0,
             efectividad: dict[tuple[str, str], float] | None = None, factor_costo: float = 1.0, exacto: bool = True) -> Solucion:
    """`efectividad` escala la reducción de riesgo de opciones concretas (grupo, opción); se usa en la sensibilidad.

    Con `exacto` se busca el óptimo con brecha 0 durante LIMITE_SEGUNDOS. Si no se demuestra a tiempo (carteras grandes) o
    `exacto` es False, se usa la mejor entre la solución parcial del optimizador y la heurística de relajación lineal, y se
    reporta la brecha contra la cota de la relajación lineal.
    """
    idx, costo, beneficio, cota = _variables(grupos, efectividad or {}, factor_costo)
    n = len(idx)
    grupo_de = np.array([a for a, _ in idx])
    filas, lb, ub = [costo], [0.0], [presupuesto]
    for gi, g in enumerate(grupos):
        filas.append((grupo_de == gi).astype(float)); lb.append(0.0); ub.append(float(g.viviendas))
    zonas = sorted({g.zona for g in grupos})
    base_zona = {z: sum(g.viviendas * g.ocupantes_por_vivienda * g.riesgo_base for g in grupos if g.zona == z) for z in zonas}
    if reduccion_minima_por_zona > 0:
        for z in zonas:
            fila = np.array([beneficio[k] if grupos[a].zona == z else 0.0 for k, (a, _) in enumerate(idx)])
            filas.append(fila); lb.append(reduccion_minima_por_zona * base_zona[z]); ub.append(np.inf)
    A = np.vstack(filas)
    x, exacta, brecha, infactible = None, False, 0.0, False
    if exacto:
        r = milp(-beneficio, integrality=np.ones(n), bounds=Bounds(np.zeros(n), cota), constraints=LinearConstraint(A, lb, ub),
                 options={"mip_rel_gap": 0.0, "presolve": True, "time_limit": LIMITE_SEGUNDOS})
        if r.status == 0:
            x, exacta = r.x, True
        elif r.status == 2:  # el optimizador demostró que no hay solución
            infactible = True
        elif r.x is not None:
            x = r.x
    if not exacta and not infactible:
        xh, cota_sup = _heuristica(costo, beneficio, cota, grupo_de, A, lb, ub, presupuesto)
        infactible = cota_sup is None  # ni la relajación lineal tiene solución: no existe asignación entera
        if xh is not None and (x is None or beneficio @ xh > beneficio @ np.rint(x)):
            x = xh
        if x is not None and cota_sup:
            brecha = max(0.0, (cota_sup - float(beneficio @ np.rint(x))) / cota_sup)
    if x is None and not infactible:
        raise SinSolucion("la cartera es demasiado grande para encontrar una asignación que cumpla la equidad en el tiempo "
                          "límite; no significa que no exista: divida la cartera por zonas")
    if x is None:
        if reduccion_minima_por_zona > 0:
            raise SinSolucion(f"no hay forma de reducir al menos el {reduccion_minima_por_zona:.0%} del riesgo de cada zona "
                              f"con un presupuesto de {presupuesto:,.0f} COP: aumente el presupuesto, baje la reducción mínima "
                              f"o divida la cartera por zonas")
        raise SinSolucion("el optimizador no encontró solución: divida la cartera en partes más pequeñas")
    x = np.rint(x).astype(int)
    asignaciones = []
    for k, (gi, oi) in enumerate(idx):
        if x[k] > 0:
            g, o = grupos[gi], grupos[gi].opciones[oi]
            c, b = x[k] * costo[k], x[k] * beneficio[k]
            asignaciones.append(Asignacion(g.id, g.zona, o.nombre, int(x[k]), float(c), float(b), float(b / c * 1e6)))
    asignaciones.sort(key=lambda a: (-a.eficiencia, a.grupo, a.opcion))
    por_zona = {}
    for z in zonas:
        red = sum(a.riesgo_reducido for a in asignaciones if a.zona == z)
        por_zona[z] = {"riesgo_base": base_zona[z], "riesgo_reducido": red,
                       "fraccion_reducida": red / base_zona[z], "costo": sum(a.costo for a in asignaciones if a.zona == z)}
    return Solucion(asignaciones, float(sum(a.costo for a in asignaciones)), float(sum(base_zona.values())),
                    float(sum(a.riesgo_reducido for a in asignaciones)), por_zona, exacta=exacta, brecha=brecha)


def curva(grupos: list[GrupoVivienda], presupuesto: float, reduccion_minima_por_zona: float, puntos: int,
          exacto: bool = True) -> list[dict]:
    """Riesgo reducido óptimo para presupuestos de B/(p−1) hasta B. Un punto sin solución se marca factible=False."""
    salida = []
    for k in range(1, puntos):
        b = presupuesto * k / (puntos - 1)
        try:
            s = resolver(grupos, b, reduccion_minima_por_zona, exacto=exacto)
            salida.append({"presupuesto": b, "factible": True, "riesgo_reducido": s.riesgo_reducido_total, "costo": s.costo_total})
        except SinSolucion:
            salida.append({"presupuesto": b, "factible": False, "riesgo_reducido": None, "costo": None})
    return [{"presupuesto": 0.0, "factible": reduccion_minima_por_zona == 0, "riesgo_reducido": 0.0 if reduccion_minima_por_zona == 0 else None,
             "costo": 0.0 if reduccion_minima_por_zona == 0 else None}] + salida


def _conteos(s: Solucion) -> dict[tuple[str, str], int]:
    return {(a.grupo, a.opcion): a.viviendas for a in s.asignaciones}


def coincidencia(a: Solucion, b: Solucion) -> float:
    """Fracción de viviendas intervenidas en `a` que reciben la misma opción en `b` (1 = asignación idéntica)."""
    ca, cb = _conteos(a), _conteos(b)
    total = sum(ca.values())
    if total == 0:
        return 1.0 if not cb else 0.0
    # Una pareja (grupo, opción) que no aparece en `b` no tiene viviendas allí: no suma coincidencia.
    return sum(min(v, cb[k]) for k, v in ca.items() if k in cb) / total


def sensibilidad(grupos: list[GrupoVivienda], presupuesto: float, reduccion_minima_por_zona: float, base: Solucion) -> dict:
    """Con una cartera grande (base no exacta) los escenarios también se resuelven con la heurística, para acotar el tiempo."""
    elegidas = {k: 0.8 for k in _conteos(base)}
    factores = {"elegidas_menos_efectivas_20": (elegidas, 1.0), "costos_mas_20": (None, 1.2)}
    salida = {}
    for nombre, (fe, fc) in factores.items():
        try:
            s = resolver(grupos, presupuesto, reduccion_minima_por_zona, fe, fc, exacto=base.exacta)
            salida[nombre] = {"descripcion": ESCENARIOS_SENSIBILIDAD[nombre], "factible": True,
                              "riesgo_reducido": s.riesgo_reducido_total, "coincidencia_asignacion": coincidencia(base, s)}
        except SinSolucion:
            salida[nombre] = {"descripcion": ESCENARIOS_SENSIBILIDAD[nombre], "factible": False,
                              "riesgo_reducido": None, "coincidencia_asignacion": None}
    return salida
