"""Priorización del mejoramiento de vivienda con presupuesto limitado (#378, #394).

Problema (programación lineal entera), por grupo g de n_g viviendas con riesgo r_g:
    y[g,k] ∈ {0, 1}          el grupo recibe la obra de grupo k (estabilización, drenaje, muro…), con costo C_gk y factor f_k
    x[g,o,k] ∈ {0, …, n_g}   viviendas con la opción por vivienda o; k = 0 sin obra, k ≥ 1 dentro de un grupo con la obra k
    riesgo final             r_go · f_k para una vivienda con opción o y obra k; r_g · f_k sin opción (f_0 = 1)
    máximo                   Σ y·ocup·n·r·(1 − f_k)  +  Σ x[·,·,0]·ocup·(r − r_o)  +  Σ x[·,·,k]·ocup·f_k·(r − r_o)
    sujeto a                 Σ x·c_o + Σ y·C_k ≤ B                                  presupuesto
                             Σ_k y[g,k] ≤ 1                                         a lo sumo una obra por grupo
                             Σ_o x[g,o,0] ≤ n_g·(1 − Σ_k y[g,k])                    sin obra
                             Σ_o x[g,o,k] ≤ n_g·y[g,k]                              con la obra k
                             reducción de la zona z ≥ α · riesgo de la zona z       equidad por zona (opcional)

Es la formulación desagregada por obra: es exacta (cada vivienda recibe a lo sumo una opción) y su relajación lineal es
ajustada, así que la brecha que se reporta en carteras grandes es pequeña y honesta. Sin obras de grupo se reduce a la
mochila de la V1. Es la formulación de la literatura de carteras de reforzamiento (ver
docs/investigacion/VIVIENDA_PRIORIZACION_2026-11.md §1). Se resuelve con scipy.optimize.milp (HiGHS) con brecha de
optimalidad 0, así que el resultado es el óptimo exacto.

El motor NO calcula el índice de riesgo: lo recibe y lo optimiza. Tampoco dice que una vivienda quede «segura».
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_matrix

from .schemas import GrupoVivienda

ESCENARIOS_SENSIBILIDAD = {
    "elegidas_menos_efectivas_20": "las intervenciones elegidas reducen 20 % menos riesgo del declarado (las demás no cambian)",
    "costos_mas_20": "los costos de intervención suben 20 %",
}


# Tiempo máximo por resolución. Con carteras grandes HiGHS puede no demostrar el óptimo a tiempo: entonces se entrega la
# mejor solución encontrada con su brecha de optimalidad y una advertencia (nunca se presenta como exacta).
LIMITE_SEGUNDOS = 1.0
# HiGHS no siempre respeta el límite: con miles de variables su procesamiento inicial puede tardar 10–20 s. Por encima de
# este tamaño se va directo a la heurística, cuya brecha contra la relajación lineal se reporta (medido en #394).
MAX_VARIABLES_EXACTO = 1500


class SinSolucion(ValueError):
    """No existe asignación que cumpla las restricciones (p. ej. equidad imposible con ese presupuesto)."""
    estado = "inviable"


class NoDeterminada(SinSolucion):
    """No se encontró una asignación, pero tampoco se demostró que no exista (#733)."""
    estado = "no_determinado"


@dataclass
class Asignacion:
    grupo: str
    zona: str
    opcion: str
    viviendas: int
    costo: float
    riesgo_reducido: float
    eficiencia: float  # riesgo reducido por millón de pesos
    tipo: str = "vivienda"  # «vivienda»: opción por vivienda; «grupo»: obra que cubre todas las viviendas del grupo


@dataclass
class Solucion:
    asignaciones: list[Asignacion]
    costo_total: float
    riesgo_base_total: float
    riesgo_reducido_total: float
    por_zona: dict[str, dict] = field(default_factory=dict)
    exacta: bool = True
    brecha: float = 0.0


@dataclass
class _Modelo:
    """Variables ('x', (g, o, k)) con k = 0 sin obra y k = 1… la obra k−1 de la lista; ('y', (g, k))."""
    tipo: list[str]
    ref: list[tuple]
    costo: np.ndarray
    beneficio: np.ndarray
    cota: np.ndarray
    A: csr_matrix
    lb: list[float]
    ub: list[float]


def _efect(efectividad: dict, gid: str, nombre: str) -> float:
    return efectividad[(gid, nombre)] if (gid, nombre) in efectividad else 1.0


def _modelo(grupos: list[GrupoVivienda], presupuesto: float, alfa: float, efectividad: dict, factor_costo: float):
    tipo, ref, costo, benef, cota = [], [], [], [], []
    for gi, g in enumerate(grupos):
        # Fracción del riesgo que deja cada rama: 1 sin obra; con la obra k, 1 − e_k·(1 − f_k).
        ramas = [1.0] + [1 - _efect(efectividad, g.id, k.nombre) * (1 - k.factor_riesgo) for k in g.obras_grupo]
        for oi, o in enumerate(g.opciones):
            eo = _efect(efectividad, g.id, o.nombre)
            for ki, queda in enumerate(ramas):
                tipo.append("x"); ref.append((gi, oi, ki)); costo.append(o.costo_total_por_vivienda * factor_costo); cota.append(g.viviendas)
                benef.append(g.ocupantes_por_vivienda * eo * (g.riesgo_base - o.riesgo_residual) * queda)
        for ki, k in enumerate(g.obras_grupo, start=1):
            tipo.append("y"); ref.append((gi, ki)); costo.append(k.costo_total * factor_costo); cota.append(1)
            benef.append(g.ocupantes_por_vivienda * _efect(efectividad, g.id, k.nombre) * (1 - k.factor_riesgo) * g.riesgo_base * g.viviendas)
    n = len(tipo)
    pos = {(t, r): i for i, (t, r) in enumerate(zip(tipo, ref))}
    fil, col, val, lb, ub = [], [], [], [], []

    def fila(coefs, lo, hi):
        k = len(lb)
        for j, a in coefs:
            if a != 0.0:
                fil.append(k); col.append(j); val.append(a)
        lb.append(lo); ub.append(hi)

    fila(enumerate(costo), 0.0, presupuesto)
    for gi, g in enumerate(grupos):
        nk = len(g.obras_grupo)
        ys = [pos[("y", (gi, ki))] for ki in range(1, nk + 1)]
        # Sin obra: Σ_o x[g,o,0] + n·Σ y ≤ n.   Con la obra k: Σ_o x[g,o,k] − n·y_k ≤ 0.
        fila([(pos[("x", (gi, oi, 0))], 1.0) for oi in range(len(g.opciones))] + [(j, float(g.viviendas)) for j in ys],
             0.0, float(g.viviendas))
        for ki, j in enumerate(ys, start=1):
            fila([(pos[("x", (gi, oi, ki))], 1.0) for oi in range(len(g.opciones))] + [(j, -float(g.viviendas))], -np.inf, 0.0)
        if nk:
            fila([(j, 1.0) for j in ys], 0.0, 1.0)
    zonas = sorted({g.zona for g in grupos})
    base_zona = {z: sum(g.viviendas * g.ocupantes_por_vivienda * g.riesgo_base for g in grupos if g.zona == z) for z in zonas}
    if alfa > 0:
        for z in zonas:
            # #733: en fracción del riesgo de la zona. En unidades de riesgo, con índices pequeños (1e-6) la tolerancia del optimizador
            # daba por cumplida una equidad del 100 % sin intervenir nada.
            if base_zona[z] > 0:
                fila([(i, benef[i] / base_zona[z]) for i, r in enumerate(ref) if grupos[r[0]].zona == z], alfa, np.inf)
    A = csr_matrix((val, (fil, col)), shape=(len(lb), n))
    return _Modelo(tipo, ref, np.array(costo, float), np.array(benef, float), np.array(cota, float), A, lb, ub), zonas, base_zona


def _factible(m: _Modelo, v: np.ndarray) -> bool:
    ax = m.A @ v
    lb, ub = np.asarray(m.lb, float), np.asarray(m.ub, float)
    tol_l = 1e-6 * np.maximum(1.0, np.abs(np.where(np.isfinite(lb), lb, 0.0)))
    tol_u = 1e-6 * np.maximum(1.0, np.abs(np.where(np.isfinite(ub), ub, 0.0)))
    # #749: la fila 0 es el presupuesto en pesos; con la tolerancia relativa se admitían hasta 100 millones de más en 1e14 COP.
    # Solo se tolera el redondeo de la suma en coma flotante.
    tol_u[0] = max(0.01, 1e-12 * abs(ub[0]))
    return bool(np.all(ax >= lb - tol_l) and np.all(ax <= ub + tol_u))


def _escala(m: _Modelo) -> float:
    """El objetivo se resuelve normalizado: la brecha absoluta de HiGHS (1e-6) no depende así de la unidad del riesgo (#733)."""
    s = float(m.beneficio.max(initial=0.0))
    return s if s > 0 else 1.0


def _heuristica(m: _Modelo, grupos: list[GrupoVivienda], presupuesto: float):
    """Relajación lineal redondeada hacia abajo y completada por eficiencia. Devuelve (v, cota_superior) o (None, cota).

    La relajación lineal da una COTA SUPERIOR del óptimo entero: la brecha que se reporta contra ella es honesta.
    Después de redondear se completan obras de grupo en grupos todavía sin intervenir y luego opciones por vivienda,
    siempre por riesgo reducido por peso y en la rama que corresponde (sin obra o con la obra elegida).
    """
    n, esc = len(m.tipo), _escala(m)
    lp = milp(-m.beneficio / esc, integrality=np.zeros(n), bounds=Bounds(np.zeros(n), m.cota),
              constraints=LinearConstraint(m.A, m.lb, m.ub))
    if lp.status == 2:                                           # demostrado: ni la relajación lineal tiene solución
        return None, None
    if lp.status != 0 or lp.x is None:                           # #733: fallo del optimizador, que no demuestra inviabilidad
        return None, float(m.beneficio @ m.cota)                 # cota superior trivial: todo intervenido
    v = np.floor(lp.x + 1e-9)
    obra: dict[int, int] = {}  # grupo → rama de la obra elegida (sin entrada = sin obra)

    def rama(gi: int) -> int:
        return obra[gi] if gi in obra else 0

    for i, (t, r) in enumerate(zip(m.tipo, m.ref)):
        if t == "y" and v[i] > 0.5:
            obra[r[0]] = r[1]
    usadas: defaultdict[int, float] = defaultdict(float)
    for i, (t, r) in enumerate(zip(m.tipo, m.ref)):
        if t == "x":
            if r[2] != rama(r[0]):  # rama que quedó sin obra al redondear: esas viviendas se liberan
                v[i] = 0.0
            usadas[r[0]] += v[i]
    restante = presupuesto - float(m.costo @ v)
    for i in sorted((i for i, t in enumerate(m.tipo) if t == "y"), key=lambda i: -m.beneficio[i] / m.costo[i]):
        gi, ki = m.ref[i]
        if gi not in obra and usadas[gi] == 0 and m.costo[i] <= restante:
            v[i] = 1.0; obra[gi] = ki; restante -= m.costo[i]
    xs = [i for i, (t, r) in enumerate(zip(m.tipo, m.ref)) if t == "x" and r[2] == rama(r[0])]
    for i in sorted(xs, key=lambda i: -m.beneficio[i] / m.costo[i]):
        gi = m.ref[i][0]
        k = min(grupos[gi].viviendas - usadas[gi], np.floor(restante / m.costo[i] + 1e-12))
        if k > 0:
            v[i] += k; usadas[gi] += k; restante -= k * m.costo[i]
    if not _factible(m, v):
        return None, -lp.fun * esc
    return v, -lp.fun * esc


def resolver(grupos: list[GrupoVivienda], presupuesto: float, reduccion_minima_por_zona: float = 0.0,
             efectividad: dict[tuple[str, str], float] | None = None, factor_costo: float = 1.0, exacto: bool = True) -> Solucion:
    """`efectividad` escala la reducción de riesgo de opciones u obras concretas (grupo, nombre); se usa en la sensibilidad.

    Con `exacto` se busca el óptimo con brecha 0 durante LIMITE_SEGUNDOS. Si no se demuestra a tiempo (carteras grandes) o
    `exacto` es False, se usa la mejor entre la solución parcial del optimizador y la heurística de relajación lineal, y se
    reporta la brecha contra la cota de la relajación lineal.
    """
    m, zonas, base_zona = _modelo(grupos, presupuesto, reduccion_minima_por_zona, efectividad or {}, factor_costo)
    n = len(m.tipo)
    v, exacta, brecha, infactible = None, False, 0.0, False
    if exacto and n <= MAX_VARIABLES_EXACTO:
        r = milp(-m.beneficio / _escala(m), integrality=np.ones(n), bounds=Bounds(np.zeros(n), m.cota),
                 constraints=LinearConstraint(m.A, m.lb, m.ub),
                 options={"mip_rel_gap": 0.0, "presolve": True, "time_limit": LIMITE_SEGUNDOS})
        if r.status == 0 and _factible(m, np.rint(r.x)):
            v, exacta = np.rint(r.x), True
        elif r.status == 2:  # el optimizador demostró que no hay solución
            infactible = True
        elif r.x is not None and _factible(m, np.rint(r.x)):
            v = np.rint(r.x)
    if not exacta and not infactible:
        vh, cota_sup = _heuristica(m, grupos, presupuesto)
        infactible = cota_sup is None  # ni la relajación lineal tiene solución: no existe asignación entera
        if vh is not None and (v is None or m.beneficio @ vh > m.beneficio @ v):
            v = vh
        if v is not None and cota_sup:
            brecha = max(0.0, (cota_sup - float(m.beneficio @ v)) / cota_sup)
    if v is None and not infactible:
        raise NoDeterminada("la cartera es demasiado grande para encontrar una asignación que cumpla la equidad en el tiempo "
                          "límite; no significa que no exista: divida la cartera por zonas")
    if v is None:
        if reduccion_minima_por_zona > 0:
            raise SinSolucion(f"no hay forma de reducir al menos el {reduccion_minima_por_zona:.0%} del riesgo de cada zona "
                              f"con un presupuesto de {presupuesto:,.0f} COP: aumente el presupuesto, baje la reducción mínima "
                              f"o divida la cartera por zonas")
        raise SinSolucion("el optimizador no encontró solución: divida la cartera en partes más pequeñas")
    # Una asignación por (grupo, opción), sumando sus ramas. La obra se lleva su efecto sobre todas las viviendas del grupo;
    # cada opción, lo que agrega encima de la obra.
    acum: dict[tuple[int, int], list[float]] = {}
    asignaciones = []
    for i, (t, r) in enumerate(zip(m.tipo, m.ref)):
        if v[i] < 0.5:
            continue
        if t == "x":
            a = acum.setdefault((r[0], r[1]), [0.0, 0.0, 0.0])
            a[0] += v[i]; a[1] += v[i] * m.costo[i]; a[2] += v[i] * m.beneficio[i]
        else:
            g, k = grupos[r[0]], grupos[r[0]].obras_grupo[r[1] - 1]
            c, b = float(m.costo[i]), float(m.beneficio[i])
            asignaciones.append(Asignacion(g.id, g.zona, k.nombre, g.viviendas, c, b, b / c * 1e6, tipo="grupo"))
    for (gi, oi), (x, c, b) in acum.items():
        g = grupos[gi]
        asignaciones.append(Asignacion(g.id, g.zona, g.opciones[oi].nombre, int(round(x)), float(c), float(b), float(b / c * 1e6)))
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
    """Riesgo reducido para presupuestos de B/(p−1) hasta B. Cada punto dice si es el óptimo demostrado (`exacta`) o cuánto puede
    quedar por debajo (`brecha`, #559). Un punto sin solución lleva factible=False, y su
    `estado` dice si se demostró que no hay («inviable») o si solo no se encontró («no_determinado»)."""
    salida = []
    for k in range(1, puntos):
        b = presupuesto * k / (puntos - 1)
        try:
            s = resolver(grupos, b, reduccion_minima_por_zona, exacto=exacto)
            salida.append({"presupuesto": b, "factible": True, "estado": "factible", "riesgo_reducido": s.riesgo_reducido_total, "costo": s.costo_total,
                           "exacta": s.exacta, "brecha": s.brecha})
        except SinSolucion as e:
            salida.append({"presupuesto": b, "factible": False, "estado": e.estado, "riesgo_reducido": None, "costo": None,
                           "exacta": None, "brecha": None})
    return [{"presupuesto": 0.0, "factible": reduccion_minima_por_zona == 0,
             "estado": "factible" if reduccion_minima_por_zona == 0 else "inviable", "riesgo_reducido": 0.0 if reduccion_minima_por_zona == 0 else None,
             "costo": 0.0 if reduccion_minima_por_zona == 0 else None, "exacta": True if reduccion_minima_por_zona == 0 else None,
             "brecha": 0.0 if reduccion_minima_por_zona == 0 else None}] + salida


def _conteos(s: Solucion) -> dict[tuple[str, str], int]:
    return {(a.grupo, a.opcion): a.viviendas for a in s.asignaciones}


_SIN = ("", "")                                             # (obra, opción): la vivienda no recibe nada


def _estados(grupos: list[GrupoVivienda], s: Solucion) -> dict[str, dict[tuple[str, str], int]]:
    """grupo → {(obra del grupo, opción por vivienda): viviendas}. Cada vivienda cuenta una sola vez (#701)."""
    obra = {x.grupo: x.opcion for x in s.asignaciones if x.tipo == "grupo"}
    salida = {}
    for g in grupos:
        k = obra[g.id] if g.id in obra else ""
        e = {(k, x.opcion): x.viviendas for x in s.asignaciones if x.grupo == g.id and x.tipo != "grupo" and x.viviendas > 0}
        resto = g.viviendas - sum(e.values())
        if resto > 0:
            e[(k, "")] = resto
        salida[g.id] = e
    return salida


def coincidencia(grupos: list[GrupoVivienda], a: Solucion, b: Solucion) -> float:
    """De las viviendas que `a` o `b` intervienen, fracción que recibe lo mismo en las dos (#701): 1 = asignación idéntica,
    0 = ninguna coincide. Es simétrica. «Lo mismo» es la pareja (obra del grupo, opción por vivienda). Las viviendas que
    ninguna de las dos interviene no cuentan: en una cartera grande con poco presupuesto taparían un cambio total."""
    ea, eb = _estados(grupos, a), _estados(grupos, b)
    iguales = total = 0
    for g in grupos:
        comunes = {k: min(ea[g.id][k], eb[g.id][k]) for k in ea[g.id].keys() & eb[g.id].keys()}
        ninguna = comunes.pop(_SIN) if _SIN in comunes else 0
        iguales += sum(comunes.values())
        total += g.viviendas - ninguna
    return iguales / total if total else 1.0


def sensibilidad(grupos: list[GrupoVivienda], presupuesto: float, reduccion_minima_por_zona: float, base: Solucion,
                 exacto: bool | None = None) -> dict:
    """Con una cartera grande (base no exacta) los escenarios también se resuelven con la heurística, para acotar el tiempo."""
    exacto = base.exacta if exacto is None else exacto
    elegidas = {k: 0.8 for k in _conteos(base)}
    factores = {"elegidas_menos_efectivas_20": (elegidas, 1.0), "costos_mas_20": (None, 1.2)}
    salida = {}
    for nombre, (fe, fc) in factores.items():
        try:
            s = resolver(grupos, presupuesto, reduccion_minima_por_zona, fe, fc, exacto=exacto)
            salida[nombre] = {"descripcion": ESCENARIOS_SENSIBILIDAD[nombre], "factible": True, "estado": "factible",
                              "riesgo_reducido": s.riesgo_reducido_total, "coincidencia_asignacion": coincidencia(grupos, base, s),
                              "exacta": s.exacta, "brecha": s.brecha}
        except SinSolucion as e:
            salida[nombre] = {"descripcion": ESCENARIOS_SENSIBILIDAD[nombre], "factible": False, "estado": e.estado,
                              "riesgo_reducido": None, "coincidencia_asignacion": None, "exacta": None, "brecha": None}
    return salida
