"""Datos que el usuario declara y no entran en la cuenta: la respuesta los devuelve en vez de callarlos (#1356).

- `con_procedencia`: agrega a los supuestos cada `fuente…` de la solicitud (de dónde salió un coeficiente, un ensayo, un registro).
- `declara_no_evaluados`: agrega `datos_no_evaluados` con los campos que una verificación recibe y no compara con ningún requisito.
"""
from __future__ import annotations

import functools
from enum import Enum
from typing import Any, Callable, Iterator

from pydantic import BaseModel


def _fuentes(o: Any, ruta: str = "") -> Iterator[tuple[str, str]]:
    if isinstance(o, BaseModel):
        for k in type(o).model_fields:
            v = getattr(o, k)
            if k.startswith("fuente") and isinstance(v, str):
                yield f"{ruta}{k}", v
            else:
                yield from _fuentes(v, f"{ruta}{k}.")
    elif isinstance(o, (list, tuple)):
        for i, x in enumerate(o):
            yield from _fuentes(x, f"{ruta[:-1]}[{i}].")


def procedencias(solicitud: BaseModel) -> list[str]:
    por_texto: dict[str, list[str]] = {}
    for ruta, texto in _fuentes(solicitud):
        por_texto.setdefault(texto, []).append(ruta)
    return [f"Procedencia declarada en {', '.join(r[:4])}{' y otros' if len(r) > 4 else ''}: {t}" for t, r in por_texto.items()]


def con_procedencia(f: Callable) -> Callable:
    @functools.wraps(f)
    def g(s, *a, **k):
        r = f(s, *a, **k)
        faltan = [p for p in procedencias(s) if p not in r.supuestos]
        return r.model_copy(update={"supuestos": [*r.supuestos, *faltan]}) if faltan else r
    return g


def _leer(o: Any, ruta: str) -> Any:
    for k in ruta.split("."):
        o = getattr(o, k)
    return o.value if isinstance(o, Enum) else o


def declara_no_evaluados(*campos: str) -> Callable:
    """Para funciones que devuelven un dict. Solo lista lo que el usuario envió (no los opcionales vacíos)."""
    def deco(f: Callable) -> Callable:
        @functools.wraps(f)
        def g(req, *a, **k):
            datos = {c: v for c in campos if (v := _leer(req, c)) not in (None, "", [])}
            return {**f(req, *a, **k), "datos_no_evaluados": datos}
        return g
    return deco
