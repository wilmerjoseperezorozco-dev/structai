"""Política de llamadas al LLM (#255): reintento con espera, plazo por solicitud y costo por proveedor.

Sin red ni dependencias pesadas, para poder probarla sola. rag_multi_norma._llamar_llm_con_respaldo la usa.

    LLM_REINTENTOS_GROQ          reintentos de Groq ante 429, red o 5xx antes de pasar al respaldo (defecto 2).
    LLM_ESPERA_BASE_SEGUNDOS     base de la espera exponencial con jitter completo (defecto 0.5 s).
    LLM_ESPERA_MAXIMA_SEGUNDOS   si Groq pide esperar más que esto (Retry-After), no se reintenta: se pasa al
                                 respaldo. Un 429 por cuota diaria agotada pide minutos u horas (defecto 4 s).
    LLM_ESPERA_SIN_RESPALDO_SEGUNDOS  lo mismo cuando no hay proveedor de respaldo configurado (defecto 12 s).
    LLM_PLAZO_SOLICITUD_SEGUNDOS tiempo total de una solicitud, sumando intentos y esperas (defecto 25 s).
    LLM_TOPE_COSTO_DIARIO_USD    al superarlo se emite UNA alerta por día (defecto 1.0 USD).
"""
from __future__ import annotations

import datetime
import logging
import os
import random
import time
from dataclasses import dataclass, field

log = logging.getLogger(__name__)


def _no_negativo(valor: str | None, defecto: float) -> float:
    try:
        return max(0.0, float(valor)) if valor is not None else defecto
    except ValueError:
        return defecto


REINTENTOS_GROQ = int(_no_negativo(os.getenv("LLM_REINTENTOS_GROQ"), 2))
ESPERA_BASE_SEGUNDOS = _no_negativo(os.getenv("LLM_ESPERA_BASE_SEGUNDOS"), 0.5)
ESPERA_MAXIMA_SEGUNDOS = _no_negativo(os.getenv("LLM_ESPERA_MAXIMA_SEGUNDOS"), 4.0)
ESPERA_SIN_RESPALDO_SEGUNDOS = _no_negativo(os.getenv("LLM_ESPERA_SIN_RESPALDO_SEGUNDOS"), 12.0)
PLAZO_SOLICITUD_SEGUNDOS = _no_negativo(os.getenv("LLM_PLAZO_SOLICITUD_SEGUNDOS"), 25.0)
TOPE_COSTO_DIARIO_USD = _no_negativo(os.getenv("LLM_TOPE_COSTO_DIARIO_USD"), 1.0)
# Por debajo de este margen no vale la pena empezar otra llamada: casi seguro se corta por timeout.
MARGEN_MINIMO_SEGUNDOS = 1.0

# USD por millón de tokens (entrada, salida). Groq: plan gratuito, costo 0 (su límite es la cuota diaria).
# OpenAI gpt-4o-mini: 0.15 / 0.60, verificado el 2026-09-16 (ver rag_multi_norma).
PRECIOS_USD_POR_MTOK: dict[str, tuple[float, float]] = {
    "groq": (0.0, 0.0),
    "openai": (0.15, 0.60),
}

# Se puede reemplazar en pruebas para no dormir de verdad.
dormir = time.sleep
reloj = time.monotonic


class Plazo:
    """Plazo total de una solicitud: cada llamada recibe como timeout lo que queda, nunca más que su propio límite."""

    def __init__(self, segundos: float | None = None):
        self.fin = reloj() + (PLAZO_SOLICITUD_SEGUNDOS if segundos is None else segundos)

    def restante(self) -> float:
        return max(0.0, self.fin - reloj())

    def timeout_para(self, limite_llamada: float) -> float | None:
        """Timeout de la próxima llamada, o None si ya no alcanza el margen mínimo."""
        restante = self.restante()
        if restante < MARGEN_MINIMO_SEGUNDOS:
            return None
        return min(limite_llamada, restante)


def retry_after(error: Exception) -> float | None:
    """Segundos que pide esperar el proveedor (encabezado Retry-After), si los dice."""
    respuesta = getattr(error, "response", None)
    encabezados = getattr(respuesta, "headers", None)
    if not encabezados:
        return None
    valor = encabezados.get("retry-after")
    try:
        return float(valor) if valor is not None else None
    except (TypeError, ValueError):
        return None  # formato fecha HTTP: se trata como "no dice"


def espera_antes_de_reintentar(intento: int, error: Exception, plazo: Plazo, hay_respaldo: bool = True) -> float | None:
    """Cuánto esperar antes del reintento `intento` (0 = primer reintento), o None si no conviene reintentar.

    Espera exponencial con jitter completo: uniforme entre 0 y base·2^intento. Si el proveedor pide una espera
    (Retry-After), se respeta como mínimo; si pide más de ESPERA_MAXIMA_SEGUNDOS, no se reintenta. Sin otro
    proveedor detrás se aguanta hasta ESPERA_SIN_RESPALDO_SEGUNDOS: esperar unos segundos es mejor que devolver un error.
    Tampoco se reintenta si después de esperar no quedaría plazo para otra llamada.
    """
    if intento >= REINTENTOS_GROQ:
        return None
    pedido = retry_after(error)
    maxima = ESPERA_MAXIMA_SEGUNDOS if hay_respaldo else max(ESPERA_MAXIMA_SEGUNDOS, ESPERA_SIN_RESPALDO_SEGUNDOS)
    if pedido is not None and pedido > maxima:
        return None
    espera = random.uniform(0, ESPERA_BASE_SEGUNDOS * (2 ** intento))
    if pedido is not None:
        espera = max(espera, pedido)
    if plazo.restante() - espera < MARGEN_MINIMO_SEGUNDOS:
        return None
    return espera


@dataclass
class _UsoDia:
    fecha: str | None = None
    alertado: bool = False
    por_proveedor: dict[str, dict] = field(default_factory=dict)


_uso = _UsoDia()


def _hoy() -> str:
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def registrar_uso(proveedor: str, tokens_entrada: int, tokens_salida: int) -> float:
    """Suma tokens y costo de una llamada exitosa al contador del día (UTC). Devuelve el costo de esta llamada."""
    hoy = _hoy()
    if _uso.fecha != hoy:
        _uso.fecha, _uso.alertado, _uso.por_proveedor = hoy, False, {}
    precio_entrada, precio_salida = PRECIOS_USD_POR_MTOK.get(proveedor, (0.0, 0.0))
    costo = (tokens_entrada * precio_entrada + tokens_salida * precio_salida) / 1_000_000
    p = _uso.por_proveedor.setdefault(
        proveedor, {"llamadas": 0, "tokens_entrada": 0, "tokens_salida": 0, "costo_usd": 0.0})
    p["llamadas"] += 1
    p["tokens_entrada"] += tokens_entrada
    p["tokens_salida"] += tokens_salida
    p["costo_usd"] += costo
    total = sum(x["costo_usd"] for x in _uso.por_proveedor.values())
    if not _uso.alertado and total > TOPE_COSTO_DIARIO_USD:
        _uso.alertado = True
        _alertar(f"Costo del LLM hoy: {total:.4f} USD, supera el tope diario de {TOPE_COSTO_DIARIO_USD:.2f} USD.")
    return costo


def _alertar(mensaje: str) -> None:
    log.warning(mensaje)
    try:
        import sentry_sdk
        sentry_sdk.capture_message(mensaje, level="warning")
    except Exception:  # noqa: BLE001 -- sin Sentry, queda el log en Cloud Logging
        pass


def uso_hoy() -> dict:
    """Snapshot de solo lectura: llamadas, tokens y costo por proveedor del día UTC."""
    if _uso.fecha != _hoy():
        return {"fecha": _hoy(), "costo_usd": 0.0, "tope_usd": TOPE_COSTO_DIARIO_USD, "por_proveedor": {}}
    por = {k: {**v, "costo_usd": round(v["costo_usd"], 4)} for k, v in _uso.por_proveedor.items()}
    total = round(sum(v["costo_usd"] for v in _uso.por_proveedor.values()), 4)
    return {"fecha": _uso.fecha, "costo_usd": total, "tope_usd": TOPE_COSTO_DIARIO_USD, "por_proveedor": por}
