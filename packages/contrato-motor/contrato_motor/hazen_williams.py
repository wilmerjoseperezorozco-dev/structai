"""Hazen-Williams en SI, una sola vez para todos los motores (#1364).

    hf [m] = 10,67 · L · Q^1,852 / (C^1,852 · D^4,871)      Q en m³/s; L y D (interior) en m

Fuente: EPANET 2.2 User Manual (USEPA), Tabla 3.1: hL [ft] = 4,727 · C^-1,852 · d^-4,871 · L · q^1,852 (ft, ft³/s). Pasada a SI:
4,727 · 0,0283168466^-1,852 · 0,3048^4,871 = 10,667; se usa 10,67 (0,03 % mayor, del lado de más pérdida).

Es una ecuación empírica para agua a temperatura ambiente en flujo turbulento. Esto solo calcula la pérdida: el coeficiente C, los
límites de velocidad o presión y la norma que aplica los pone cada motor.
"""
from __future__ import annotations

import math

COEFICIENTE_SI = 10.67
N_CAUDAL = 1.852
N_DIAMETRO = 4.871


def resistencia(largo_m: float, c: float, diametro_m: float) -> float:
    """r de hf = r·Q^1,852, con Q en m³/s y hf en m."""
    return COEFICIENTE_SI * largo_m / (c ** N_CAUDAL * diametro_m ** N_DIAMETRO)


def perdida_m(caudal_m3s: float, largo_m: float, c: float, diametro_m: float) -> float:
    """Pérdida de carga por fricción (m)."""
    if not (all(map(math.isfinite, (caudal_m3s, largo_m, c, diametro_m)))       # un caudal negativo daba un número complejo (#559)
            and caudal_m3s >= 0 and largo_m >= 0 and c > 0 and diametro_m > 0):
        raise ValueError("Hazen-Williams: valores finitos, caudal y longitud no negativos, C y diámetro positivos")
    return resistencia(largo_m, c, diametro_m) * caudal_m3s ** N_CAUDAL


def coeficiente_equivalente(perdida: float, caudal_m3s: float, largo_m: float, diametro_m: float) -> float:
    """C con el que Hazen-Williams da esa pérdida."""
    if not (math.isfinite(perdida) and perdida > 0 and caudal_m3s > 0 and largo_m > 0):     # sin pérdida o sin flujo, C no existe (#1364)
        raise ValueError("Hazen-Williams: para despejar C hacen falta pérdida, caudal y longitud positivos")
    return (perdida_m(caudal_m3s, largo_m, 1.0, diametro_m) / perdida) ** (1.0 / N_CAUDAL)
