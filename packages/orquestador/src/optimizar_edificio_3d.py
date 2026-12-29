"""Edificio de pórticos 3D más barato que cumple (#275, F1): búsqueda sobre secciones con el diseño completo de F4 como juez.

Variables (rejilla declarada, no un óptimo continuo):
  h de viga ∈ ALTURAS_VIGA (todas las vigas iguales), b = máx(300; ⌈h/2⌉₅₀) mm;
  columna cuadrada c ∈ COLUMNAS en la mitad inferior y c − Δ (≥ 300) en la superior, Δ ∈ REDUCCIONES.
Algoritmo:
  1. Para cada (h, Δ), la menor c que cumple la deriva (A.6.4), por bisección: la deriva baja al crecer c (chequeo barato,
     sin diseño de elementos).
  2. Con esa c y tamaños mayores, el diseño completo (vigas, columnas, columna fuerte–viga débil, biaxial); se queda el
     primero que cumple todo. Se prueban al menos PASOS_EXTRA tamaños; después se sigue subiendo mientras el número de
     fallas baje, y se para tras PACIENCIA tamaños seguidos sin mejora o al llegar a COLUMNAS[-1] (#334: con viento,
     la columna que pide la flexocompresión biaxial queda lejos de la mínima por deriva). Si se para por paciencia sin
     encontrar diseño, el candidato queda con `busqueda_incompleta=True`.
  3. El edificio elegido es el de menor costo directo (vigas + columnas) entre los (h, Δ) factibles.
Formas (#541): con `proporciones` distintas de (1,), cada columna es rectangular de lado corto c (el que recorre la
rejilla y la bisección) y lado largo ⌈c·r / 50⌉·50, con el lado largo en x o en y (igual en todo el edificio). Se
respetan C.21.6.1.1/.2 (DES) y C.21.3.5.1 (DMO). La reducción Δ se aplica al lado corto y se conserva r.
El resultado es el óptimo de esta rejilla con esta heurística, no el diseño que haría un ingeniero.
"""
from __future__ import annotations

import dataclasses
import math
import time
from dataclasses import dataclass, field
from typing import Optional

from . import diseno_edificio_3d as de

ALTURAS_VIGA = tuple(range(400, 851, 50))
COLUMNAS = tuple(range(300, 1501, 50))
REDUCCIONES = (0, 150)
PROPORCIONES_RECT = (1.0, 1.5, 2.0, 2.5)      # #541 F0: brazo B
PASOS_EXTRA = 4
PACIENCIA = 3


@dataclass
class ResultadoOptimizacion:
    mejor: Optional[de.InformeEdificio3D]
    evaluaciones_deriva: int = 0
    evaluaciones_diseno: int = 0
    segundos: float = 0.0
    candidatos: list[dict] = field(default_factory=list)
    motivo_sin_solucion: str = ""

    @property
    def busqueda_incompleta(self) -> bool:
        """Algún (h, Δ) se descartó sin llegar a la columna máxima: puede existir un diseño factible que no se probó."""
        return any(c.get("busqueda_incompleta") for c in self.candidatos)


def _secciones(n: int, c: float, delta: float, h: float):
    b = max(300.0, 50.0 * math.ceil(h / 2 / 50.0))
    abajo = math.ceil(n / 2)
    cols = tuple(c if i < abajo else max(300.0, c - delta) for i in range(n))
    return cols, tuple((b, float(h)) for _ in range(n))


def _largo(c: float, r: float) -> float:
    return c if r == 1.0 else 50.0 * math.ceil(c * r / 50.0 - 1e-9)


def _forma_valida(c: float, r: float, capacidad: str) -> bool:
    """Lado corto c y proporción r: C.21.6.1.1/.2 en DES (≥ 300 mm, corto/largo ≥ 0,4) y C.21.3.5.1 en DMO (≥ 250 mm)."""
    largo = _largo(c, r)
    if largo > COLUMNAS[-1]:
        return False
    if capacidad == "DES":
        return c >= 300.0 and c / largo >= 0.4 - 1e-9
    return c >= (250.0 if capacidad == "DMO" else 0.0)


def _proyecto(base, n, c, delta, h, r, eje):
    """Proyecto con columna de lado corto c (Δ en la mitad superior) y proporción r con el lado largo en `eje`."""
    cortos, vigas = _secciones(n, c, delta, h)
    if r == 1.0:
        return dataclasses.replace(base, columnas_mm=cortos, vigas_mm=vigas, columnas_y_mm=None)
    largos = tuple(_largo(x, r) for x in cortos)
    cx, cy = (largos, cortos) if eje == "x" else (cortos, largos)
    return dataclasses.replace(base, columnas_mm=cx, vigas_mm=vigas, columnas_y_mm=cy)


def _uso_deriva(p: de.ProyectoEdificio3D) -> float:
    m = de.construir_modelo(p)
    s = de.analisis_sismico(p, m)
    d = de._s3.analizar_fhe(m.portico, m.pisos, s["x"]["Fs_deriva_kn"], s["y"]["Fs_deriva_kn"], "general", True)
    return float(d["uso_max_limite"])


def _gravedad(inf: de.InformeEdificio3D) -> tuple:
    """Qué tan lejos está un diseño que no cumple: (número de fallas, peor razón biaxial de las columnas que fallan).
    Menor es mejor; la búsqueda sigue subiendo c mientras baje."""
    peor = max((f.get("biaxial_min", 0.0) for f in inf.columnas if f.get("diseno") is None), default=0.0)
    return (len(inf.fallas), peor)


def optimizar(base: de.ProyectoEdificio3D, alturas_viga: tuple = ALTURAS_VIGA,
              proporciones: tuple = (1.0,)) -> ResultadoOptimizacion:
    """`base` da geometría, cargas y sitio; sus secciones se ignoran. `alturas_viga` restringe la rejilla de h (p. ej. una
    sola h para comparar contra un diseño que solo crece en columnas, #333 H7). `proporciones`: (1,) = solo cuadradas
    (por defecto, idéntico a antes); PROPORCIONES_RECT = brazo B de #541."""
    formas = [(r, e) for r in proporciones for e in (("x",) if r == 1.0 else ("x", "y"))]
    t0 = time.time()
    r = ResultadoOptimizacion(None)
    n = len(base.alturas_piso_m)
    mejor_costo = math.inf
    for h in alturas_viga:
        for delta, (rp, eje) in ((d_, f_) for d_ in REDUCCIONES for f_ in formas):
            b = _secciones(n, 300.0, 0.0, h)[1][0][0]
            validas = [c for c in COLUMNAS if c >= b and c - delta >= b
                       and (rp == 1.0 or (_forma_valida(c, rp, base.capacidad) and _forma_valida(c - delta, rp, base.capacidad)))]
            if not validas:
                continue
            forma = {} if rp == 1.0 else {"proporcion": rp, "eje_largo": eje}

            def prueba(c):
                r.evaluaciones_deriva += 1
                return _uso_deriva(_proyecto(base, n, c, delta, h, rp, eje))
            lo, hi = 0, len(validas) - 1
            if prueba(validas[hi]) > 1.0:
                r.candidatos.append({"h": h, "delta": delta, **forma, "c": None, "motivo": "deriva con la columna máxima"})
                continue
            while lo < hi:
                mid = (lo + hi) // 2
                if prueba(validas[mid]) <= 1.0:
                    hi = mid
                else:
                    lo = mid + 1
            menos_fallas, sin_mejora, inf, encontrado = (math.inf, math.inf), 0, None, False
            for k, c in enumerate(validas[lo:]):
                inf = de.disenar_edificio(_proyecto(base, n, c, delta, h, rp, eje))
                r.evaluaciones_diseno += 1
                if inf.cumple:
                    costo = inf.cantidades["costo_cop"]
                    r.candidatos.append({"h": h, "delta": delta, **forma, "c": c, "costo_cop": costo,
                                         "pasos_sobre_deriva": k})
                    if costo < mejor_costo:
                        mejor_costo, r.mejor = costo, inf
                    encontrado = True
                    break
                gravedad = _gravedad(inf)
                if gravedad < menos_fallas:
                    menos_fallas, sin_mejora = gravedad, 0
                else:
                    sin_mejora += 1
                if k >= PASOS_EXTRA and sin_mejora >= PACIENCIA:
                    break
            if not encontrado:
                incompleta = c != validas[-1]
                r.candidatos.append({"h": h, "delta": delta, **forma, "c": None, "busqueda_incompleta": incompleta,
                                     "c_max_probada": c,
                                     "motivo": "diseño de elementos (" + "; ".join(inf.fallas[:2]) + ")"})
    if r.mejor is None:
        r.motivo_sin_solucion = "ninguna combinación de la rejilla cumple: " + "; ".join(
            sorted({c["motivo"].split(" (")[0] for c in r.candidatos if c.get("motivo")}))
    r.segundos = time.time() - t0
    return r
