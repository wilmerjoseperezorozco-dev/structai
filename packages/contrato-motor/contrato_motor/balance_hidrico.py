"""Balance de agua de una cuenca: ¿el área delineada cuadra con la lluvia? (#1566).

De una cuenca no puede salir en promedio más agua que la que llueve en ella. Si el caudal medio pasa ese tope, el área está mal
(ajuste a un cauce vecino, terreno cortado), hay un trasvase o la lluvia
satelital se queda corta. Cerca del margen puede ser cualquiera de las tres: en 3 de 12 casos comparados con CAMELS-COL el área
estaba bien. Pasar la prueba tampoco demuestra que el área esté bien.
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


def area_incompatible(caudal_medio_m3s: float, area_km2: float, lluvia_mm: float, margen: float = MARGEN_LLUVIA) -> bool:
    """True si la escorrentía media supera margen × lluvia media anual: hay que revisar el área antes de usarla."""
    if not (math.isfinite(lluvia_mm) and lluvia_mm > 0 and math.isfinite(margen) and margen >= 1):
        raise ValueError("la lluvia debe ser finita y positiva, y el margen al menos 1")
    return escorrentia_mm(caudal_medio_m3s, area_km2) > margen * lluvia_mm


def falta_agua(caudal_medio_m3s: float, area_km2: float, lluvia_mm: float, minimo: float = 0.10) -> bool:
    """¿Sale menos de `minimo` de la lluvia? El área puede ser demasiado grande, o el agua se capta o se desvía antes de la estación.

    Contra 337 áreas de CAMELS-COL, el 10 % detecta 7 de 18 áreas infladas más de 2 veces, con 4 falsas alarmas en 305 buenas (#1568).
    """
    if not (math.isfinite(lluvia_mm) and lluvia_mm > 0 and 0 < minimo < 1):
        raise ValueError("la lluvia debe ser finita y positiva, y el mínimo una fracción entre 0 y 1")
    return escorrentia_mm(caudal_medio_m3s, area_km2) < minimo * lluvia_mm
