"""Rugosidad del relieve: desviación estándar de la pendiente en una ventana cuadrada, solo con celdas válidas (#836).

Antes las celdas sin dato (mar, huecos del DEM) entraban como pendiente cero: en un plano inclinado junto a la costa daba
rugosidad donde no la hay, y en terreno quebrado podía bajarla o subirla.
"""
from __future__ import annotations

import numpy as np

MIN_FRACCION_VALIDA = 0.6     # 15 de 25 celdas en 5×5: criterio propio, no calibrado; con menos, la celda queda sin dato


def _suma_ventana(a: np.ndarray, radio: int) -> np.ndarray:
    """Suma en la ventana (2·radio+1)². Lo que cae fuera del ráster no cuenta (no se da la vuelta al otro borde)."""
    n = 2 * radio + 1
    b = np.pad(a, ((radio + 1, radio), (radio + 1, radio))).cumsum(0).cumsum(1)
    return b[n:, n:] - b[:-n, n:] - b[n:, :-n] + b[:-n, :-n]


def rugosidad(pendiente: np.ndarray, radio: int = 2, min_fraccion: float = MIN_FRACCION_VALIDA) -> np.ndarray:
    """NaN donde la celda no tiene pendiente o la ventana tiene menos de ``min_fraccion`` de celdas válidas."""
    p = np.asarray(pendiente, dtype=float)
    ok = np.isfinite(p)
    centro = float(p[ok].mean()) if ok.any() else 0.0            # restar la media evita perder cifras en las sumas acumuladas
    q = np.where(ok, p - centro, 0.0)
    n = np.rint(_suma_ventana(ok.astype(float), radio))
    with np.errstate(invalid="ignore", divide="ignore"):
        media = _suma_ventana(q, radio) / n
        r = np.sqrt(np.maximum(_suma_ventana(q * q, radio) / n - media ** 2, 0.0))
    r[~ok | (n < min_fraccion * (2 * radio + 1) ** 2)] = np.nan
    return r
