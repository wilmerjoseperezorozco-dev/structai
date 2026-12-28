"""Huella canónica de una solicitud (#1246): misma entrada + misma versión → misma huella.

La huella es sha256 de: método, ruta (sin el prefijo /v1), versión de la API y el cuerpo JSON en forma canónica
(claves ordenadas, sin espacios, números como los serializa json). Dos solicitudes con el mismo contenido y distinto
orden de claves o espaciado tienen la misma huella. Sirve para reproducir y reportar un resultado y para auditar que la
misma solicitud recibe la misma respuesta y la misma abstención.
"""
from __future__ import annotations

import hashlib
import json

PREFIJO = "sha256:"


def cuerpo_canonico(cuerpo: bytes) -> bytes:
    if not cuerpo:
        return b""
    try:
        datos = json.loads(cuerpo)
    except (ValueError, UnicodeDecodeError):
        return cuerpo                       # no es JSON: se usan los bytes tal cual
    return json.dumps(datos, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def huella(metodo: str, ruta: str, version: str, cuerpo: bytes) -> str:
    ruta = ruta[3:] if ruta.startswith("/v1/") else ruta
    h = hashlib.sha256()
    for parte in (metodo.upper().encode(), ruta.encode(), version.encode(), cuerpo_canonico(cuerpo)):
        h.update(len(parte).to_bytes(8, "big"))
        h.update(parte)
    return PREFIJO + h.hexdigest()
