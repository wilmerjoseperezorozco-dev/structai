"""Magnitudes físicas de entrada: reales, finitas y nunca booleanas (auditoría #933, criterio C de #559).

Dos defectos de Python y de Pydantic convierten una entrada inválida en un resultado plausible:
  - `bool` es subclase de `int`: `True` pasa `isinstance(v, (int, float))`, `math.isfinite` y `v > 0`, y entra como 1.
  - Pydantic, por defecto, acepta ±inf en `float` y convierte `True` en 1.0. `ge=0` no rechaza +inf.

`MagnitudFinita` cierra los dos en los contratos HTTP (acepta enteros JSON, rechaza `true`, NaN e infinitos);
`EnteroEstricto` hace lo mismo con conteos (filas, nodos, semillas).
`exigir_magnitud` hace lo mismo en los núcleos que se llaman sin pasar por el contrato.
"""
from __future__ import annotations

import math
import numbers
from typing import Annotated, Optional

from pydantic import AllowInfNan, Strict

MagnitudFinita = Annotated[float, Strict(), AllowInfNan(False)]
EnteroEstricto = Annotated[int, Strict()]          # rechaza true/false (Pydantic los convierte en 1/0 por defecto)


def es_magnitud(v: object) -> bool:
    """Real finito que no es booleano (acepta int, float y escalares de numpy)."""
    if not isinstance(v, numbers.Real) or isinstance(v, bool):
        return False
    try:
        return math.isfinite(v)
    except OverflowError:                                    # un entero que no cabe en un float, como 10**400
        return False


def exigir_magnitud(v: object, nombre: str, *, minimo: Optional[float] = None, minimo_incluido: bool = False,
                    maximo: Optional[float] = None, maximo_incluido: bool = True, referencia: str = "") -> float:
    """Devuelve `float(v)` o lanza ValueError si no es una magnitud finita dentro del intervalo pedido.

    Por defecto el mínimo es exclusivo (v > minimo) y el máximo inclusivo (v <= maximo).
    """
    sufijo = f" ({referencia})" if referencia else ""
    if not es_magnitud(v):
        raise ValueError(f"{nombre} debe ser un número real finito (no booleano); se recibió {v!r}{sufijo}.")
    x = float(v)
    if minimo is not None and (x < minimo or (x == minimo and not minimo_incluido)):
        rel = ">=" if minimo_incluido else ">"
        raise ValueError(f"{nombre} debe ser {rel} {minimo}; se recibió {v!r}{sufijo}.")
    if maximo is not None and (x > maximo or (x == maximo and not maximo_incluido)):
        rel = "<=" if maximo_incluido else "<"
        raise ValueError(f"{nombre} debe ser {rel} {maximo}; se recibió {v!r}{sufijo}.")
    return x
