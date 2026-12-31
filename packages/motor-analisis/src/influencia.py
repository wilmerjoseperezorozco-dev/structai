"""Líneas de influencia de vigas continuas y carga móvil (#1240 F3).

La ordenada en x es la respuesta (reacción, cortante o momento en una sección) a una carga unitaria hacia abajo en x,
calculada exactamente: la carga puntual entra al elemento como fuerzas de empotramiento (polinomios de Hermite) y la
sección suma su efecto en el tramo. Con una carga móvil declarada (ejes y separaciones, p. ej. un camión de diseño
CCP-14 que define quien llama), se recorre la viga y se informan el efecto máximo y el mínimo con su posición.

Verificación independiente (#1245):
- reacciones: principio de Müller-Breslau. Se quita la restricción, se impone un desplazamiento unitario y la
  deformada (dividida por ese desplazamiento) debe coincidir con la línea de influencia (teorema de Betti). Si al
  quitarla la viga queda como mecanismo (isostática), se comprueba en su lugar el equilibrio global ΣFy y ΣM;
- cortante y momento: equilibrio del tramo a la izquierda de la sección con las reacciones obtenidas.
"""
from __future__ import annotations

import math

import numpy as np

from .portico import Caso, Portico

TOL = 1e-7
_MEJORES = 5            # posiciones de la malla con más y con menos efecto, alrededor de las que se busca el extremo exacto


def validar_viga(modelo: Portico) -> list[int]:
    """Elementos horizontales, colineales y orientados de izquierda a derecha, encadenados; devuelve el orden."""
    y0 = modelo.nodos[modelo.elementos[0].i].y
    for k, e in enumerate(modelo.elementos):
        a, b = modelo.nodos[e.i], modelo.nodos[e.j]
        if abs(a.y - y0) > 1e-9 or abs(b.y - y0) > 1e-9:
            raise ValueError("Las líneas de influencia se calculan en vigas continuas: todos los elementos horizontales "
                             "y sobre la misma línea")
        if b.x <= a.x:
            raise ValueError(f"Elemento {k}: orientelo de izquierda a derecha (x_j > x_i)")
    orden = sorted(range(len(modelo.elementos)), key=lambda k: modelo.nodos[modelo.elementos[k].i].x)
    for a, b in zip(orden, orden[1:]):
        if modelo.elementos[a].j != modelo.elementos[b].i:
            raise ValueError("Los elementos de la viga deben ser consecutivos (el nudo final de uno es el inicial del "
                             "siguiente)")
    return orden


class Viga:
    def __init__(self, modelo: Portico):
        self.m = modelo
        self.orden = validar_viga(modelo)
        self.x0 = modelo.nodos[modelo.elementos[self.orden[0]].i].x
        self.x1 = modelo.nodos[modelo.elementos[self.orden[-1]].j].x
        self._cache: dict[float, object] = {}

    def _elemento_en(self, x: float, derecha: bool = False) -> tuple[int, float]:
        for k in self.orden:
            e = self.m.elementos[k]
            a, b = self.m.nodos[e.i].x, self.m.nodos[e.j].x
            if a - 1e-12 <= x <= b + 1e-12 and not (derecha and abs(x - b) < 1e-12 and k != self.orden[-1]):
                return k, min(max(x - a, 0.0), b - a)
        raise ValueError(f"x = {x:g} m está fuera de la viga ({self.x0:g} a {self.x1:g} m)")

    def estado(self, p: float):
        """Solución con una carga unitaria hacia abajo en x = p."""
        clave = round(p, 12)
        if clave not in self._cache:
            k, a = self._elemento_en(p)
            L = self.m.longitud(self.m.elementos[k])
            b = L - a
            P = -1.0                                   # local +y hacia arriba
            f0 = np.array([0.0, -P * b * b * (L + 2 * a) / L ** 3, -P * a * b * b / L ** 2,
                           0.0, -P * a * a * (L + 2 * b) / L ** 3, P * a * a * b / L ** 2])
            self._cache[clave] = (self.m.resolver(Caso("unitaria", empotramiento_extra={k: f0})), k, a)
        return self._cache[clave]

    def respuesta(self, p: float, tipo: str, nudo: int | None = None, gdl: str | None = None,
                  x: float | None = None) -> float:
        r, kp, ap = self.estado(p)
        if tipo == "reaccion":
            return float(r.reacciones[nudo][{"ux": 0, "uy": 1, "rz": 2}[gdl]])
        k, xl = self._elemento_en(x, derecha=True)
        f = r.f_extremos[k]
        carga = (k == kp and xl > ap + 1e-12)
        if tipo == "momento":
            return float(-f[2] + f[1] * xl + (-1.0) * (xl - ap) * carga)
        return float(f[1] + (-1.0) * carga)

    def estatica_izquierda(self, p: float, tipo: str, s: float) -> float:
        """V o M en s por equilibrio del tramo izquierdo con las reacciones de la solución."""
        r, _, _ = self.estado(p)
        V = M = 0.0
        for n, (rx, ry, mz) in r.reacciones.items():
            xn = self.m.nodos[n].x
            if xn < s - 1e-12:
                V += ry
                M += ry * (s - xn) - mz
        if p < s - 1e-12:
            V -= 1.0
            M -= (s - p)
        return V if tipo == "cortante" else M


def muller_breslau(viga: Viga, nudo: int, gdl: str, xs: np.ndarray) -> np.ndarray | None:
    """Deformada de la viga sin la restricción (nudo, gdl) y con desplazamiento unitario en ella; None si es mecanismo."""
    m = viga.m
    apoyos = {n: list(v) for n, v in m.apoyos.items()}
    apoyos[nudo][{"uy": 1, "rz": 2}[gdl]] = False
    apoyos = {n: tuple(v) for n, v in apoyos.items() if any(v)}
    try:
        lib = Portico(m.nodos, m.elementos, apoyos)
    except ValueError:
        return None
    unit = [0.0, 0.0, 0.0]
    unit[{"uy": 1, "rz": 2}[gdl]] = 1.0
    r = lib.resolver(Caso("MB", nodales={nudo: tuple(unit)}))
    d = r.u[nudo, {"uy": 1, "rz": 2}[gdl]]
    out = []
    for x in xs:
        k, a = viga._elemento_en(float(x))
        out.append(float(lib.deformada(r, k, np.array([a]))[0]))
    return np.array(out) / d


def malla(viga: Viga, puntos_por_elemento: int) -> np.ndarray:
    xs = []
    for k in viga.orden:
        e = viga.m.elementos[k]
        a, b = viga.m.nodos[e.i].x, viga.m.nodos[e.j].x
        xs.extend(np.linspace(a, b, puntos_por_elemento + 1)[:-1])
    xs.append(viga.x1)
    return np.array(xs)


def carga_movil(viga: Viga, ejes: list[tuple[float, float]], resp, paso: float, criticos: list[float],
                saltos: tuple[float, ...] = ()) -> dict:
    """ejes: (carga kN hacia abajo, posición relativa al primer eje en m, ≥ 0). Recorre la viga de izquierda a derecha
    con paso fijo y, además, con cada eje exactamente sobre cada punto crítico (nudos y sección), donde las líneas de
    influencia tienen sus picos. Entre dos posiciones seguidas cada ordenada es un polinomio cúbico, así que alrededor de las
    mejores se ajusta el cúbico y se evalúa en su extremo: antes el máximo dependía del paso (#1240).

    saltos: secciones donde la línea de influencia es discontinua (el cortante en su propia sección). Ahí el extremo es un límite
    lateral: cada eje se pone también a una distancia despreciable a la izquierda y a la derecha, con los demás donde les toca."""
    largo = max(d for _, d in ejes)
    mejor_max, mejor_min = (-math.inf, None), (math.inf, None)
    n = int(math.ceil((viga.x1 - viga.x0 + largo) / paso))
    frentes = {round(viga.x0 + i * paso, 12) for i in range(n + 1)}
    frentes |= {round(c + d, 12) for c in criticos for _, d in ejes}
    junto = 1e-9 * (viga.x1 - viga.x0)
    frentes |= {c + d + lado * junto for c in saltos for _, d in ejes for lado in (-1, 1)}
    frentes = sorted(frentes)

    def efecto(x_frente: float) -> float:
        total = 0.0
        for P, d in ejes:
            xe = x_frente - d
            if viga.x0 - 1e-12 <= xe <= viga.x1 + 1e-12:
                total += P * resp(min(max(xe, viga.x0), viga.x1))
        return total

    en_malla = [(efecto(x), x) for x in frentes]
    orden = sorted(range(len(frentes)), key=lambda i: en_malla[i][0])
    candidatos = list(en_malla)
    for i in {j for k in orden[:_MEJORES] + orden[-_MEJORES:] for j in (k - 1, k) if 0 <= j < len(frentes) - 1}:
        a, b = frentes[i], frentes[i + 1]
        if b - a < 1e-9:
            continue
        u = np.array([0.05, 0.35, 0.65, 0.95])        # puntos interiores: en los bordes el cortante salta
        c = np.polyfit(u, [efecto(a + v * (b - a)) for v in u], 3)
        for raiz in np.roots(np.polyder(c)) if np.abs(c[:3]).max() > 1e-12 * max(np.abs(c).max(), 1e-300) else []:
            if abs(raiz.imag) < 1e-9 and 0 < raiz.real < 1:
                x = float(a + raiz.real * (b - a))
                candidatos.append((efecto(x), x))
    for total, x_frente in candidatos:
        if total > mejor_max[0]:
            mejor_max = (total, x_frente)
        if total < mejor_min[0]:
            mejor_min = (total, x_frente)
    return dict(maximo=mejor_max, minimo=mejor_min)
