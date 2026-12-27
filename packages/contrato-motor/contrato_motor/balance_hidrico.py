"""Balance de agua de una cuenca: ¿el área delineada es físicamente posible? (#1566).

De una cuenca no puede salir en promedio más agua que la que llueve en ella. Si el caudal medio pasa ese tope, el área está mal
(ajuste a un cauce vecino, terreno cortado) o hay trasvase. Pasar la prueba NO demuestra que el área esté bien.
"""
from __future__ import annotations

import math

MM_ANIO = 365.25 * 86400 / 1000   # 1 m³/s sobre 1 km², en mm/año
MARGEN_LLUVIA = 1.2               # tolerancia por el error de la lluvia satelital


def escorrentia_mm(caudal_medio_m3s: float, area_km2: float) -> float:
    """Lámina media anual que sale de la cuenca, en mm/año."""
    if not (math.isfinite(caudal_medio_m3s) and caudal_medio_m3s >= 0 and math.isfinite(area_km2) and area_km2 > 0):
        raise ValueError("el caudal medio debe ser finito y no negativo, y el área finita y positiva")
    return caudal_medio_m3s * MM_ANIO / area_km2


def area_imposible(caudal_medio_m3s: float, area_km2: float, lluvia_mm: float, margen: float = MARGEN_LLUVIA) -> bool:
    """True si la escorrentía media supera margen × lluvia media anual: el área es demasiado pequeña para ese río."""
    if not (math.isfinite(lluvia_mm) and lluvia_mm > 0 and math.isfinite(margen) and margen >= 1):
        raise ValueError("la lluvia debe ser finita y positiva, y el margen al menos 1")
    return escorrentia_mm(caudal_medio_m3s, area_km2) > margen * lluvia_mm
