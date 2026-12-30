"""Cálculo hidráulico de la red de rociadores (#336 F5).

Física (no normativa):
  - Hazen-Williams en SI: h_f [m] = 10,67 · L · Q^1,852 / (C^1,852 · d^4,871), con Q en m³/s y d interior en m.
  - Presión estática: ΔP = γ · Δz, con γ = 9,81 kPa/m (agua; dato declarable).
  - Rociador: Q = K · √P, con K en L/(min·√bar) y P en bar. Internamente P está en kPa (1 bar = 100 kPa).
Datos del proyecto, sin valores por defecto:
  - K, presión mínima y caudal mínimo por rociador (de la densidad × área de cobertura de la norma aplicable);
  - C y diámetro interior de cada tubería;
  - longitudes equivalentes de accesorios por (tipo, diámetro nominal);
  - caudal de mangueras que se suma en la alimentación;
  - qué rociadores operan (el área de diseño que eligió el diseñador).

Método: la red de F4 es un árbol, así que el caudal de cada tramo es la suma exacta de lo que descargan los rociadores
aguas abajo. Las descargas dependen de la presión y se resuelven por Newton con jacobiano analítico sobre las
presiones de los rociadores que operan, con búsqueda lineal (J = I + A·diag(dh/dQ)·Aᵀ·diag(dQ/dP), donde A es la
incidencia rociador–tramo). La iteración de punto fijo no convergía y se descartó. La presión de alimentación también es incógnita:
el rociador gobernante queda fijado en su requisito max(P_min, (q_min/K)²). Si al resolver otro rociador queda por
debajo, ese pasa a gobernar y se resuelve de nuevo.
Accesorios: un cambio de dirección en un nodo de paso es un "codo90". Un ramal que sale girando de un nodo con 3 o
más tramos es una "te_lateral". El tramo recto que atraviesa una te no suma longitud equivalente. La longitud
equivalente se suma al tramo aguas abajo, con su diámetro.
Lo que v1 NO hace: seleccionar automáticamente el área de diseño más remota, redes en anillo o malla, ni el
equilibrio por ramales con factor K equivalente (no hace falta: la solución es exacta sobre el árbol).
"""
from __future__ import annotations

import math
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Union

import numpy as np

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)
from contrato_motor import hazen_williams as _hw  # noqa: E402

GAMMA_AGUA_KPA_M = 9.81
P_REQ_MAX_KPA = 10_000.0      # 100 bar: cota de cordura de la entrada, no un límite de norma


def _finito_positivo(nombre: str, v, *, cero: bool = False) -> float:
    """#711: NaN e infinito no satisfacen `<= 0`, así que pasaban la validación y un diámetro o C infinito anulaba
    la pérdida por fricción (no conservador). Se exige un número finito y > 0 (o ≥ 0 si `cero`)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 or (v == 0 and not cero):
        raise ValueError(f"{nombre} debe ser finito y {'≥' if cero else '>'} 0; se recibió {v!r}")
    return float(v)


@dataclass(frozen=True)
class Tuberia:
    dn: str                     # designación nominal (p. ej. "1in", "DN25"), clave de la tabla de accesorios
    d_int_m: float
    c_hw: float                 # coeficiente de Hazen-Williams declarado

    def __post_init__(self):
        _finito_positivo(f"diámetro interior de {self.dn}", self.d_int_m)
        _finito_positivo(f"C de Hazen-Williams de {self.dn}", self.c_hw)


@dataclass(frozen=True)
class Demanda:
    k_lpm_bar05: float          # factor K del rociador, L/(min·√bar)
    p_min_kpa: float            # presión mínima en el rociador
    q_min_lpm: float            # caudal mínimo por rociador (densidad × área de cobertura); 0 si no aplica
    q_mangueras_lpm: float      # caudal de mangueras sumado en la alimentación
    fuente: str

    def __post_init__(self):
        if not self.fuente.strip():
            raise ValueError("declare la fuente de la demanda (norma, edición, numeral)")
        _finito_positivo("factor K", self.k_lpm_bar05)
        _finito_positivo("presión mínima del rociador", self.p_min_kpa)
        _finito_positivo("caudal mínimo por rociador", self.q_min_lpm, cero=True)
        _finito_positivo("caudal de mangueras", self.q_mangueras_lpm, cero=True)

    @property
    def p_requerida_kpa(self) -> float:
        r = self.q_min_lpm / self.k_lpm_bar05
        # #336: con K ≈ 0 el cuadrado desborda (OverflowError) y la red «pedía» presiones sin sentido
        if not r <= math.sqrt(P_REQ_MAX_KPA / 100.0):
            raise ValueError(f"con K = {self.k_lpm_bar05:g} L/(min·√bar) y q_min = {self.q_min_lpm:g} L/min el rociador necesitaría más de "
                             f"{P_REQ_MAX_KPA:g} kPa: revise K y q_min")
        return max(self.p_min_kpa, 100.0 * r ** 2)

    def caudal_lpm(self, p_kpa: float) -> float:
        return self.k_lpm_bar05 * math.sqrt(max(p_kpa, 0.0) / 100.0)


def perdida_hw_kpa(q_lpm: float, d_m: float, c: float, largo_m: float, gamma: float = GAMMA_AGUA_KPA_M) -> float:
    q = abs(q_lpm) / 60000.0
    return gamma * _hw.perdida_m(q, largo_m, c, d_m)


@dataclass
class TramoH:
    a: tuple                    # nodo aguas arriba
    b: tuple                    # nodo aguas abajo
    tuberia: Tuberia
    largo_m: float
    accesorios: list = field(default_factory=list)
    largo_eq_m: float = 0.0
    q_lpm: float = 0.0
    v_m_s: float = 0.0
    dp_friccion_kpa: float = 0.0


@dataclass
class Resultado:
    p_alimentacion_kpa: float
    q_rociadores_lpm: float
    q_total_lpm: float                  # con mangueras
    rociadores: list                    # [(punto, P kPa, Q L/min)]
    tramos: list                        # [TramoH]
    gobernante: tuple
    iteraciones: int
    gamma_kpa_m: float = GAMMA_AGUA_KPA_M

    @property
    def v_max_m_s(self) -> float:
        return max(t.v_m_s for t in self.tramos)

    @property
    def nodo_p_min(self) -> tuple:
        """(nodo, kPa manométricos) de la presión más baja de TODA la red, no solo de los rociadores (#336: una cumbre
        intermedia podía quedar bajo cero sin que nada lo dijera)."""
        return min(presiones(self).items(), key=lambda x: x[1])


def presiones(res: "Resultado") -> dict:
    """Presión manométrica en cada nodo, recalculada con la energía de cada tramo desde la alimentación."""
    p = {res.tramos[0].a: res.p_alimentacion_kpa}
    for t in res.tramos:
        p[t.b] = p[t.a] - perdida_hw_kpa(t.q_lpm, t.tuberia.d_int_m, t.tuberia.c_hw, t.largo_m + t.largo_eq_m, res.gamma_kpa_m) \
                 - res.gamma_kpa_m * (t.b[2] - t.a[2])
    return p


_SEN_MIN_GIRO = math.sin(math.radians(1.0))      # hasta 1° de desvío se trata como dibujo, no como accesorio


def _gira(pa: tuple, a: tuple, b: tuple) -> bool:
    """True si el agua gira 90° en `a`; False si sigue recto. #336: antes cualquier cambio de signo (5,7° o 45°) recibía la longitud
    equivalente de un codo de 90°. Solo hay longitudes de codo90 y te_lateral, así que otro ángulo se rechaza en vez de adivinarse."""
    u, w = [x - y for x, y in zip(a, pa)], [x - y for x, y in zip(b, a)]
    cos = sum(x * y for x, y in zip(u, w)) / (math.hypot(*u) * math.hypot(*w))
    if cos >= math.cos(math.radians(1.0)):
        return False
    if abs(cos) > _SEN_MIN_GIRO:
        raise ValueError(f"giro de {math.degrees(math.acos(max(-1.0, min(1.0, cos)))):.1f}° en {a}: el cálculo solo admite tramos rectos o "
                         "giros de 90° (codo90, te_lateral); no hay longitud equivalente declarada para otro ángulo")
    return True


def _orientar(tramos: list, raiz: tuple) -> tuple[list, dict]:
    """Ordena los tramos desde la raíz (BFS): devuelve [(a, b)] con a aguas arriba y el padre de cada nodo."""
    ady: dict = {}
    for p, q in tramos:
        ady.setdefault(p, []).append(q)
        ady.setdefault(q, []).append(p)
    if raiz not in ady:
        raise ValueError("la alimentación no está en la red")
    orden, padre, cola = [], {raiz: None}, [raiz]
    while cola:
        n = cola.pop(0)
        for v in ady[n]:
            if v not in padre:
                padre[v] = n
                orden.append((n, v))
                cola.append(v)
    if len(orden) != len(tramos):
        raise ValueError("la red no es un árbol conexo desde la alimentación")
    return orden, ady


def calcular(tramos: list, alimentacion: tuple, operan: list, demanda: Demanda,
             tuberias: Union[Tuberia, dict], long_equivalente: dict,
             gamma: float = GAMMA_AGUA_KPA_M, tol_kpa: float = 1e-6, max_iter: int = 100) -> Resultado:
    """tramos: [(p, q)] de Red.tramos(). operan: rociadores del área de diseño (puntos que son nodos de la red).
    tuberias: una Tuberia para toda la red o un dict {frozenset((p, q)): Tuberia}.
    long_equivalente: {(tipo, dn): m}, con tipo "codo90" o "te_lateral"; si falta una entrada que se necesita, error."""
    _finito_positivo("gamma", gamma)
    _finito_positivo("tolerancia", tol_kpa)
    if isinstance(max_iter, bool) or not isinstance(max_iter, int) or max_iter < 1:
        raise ValueError(f"max_iter debe ser un entero ≥ 1; se recibió {max_iter!r}")
    for (acc, dn), le in long_equivalente.items():
        _finito_positivo(f"longitud equivalente de {acc} en {dn}", le, cero=True)
    for p, q in tramos:
        for c in (*p, *q):
            if isinstance(c, bool) or not isinstance(c, (int, float)) or not math.isfinite(c):
                raise ValueError(f"coordenada no finita en el tramo {p}–{q}")
    if len(operan) != len(set(operan)):
        raise ValueError("operan contiene puntos de rociador duplicados")
    orden, ady = _orientar(tramos, alimentacion)
    padre = {b: a for a, b in orden}
    ops = set(operan)
    if any(math.dist(a, b) <= 0 for a, b in orden):
        raise ValueError("hay un tramo de longitud cero")
    faltan = [p for p in ops if p not in padre]
    if faltan:
        raise ValueError(f"rociadores que no son nodos de la red: {faltan[:3]}")
    th: list[TramoH] = []
    for a, b in orden:
        tub = tuberias if isinstance(tuberias, Tuberia) else tuberias[frozenset((a, b))]
        t = TramoH(a, b, tub, math.dist(a, b))
        pa = padre.get(a)
        if pa is not None and _gira(pa, a, b):
            t.accesorios.append("codo90" if len(ady[a]) == 2 else "te_lateral")
        for acc in t.accesorios:
            if (acc, tub.dn) not in long_equivalente:
                raise ValueError(f"falta la longitud equivalente de {acc} en {tub.dn}")
            t.largo_eq_m += long_equivalente[(acc, tub.dn)]
        th.append(t)
    hijos: dict = {}
    for t in th:
        hijos.setdefault(t.a, []).append(t)

    lista_ops = list(dict.fromkeys(operan))
    idx_tramo = {t.b: k for k, t in enumerate(th)}             # tramo que llega a cada nodo
    caminos = []
    for n in lista_ops:                                         # tramos entre la alimentación y cada rociador
        c, x = [], n
        while x != alimentacion:
            c.append(idx_tramo[x])
            x = th[idx_tramo[x]].a
        caminos.append(set(c))
    comun = [[sorted(ci & cj) for cj in caminos] for ci in caminos]

    def bajar(p0: float, q_roc: dict) -> dict:
        q_sal = {n: (q_roc[n] if n in q_roc else 0.0) for n in ady}   # nodo sin rociador: no extrae caudal
        for t in reversed(th):                                 # caudales: de las hojas hacia la raíz (exacto en árbol)
            t.q_lpm = q_sal[t.b] + sum(x.q_lpm for x in hijos.get(t.b, ()))
        p = {alimentacion: p0}
        for t in th:                                           # presiones: de la raíz hacia las hojas
            t.dp_friccion_kpa = perdida_hw_kpa(t.q_lpm, t.tuberia.d_int_m, t.tuberia.c_hw, t.largo_m + t.largo_eq_m, gamma)
            p[t.b] = p[t.a] - t.dp_friccion_kpa - gamma * (t.b[2] - t.a[2])
        return p

    A = np.zeros((len(lista_ops), len(th)))                    # incidencia rociador–tramo de su camino
    for i, c in enumerate(caminos):
        A[i, list(c)] = 1.0
    preq = demanda.p_requerida_kpa
    m = len(lista_ops)

    def residuo(x, g):
        P, p0 = x[:m], x[m]
        p = bajar(p0, {n: demanda.caudal_lpm(Pi) for n, Pi in zip(lista_ops, P)})
        F = np.array([Pi - p[n] for n, Pi in zip(lista_ops, P)] + [P[g] - preq])
        return F, p

    def resolver(g: int, x):
        """Newton sobre (P de los rociadores que operan, P de alimentación) con el rociador g fijado en su requisito."""
        F, p = residuo(x, g)
        for it in range(1, max_iter + 1):
            nF = float(np.max(np.abs(F)))
            if nF < tol_kpa:
                return x, p, it
            dh = np.array([_hw.N_CAUDAL * t.dp_friccion_kpa / t.q_lpm if t.q_lpm > 0 else 0.0 for t in th])
            dq = np.array([demanda.k_lpm_bar05 / (200.0 * math.sqrt(Pj / 100.0)) if Pj > 1e-9 else 0.0 for Pj in x[:m]])
            J = np.zeros((m + 1, m + 1))
            J[:m, :m] = np.eye(m) + (A * dh) @ A.T * dq
            J[:m, m] = -1.0
            J[m, g] = 1.0
            paso = np.linalg.solve(J, -F)
            a = 1.0
            while True:                                        # búsqueda lineal: el residuo debe bajar
                xn = x + a * paso
                Fn, pn = residuo(xn, g)
                if float(np.max(np.abs(Fn))) < nF or a < 1e-6:
                    break
                a *= 0.5
            x, F, p = xn, Fn, pn
        raise RuntimeError(f"el cálculo hidráulico no convergió en {max_iter} iteraciones")

    # Rociador gobernante inicial: el de camino más largo. Si al resolver otro queda por debajo, gobierna ese.
    largo_camino = [sum(th[k].largo_m + th[k].largo_eq_m for k in c) for c in caminos]
    g = int(np.argmax(largo_camino))
    x = np.full(m + 1, preq)
    it_total = 0
    for _ in range(m + 1):
        x, p, it = resolver(g, x)
        it_total += it
        k = int(np.argmin(x[:m]))
        if x[k] >= preq - tol_kpa:
            break
        g = k
    else:
        raise RuntimeError("no se encontró el rociador gobernante")
    hi, it = float(x[m]), it_total
    for t in th:
        t.v_m_s = (t.q_lpm / 60000.0) / (math.pi * t.tuberia.d_int_m ** 2 / 4)
    roc = [(n, p[n], demanda.caudal_lpm(p[n])) for n in operan]
    q_roc = sum(r[2] for r in roc)
    gob = min(roc, key=lambda r: r[1])[0]
    return Resultado(hi, q_roc, q_roc + demanda.q_mangueras_lpm, roc, th, gob, it, gamma)


def verificar(res: Resultado, demanda: Demanda, v_max_m_s: Optional[float] = None, tol: float = 1e-3) -> list[str]:
    """Revisión independiente: requisito en cada rociador, balance de caudal en cada nodo, energía tramo a tramo y,
    si se declara, la velocidad máxima."""
    err = []
    # #336: con NaN toda comparación es falsa y la verificación «pasaba»: primero se exige que todo sea finito
    numeros = [res.p_alimentacion_kpa, res.q_rociadores_lpm, res.q_total_lpm, res.gamma_kpa_m,
               *(x for _, P, Q in res.rociadores for x in (P, Q)),
               *(x for t in res.tramos for x in (t.q_lpm, t.v_m_s, t.largo_m, t.largo_eq_m, t.dp_friccion_kpa))]
    if not all(math.isfinite(x) for x in numeros):
        return ["la salida contiene valores no finitos: no se puede verificar"]
    nodos_rociadores = [n for n, _, _ in res.rociadores]
    if len(nodos_rociadores) != len(set(nodos_rociadores)):
        err.append("la salida contiene puntos de rociador duplicados")
    caudal_rociadores_salida = sum(Q for _, _, Q in res.rociadores)
    if abs(res.q_rociadores_lpm - caudal_rociadores_salida) > tol:
        err.append(
            f"caudal de rociadores no concilia: declarado {res.q_rociadores_lpm:.6g} L/min, "
            f"suma de puntos {caudal_rociadores_salida:.6g} L/min"
        )
    pres = {n: P for n, P, _ in res.rociadores}
    for n, P, Q in res.rociadores:
        if P < demanda.p_requerida_kpa - tol:
            err.append(f"rociador {n}: {P:.2f} kPa < requerida {demanda.p_requerida_kpa:.2f}")
        if abs(Q - demanda.caudal_lpm(P)) > tol:              # #336: sin esto, una salida con caudal cero pasaba
            err.append(f"rociador {n}: Q = {Q:.4g} L/min no es K·√P = {demanda.caudal_lpm(P):.4g}")
    if abs(res.q_total_lpm - res.q_rociadores_lpm - demanda.q_mangueras_lpm) > tol:
        err.append("el caudal total no es rociadores + mangueras")
    sale: dict = defaultdict(float)
    entra: dict = {}
    for t in res.tramos:
        sale[t.a] += t.q_lpm
        entra[t.b] = t.q_lpm
    qroc = defaultdict(float, {n: Q for n, _, Q in res.rociadores})
    for n, qin in entra.items():
        if abs(qin - sale[n] - qroc[n]) > tol:
            err.append(f"balance de caudal no cierra en {n}")
    p = presiones(res)
    for n, P in pres.items():
        if abs(p[n] - P) > 1e-2:
            err.append(f"energía no cierra en {n}: {p[n]:.3f} vs {P:.3f}")
    for t in res.tramos:                                       # #336: la velocidad se recalcula, no se cree la guardada
        v = t.q_lpm / 60000.0 / (math.pi * t.tuberia.d_int_m ** 2 / 4)
        if abs(v - t.v_m_s) > tol:
            err.append(f"v declarada {t.v_m_s:.4g} m/s no es Q/A = {v:.4g} en {t.a}–{t.b}")
        if v_max_m_s is not None and v > v_max_m_s + 1e-9:
            err.append(f"velocidad {v:.2f} m/s > máxima en {t.a}–{t.b}")
    return err
