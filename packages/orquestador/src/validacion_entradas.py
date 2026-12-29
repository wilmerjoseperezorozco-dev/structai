"""Validación de magnitudes en los dataclass de proyecto del orquestador (#1047, #1048).

Las comparaciones `min(...) <= 0` o `carga < 0` no detectan NaN (toda comparación con NaN es falsa) ni +inf (es
positivo), y `bool` es subclase de `int`: True pasaba como 1. Esto exige que toda hoja numérica de un dataclass
(escalares y tuplas, anidadas) sea un real finito no booleano; los dominios particulares los fija cada dataclass.
"""
from __future__ import annotations

import dataclasses
import math
import numbers


def _hojas(v, ruta):
    if isinstance(v, (tuple, list)):
        for i, x in enumerate(v):
            yield from _hojas(x, f"{ruta}[{i}]")
    else:
        yield ruta, v


def exigir_magnitudes_finitas(obj) -> None:
    """ValueError con el campo si una hoja numérica de `obj` es NaN, ±inf o booleana donde se espera un número."""
    for f in dataclasses.fields(obj):
        tipo = str(f.type)
        if "bool" in tipo and "float" not in tipo and "int" not in tipo:
            continue
        v = getattr(obj, f.name)
        if v is None or isinstance(v, str) or dataclasses.is_dataclass(v):
            continue
        for ruta, x in _hojas(v, f.name):
            if isinstance(x, bool) or (isinstance(x, numbers.Number) and not (isinstance(x, numbers.Real) and math.isfinite(x))):
                raise ValueError(f"{ruta} debe ser un número real finito (no booleano); se recibió {x!r}")


def exigir_positivos(obj, *nombres: str, incluir_cero: bool = False) -> None:
    for n in nombres:
        v = getattr(obj, n)
        if v is None:
            continue
        for ruta, x in _hojas(v, n):
            if isinstance(x, numbers.Real) and (x < 0 or (x == 0 and not incluir_cero)):
                rel = "≥ 0" if incluir_cero else "> 0"
                raise ValueError(f"{ruta} debe ser {rel}; se recibió {x!r}")
