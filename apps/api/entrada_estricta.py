"""Rechaza `true` y `false` donde el contrato pide un número (#1507).

Pydantic los convierte en 1 y 0, y el motor calcula con ellos. Se revisa aquí, una vez para todas las rutas, en vez de campo por
campo: así también quedan cubiertos los contratos que un paquete de evidencia no deja modificar.

Y dice en una cabecera qué supuso o dejó de revisar el motor porque faltaba un dato (#1508). El cuerpo de la respuesta no cambia.
"""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from fastapi import Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import TypeAdapter

from contrato_motor.compuerta import booleanos_fuera_de_lugar
from contrato_motor.supuestos import CABECERA, cabecera, supuestos_de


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


# Rutas que no calculan con un motor (docs/motores.json, `rutas_sin_motor`): allí un valor por defecto no es un supuesto de ingeniería.
SIN_MOTOR = ("/admin", "/amenaza-sismica", "/ask", "/consultar", "/consultas", "/detect", "/pagos", "/proyecto", "/sitio", "/voz")


async def decir_supuestos(request: Request, response: Response) -> None:
    ruta = request.scope.get("route")
    campo, camino = getattr(ruta, "body_field", None), getattr(ruta, "path", "").removeprefix("/v1")
    if campo is None or camino.startswith(SIN_MOTOR) or "json" not in request.headers.get("content-type", "json"):
        return
    try:
        cuerpo = json.loads(await request.body())
    except ValueError:
        return
    hallados = supuestos_de(camino, _esquema(campo.field_info.annotation), cuerpo) if isinstance(cuerpo, dict) else []
    response.headers[CABECERA] = cabecera(hallados)        # también vacía: sin cabecera es «no se sabe», no «no supuso nada» (#1610)
