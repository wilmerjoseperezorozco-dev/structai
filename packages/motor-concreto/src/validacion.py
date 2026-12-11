"""Validación de escalares en los núcleos de concreto (#760–#764, auditoría #933).

NaN pasa cualquier comparación de rango sin activarla (`NaN <= 0` es falso) y `True` es un `int` que vale 1: ambas
cosas convierten una entrada inválida en un resultado plausible, a veces favorable («riesgo bajo», «cumple»). Estas
funciones se llaman ANTES de cualquier comparación física, en las funciones públicas que no pasan por un contrato.
"""
from __future__ import annotations

import math
import numbers

import numpy as np


def _es_magnitud(v: object) -> bool:
    return isinstance(v, numbers.Real) and not isinstance(v, (bool, np.bool_)) and math.isfinite(v)


def exigir_finitos(contexto: str, **vals) -> None:
    """ValueError si algún valor no es un real finito no booleano. `None` se admite (parámetro opcional ausente)."""
    malos = [k for k, v in vals.items() if v is not None and not _es_magnitud(v)]
    if malos:
        raise ValueError(f"{contexto}: {', '.join(malos)} debe(n) ser número(s) real(es) finito(s), no booleano(s) "
                         "ni NaN/±inf")


def exigir_arreglo_finito(contexto: str, nombre: str, x) -> np.ndarray:
    """Convierte a arreglo float y exige que todos sus elementos sean finitos y ninguno booleano."""
    crudo = np.asarray(x, dtype=object)
    if any(isinstance(v, (bool, np.bool_)) for v in crudo.ravel()):
        raise ValueError(f"{contexto}: {nombre} no admite booleanos")
    try:
        arr = np.asarray(x, dtype=float)
    except (TypeError, ValueError) as ex:
        raise ValueError(f"{contexto}: {nombre} debe ser numérico") from ex
    if not np.all(np.isfinite(arr)):
        raise ValueError(f"{contexto}: {nombre} contiene NaN o ±inf")
    return arr
