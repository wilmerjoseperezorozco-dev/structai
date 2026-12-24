"""Rechaza `true` y `false` donde el contrato pide un número (#1507).

Pydantic los convierte en 1 y 0, y el motor calcula con ellos. Se revisa aquí, una vez para todas las rutas, en vez de campo por
campo: así también quedan cubiertos los contratos que un paquete de evidencia no deja modificar.

El esquema se construye la primera vez que una ruta recibe un booleano; si el cuerpo no trae ninguno, no se analiza nada.
"""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from pydantic import TypeAdapter

from contrato_motor.compuerta import booleanos_fuera_de_lugar


@lru_cache(maxsize=256)
def _esquema(anotacion: Any) -> dict:
    return TypeAdapter(anotacion).json_schema()


async def sin_booleanos_como_numero(request: Request) -> None:
    campo = getattr(request.scope.get("route"), "body_field", None)
    if campo is None or "json" not in request.headers.get("content-type", "json"):
        return
    crudo = await request.body()  # Starlette lo guarda: FastAPI ya lo leyó
    if b"true" not in crudo and b"false" not in crudo:
        return
    try:
        cuerpo = json.loads(crudo)
    except ValueError:
        return  # JSON dañado: FastAPI responde su propio 422
    malos = booleanos_fuera_de_lugar(_esquema(campo.field_info.annotation), cuerpo)
    if malos:
        raise RequestValidationError([
            {"loc": ("body", *r.split(".")), "type": "booleano_como_numero", "msg": "se esperaba otro tipo de dato, no verdadero o falso"}
            for r in malos])
