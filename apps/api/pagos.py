"""Pagos del plan Pro con Wompi (#210): cobro firmado y aviso del resultado.

Contrato de Wompi: https://docs.wompi.co/docs/colombia/widget-checkout-web/ y .../eventos/. El monto lo fija el servidor y va
en la firma de integridad. El plan solo cambia con el aviso firmado, nunca con la vuelta del navegador. La firma del aviso no
cubre la referencia, así que del aviso solo se toma el id: lo demás se le pregunta a Wompi (.../transacciones/).

Sin `from __future__ import annotations`: slowapi rompe la resolución de los tipos de la ruta (ver main.py).
"""
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from auth import get_current_user
from rate_limit import limiter

log = logging.getLogger("structai.pagos")
router = APIRouter(prefix="/pagos", tags=["Pagos"])

# Compras en pausa por decisión de Wilmer (2026-12-23): no se crean cobros nuevos. Los avisos de Wompi se siguen aplicando, para no
# perder un pago que ya estuviera en camino. La misma decisión que COBROS_ACTIVOS en apps/web/src/lib/freemium.ts.
COBROS_ACTIVOS = False
CHECKOUT = "https://checkout.wompi.co/p/"
# Los mismos precios que muestra apps/web/src/lib/freemium.ts (test_pagos_wompi.py los compara).
PERIODOS = {"mensual": {"centavos": 59_900 * 100, "dias": 30}, "anual": {"centavos": 599_000 * 100, "dias": 365}}
API_WOMPI = {"test": "https://sandbox.wompi.co/v1", "prod": "https://production.wompi.co/v1"}
MAX_BYTES_EVENTO = 64 * 1024
_ESTADOS = {"PENDING", "APPROVED", "DECLINED", "VOIDED", "ERROR"}


class SolicitudPago(BaseModel):
    model_config = ConfigDict(extra="forbid")
    periodo: Literal["mensual", "anual"] = Field(description="mensual = 30 días de Pro; anual = 365 días")


class CobroFirmado(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(description="Página de pago de Wompi a la que se envía al usuario")
    referencia: str = Field(description="Referencia del cobro en StructAI")
    monto_cop: int = Field(description="Valor que se cobra, en pesos")
    dias: int = Field(description="Días de Pro que se suman al aprobarse el pago")
    es_prueba: bool = Field(description="true si las llaves son de prueba: no se cobra dinero")


class AvisoRecibido(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resultado: str = Field(description="Qué se hizo con el aviso")


class _Wompi:
    """Llaves de Wompi. Las cuatro deben ser del mismo ambiente: mezclar prueba y producción regalaría planes."""

    def __init__(self) -> None:
        self.publica = os.getenv("WOMPI_LLAVE_PUBLICA", "").strip()
        self.privada = os.getenv("WOMPI_LLAVE_PRIVADA", "").strip()
        self.integridad = os.getenv("WOMPI_SECRETO_INTEGRIDAD", "").strip()
        self.eventos = os.getenv("WOMPI_SECRETO_EVENTOS", "").strip()
        self.ambiente: Optional[str] = next((a for a in ("test", "prod") if (
            self.publica.startswith(f"pub_{a}_") and self.privada.startswith(f"prv_{a}_") and self.integridad.startswith(f"{a}_integrity_")
            and self.eventos.startswith(f"{a}_events_"))), None)


def _wompi() -> _Wompi:
    w = _Wompi()
    if w.ambiente is None:
        raise HTTPException(503, "El pago en línea todavía no está activo. Escríbenos a ventas@structai.online.")
    return w


def _supabase():
    from supabase import create_client
    return create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])


def firma_integridad(referencia: str, centavos: int, moneda: str, vence: str, secreto: str) -> str:
    return hashlib.sha256(f"{referencia}{centavos}{moneda}{vence}{secreto}".encode()).hexdigest()


def firma_evento_valida(evento: dict, secreto: str) -> bool:
    """SHA-256 de los valores que nombra signature.properties, el timestamp y el secreto, en ese orden."""
    try:
        firma = evento["signature"]
        propiedades = firma["properties"]
        if not isinstance(propiedades, list) or not propiedades:
            return False
        partes = []
        for ruta in propiedades:
            valor = evento["data"]
            for clave in ruta.split("."):
                valor = valor[clave]
            if isinstance(valor, (dict, list, bool)) or valor is None:
                return False
            partes.append(str(valor))
        # Lo que decide el plan debe ir firmado: si Wompi lo sacara de la lista, un tercero podría cambiarlo.
        if not {"transaction.id", "transaction.status", "transaction.amount_in_cents"} <= set(propiedades):
            return False
        esperada = hashlib.sha256(("".join(partes) + str(evento["timestamp"]) + secreto).encode()).hexdigest()
        return hmac.compare_digest(esperada.encode(), str(firma["checksum"]).lower().encode())
    except (KeyError, TypeError, AttributeError):
        return False


def consultar_transaccion(w: _Wompi, id_transaccion: str) -> dict:
    """La transacción según Wompi. Lanza si no se puede leer: el aviso se responde 503 y Wompi lo repite."""
    if not re.fullmatch(r"[\w-]{1,100}", id_transaccion, re.ASCII):
        raise ValueError("id de transacción inesperado")
    r = httpx.get(f"{API_WOMPI[w.ambiente or '']}/transactions/{id_transaccion}",
                  headers={"Authorization": f"Bearer {w.privada}"}, timeout=10)
    r.raise_for_status()
    t = r.json()["data"]
    if t["id"] != id_transaccion or t["status"] not in _ESTADOS:
        raise ValueError("respuesta inesperada de Wompi")
    return {k: t[k] for k in ("id", "status", "reference", "amount_in_cents", "currency")}


@router.post("/checkout", response_model=CobroFirmado, summary="Crea el cobro del plan Pro y devuelve la página de pago")
@limiter.limit("10/minute")
def crear_cobro(request: Request, solicitud: SolicitudPago) -> CobroFirmado:
    usuario = get_current_user(request)
    if not COBROS_ACTIVOS:
        raise HTTPException(503, "Las compras del plan Pro están en pausa. No se te cobró nada.")
    w = _wompi()
    periodo = PERIODOS[solicitud.periodo]
    referencia = f"structai-{secrets.token_hex(12)}"
    try:
        sb = _supabase()
        perfil = sb.table("profiles").select("plan, plan_vence, role").eq("id", usuario.id).maybe_single().execute()
        datos = perfil.data if perfil else None
        # Con llaves de prueba se paga con tarjetas de mentira: solo el administrador puede ensayar, o cualquiera tendría Pro.
        if w.ambiente == "test" and (datos or {}).get("role") != "admin":
            raise HTTPException(503, "El pago en línea todavía no está activo. Escríbenos a ventas@structai.online.")
        if datos and datos["plan"] != "free" and not datos.get("plan_vence"):
            raise HTTPException(409, "Tu plan ya incluye todo lo de Pro y no vence. No necesitas pagar.")
        if not datos:
            raise HTTPException(409, "Tu cuenta no tiene perfil todavía. Escríbenos a ventas@structai.online para activarla.")
        sb.table("pagos").insert({
            "user_id": usuario.id, "referencia": referencia, "periodo": solicitud.periodo, "dias": periodo["dias"],
            "monto_centavos": periodo["centavos"], "ambiente": w.ambiente,
        }).execute()
    except HTTPException:
        raise
    except Exception as e:
        log.error("No se pudo crear el cobro: %s", type(e).__name__)
        raise HTTPException(503, "No se pudo preparar el pago. No se te cobró nada; inténtalo en unos minutos.") from e

    vence = (datetime.now(timezone.utc) + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    parametros = {
        "public-key": w.publica, "currency": "COP", "amount-in-cents": periodo["centavos"], "reference": referencia,
        "signature:integrity": firma_integridad(referencia, periodo["centavos"], "COP", vence, w.integridad),
        "expiration-time": vence, "redirect-url": os.getenv("WEB_URL", "https://structai.online").rstrip("/") + "/pago",
    }
    return CobroFirmado(url=f"{CHECKOUT}?{urlencode(parametros, safe=':')}", referencia=referencia,
                        monto_cop=periodo["centavos"] // 100, dias=periodo["dias"], es_prueba=w.ambiente == "test")


@router.post("/wompi/eventos", response_model=AvisoRecibido, summary="Recibe el aviso firmado de Wompi")
async def recibir_evento(request: Request) -> AvisoRecibido:
    """Público porque lo llama Wompi: lo autentica la firma. Wompi reintenta si la respuesta no es 200."""
    w = _wompi()
    cuerpo = bytearray()
    async for parte in request.stream():
        cuerpo += parte
        if len(cuerpo) > MAX_BYTES_EVENTO:
            raise HTTPException(413, "Aviso demasiado grande")
    try:
        evento = json.loads(bytes(cuerpo))
    except (ValueError, RecursionError) as e:
        raise HTTPException(400, "El aviso no es JSON") from e
    if not isinstance(evento, dict) or not firma_evento_valida(evento, w.eventos):
        raise HTTPException(401, "Firma inválida")
    if evento.get("event") != "transaction.updated":
        return AvisoRecibido(resultado="ignorado")
    if evento.get("environment") != w.ambiente:
        log.error("Aviso de Wompi de otro ambiente")
        return AvisoRecibido(resultado="ignorado")

    def aplicar() -> tuple[dict, str]:
        t = consultar_transaccion(w, str(evento["data"]["transaction"]["id"]))
        res = _supabase().rpc("aplicar_pago_wompi", {
            "p_referencia": t["reference"], "p_transaccion": t["id"], "p_estado": t["status"],
            "p_monto": t["amount_in_cents"], "p_moneda": t["currency"], "p_ambiente": w.ambiente,
        }).execute()
        return t, str(res.data)

    from starlette.concurrency import run_in_threadpool
    try:
        t, resultado = await run_in_threadpool(aplicar)
    except Exception as e:
        # 503: Wompi vuelve a avisar (30 min, 3 h y 24 h).
        log.error("No se pudo aplicar un aviso de Wompi: %s", type(e).__name__)
        raise HTTPException(503, "No se pudo registrar el aviso") from e
    # Dinero recibido que no sumó días (incluye los links de precio fijo, que se activan a mano).
    if t["status"] == "APPROVED" and resultado not in ("aplicado", "repetido"):
        log.error("Pago de Wompi por revisar a mano: %s, transacción %s", resultado, t["id"])
    return AvisoRecibido(resultado=resultado)
