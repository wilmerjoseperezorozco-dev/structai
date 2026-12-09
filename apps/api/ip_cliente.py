"""IP real del cliente detrás del proxy de producción (#403): AWS Lambda desde el 2026-12-09, antes Cloud Run.

Detrás del proxy, `request.client.host` es la dirección del proxy (en Lambda, 127.0.0.1 del Web Adapter), no la del cliente: uvicorn solo confía en
X-Forwarded-For si la conexión viene de 127.0.0.1. Si se usara esa dirección, todos los anónimos compartirían un
mismo cupo del rate limit.

Tampoco sirve la PRIMERA entrada de X-Forwarded-For (lo que haría `--forwarded-allow-ips="*"`): la escribe el cliente,
y un bot podría inventar una IP distinta en cada petición. Cada proxy AGREGA al final, así que la entrada confiable
es la que agregó el último proxy de confianza: con N proxies confiables, la N-ésima contando desde la derecha.

    XFF_SALTOS_CONFIABLES = N   proxies de confianza que agregan su entrada (Lambda Function URL: 1; Cloud Run: 1).
                                Por defecto: 1 si corre en AWS Lambda (existe AWS_LAMBDA_FUNCTION_NAME, que Lambda
                                define sola) o en Cloud Run (existe K_SERVICE); 0 en otro caso.
                                Con 0 se ignora X-Forwarded-For y se usa la dirección de la conexión.
"""
from __future__ import annotations

import ipaddress
import logging
import os

from starlette.requests import Request

log = logging.getLogger("structai.ip_cliente")
_forma_registrada = False


def saltos_confiables() -> int:
    valor = os.environ.get("XFF_SALTOS_CONFIABLES")
    if valor is None:
        return 1 if (os.environ.get("AWS_LAMBDA_FUNCTION_NAME") or os.environ.get("K_SERVICE")) else 0
    try:
        return max(0, int(valor))
    except ValueError:
        return 0


def _es_ip(texto: str) -> bool:
    try:
        ipaddress.ip_address(texto)
        return True
    except ValueError:
        return False


def _registrar_forma(entradas: int, saltos: int) -> None:
    """Una vez por instancia, la forma del encabezado (sin IPs) para verificar la configuración en producción."""
    global _forma_registrada
    if not _forma_registrada:
        _forma_registrada = True
        log.info("X-Forwarded-For: %d entradas, %d saltos confiables configurados", entradas, saltos)


def ip_cliente(request: Request) -> str:
    conexion = request.client.host if request.client else "desconocida"
    saltos = saltos_confiables()
    crudo = request.headers.get("x-forwarded-for", "")
    if saltos == 0 or not crudo:
        return conexion
    entradas = [e.strip() for e in crudo.split(",") if e.strip()]
    _registrar_forma(len(entradas), saltos)
    if len(entradas) < saltos:
        return conexion  # llegó sin pasar por los proxies esperados: no se confía en el encabezado
    candidata = entradas[-saltos]
    return candidata if _es_ip(candidata) else conexion
