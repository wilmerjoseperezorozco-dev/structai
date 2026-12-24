"""Núcleo numérico (#1283): ángulo exacto en racionales, condicionamiento y comparación de dos caminos."""
from __future__ import annotations

import math
from fractions import Fraction
from typing import Iterable, Optional

from .schemas import GMS, Verificacion

CONDICION_MAX = 1e6      # con datos de 1 ppm el resultado ya no conserva ninguna cifra: el motor se abstiene
CONDICION_AVISO = 100.0  # un error de 1 % en un dato cambia el resultado del orden de su propio tamaño
CENTESIMAS_POR_GRADO = 360_000


def exacto(x: float) -> Fraction:
    """El decimal que escribió el usuario, no su aproximación binaria: 0,1 es 1/10."""
    return Fraction(repr(x)) if isinstance(x, float) else Fraction(x)


def de_gms(grados: int, minutos: int, segundos: float) -> Fraction:
    return grados + Fraction(minutos, 60) + exacto(segundos) / 3600


def a_gms(grados: Fraction) -> GMS:
    """Redondea una sola vez, en centésimas de segundo enteras, y después reparte: así nunca sale 59'60,00\"."""
    total = round(abs(grados) * CENTESIMAS_POR_GRADO)
    g, resto = divmod(total, CENTESIMAS_POR_GRADO)
    m, cs = divmod(resto, 6000)
    negativo = grados < 0 and total > 0
    return GMS(negativo=negativo, grados=g, minutos=m, segundos=cs / 100,
               texto=f"{'-' if negativo else ''}{g}°{m:02d}'{cs // 100:02d}.{cs % 100:02d}\"")


def rumbo(azimut: Fraction) -> str:
    """Cuadrante del azimut en [0, 360)."""
    if azimut <= 90:
        desde, ang, hacia = "N", azimut, "E"
    elif azimut <= 180:
        desde, ang, hacia = "S", 180 - azimut, "E"
    elif azimut <= 270:
        desde, ang, hacia = "S", azimut - 180, "W"
    else:
        desde, ang, hacia = "N", 360 - azimut, "W"
    return f"{desde} {a_gms(ang).texto} {hacia}"


def tolerancia(condicion: float) -> float:
    return max(1e-10, 1e-12 * condicion)


def comparar(camino_1: str, camino_2: str, diferencias: Iterable[float], condicion: float = 1.0) -> Verificacion:
    residuo, tol = max(abs(d) for d in diferencias), tolerancia(condicion)
    return Verificacion(camino_1=camino_1, camino_2=camino_2, residuo_relativo=residuo, tolerancia=tol, coincide=residuo <= tol)


def finito(x: float) -> Optional[float]:
    return x if math.isfinite(x) else None
