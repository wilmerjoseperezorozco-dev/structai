"""
══════════════════════════════════════════════════════════════════
RAG MULTI-NORMA — NTC + NSR-10 + Seguridad Industrial
Búsqueda híbrida RRF (semántica + BM25) sobre knowledge_graph
Embeddings: sentence-transformers local (sin costo, sin llamadas externas).
Síntesis de respuesta: Groq (API compatible con OpenAI, respuestas en 1-3s —
Ollama local queda descartado para producción: en CPU sin GPU tarda 4-5 min
por respuesta, inviable para un SaaS con usuarios reales).
Uso: from rag_multi_norma import ask, route_query
══════════════════════════════════════════════════════════════════
"""
import hashlib
import json
import logging
import os
import threading
import time
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Optional
from openai import APIConnectionError, APIStatusError, InternalServerError, OpenAI, RateLimitError
from supabase import create_client

import sgc_amenaza_sismica
import sgc_movimientos_masa
import igac_client
import ideam_client
import ideam_deforestacion_client
import microzonificacion_local
import actualizacion_precios
import precio_vigencia
import relevancia_precios
import vigencia_evidencia
import noticias_colombia
import pais_zonificacion
import plugins_chat
import politica_llm
import alcance_territorial
import calculo_chat
import articulos_fijos
import complementos_nsr10
import formulas_texto
import referencia_internacional
from clave_pregunta import VERSION as VERSION_CLAVE, clave_pregunta

log = logging.getLogger(__name__)


def _con_plugins(resultado: dict, question: str) -> dict:
    """Añade al final de la respuesta los resultados de los plugins determinísticos (ENSO por región, vigencia de normas, revisión de un precio, insumos de una
    actividad -- ver plugins_chat.py). Devuelve una copia; es idempotente (si ask() ya los aplicó, ask_delegado() no los repite) y NUNCA rompe el chat: ante cualquier
    fallo devuelve la respuesta original sin tocar."""
    try:
        return plugins_chat.aplicar(resultado, question, sb=sb, detectar_municipio=sgc_amenaza_sismica.detectar_municipio_en_texto, bloque_sitio=_bloque_contexto_sgc)
    except Exception as e:  # noqa: BLE001
        log.warning("plugins_chat.aplicar falló, se devuelve la respuesta sin plugins: %s", e)
        return resultado


def _respuesta_degradada(question: str) -> Optional[dict]:
    """Ver plugins_chat.respuesta_degradada: respuesta solo con plugins cuando Groq y OpenAI no están disponibles; None si ningún plugin aplica."""
    try:
        return plugins_chat.respuesta_degradada(question, sb=sb, detectar_municipio=sgc_amenaza_sismica.detectar_municipio_en_texto, bloque_sitio=_bloque_contexto_sgc)
    except Exception as e:  # noqa: BLE001
        log.warning("respuesta degradada falló: %s", e)
        return None


def _informe_sitio_directo(question: str) -> Optional[dict]:
    """Ver plugins_chat.respuesta_informe_directa: el informe de sitio se entrega sin pasar por el modelo de lenguaje."""
    try:
        return plugins_chat.respuesta_informe_directa(question, sb=sb, detectar_municipio=sgc_amenaza_sismica.detectar_municipio_en_texto, bloque_sitio=_bloque_contexto_sgc)
    except Exception as e:  # noqa: BLE001
        log.warning("informe de sitio directo falló: %s", e)
        return None

sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])

EMBEDDING_MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"  # 384-dim, multilingüe — debe calzar con nsr10_chunks/ntc_chunks.embedding vector(384)

# Re-ranking (2026-08-27): cross-encoder local, mismo paquete
# sentence-transformers ya instalado -- sin dependencia nueva ni costo por
# consulta (a diferencia de una API de rerank paga). Motivado por la línea
# base real de RAGAS (scripts/evaluacion/): context_precision=0.743 fue el
# cuello de botella medido, no la generación -- verificado a mano en 3
# preguntas reales que la cláusula correcta SÍ existe en el corpus pero no
# llegaba al contexto. mmarco-mMiniLMv2-L12-H384-v1 es multilingüe
# (100 idiomas, incluye español) y del mismo tamaño/familia que el modelo
# de embeddings ya cargado -- no duplica el costo de RAM de forma
# desproporcionada. Verificado en vivo antes de integrarlo: distingue
# correctamente un texto de "compresión" (score -5.6) de uno de "cortante"
# (score +2.9) para una consulta sobre cortante -- el error exacto
# encontrado en la auditoría de faithfulness (C-factor-phi-traccion-090).
RERANKER_MODEL_NAME = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
# llama-3.3-70b-versatile fue reemplazado el 2026-07-31 — Groq lo deprecó
# (apagado programado 2026-08-16 para cuentas free/developer). gpt-oss-120b
# es el reemplazo recomendado por Groq y, a diferencia de llama-3.3, sí
# soporta prompt caching automático (50% descuento en tokens de prefijo
# repetido, sin cambios de código — el SYSTEM_PROMPT ya va fijo primero en
# cada llamada en _generar_respuesta, así que se cachea solo).
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

# Timeout explícito -- agregado 2026-09-16 (idea 2 del roadmap de costos:
# https://github.com/wilmerjoseperezorozco-dev/structai). Antes de este
# cambio el cliente no tenía timeout propio (usaba el default del SDK de
# OpenAI, ~10 minutos) -- si Groq se colgaba en vez de fallar rápido, la
# petición completa quedaba esperando ese tiempo en vez de caer al respaldo.
# 8s, no los 2s que se pidieron originalmente: el propio comentario de este
# archivo documenta respuestas típicas de Groq en 1-3s, así que un corte a
# 2s dispararía el respaldo en una fracción real de respuestas normales
# (cualquier variación de red o un caso con reasoning_effort más largo), sin
# ganar nada -- el respaldo (OpenAI, pago) empezaría a absorber tráfico que
# Groq habría resuelto bien un segundo después. 8s da margen generoso sobre
# el caso normal y sigue cortando mucho antes del cuelgue real que este
# cambio busca evitar. Ajustar con datos reales de latencia (Sentry) si se
# observa que 8s sigue siendo demasiado laxo o demasiado agresivo.
GROQ_TIMEOUT_SEGUNDOS = float(os.getenv("GROQ_TIMEOUT_SEGUNDOS", "8.0"))

groq_client = OpenAI(
    api_key=os.environ["GROQ_API_KEY"], base_url="https://api.groq.com/openai/v1",
    timeout=GROQ_TIMEOUT_SEGUNDOS, max_retries=0,
)

# ─── Respaldo NVIDIA NIM — RETIRADO el 2026-08-20 ─────────────────────────────
# Se probó del 2026-08-02 al 2026-08-20 como segundo nivel de respaldo. Se
# retira por decisión explícita del usuario: la latencia real (20s a 199s en
# pruebas reales, hardware free tier no es LPU) hacía que la app se quedara
# "colgada" en vez de responder rápido, y ya existe un respaldo mejor y
# pagado (OpenAI, ver abajo) que no tiene ese problema de inconsistencia.
# Dos niveles (Groq -> OpenAI) son más simples de operar y más predecibles
# que tres. Si se necesita reactivar, el código completo está en el
# historial de git (commit anterior a este cambio).

# ─── Respaldo OpenAI (segundo nivel) ──────────────────────────────────────────
# Agregado 2026-08-20: Groq se agota casi a diario con el volumen real del
# piloto (200K TPD, confirmado agotado múltiples veces en la misma sesión).
# El usuario financia esto con crédito propio de OpenAI ($9, comprado
# explícitamente para este uso). gpt-4o-mini (no gpt-4o): basta para
# síntesis fiel de un contexto RAG ya recuperado -- no requiere razonamiento
# profundo -- y es ~15x más barato que gpt-4o, así que $9 rinde meses de uso
# ocasional como respaldo, no como motor principal.
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
_openai_api_key = os.getenv("OPENAI_API_KEY")
OPENAI_TIMEOUT_SEGUNDOS = 20.0
openai_client = (
    OpenAI(api_key=_openai_api_key, timeout=OPENAI_TIMEOUT_SEGUNDOS, max_retries=0)
    if _openai_api_key else None
)
AVISO_SIN_RESPALDO = ("OPENAI_API_KEY no configurada: la cadena es Groq -> OpenAI y falta el respaldo. Si Groq falla, el chat responde que la IA no está disponible.")
if openai_client is None:
    log.warning(AVISO_SIN_RESPALDO)

# Issue #53 (2026-09-17): GROQ_API_KEY es la MISMA en CI y en producción --
# cada corrida de la batería de regresión de CI (~125 preguntas, cada una
# una llamada LLM real) gasta cuota real de producción. Además, la cuota
# diaria de Groq (200K tokens) parece ser una ventana móvil de 24h, no un
# reset a hora fija: confirmado en vivo que 8h después de agotarse seguía
# reportando ~199.800/200.000 usados. Esta bandera (solo para CI, la cuota
# de Groq en producción queda intacta) salta Groq por completo y va directo
# a OpenAI -- no consume ni un token de Groq al correr la batería completa.
LLM_FORZAR_OPENAI = os.getenv("LLM_FORZAR_OPENAI", "false").lower() == "true"


# Tope de tokens de una respuesta del chat. 700 venía del proxy de DigitalOcean (cortaba a ~30 s);
# en AWS Lambda el límite es la función (120 s) y Groq genera cientos de tokens por segundo, así
# que el tope ya no lo impone el tiempo. Con 700, las respuestas con tablas se cortaban a mitad
# de frase sin aviso (visto en producción 2026-12-11). Ajustable sin tocar código.
MAX_TOKENS_RESPUESTA = int(os.getenv("MAX_TOKENS_RESPUESTA", "1600"))

AVISO_RESPUESTA_RECORTADA = (
    "\n\n_(La respuesta llegó al límite de longitud y quedó incompleta. "
    "Pregunta por el punto que necesites y lo desarrollo aparte.)_"
)


def _con_aviso_si_recortada(contenido: str, finish_reason: Optional[str]) -> str:
    """finish_reason == "length": el modelo se quedó sin tokens a mitad de la respuesta. Antes se
    devolvía tal cual y el usuario veía una frase cortada sin saber por qué."""
    if finish_reason == "length":
        log.warning("Respuesta del LLM recortada por max_tokens (finish_reason=length).")
        return contenido.rstrip() + AVISO_RESPUESTA_RECORTADA
    return contenido


def _llamar_groq(messages: list, max_tokens: int, timeout: float) -> Optional[str]:
    response = groq_client.chat.completions.create(
        model=GROQ_MODEL, messages=messages, temperature=0.1,
        max_tokens=max_tokens, extra_body={"reasoning_effort": "low"}, timeout=timeout,
    )
    if response.usage is not None:
        _registrar_uso_groq(response.usage.total_tokens)
        politica_llm.registrar_uso("groq", response.usage.prompt_tokens or 0, response.usage.completion_tokens or 0)
    contenido = response.choices[0].message.content
    return _con_aviso_si_recortada(contenido, response.choices[0].finish_reason) if contenido else contenido


def _llamar_llm_con_respaldo(messages: list, max_tokens_groq: int = 700) -> str:
    """Intenta Groq, luego OpenAI, en ese orden -- el respaldo solo se
    prueba si Groq falló por capacidad/red/tamaño (nunca por un bug propio
    como 400/401/403/404/422, que el respaldo fallaría igual o peor,
    enmascarando el error real). Usado por _generar_respuesta() y
    ask_precios() -- unificado aquí para no duplicar la lógica en dos
    sitios. Lanza RespuestaIAIndisponibleError solo si ambos fallan o
    OpenAI no está configurado.

    #255: ante 429, red/timeout o 5xx, Groq se reintenta con espera exponencial y jitter
    (politica_llm), salvo que pida esperar demasiado (cuota diaria agotada). Toda la solicitud
    tiene un plazo total: cada llamada recibe como timeout lo que queda, sin pasar de su propio
    límite. El 413 no se reintenta: el mismo contexto volvería a ser demasiado grande.

    Si LLM_FORZAR_OPENAI está activo (solo CI, ver issue #53), Groq ni
    siquiera se llama -- va directo a OpenAI, para no gastar la cuota
    compartida con producción."""
    plazo = politica_llm.Plazo()
    if not LLM_FORZAR_OPENAI:
        intento = 0
        while True:
            timeout = plazo.timeout_para(GROQ_TIMEOUT_SEGUNDOS)
            if timeout is None:
                log.warning("Sin plazo para otro intento de Groq, intentando respaldo OpenAI.")
                break
            try:
                contenido = _llamar_groq(messages, max_tokens_groq, timeout)
                if contenido:
                    return contenido
                log.warning("Groq devolvió respuesta vacía, intentando respaldo OpenAI.")
                break
            except (RateLimitError, APIConnectionError, InternalServerError) as e:
                espera = politica_llm.espera_antes_de_reintentar(intento, e, plazo, hay_respaldo=openai_client is not None)
                if espera is None:
                    log.warning(f"Groq no disponible ({type(e).__name__}) tras {intento + 1} intento(s), intentando respaldo OpenAI: {e}")
                    break
                log.info(f"Groq no disponible ({type(e).__name__}), reintento {intento + 1} en {espera:.2f} s.")
                politica_llm.dormir(espera)
                intento += 1
            except APIStatusError as e:
                if e.status_code != 413:
                    raise
                log.warning(f"Groq rechazó la petición por tamaño de contexto (413), intentando respaldo OpenAI: {e}")
                break

    timeout = plazo.timeout_para(OPENAI_TIMEOUT_SEGUNDOS)
    if openai_client is not None and timeout is not None:
        try:
            response = openai_client.chat.completions.create(
                model=OPENAI_MODEL, messages=messages, temperature=0.1, max_tokens=max_tokens_groq, timeout=timeout,
            )
            if response.usage is not None:
                _registrar_uso_openai(response.usage.prompt_tokens, response.usage.completion_tokens)
                politica_llm.registrar_uso("openai", response.usage.prompt_tokens, response.usage.completion_tokens)
            contenido = response.choices[0].message.content
            if contenido:
                log.info(f"Respuesta generada con respaldo OpenAI ({OPENAI_MODEL}) porque Groq no estaba disponible.")
                return _con_aviso_si_recortada(contenido, response.choices[0].finish_reason)
        except Exception as e:
            log.error(f"Respaldo OpenAI también falló: {e}", exc_info=True)

    raise RespuestaIAIndisponibleError(
        "Groq y el respaldo OpenAI no pudieron generar una respuesta. Intenta de nuevo en unos minutos."
    )


class RespuestaIAIndisponibleError(RuntimeError):
    """Ni Groq ni el respaldo OpenAI pudieron generar una respuesta."""


# ─── Alerta de cuota diaria de Groq ───────────────────────────────────────────
# Encontrado el 2026-08-01: la cuota free de Groq (200K tokens/día) se agotó
# solo con el volumen de pruebas de una sesión, y nadie se enteró hasta que
# el pipeline empezó a fallar de verdad. Antes de hoy no se registraba ni un
# solo token real consumido — esto lo corrige: cuenta tokens reales de cada
# respuesta exitosa de Groq (response.usage.total_tokens, viene gratis en
# cada respuesta, no hay que estimarlo) y dispara UNA alerta a Sentry cuando
# se cruza el umbral, no una por cada request restante del día (eso solo
# generaría ruido). Contador en memoria del proceso — se reinicia solo (no
# hace falta lógica de reset explícita) porque compara la fecha en cada
# actualización.
GROQ_LIMITE_DIARIO_TOKENS = int(os.getenv("GROQ_LIMITE_DIARIO_TOKENS", "200000"))
GROQ_UMBRAL_ALERTA_PCT = float(os.getenv("GROQ_UMBRAL_ALERTA_PCT", "0.8"))

_uso_groq_hoy = {"fecha": None, "tokens": 0, "alertado": False}


def _registrar_uso_groq(tokens_usados: int) -> None:
    import datetime

    hoy = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    if _uso_groq_hoy["fecha"] != hoy:
        _uso_groq_hoy["fecha"] = hoy
        _uso_groq_hoy["tokens"] = 0
        _uso_groq_hoy["alertado"] = False

    _uso_groq_hoy["tokens"] += tokens_usados
    umbral = GROQ_LIMITE_DIARIO_TOKENS * GROQ_UMBRAL_ALERTA_PCT

    if not _uso_groq_hoy["alertado"] and _uso_groq_hoy["tokens"] >= umbral:
        _uso_groq_hoy["alertado"] = True
        mensaje = (
            f"Cuota de Groq al {_uso_groq_hoy['tokens'] / GROQ_LIMITE_DIARIO_TOKENS * 100:.0f}% "
            f"del límite diario ({_uso_groq_hoy['tokens']}/{GROQ_LIMITE_DIARIO_TOKENS} tokens). "
            "El respaldo OpenAI entra automáticamente si Groq se agota."
        )
        log.warning(mensaje)
        try:
            import sentry_sdk
            sentry_sdk.capture_message(mensaje, level="warning")
        except Exception:
            # sentry_sdk no instalado/configurado — el log.warning de arriba
            # ya deja rastro en CloudWatch (AWS Lambda, desde el
            # 2026-12-09) aunque no llegue a Sentry.
            pass


# ─── Costo real del respaldo OpenAI (idea 2 del roadmap de costos) ───────────
# Agregado 2026-09-16: antes de este cambio, cada llamada exitosa al
# respaldo OpenAI (línea de arriba) no dejaba ningún rastro de cuánto costó
# -- el único contador real del archivo era el de Groq (gratis). El respaldo
# es la única pierna paga de todo `_llamar_llm_con_respaldo`, así que es la
# que de verdad hay que ver en dinero real, no solo en tokens.
# Precios verificados en vivo (WebSearch, 2026-09-16, múltiples fuentes de
# agosto 2026 coinciden): gpt-4o-mini = $0.15 / 1M tokens de entrada,
# $0.60 / 1M tokens de salida -- USD, sin caché de prompt (no se está usando
# acá). Se separan entrada/salida (no total_tokens) porque el precio real es
# 4x distinto entre uno y otro -- un total_tokens ciego subestimaría el
# costo real en preguntas con contexto largo y respuesta corta (el caso
# típico de este RAG).
OPENAI_PRECIO_USD_POR_TOKEN_ENTRADA = 0.15 / 1_000_000
OPENAI_PRECIO_USD_POR_TOKEN_SALIDA = 0.60 / 1_000_000

_uso_openai_hoy = {"fecha": None, "tokens_entrada": 0, "tokens_salida": 0, "costo_usd": 0.0, "llamadas": 0}


def _registrar_uso_openai(tokens_entrada: int, tokens_salida: int) -> None:
    """Mismo patrón que _registrar_uso_groq -- contador en memoria del
    proceso, se reinicia solo comparando la fecha UTC en cada actualización.
    A diferencia de Groq (cuota gratis con techo), acá no hay umbral de
    alerta por token: cada llamada es dinero real desde la primera, así que
    el número visible en /health?deep=true (ver apps/api/main.py) es el
    costo acumulado del día, no un porcentaje de cuota."""
    import datetime

    hoy = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    if _uso_openai_hoy["fecha"] != hoy:
        _uso_openai_hoy["fecha"] = hoy
        _uso_openai_hoy["tokens_entrada"] = 0
        _uso_openai_hoy["tokens_salida"] = 0
        _uso_openai_hoy["costo_usd"] = 0.0
        _uso_openai_hoy["llamadas"] = 0

    _uso_openai_hoy["tokens_entrada"] += tokens_entrada
    _uso_openai_hoy["tokens_salida"] += tokens_salida
    _uso_openai_hoy["costo_usd"] += (
        tokens_entrada * OPENAI_PRECIO_USD_POR_TOKEN_ENTRADA
        + tokens_salida * OPENAI_PRECIO_USD_POR_TOKEN_SALIDA
    )
    _uso_openai_hoy["llamadas"] += 1


def uso_openai_hoy() -> dict:
    """Snapshot de solo lectura del uso pago de HOY -- cuántas veces entró
    el respaldo OpenAI (= cuántas veces Groq no alcanzó) y cuánto costó en
    USD real, no una estimación de plan."""
    return {**_uso_openai_hoy, "costo_usd": round(_uso_openai_hoy["costo_usd"], 4)}


# ─── Caché de respuestas exactas (idea 2, la parte barata) ───────────────────
# Agregado 2026-09-16: "misma pregunta = costo cero", sin Redis/Memorystore
# -- Supabase ya está pagado y ya es compartido entre instancias de Cloud
# Run (a diferencia de un cache en memoria de proceso, que no sobrevive un
# cold start ni se comparte si max-instances > 1). Tabla:
# rag_cache_respuestas (migración 20260916143000).
#
# Solo coincidencia EXACTA de pregunta normalizada -- nunca similitud
# semántica: dos preguntas "parecidas" pueden tener respuestas correctas
# distintas, cachear por similitud arriesgaría servir la respuesta
# equivocada para ahorrar un llamado a Groq (que ya es gratis, el ahorro
# real acá es de LATENCIA para el usuario, no solo de dinero).
RAG_CACHE_TTL_DIAS = int(os.getenv("RAG_CACHE_TTL_DIAS", "30"))

# Bug real encontrado 2026-09-16 (mismo día que se agregó el caché,
# verificando el CI del PR #50): test_rag_nsr10_regresion.py/
# test_rag_motores_regresion.py corren contra el Supabase REAL de
# producción (mismas credenciales que /ask en vivo) y usan
# pytest.mark.flaky(reruns=1) para tolerar la variación normal de
# fraseo del LLM entre corridas -- pero el caché de arriba interceptaba
# esos reintentos y devolvía la MISMA respuesta ya guardada, anulando
# por completo esa red de seguridad. Peor: cada re-ejecución del mismo
# job de CI (ej. 3 pushes seguidos a un PR) volvía a servir la primera
# respuesta generada, "congelando" un resultado (bueno o malo) en vez
# de darle a cada corrida una oportunidad real de generación fresca.
# Confirmado en vivo: las ~125 preguntas de la batería completa
# quedaron con hits=2 a 7 tras 3 corridas de CI del mismo PR. Se
# desactiva el caché explícitamente en el job de CI (ver ci.yml,
# RAG_CACHE_DISABLED=true) -- en producción real sigue activo.
RAG_CACHE_DISABLED = os.getenv("RAG_CACHE_DISABLED", "false").lower() == "true"

# Nivel 1 en memoria del proceso (2026-11-16, descarga de Supabase para seguir en el plan gratuito): Supabase queda como
# nivel 2, compartido entre instancias y sobreviviente a reinicios. Un acierto de nivel 1 no viaja a Supabase; un acierto
# de nivel 2 hace UNA lectura (antes eran dos: lectura + UPDATE del contador `hits`, que era el 34 % de las operaciones
# sobre la tabla) y sube la entrada al nivel 1. La entrada del nivel 1 guarda su `expira_en` de Supabase: nunca se sirve
# algo que en Supabase ya expiró. El contador de aciertos vive en memoria (uso_cache_hoy).
RAG_CACHE_L1_HORAS = float(os.getenv("RAG_CACHE_L1_HORAS", "6"))
# Diagnóstico de rag_cache_respuestas (2026-11-16): 190 de 222 filas estaban vencidas (nunca se borraban) y cada fila
# pesaba ~9,8 KB porque guardaba `contextos_recuperados` (el texto completo de los trozos, que FastAPI ni siquiera devuelve:
# solo lo usan las evaluaciones RAGAS, que ahora corren con la caché apagada). Se guarda sin ese campo y se purgan las
# vencidas como máximo una vez por hora por instancia.
_CAMPOS_NO_CACHEADOS = ("contextos_recuperados",)
RAG_CACHE_PURGA_S = float(os.getenv("RAG_CACHE_PURGA_S", "3600"))
_ultima_purga_cache = {"t": None}

try:
    from cache import TTLCache as _TTLCache          # apps/api/cache.py (en la API está en sys.path)
    _cache_l1 = _TTLCache(ttl_seconds=RAG_CACHE_L1_HORAS * 3600, max_size=int(os.getenv("RAG_CACHE_L1_MAX", "2000")))
except ImportError:                                  # scripts sueltos sin la API: solo nivel 2, como antes
    _cache_l1 = None


# #193: la clave lleva la versión de los datos de los que salió la respuesta. Antes era solo ruta|pregunta y una
# corrección del corpus (Decreto 1711, Supía, B.6) seguía sirviendo la respuesta vieja hasta 30 días. La versión es el
# hash de contenido del índice local horneado en la imagen (#1061): cambia con cualquier texto o embedding nuevo y deja
# como miss todo lo guardado con el corpus anterior. RAG_CACHE_VERSION permite invalidar a mano cuando se corrige una
# tabla que no entra en el índice (p. ej. nsr10_apendice_a4_municipios) sin redesplegar.
RAG_CACHE_VERSION = os.getenv("RAG_CACHE_VERSION", "1")


def version_datos_cache() -> str:
    idx = _indice_local()
    hd = (getattr(idx, "manifiesto", None) or {}).get("hash_datos") if idx is not None else None
    return f"k{VERSION_CLAVE}:m{RAG_CACHE_VERSION}:" + (f"d{hd[:16]}" if hd else "rpc")


def _hash_cache(ruta: str, pregunta_normalizada: str) -> str:
    return hashlib.sha256(f"{version_datos_cache()}|{ruta}|{pregunta_normalizada}".encode("utf-8")).hexdigest()


_uso_cache_hoy = {"fecha": None, "hits": 0, "misses": 0, "hits_l1": 0, "hits_l2": 0}


def _registrar_cache(hit: bool, nivel: Optional[int] = None) -> None:
    import datetime

    hoy = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    if _uso_cache_hoy["fecha"] != hoy:
        _uso_cache_hoy.update(fecha=hoy, hits=0, misses=0, hits_l1=0, hits_l2=0)
    _uso_cache_hoy["hits" if hit else "misses"] += 1
    if hit and nivel in (1, 2):
        _uso_cache_hoy[f"hits_l{nivel}"] += 1


def uso_cache_hoy() -> dict:
    """Snapshot de solo lectura del uso del caché de HOY -- cuántas
    preguntas se sirvieron gratis desde caché vs. cuántas fueron a la
    pipeline real (retrieval + LLM)."""
    return dict(_uso_cache_hoy)


def _buscar_en_cache(ruta: str, question: str) -> Optional[dict]:
    """None si no hay entrada válida (miss real, o expiró) -- nunca lanza:
    un fallo de Supabase acá no debe tumbar una pregunta que sí puede
    responderse por la vía normal, solo pierde el ahorro de esta vez."""
    if RAG_CACHE_DISABLED:
        return None

    import datetime

    pregunta_normalizada = clave_pregunta(question)
    cache_id = _hash_cache(ruta, pregunta_normalizada)
    ahora = datetime.datetime.now(datetime.timezone.utc)
    if _cache_l1 is not None:
        en_l1 = _cache_l1.get(cache_id)
        if en_l1 is not None and en_l1[1] > ahora:
            _registrar_cache(hit=True, nivel=1)
            return {**en_l1[0], "desde_cache": True}
    try:
        res = (
            sb.table("rag_cache_respuestas")
            .select("respuesta, expira_en")
            .eq("id", cache_id)
            .limit(1)
            .execute()
        )
    except Exception as e:
        log.warning(f"Caché de respuestas no disponible (lectura): {e}")
        _registrar_cache(hit=False)
        return None

    if not res.data:
        _registrar_cache(hit=False)
        return None

    fila = res.data[0]
    expira_en = datetime.datetime.fromisoformat(fila["expira_en"].replace("Z", "+00:00"))
    if expira_en < ahora:
        _registrar_cache(hit=False)
        return None

    # Sin UPDATE del contador `hits` (escritura por cada acierto): el conteo queda en memoria (uso_cache_hoy).
    if _cache_l1 is not None:
        _cache_l1.set(cache_id, (fila["respuesta"], expira_en))
    _registrar_cache(hit=True, nivel=2)
    return {**fila["respuesta"], "desde_cache": True}


def _guardar_en_cache(ruta: str, question: str, respuesta: dict) -> None:
    """Best-effort -- un fallo al guardar en caché nunca debe afectar la
    respuesta que ya se le va a devolver al usuario."""
    if RAG_CACHE_DISABLED:
        return

    import datetime

    pregunta_normalizada = clave_pregunta(question)
    cache_id = _hash_cache(ruta, pregunta_normalizada)
    respuesta = {k: v for k, v in respuesta.items() if k not in _CAMPOS_NO_CACHEADOS}
    expira_en = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=RAG_CACHE_TTL_DIAS)
    if _cache_l1 is not None:
        _cache_l1.set(cache_id, (respuesta, expira_en))
    try:
        sb.table("rag_cache_respuestas").upsert({
            "id": cache_id,
            "ruta": ruta,
            "pregunta_normalizada": pregunta_normalizada,
            "respuesta": respuesta,
            "expira_en": expira_en.isoformat(),
        }, on_conflict="id").execute()
    except Exception as e:
        log.warning(f"Caché de respuestas no disponible (escritura): {e}")
    _purgar_cache_vencida()


def _purgar_cache_vencida() -> None:
    """Borra las filas vencidas de rag_cache_respuestas (nunca se sirven: _buscar_en_cache revisa expira_en), como máximo
    una vez cada RAG_CACHE_PURGA_S por instancia. Best-effort, igual que el resto de la caché."""
    import datetime

    t = time.monotonic()
    if _ultima_purga_cache["t"] is not None and t - _ultima_purga_cache["t"] < RAG_CACHE_PURGA_S:
        return
    _ultima_purga_cache["t"] = t
    try:
        sb.table("rag_cache_respuestas").delete().lt("expira_en", datetime.datetime.now(datetime.timezone.utc).isoformat()).execute()
    except Exception as e:
        log.warning(f"Caché de respuestas: no se pudieron purgar las vencidas: {e}")


def uso_groq_hoy() -> dict:
    """Para exponer en /health?deep=true — visibilidad sin esperar la alerta."""
    return dict(_uso_groq_hoy)


# Candados de carga (2026-12-11): en AWS Lambda el hilo de precalentamiento y la primera consulta cargaban el MISMO
# modelo a la vez (dos "Loading SentenceTransformer" en el registro, 1,68 GB de RAM y el doble de CPU en el arranque
# en frío). @lru_cache no impide eso: solo guarda el resultado cuando la primera carga termina.
_lock_embedding = threading.Lock()
_lock_reranker = threading.Lock()


def _embedding_model():
    with _lock_embedding:
        return _cargar_embedding_model()


def _reranker_model():
    with _lock_reranker:
        return _cargar_reranker_model()


@lru_cache(maxsize=1)
def _cargar_embedding_model():
    # Fuerza modo offline: el modelo ya está en caché local (~/.cache/huggingface).
    # Sin esto, sentence-transformers intenta primero contactar HF Hub para
    # revisar actualizaciones y, sin token, puede colgarse por rate-limit.
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(EMBEDDING_MODEL_NAME)


@lru_cache(maxsize=1)
def _cargar_reranker_model():
    """Mismo patrón que _embedding_model() -- cacheado, carga perezosa (solo
    la primera vez que se necesita, no al importar el módulo). CrossEncoder
    es parte de sentence-transformers, ya instalado -- ver RERANKER_MODEL_NAME
    arriba para el porqué de este modelo específico."""
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from sentence_transformers import CrossEncoder
    return CrossEncoder(RERANKER_MODEL_NAME)


# Peso del cross-encoder en el score combinado (ver _rerank_chunks). 1.0
# sería reemplazar el RRF por completo -- exactamente lo que se probó
# primero (2026-08-27) y midió con RAGAS: mejoró context_precision
# (0.743 -> 0.793) pero empeoró faithfulness/answer_relevancy/recall,
# porque el cross-encoder evalúa cada chunk AISLADO de los demás y puede
# descartar un fragmento que el RRF sí tenía bien rankeado en preguntas
# compuestas (ej. "factores phi para tracción Y cortante" perdió el
# fragmento de tracción por completo, recall de esa pregunta se fue a
# 0.0). 0.7 -- el cross-encoder pesa más que el RRF pero ya no lo
# reemplaza -- es un punto de partida razonable, no un valor definitivo:
# ajustar según lo que mida la próxima corrida real de RAGAS.
PESO_RERANKER = 0.7


def _con_articulos_fijos(query: str, chunks: list["ChunkResult"], top_k: int) -> list["ChunkResult"]:
    """Pone primero los artículos que responden una cuantía o el f'c mínimo y conserva el resto (#1540). Sin índice local no cambia nada."""
    idx = _indice_local()
    numerales = articulos_fijos.numerales_para(query) if idx is not None else {}
    if not numerales:
        return chunks
    fijos: dict[str, ChunkResult] = {}
    vistos = set()
    for fila in idx.fragmentos_de_numerales(tuple(numerales)):
        c, num = _chunk_de_fila(fila), fila.metadata["numeral"]
        vistos.add(c.identidad)
        if num in fijos and num in articulos_fijos.SIN_CONTINUACION:
            continue
        if num in fijos:                       # la continuación va pegada: el corte caía entre «No.» y «5»
            fijos[num].contenido += f" {c.contenido}"
        else:
            c.contenido = f"[Aplica a: {numerales[num]}] {c.contenido}"
            fijos[num] = c
    for num, c in fijos.items():
        if num in articulos_fijos.FORMULAS:
            c.contenido += f"\n{articulos_fijos.FORMULAS[num]}"
    resto = [c for c in chunks if c.identidad not in vistos]
    for c in resto:                            # un artículo de cuantía de OTRO elemento también dice a cuál aplica
        if caso := articulos_fijos.caso_de(c.contenido):
            c.contenido = f"[Aplica a: {caso}] {c.contenido}"
    return (list(fijos.values()) + resto)[:max(top_k, len(fijos))]


# Caracteres que se agregan a los top_k fragmentos hallados para completar artículos (#1544). Son unos 900 tokens más por
# pregunta (3,9 caracteres por token, medido): el plan gratuito de Groq da 8000 por minuto, con la respuesta incluida.
EXTRA_ARTICULO, EXTRA_TOTAL = 1800, 3500
AVISO_ARTICULO_PARCIAL = "[Texto parcial: este artículo tiene más condiciones o valores que no están aquí. Dilo al responder.]"


def _articulos_completos(chunks: list["ChunkResult"], top_k: int) -> list["ChunkResult"]:
    """Une los fragmentos de un mismo artículo de la NSR-10 y agrega los que faltan, empezando por el más relevante.

    El corpus parte los artículos por frases: llegaba «90 % en una planta y salidas al exterior» sin el fragmento con las
    otras dos condiciones, y el modelo respondía que no había más (4 de 16 fallos de la medición). Nunca quita un
    fragmento hallado; si el artículo no cabe entero, lo avisa. Sin índice local no cambia nada."""
    idx = _indice_local()
    if idx is None:
        return chunks[:top_k]
    grupos: dict[tuple, tuple[ChunkResult, list[str], set[int]]] = {}
    fijos: set[tuple[str, str]] = set()
    salida: list[ChunkResult] = []
    for c in chunks[:top_k]:
        clave = (c.norma, c.seccion)
        if clave in fijos:
            continue
        art = None if c.contenido.startswith("[Aplica a: ") else idx.articulo_de(c.chunk_id, c.seccion)
        if clave in grupos and art:
            grupos[clave][2].add(art[0])
            continue
        if art:
            grupos[clave] = (c, art[1], {art[0]})
        elif c.contenido.startswith("[Aplica a: "):
            fijos.add(clave)
        salida.append(c)
    libre = EXTRA_TOTAL
    for c, partes, hay in grupos.values():
        if len(partes) == 1:
            continue
        cupo = min(EXTRA_ARTICULO, libre)
        a, b = min(hay), max(hay)
        orden = [i for i in range(a, b) if i not in hay]                       # primero los huecos, luego hacia los lados
        for d in range(1, len(partes)):
            orden += [i for i in (b + d, a - d) if 0 <= i < len(partes)]
        for i in orden:
            if len(partes[i]) > cupo:
                break
            hay.add(i)
            cupo -= len(partes[i])
            libre -= len(partes[i])
        texto, previo = "", None
        for i in sorted(hay):
            texto += ("" if previo is None else " " if i == previo + 1 else " […] ") + partes[i]
            previo = i
        c.contenido = formulas_texto.simbolos_de_norma(c.norma, texto) + ("" if len(hay) == len(partes) else f"\n{AVISO_ARTICULO_PARCIAL}")
    # Los puestos que dejó la unión se llenan con los siguientes candidatos, mientras quepan
    for c in chunks[top_k:]:
        if len(salida) == top_k or len(c.contenido) > libre:
            break
        if (c.norma, c.seccion) not in grupos and (c.norma, c.seccion) not in fijos:
            salida.append(c)
            libre -= len(c.contenido)
    return salida


def _rerank_chunks(query: str, chunks: list["ChunkResult"], top_k: int) -> list["ChunkResult"]:
    """Reordena `chunks` combinando el score original de búsqueda híbrida
    (RRF de KNN + full-text) con el del cross-encoder (relevancia real
    query-vs-contenido, par a par) -- no reemplaza uno por el otro, ver
    PESO_RERANKER arriba para el motivo real medido con RAGAS de por qué
    un reemplazo puro es peor que combinarlos. Ambos scores vienen en
    escalas distintas (RRF ~0-1, cross-encoder logit sin acotar) -- se
    normalizan min-max dentro del propio pool de candidatos antes de
    combinar, no tienen unidades comparables de otra forma.

    Sin chunks o con 1 solo, no hay nada que reordenar -- se devuelve tal
    cual para no pagar el costo del modelo en vano."""
    if len(chunks) <= 1:
        return chunks
    modelo = _reranker_model()
    pares = [(query, c.contenido) for c in chunks]
    puntajes_ce = list(modelo.predict(pares))
    puntajes_rrf = [c.score for c in chunks]

    def _normalizar(valores: list[float]) -> list[float]:
        lo, hi = min(valores), max(valores)
        if hi - lo < 1e-9:
            return [0.5] * len(valores)  # todos iguales -- no distorsionar con 0/1 arbitrario
        return [(v - lo) / (hi - lo) for v in valores]

    ce_norm = _normalizar(puntajes_ce)
    rrf_norm = _normalizar(puntajes_rrf)
    combinados = [
        PESO_RERANKER * ce + (1 - PESO_RERANKER) * rrf
        for ce, rrf in zip(ce_norm, rrf_norm)
    ]
    reordenados = sorted(zip(chunks, combinados), key=lambda par: par[1], reverse=True)
    return [c for c, _ in reordenados[:top_k]]


def _seleccionar_contexto(question: str, candidatos: list["ChunkResult"], top_k: int) -> list["ChunkResult"]:
    """Los top_k artículos que llegan al modelo. Se reordena el doble: al unir fragmentos del mismo artículo quedan puestos
    libres para otros."""
    propios = _complementos(question)
    vistos = {c.identidad for c in propios}
    reordenados = _rerank_chunks(question, [c for c in candidatos if c.identidad not in vistos], top_k * 2)
    fijos = _con_articulos_fijos(question, propios + reordenados, top_k * 2)
    salida = _articulos_completos(fijos, top_k)
    cupo = complementos_nsr10.MAX_FORMULAS
    for c in salida:                           # al final: así ningún paso anterior confunde la nota con texto de la norma
        nota = complementos_nsr10.notas(c.norma, c.seccion, c.contenido, cupo)
        c.contenido += nota
        cupo -= len(nota)
    return salida


def _complementos(question: str) -> list["ChunkResult"]:
    """Artículos que la base no tiene o que el buscador deja fuera, cuando la pregunta trata de ellos (#1544)."""
    propios = [ChunkResult(f"complemento-{n}", norma, n, texto, 1.0, estado_vigencia="vigente")     # como el resto de la NSR-10 en el registro
               for n, (norma, texto) in complementos_nsr10.ausentes_para(question).items()]
    idx, numerales = _indice_local(), complementos_nsr10.guardados_para(question)
    if idx is not None and numerales:
        propios += [_chunk_de_fila(f) for f in idx.fragmentos_de_numerales(numerales)]
    return propios


# ─── DESCOMPOSICIÓN DE CONSULTAS COMPUESTAS (issue #30) ──────────────────────
# Motivado por la investigación real del bug de search_knowledge (2026-08-27,
# ver project_structai_ragas_baseline en memoria): la pregunta "factores phi
# para tracción Y cortante" diluye tanto el embedding que el chunk correcto
# (NSR10-C-C_9_3_2_1) tiene rank semántico puro = 288 sobre 8387 chunks --
# muy malo -- aunque su rank léxico puro es 19 (excelente). Esa vez el fix de
# estabilidad de search_knowledge lo salvó porque la rama léxica tuvo suerte;
# la próxima pregunta compuesta con peor suerte léxica no se salva sola. El
# re-ranking tampoco alcanza: _rerank_chunks evalúa cada chunk AISLADO, así
# que si el candidato de "tracción" nunca entra al pool en primer lugar, no
# hay nada que reordenar (ver comentario de PESO_RERANKER arriba -- el
# reemplazo puro por cross-encoder perdió ese fragmento por completo).
#
# El fix real es en la RECUPERACIÓN, no en el ranking: separar la pregunta en
# sub-preguntas independientes ANTES de buscar, y fusionar los candidatos de
# cada una. Se usa un LLM barato (mismo respaldo Groq->OpenAI que el resto
# del pipeline) en vez de una heurística de regex porque distinguir "dos
# conceptos independientes" ("tracción Y cortante", dos secciones distintas)
# de "un solo hecho con dos valores de la misma fila" ("Aa Y Av para
# Barranquilla", ya cubierto por A-Aa-Av-Barranquilla en
# test_rag_nsr10_regresion.py) es semántico, no sintáctico -- una regex sobre
# conjunciones se habría equivocado con ese segundo caso.
#
# Costo real, no ocultado: esto agrega una llamada a LLM en TODA pregunta
# (antes de este cambio, ask() no llamaba al LLM hasta la síntesis final) --
# el prompt es corto (sin system prompt, no se beneficia del cache de Groq)
# y max_tokens_groq bajo, pero sigue siendo una llamada real que acelera el
# consumo de la cuota diaria de Groq (ver GROQ_LIMITE_DIARIO_TOKENS). Si esto
# se vuelve un problema medido (no hipotético), la primera palanca es un
# pre-filtro barato (regex) que solo dispare esta llamada cuando ya hay una
# señal sintáctica de conjunción -- no implementado todavía porque no hay
# evidencia hoy de que la cuota se agote por esto específicamente.
_MAX_SUBPREGUNTAS = 3
_MIN_CHARS_SUBPREGUNTA = 15


def _descomponer_pregunta(question: str) -> list[str]:
    """Si `question` combina 2+ conceptos independientes que competirían por
    el mismo embedding, la separa en sub-preguntas autocontenidas para que
    ask() busque cada una por separado y fusione los candidatos (ver
    _fusionar_candidatos). Degrada SIEMPRE de forma segura a [question] --
    cualquier fallo (red, JSON inválido, forma inesperada) no debe bloquear
    ni cambiar el comportamiento de una pregunta simple."""
    prompt = (
        "Analiza esta pregunta técnica de ingeniería civil/normativa "
        "colombiana. Si combina 2 o más conceptos INDEPENDIENTES que se "
        "responderían con secciones/artículos distintos de la norma (ej. "
        "\"factores phi para tracción Y para cortante\" son dos valores en "
        "secciones distintas), sepárala en sub-preguntas autocontenidas y "
        "completas -- cada una debe poder buscarse sola, sin la otra. Si es "
        "una sola pregunta, o pide un solo hecho aunque mencione 2 valores "
        "de la MISMA fila de tabla/artículo (ej. \"valores de Aa y Av para "
        "Barranquilla\" es una sola consulta a una sola fila), NO la "
        "separes -- devuelve la pregunta original tal cual, sin cambios.\n\n"
        "Responde SOLO con JSON, sin texto adicional ni explicación: "
        '{"subpreguntas": ["...", "..."]}\n\n'
        f"Pregunta: {question}"
    )
    try:
        contenido = _llamar_llm_con_respaldo(
            [{"role": "user", "content": prompt}], max_tokens_groq=250,
        )
        bloque_json = re.search(r"\{.*\}", contenido, re.DOTALL)
        if not bloque_json:
            return [question]
        subpreguntas = json.loads(bloque_json.group(0)).get("subpreguntas")
        if (
            isinstance(subpreguntas, list)
            and 2 <= len(subpreguntas) <= _MAX_SUBPREGUNTAS
            and all(isinstance(s, str) and len(s.strip()) >= _MIN_CHARS_SUBPREGUNTA for s in subpreguntas)
        ):
            return [s.strip() for s in subpreguntas]
    except Exception as e:
        log.warning(f"No se pudo descomponer la pregunta, se usa tal cual: {e}")
    return [question]


def _fusionar_candidatos(chunks_por_pregunta: list[list["ChunkResult"]], limite: int = 60) -> list["ChunkResult"]:
    """Une los candidatos recuperados para cada (sub)pregunta, deduplicando
    por chunk_id -- si el mismo chunk aparece en más de una sub-búsqueda se
    queda con el score más alto, no lo cuenta dos veces -- y trunca al pool
    que se re-rankea después.

    Límite subido de 40 a 60 (issue #59, 2026-09-29): con el corpus ya
    crecido (ingesta masiva de Título F/J), una pregunta descompuesta en 2
    sub-preguntas (issue #30) aporta hasta ~80 candidatos únicos entre
    ambas ramas (norma-filtrada + global) -- confirmado en vivo que el
    chunk correcto de C.9.3.2.1 (factores phi tracción/cortante) rankeaba
    en las posiciones 43 y 51 de 79, justo por fuera del límite de 40
    anterior. El cross-encoder sigue siendo el que decide el orden final
    (ver PESO_RERANKER) -- esto solo le da margen real para considerar
    candidatos que antes se descartaban ANTES de que pudiera evaluarlos."""
    mejores: dict[tuple[str, str, str], "ChunkResult"] = {}
    for chunks in chunks_por_pregunta:
        for c in chunks:
            actual = mejores.get(c.identidad)
            if actual is None or c.score > actual.score:
                mejores[c.identidad] = c
    return sorted(mejores.values(), key=lambda x: x.score, reverse=True)[:limite]


@dataclass
class ChunkResult:
    chunk_id: str
    norma: str
    seccion: str
    contenido: str
    score: float
    estado_vigencia: Optional[str] = None
    derogada_por: Optional[str] = None
    alcance_derogacion: Optional[str] = None

    @property
    def identidad(self) -> tuple[str, str, str]:
        """Con qué se deduplica (#1377). El id solo no basta: ntc_chunks y motor_chunks numeran por separado."""
        return (str(self.chunk_id), self.norma, self.seccion)

    @property
    def vigente(self) -> bool:
        # #867: solo el registro confirma la vigencia. None (fragmento sin vínculo a normas_registro, o corpus externo
        # como Perú/Ecuador) NO es vigente: sale el aviso "vigencia no confirmada", nunca una vigencia afirmada.
        return self.estado_vigencia == "vigente"

# ─── ROUTER INTELIGENTE ───────────────────────────────────────────────────────
KEYWORD_MAP = {
    "NTC 673":  ["resistencia compresion","cilindro","f'c","ensayo compresion","probeta"],
    "NTC 396":  ["asentamiento","slump","consistencia","cono abrams"],
    "NTC 174":  ["agregado","grava","arena","granulometria","modulo finura"],
    "NTC 121":  ["cemento portland","fraguado","clinker","tipo cemento"],
    "NTC 30":   ["tipo cemento","portland tipo","clasificacion cemento"],
    "NTC 4026": ["bloque estructural","mamposteria","muro portante","Clase A","Clase B"],
    "NTC 4076": ["bloque no estructural","tabiqueria","divisorio"],
    "NTC 3459": ["agua concreto","sulfatos agua","cloruros agua","pH agua"],
    "NTC 1299": ["aditivo","plastificante","retardante","acelerante","superplastificante"],
    "NTC 1032": ["contenido aire","metodo presion","aire atrapado"],
    "NTC 504":  ["refrentado","cilindro refrentado","yeso alta resistencia"],
    "NTC 454":  ["muestra concreto","toma de muestra","muestra compuesta"],
    "NTC 2289": ["acero refuerzo","barra corrugada","fy","ASTM A706","Grado 60"],
    "NTC 1500": ["instalacion hidraulica","fontaneria","desague","sanitaria"],
    # search_knowledge() filtra por ILIKE '%p_norma%' contra nsr10_chunks.capitulo
    # (ej. "NSR-10 Título A — Requisitos Generales (A.2 ...)"). Un filtro genérico
    # "NSR-10" agrupa los 11 títulos en un solo balde y deja que compitan por
    # similitud de coseno sin ninguna otra señal — exactamente la causa de que
    # contenido de un título gane el top-k para preguntas de otro título
    # (confirmado repetidas veces auditando Títulos E/F/G/B/A esta sesión).
    # Palabras clave específicas de título (abajo) permiten un norma_filter más
    # preciso ("NSR-10 Título A") cuando la pregunta lo amerita — sin dejar de
    # tener también la búsqueda global de respaldo (ver ask(), que SIEMPRE
    # agrega norma_filter=None al pool además de estos candidatos).
    # Solo se agregan entradas por título para los que ya tienen contenido real
    # verbatim cargado (A parcial, B, C parcial) — para los que aún no
    # (D/F/G/H/I) no tiene sentido enrutar con precisión a un corpus vacío/
    # sintético.
    "NSR-10 Título A": ["sismorresistente","zona de amenaza sismica","aceleracion pico efectiva",
                 "coeficiente r0","phi_a","phi_p","phi_r","disipacion de energia",
                 "espectro elastico","perfil de suelo","coeficiente de importancia",
                 "sistema de muros de carga","sistema combinado","sistema de portico",
                 "sistema dual","sistema estructural","sistemas estructurales",
                 "resistencia sismica","fuerza horizontal equivalente","analisis dinamico",
                 "deriva maxima","cortante sismico en la base","periodo fundamental",
                 "grado de capacidad de disipacion","des dmo dmi","microzonificacion sismica",
                 "valores de aa","valores de av","coeficiente aa","coeficiente av",
                 "movimientos sismicos de diseño","diseño sismo resistente","diseño sismico"],
    "NSR-10 Título B": ["carga muerta","carga viva","empuje de tierra","fuerzas de viento",
                 "combinacion de carga","esfuerzos de trabajo","reduccion de carga viva",
                 "densidad de materiales de construccion"],
    # Palabras clave de durabilidad/recubrimiento estaban antes en el balde
    # generico "NSR-10" pese a ser especificas de concreto estructural (Titulo
    # C) — corregido junto con la carga del contenido real de C esta sesion.
    "NSR-10 Título C": ["concreto estructural","recubrimiento","recubrimiento minimo",
                 "relacion agua","a/mc","durabilidad concreto","exposicion concreto",
                 "contacto con el suelo","clase de exposicion","resistencia a la compresion",
                 "f'c minimo","f'c no debe ser menor","resistencia promedio requerida",
                 "resistencia minima a la compresion","factor de reduccion de resistencia",
                 "factores de reduccion de resistencia","factores phi","gancho sismico",
                 "porticos especiales resistentes a momento","muros estructurales especiales",
                 "combinacion de carga mayorada","ganchos estandar","cuantia de temperatura",
                 "diametro de doblado","estribos de confinamiento"],
    "NSR-10 Título F": ["estructuras metalicas","estructuras de acero","perfiles laminados",
                 "perfiles tubulares estructurales","pte","dccr","coeficiente de reduccion de resistencia",
                 "resistencia nominal","resistencia de diseño","resistencia requerida",
                 "estructuras formadas en frio","estructuras de aluminio","acero estructural",
                 "acción compuesta","ancho efectivo","aplastamiento","pandeo elastico",
                 "titulo f","título f"],
    "NSR-10":   ["sismo","zona sismica","espectro","NSR-10","tipo de mortero"],
    "Resolución 1409 de 2012": ["trabajo alturas","caida","arnés","linea vida","andamio"],
    "Decreto 1072 de 2015":    ["SGSST","seguridad salud trabajo","SG-SST","PHVA","politica sst","copasst","vigia sst","investigacion de accidentes","indicadores sst","matriz ipvr"],
    "Resolución 0312 de 2019": ["estandares minimos","autoevaluacion sst","plan de mejoramiento","semaforo sst","calificacion sg-sst"],
    "Ley 1562 de 2012":        ["riesgos laborales","accidente de trabajo","enfermedad laboral","arl","cotizacion riesgos laborales","nivel de riesgo empresa","pension de invalidez"],
    "Resolución 5018 de 2019": ["riesgo electrico","sector electrico","alta tension","reglas oro"],
    "Resolución 3232 de 2024": ["licencia urbanistica","curador","tramite","licencia construccion"],
}

def route_query(query: str) -> list[str]:
    """Devuelve las normas más relevantes para la consulta (máx 3).

    Normaliza tildes en ambos lados de la comparación (issue #59) -- sin
    esto, una sub-pregunta generada por _descomponer_pregunta() (el LLM
    devuelve "reducción"/"φ" con acentos) no matcheaba contra KEYWORD_MAP
    (escrito sin tildes, ej. "factor de reduccion de resistencia"),
    dejando target_normas=[] y perdiendo el filtro por Título C que sí
    habría traído el chunk correcto -- confirmado con la pregunta real de
    C.9.3.2.1 (factores phi tracción/cortante), que caía a Título F por
    esta causa exacta."""
    q = _sin_tildes(query.lower())
    scores: dict[str, int] = {}
    for norma, keywords in KEYWORD_MAP.items():
        for kw in keywords:
            if _sin_tildes(kw.lower()) in q:
                scores[norma] = scores.get(norma, 0) + (2 if len(kw) > 8 else 1)
    if not scores:
        return []
    max_s = max(scores.values())
    return [n for n, s in sorted(scores.items(), key=lambda x: -x[1]) if s >= max_s * 0.5][:3]


# Detecta una norma citada EXPLÍCITAMENTE por número+año en la pregunta (ej.
# "según la Resolución 0330 de 2017") -- issue #58: la búsqueda por motor
# (motor_chunks) nunca pasaba norma_filter, a diferencia del camino NSR-10
# (route_query() arriba), así que una pregunta que cita una resolución
# específica competía sin filtro contra TODO el corpus del motor, y una
# norma con muchos chunks (ej. Resolución CRA 955/956, ~2 docenas de
# artículos administrativos) desplazaba por volumen a la norma correcta
# aunque tuviera solo 1-2 chunks. Confirmado con retrieval real: el chunk
# de "dotación bruta" (Resolución 0330 de 2017) rankeaba en la posición 8
# de 50 -- fuera del top 6 -- detrás de puro contenido de CRA 955/956.
#
# El grupo capturado deliberadamente EXCLUYE la palabra acentuada
# ("Resolución"/"Decreto"/"Ley") y se queda solo con el número+año -- mismo
# motivo que el fix de tildes de #59: search_knowledge() filtra con ILIKE
# case-insensitive pero NO accent-insensitive contra motor_chunks.norma_ref
# (que sí lleva tilde, ej. "Resolución 0330 de 2017"), así que incluir la
# palabra con o sin tilde arriesgaba un mismatch silencioso otra vez.
_NORMA_EXPLICITA_RE = re.compile(
    r"(?:resoluci[oó]n\s+(?:cra\s+|invias\s+)?|decreto\s+|ley\s+)(\d+(?:-\d+)?\s+de\s+\d{4})",
    re.IGNORECASE,
)


def detectar_norma_explicita(query: str) -> Optional[str]:
    m = _NORMA_EXPLICITA_RE.search(query)
    return m.group(1) if m else None


# ─── AGENTE DELEGADOR — routing por dominio de ingeniería ────────────────────
# Cada motor tiene su propio corpus de chunks en motor_chunks (columna `motor`).
# Solo se registra aquí un dominio cuando YA tiene chunks reales ingestados
# (ver scripts/ingesta/motores/ingest_motor_chunks.py) — si no, el routing lo dejaría cayendo
# a una búsqueda vacía en vez de al RAG normativo general, que sí tiene contenido.
MOTOR_KEYWORD_MAP = {
    "aquai": [
        "acueducto", "alcantarillado", "dotacion", "dotación", "caudal de diseño",
        "poblacion de diseño", "población de diseño", "hazen-williams", "hazen williams",
        "golpe de ariete", "ariete hidraulico", "manning", "estacion de bombeo",
        "estación de bombeo", "ptap", "potabilizacion", "potabilización", "ptar",
        "aguas residuales", "vertimiento", "lodos activados", "uasb", "laguna facultativa",
        "tarifa de acueducto", "cra ", "curva idf", "red de acueducto", "red de alcantarillado",
        "sui", "npsh", "coagulante", "floculacion", "floculación", "sedimentador",
        "caudal contra incendio", "hidrante", "dotacion neta", "dotación neta",
        "planta de tratamiento de agua potable", "reactor uasb",
        "comision de regulacion de agua potable", "comisión de regulación de agua potable",
        "resolucion cra", "resolución cra", "suspension del servicio de acueducto",
        "suspensión del servicio de acueducto", "corte del servicio", "barrido y limpieza",
        "costo de limpieza urbana", "clus", "acuerdo de pago acueducto",
        "progresividad tarifaria", "servicio publico de aseo", "servicio público de aseo",
    ],
    "geopot": [
        "uscs", "clasificacion de suelos", "clasificación de suelos", "limites de atterberg",
        "límites de atterberg", "limite liquido", "límite líquido", "limite plastico",
        "límite plástico", "indice de plasticidad", "índice de plasticidad", "proctor",
        "cbr", "subrasante", "granulometria", "granulometría", "granulometrico",
        "granulométrico", "coeficiente de uniformidad", "coeficiente de curvatura",
        "d60/d10", "d60", "d10", "modulo de finura",
        "módulo de finura", "cilindro de concreto", "resistencia a compresion",
        "resistencia a compresión", "asentamiento", "slump", "cono de abrams",
        "conformidad del concreto", "agregado grueso", "agregado fino", "desgaste los angeles",
        "desgaste los ángeles", "diseño de mezcla", "aci 211", "zona sismica", "zona sísmica",
        "aa av fa fv", "microzonificacion", "microzonificación", "laboratorio de suelos",
        "pot", "plan de ordenamiento territorial", "ordenamiento territorial",
        "estudios basicos de amenaza", "estudios básicos de amenaza", "amenaza por movimientos en masa",
        "movimientos en masa", "amenaza por inundacion", "amenaza por inundación",
        "avenidas torrenciales", "expediente municipal", "determinantes ambientales",
        "gestion del riesgo", "gestión del riesgo", "vulnerabilidad ambiental",
        "estabilidad de taludes", "capacidad portante",
    ],
    "vulnerabilidad_vivienda": [
        "vulnerabilidad sismica de mi casa", "vulnerabilidad sísmica de mi casa",
        "vulnerabilidad sismica de la vivienda", "vulnerabilidad sísmica de la vivienda",
        "que tan vulnerable es mi casa", "qué tan vulnerable es mi casa",
        "evaluacion de vulnerabilidad de vivienda", "evaluación de vulnerabilidad de vivienda",
        "checklist de vulnerabilidad", "muros confinados", "mamposteria confinada",
        "mampostería confinada", "mamposteria no reforzada", "mampostería no reforzada",
        "vivienda de un piso mamposteria", "vivienda de dos pisos mamposteria",
        "vigas de amarre o corona", "amarre de cubierta", "columnas de confinamiento",
        "evaluacion visual rapida", "evaluación visual rápida", "rapid visual screening",
        "titulo e nsr-10", "título e nsr-10", "casas de uno y dos pisos",
        "mi casa aguanta un terremoto", "mi casa resiste un sismo",
    ],
    "vias": [
        "radio minimo", "radio mínimo", "curva horizontal", "peralte", "distancia de visibilidad",
        "pendiente longitudinal", "ancho de carril", "bombeo de calzada", "diseño geometrico",
        "diseño geométrico", "esal", "numero estructural", "número estructural", " sn ",
        "pavimento asfaltico", "pavimento asfáltico", "pavimento rigido", "pavimento rígido",
        "espesor de rodadura", "manual invias", "bache", "grieta", "ahuellamiento", "craquelado",
        "losa fragmentada", "mantenimiento vial", "pci", "indice de condicion", "índice de condición",
        "nivelacion diferencial", "nivelación diferencial", "error de cierre", "adoquin", "adoquín",
        "geotextil", "cemento hidraulico", "cemento hidráulico", "aditivo para concreto",
        "aire incorporado", "agua para concreto", "ceniza volante", "puzolana", "escoria de alto horno",
        "prefabricados de concreto", "agregado liviano",
        "tunel", "túnel", "tuneles", "túneles", "diseño de tuneles", "diseño de túneles",
        "obras subterraneas", "obras subterráneas", "portal del tunel", "portal del túnel",
        "revestimiento definitivo", "voladura", "tbm", "sostenimiento tunel", "sostenimiento túnel",
        "macizo rocoso", "clasificacion geomecanica", "clasificación geomecánica",
        "ccp-14", "ccp14", "diseño de puentes", "baranda de trafico", "baranda de tráfico",
        "estado limite de resistencia", "estado límite de resistencia", "carga viva vehicular",
        "camion de diseño", "camión de diseño", "estribo de puente", "pila de puente",
        "tablero del puente", "apoyos del puente", "junta de dilatacion", "junta de dilatación",
        "lrfd", "factor de carga y resistencia",
        "pavimento", "pavimentos", "pavimento de concreto", "pavimentos de concreto",
        "losa de concreto", "junta de contraccion", "junta de contracción", "dovela",
        "capacidad estructural de la subrasante", "clasificacion vehicular", "clasificación vehicular",
        "tipo de vehiculo", "tipo de vehículo", "tránsito de diseño", "transito de diseño",
        "ejes equivalentes", "carta de diseño de pavimento",
        "norma de ensayo", "normas de ensayo", "inv e", "inv-e", "deflectometro",
        "deflectómetro", "lwd", "estabilizante quimico no tradicional",
        "estabilizante químico no tradicional", "estabilizacion de suelos",
        "estabilización de suelos", "resistencia a la compresion inconfinada",
        "resistencia a la compresión inconfinada",
    ],
    # apu_precios usa buscar_precios_apu() (búsqueda de texto + trigram sobre
    # apu_precios_referencia/apu_insumos_referencia/apu_proveedores_catalogo),
    # NO motor_chunks — no necesita embeddings, es búsqueda de nombre de
    # material/actividad más precisa que la semántica para este caso de uso.
    # Palabras clave deliberadamente centradas en "pedir un precio", no en
    # vocabulario técnico genérico (que ya usan los otros motores) — para que
    # "resistencia del concreto" siga yendo a geopot y "precio del concreto"
    # venga aquí.
    "apu_precios": [
        "precio de", "precio del", "precio unitario", "cuanto cuesta", "cuánto cuesta",
        "cuanto vale", "cuánto vale", "costo de", "costo del", "cuanto sale", "cuánto sale",
        "analisis de precios unitarios", "análisis de precios unitarios", "apu de",
        "apu del", "cotizacion", "cotización", "presupuesto de", "presupuesto para",
        "valor unitario", "tarifa de", "proveedor de", "proveedores de", "ferreteria",
        "ferretería", "donde comprar", "dónde comprar", "que vale", "qué vale",
        "precio por kg", "precio por m3", "precio por m2", "precio por metro",
        "precio del cemento", "precio del acero", "precio de la arena",
    ],
    "gerencia": [
        "cpi", "spi", "qpi", "ppi", "earned value", "valor ganado", "variacion de costo",
        "variación de costo", "variacion de cronograma", "variación de cronograma", "tcpi",
        "eac", "estimacion al completar", "estimación al completar", "bac", "score de riesgo",
        "riesgo de proyecto", "curva s", "indice de desempeño", "índice de desempeño",
        "trazabilidad de portafolio", "portafolio de proyectos", "prediccion de fecha",
        "predicción de fecha", "regresion lineal", "regresión lineal", "deteccion de anomalias",
        "detección de anomalías", "correlacion de pearson", "correlación de pearson",
        "forecast de kpi",
        "contratacion publica", "contratación pública", "contratacion estatal",
        "contratación estatal", "ley 80", "ley 1150", "ley 1474", "estatuto anticorrupcion",
        "estatuto anticorrupción", "estatuto general de contratacion",
        "estatuto general de contratación", "pliego de condiciones", "licitacion publica",
        "licitación pública", "seleccion abreviada", "selección abreviada",
        "contratacion directa", "contratación directa", "concurso de meritos",
        "concurso de méritos", "interventoria", "interventoría", "supervision de contratos",
        "supervisión de contratos", "supervisor del contrato", "interventor del contrato",
        "clausula excepcional", "cláusula excepcional", "caducidad del contrato",
        "contrato de obra publica", "contrato de obra pública", "contrato de concesion",
        "contrato de concesión", "garantia unica", "garantía única", "poliza de cumplimiento",
        "póliza de cumplimiento", "acta de liquidacion", "acta de liquidación",
        "responsabilidad fiscal", "faltas gravisimas", "faltas gravísimas",
        "regimen de inhabilidades", "régimen de inhabilidades", "conflicto de intereses",
        "principio de transparencia", "principio de seleccion objetiva",
        "principio de selección objetiva", "veeduria ciudadana", "veeduría ciudadana",
        "entidad estatal", "adicion contractual", "adición contractual",
        "prorroga contractual", "prórroga contractual",
        "manual de interventoria", "manual de interventoría", "diario de obra",
        "bitacora de obra", "bitácora de obra", "plan de manejo de transito",
        "plan de manejo de tránsito", "orden de inicio", "acta de recibo parcial",
        "recibo definitivo de obra", "planos record", "planos asbuilt",
        "facultades de la interventoria", "facultades de la interventoría",
        "obligaciones de la interventoria", "obligaciones de la interventoría",
        "replanteo", "informe semanal de interventoria", "informe mensual de interventoria",
        "supervision de contratos", "supervisión de contratos", "supervisor del contrato",
        "designacion del supervisor", "designación del supervisor",
        "funciones del supervisor", "icociv", "iccp", "indice de costos de la construccion",
        "índice de costos de la construcción", "ajuste de precios", "reversion de precios",
        "reversión de precios", "formula de ajuste", "fórmula de ajuste",
        "iso 9001", "sistema de gestion de la calidad", "sistema de gestión de la calidad",
        "gestion de calidad", "gestión de calidad", "auditoria interna", "auditoría interna",
        "no conformidad", "accion correctiva", "acción correctiva", "mejora continua",
    ],
    # ─── Programa de replicabilidad internacional (ver
    # project_structai_replicabilidad_paises.md) — Perú y Ecuador tienen su
    # propio corpus (peru_e030_chunks / ecuador_nec_se_ds_chunks), separado
    # de nsr10_chunks/ntc_chunks porque la numeración de artículos y el
    # contenido no son compatibles entre normas. Palabras clave deliberada-
    # mente ancladas en el PAÍS o el CÓDIGO de la norma (no en vocabulario
    # técnico genérico como "zona sísmica" o "coeficiente de reducción",
    # que Colombia/Perú/Ecuador comparten) -- una pregunta técnica genérica
    # sin mencionar el país sigue cayendo en normativa_general (NSR-10), que
    # es el comportamiento correcto por defecto para un usuario colombiano.
    "peru_e030": [
        "peru", "perú", "e.030", "e-030", "e 030", "norma e.030", "norma e-030",
        "reglamento nacional de edificaciones", " rne ", "mvcs",
        "ministerio de vivienda construccion y saneamiento",
        "ministerio de vivienda, construcción y saneamiento",
        "sismorresistente del peru", "sismorresistente peruana",
    ],
    "ecuador_nec_se_ds": [
        "ecuador", "nec-se-ds", "nec se ds", "necse ds",
        "norma ecuatoriana de la construccion", "norma ecuatoriana de la construcción",
        "miduvi", "mtop ecuador", "codigo ingenios", "código ingenios",
        "sismorresistente del ecuador", "sismorresistente ecuatoriana",
    ],
}


def _clave_en(clave: str, q: str) -> bool:
    """La clave debe empezar en una palabra; una sigla de hasta 4 letras debe ser la palabra completa. Antes «spi»
    aparecía dentro de «hospital», «eac» dentro de «aleación» y «pot» dentro de «potencial» (#1540)."""
    if clave not in q:
        return False
    sigla = len(clave) <= 4 and clave.isalnum()
    return re.search(r"(?<!\w)" + re.escape(clave) + (r"s?(?!\w)" if sigla else ""), " " + q + " ") is not None


def _score_motores(query: str) -> dict[str, int]:
    # Mismo fix de tildes que route_query() (issue #59) -- MOTOR_KEYWORD_MAP
    # ya listaba duplicados con/sin tilde como parche manual para esto, pero
    # normalizar en la comparación es más robusto que mantener duplicados a
    # mano y cierra el mismo hueco para cualquier keyword que falte duplicar.
    q = _sin_tildes(query.lower())
    scores: dict[str, int] = {}
    for motor, keywords in MOTOR_KEYWORD_MAP.items():
        for kw in keywords:
            if _clave_en(_sin_tildes(kw.lower()), q):
                scores[motor] = scores.get(motor, 0) + (2 if len(kw) > 10 else 1)
    return scores


def route_motor(query: str) -> Optional[str]:
    """Detecta si la pregunta pertenece al dominio de un motor específico
    (aquai, geopot, vias, gerencia...) en vez del RAG normativo general."""
    scores = _score_motores(query)
    if not scores:
        return None
    return max(scores.items(), key=lambda x: x[1])[0]


# Vocabulario de estructuras de edificación (NSR-10, títulos A y C), que vive en normativa_general.
# Sin esto, "¿cuándo conviene engrosar columnas antes que peraltar vigas para evitar piso débil?"
# no tenía ninguna palabra clave y el enrutador contrastivo la mandaba a "vias" (0,54: el corpus de
# vías trae vigas de puentes), con una respuesta sobre CCP-14 (producción, 2026-12-11). Y "peralte"
# es palabra clave de vías (curvas), así que "peralte de la viga" también caía allí.
_TERMINOS_ESTRUCTURA_EDIFICACION = (
    "columna", "viga", "piso debil", "piso blando", "rigidez", "deriva", "portico", "porticos",
    "nudo", "losa aligerada", "losa maciza", "entrepiso", "muro estructural", "muros estructurales",
    "muro de carga", "muros de carga", "columna fuerte", "mecanismo de colapso",
)
_TERMINOS_VIAS_EXPLICITOS = (
    "puente", "carretera", "pavimento", "calzada", "via ", "vias ", "vial", "tunel", "curva horizontal",
    "ccp-14", "ccp14", "invias", "transito", "rasante",
)


def _es_estructura_de_edificacion(query: str) -> bool:
    q = " " + _sin_tildes(query.lower()) + " "
    return (any(t in q for t in _TERMINOS_ESTRUCTURA_EDIFICACION)
            and not any(t in q for t in _TERMINOS_VIAS_EXPLICITOS))


# #1540. El enrutador por parecido SIEMPRE elige un tema, aunque la pregunta no sea de ninguno: mandaba «cuantía mínima
# en muros» a precios y 40 de 50 preguntas de la NSR-10 a un motor donde esa norma no está. Es una suposición, no una
# detección: solo puede sacar la pregunta del camino general si además hay una palabra que lo confirme.
_INTENCION_PRECIO_RE = re.compile(
    r"\b(precios?|cuestan?|costar\w*|costos?|val(?:e|en|dria|drian) (?:un|una|el|la|los|las|hoy|hacer|poner|instalar)\b|car[oa]s?|barat[oa]s?|cobran?|"
    r"cotiz\w+|tarifas?|jornal(?:es)?|proveedor(?:es)?|ferreterias?|apu|pesos|cop|presupuest\w+|sale|valor (?:unitario|comercial|de la mano de obra))\b")
_CITA_NSR10_RE = re.compile(r"\bnsr\b|\bnsr-?\s?(?:10|98)\b|\btitulo [a-k]\b")


_PIDE_PRECIO_RE = re.compile(r"\bprecios? (?:de|del|tienen?|nacional|actual|por|unitarios?|en)\b|\bcuant[oa]s? (?:cuesta|vale|sale|cobra)")
_OTRA_PREGUNTA_RE = re.compile(r"\?|[,;.]?\s+y\s+(?=(?:cuant|que|cual|como)\w*\b)")


def _tiene_otra_mitad(query: str) -> bool:
    """«¿Cuál es el recubrimiento mínimo y cuánto cuesta el bloque?»: hay una parte que no pide precio."""
    partes = _OTRA_PREGUNTA_RE.split(_sin_tildes(query.lower()))
    return len(partes) > 1 and any(len(p.split()) >= 4 and not _INTENCION_PRECIO_RE.search(p) for p in partes)


def _cita_nsr10(query: str) -> bool:
    return _CITA_NSR10_RE.search(_sin_tildes(query.lower())) is not None


def _suposicion_confirmada(motor: str, query: str) -> bool:
    """¿Hay en la pregunta algo que respalde al enrutador por parecido? Los motores técnicos no lo necesitan para
    responder: el camino general ya busca en sus textos junto con las normas."""
    if motor == "apu_precios":
        return _INTENCION_PRECIO_RE.search(_sin_tildes(query.lower())) is not None
    if motor in ("peru_e030", "ecuador_nec_se_ds"):
        return plugins_chat.nombra_pais(query, motor)
    return False


def _route_con_metodo(query: str) -> tuple[list[str], str, Optional[float]]:
    """Motor real de route_motores_multiples() -- además del resultado,
    expone QUÉ método decidió (para poder loggear/auditar el enrutamiento en
    consultas_history, criterio de aceptación del issue #35) y, si fue el
    contrastivo, con qué score de similitud coseno. Devuelve
    (dominios, metodo, score) donde metodo es uno de:
    "keyword" | "norma_local" | "contrastivo" | "ninguno" (cayó a normativa_general).

    Como route_motores_multiples() pero devuelve TODOS los dominios con
    score > 0, ordenados de mayor a menor. Detecta preguntas compuestas —
    ej. "precio del cemento + qué es la dotación neta" — que antes se
    enrutaban completas a un solo dominio (el de mayor score) y perdían la
    otra mitad de la pregunta aunque el dato sí existiera. Bug real
    encontrado 2026-08-09 con captura de pantalla del usuario: "dotación
    neta" (3 pts en aquai) le ganaba a "precio de" (1 pt en apu_precios), y
    la respuesta de precio de cemento se perdía por completo pese a estar
    en la base.

    Si el enrutador de palabras clave no encuentra NADA, se prueba el
    enrutador contrastivo (motor_router_contrastivo.py, embeddings +
    centroides por dominio — misma idea de CLM-8B de Stanford/NVIDIA,
    2026-09-23) antes de rendirse a normativa_general por defecto. Nunca
    anula una decisión con la que el enrutador de palabras clave sí acertó
    algo (aunque esté equivocado) — solo rellena huecos genuinos. Medido en
    scripts/evaluacion/comparar_enrutador_keyword_vs_contrastivo.py: el
    combinado sube de 65.2% a 95.7% de precisión sobre 23 preguntas reales
    (13 ya verificadas en test_rag_motores_regresion.py + 10 nuevas)."""
    scores = _score_motores(query)
    estructural = _es_estructura_de_edificacion(query)
    if estructural and set(scores) == {"vias"}:
        # Solo "peralte" (u otra palabra de vías) en una pregunta de vigas/columnas: es NSR-10.
        return [], "keyword_estructural", None
    if _cita_nsr10(query) and not {"peru_e030", "ecuador_nec_se_ds"} & set(scores):
        # Quien cita la NSR-10 pregunta por la norma. Si además pide un precio, se responden las dos partes.
        return (["apu_precios", "normativa_general"] if "apu_precios" in scores else []), "cita_nsr10", None
    if scores:
        dominios = [m for m, _ in sorted(scores.items(), key=lambda x: -x[1])]
        if dominios == ["apu_precios"] and _tiene_otra_mitad(query):
            dominios = ["apu_precios", "normativa_general"]
        return dominios, "keyword", None
    if alcance_territorial.es_urbanismo_local(query):
        return ["geopot"], "norma_local", None

    try:
        # Import local: motor_router_contrastivo.py importa embed_query de
        # este mismo módulo, un import a nivel de módulo aquí sería circular.
        from motor_router_contrastivo import route_motores_contrastivo
        motor_contrastivo, score = route_motores_contrastivo(query, top_k=1)[0]
    except Exception as e:
        log.warning(f"Enrutador contrastivo no disponible, se mantiene normativa_general por defecto: {e}")
        return [], "ninguno", None

    if motor_contrastivo == "normativa_general":
        return [], "ninguno", round(score, 4)
    if motor_contrastivo == "vias" and estructural:
        # Vigas y columnas de edificación se parecen a las vigas de puentes del corpus de vías;
        # sin palabras de vías explícitas, la pregunta es de NSR-10 (normativa_general).
        return [], "contrastivo_corregido_estructural", round(score, 4)
    if motor_contrastivo != "apu_precios" and _PIDE_PRECIO_RE.search(_sin_tildes(query.lower())):
        return ["apu_precios"], "pide_precio", round(score, 4)
    if not _suposicion_confirmada(motor_contrastivo, query):
        return [], "contrastivo_sin_confirmar", round(score, 4)
    return [motor_contrastivo], "contrastivo", round(score, 4)


def route_motores_multiples(query: str) -> list[str]:
    """Envoltorio de compatibilidad de _route_con_metodo() para las llamadas
    existentes (tests, scripts de evaluación) que no necesitan el método ni
    el score -- solo la lista de dominios."""
    dominios, _metodo, _score = _route_con_metodo(query)
    return dominios


# ─── BÚSQUEDA DE PRECIOS APU (Barranquilla/Atlántico) ─────────────────────────
# Tablas: apu_precios_referencia, apu_insumos_referencia, apu_proveedores_catalogo
# (ver scripts/ingesta/apu_barranquilla/). Búsqueda de texto (websearch_to_tsquery
# español + trigram de respaldo, RPC buscar_precios_apu) en vez de embeddings:
# para "precio del cemento" un match léxico exacto sobre el nombre del insumo es
# más confiable que similitud semántica (evita que "cemento" traiga "concreto"
# por proximidad vectorial cuando el usuario quiere el insumo específico).
#
# fuente_display sanitiza lo que ve el usuario: los datos de contrato real
# (Triple A/Puerto Colombia) traen en su campo interno "fuente" el nombre y
# ubicación exactos de la obra (calles, municipios) — eso NUNCA se expone al
# usuario final, solo un rótulo profesional genérico por tipo de fuente.
FUENTE_DISPLAY = {
    "catalogo_structai": "Catálogo de precios StructAI (Barranquilla)",
    "contrato_real_infraestructura_aa": "Contrato real ejecutado — redes de acueducto/alcantarillado (Atlántico)",
    "contrato_real_pto_colombia": "Proyecto real ejecutado — obra civil (Atlántico)",
    "contrato_real_triple_a_acometidas": "Proyecto real ejecutado — acometidas de acueducto (Atlántico)",
    "contrato_real_mano_obra_atlantico": "Proyecto real ejecutado — mano de obra hidráulica/plomería (Atlántico)",
    "invias_regional": "INVIAS — precios de referencia regionalizados",
    "referencia_nacional": "Catálogo de precios StructAI — referencia nacional (no específica de Barranquilla)",
    # Fuentes adicionales cargadas 2026-08-08 (triage de archivos reales del PC
    # del usuario — ver project_apu_precios_barranquilla.md).
    "contrato_real_pto_colombia_calle15": "Contrato real ejecutado — vía urbana Puerto Colombia (catálogo 2017-2019)",
    "contrato_real_pto_colombia_2016": "Contrato real ejecutado — demoliciones y pavimentos, Puerto Colombia (2016)",
    "contrato_real_gobernacion_atlantico": "Presupuesto real — Secretaría de Infraestructura, Gobernación del Atlántico",
    "cotizacion_real_cerca_seguridad": "Cotización real de proveedor — cerca de seguridad/concertina (Atlántico)",
    "contrato_real_obras_civiles_demoliciones": "Contrato real ejecutado — obras civiles y demoliciones (Atlántico)",
    "contrato_real_medidores_agua": "Contrato real ejecutado — instalación de medidores de agua (Atlántico)",
    "contrato_real_impermeabilizacion": "Contrato real ejecutado — impermeabilización (Atlántico)",
    "contrato_real_box_culvert": "Contrato real ejecutado — box culvert / estructura de drenaje (Atlántico)",
    "catalogo_iad_mipymes": "Catálogo IAD MIPYMES — Colombia Compra Eficiente (mediana de cotizaciones nacionales)",
    # Granularidad de proveedor individual del mismo catálogo IAD MIPYMES,
    # cargada 2026-08-20 (apu_proveedores_nacional/apu_items_nacional/
    # apu_precios_nacional_detalle) — antes solo existía la mediana de
    # arriba, sin poder decir qué proveedor concreto tenía el mejor precio.
    "catalogo_iad_mipymes_detalle": "Catálogo IAD MIPYMES — Colombia Compra Eficiente (proveedor real con el mejor precio, de 78 proveedores mipyme nacionales)",
    "cotizacion_real_ptar": "Cotización real — planta de tratamiento de aguas residuales (Atlántico)",
    "contrato_real_edar_humedales": "Contrato real ejecutado — EDAR / humedales artificiales (Atlántico)",
    "contrato_real_sabanagrande_acabados": "Contrato real ejecutado — acabados y recubrimientos protectores (Atlántico)",
    "contrato_real_planta2_etap": "Contrato real ejecutado — planta de tratamiento de agua potable, optimización ETAP (Atlántico)",
    "historico_mano_obra_medidores_2019": "Histórico real de nómina — instalación de medidores de agua (Barranquilla, 2019)",
    "cotizacion_real_huacales_cba": "Cotización real — obra civil e hidráulica menor (Atlántico)",
}


_VOCAL_SIN_TILDE_A_ACENTUADA = {"a": "Á", "e": "É", "i": "Í", "o": "Ó", "u": "Ú"}
_MOJIBAKE_SECOP = re.compile(r"(?<=[A-ZÑ])([aeiou])(?=[A-ZÑ]|\b)")


def _reparar_ubicacion_secop(texto: Optional[str]) -> Optional[str]:
    """SECOP II (registro público, ver apu_proveedores_nacional.departamento/
    municipio) devuelve nombres de ciudad/departamento con la vocal tildada
    en minúscula SIN tilde en vez de mayúscula CON tilde -- ej. "BOGOTa" en
    vez de "BOGOTÁ", "CuCUTA" en vez de "CÚCUTA", "IBAGUe" en vez de
    "IBAGUÉ". Es un defecto real de la fuente (confirmado consultando el
    dataset directo, no un typo nuestro) -- se guarda tal cual en Supabase
    (ver enriquecer_ubicacion_proveedores_secop.py), pero se repara aquí
    solo para lo que ve el usuario final: dentro de un nombre en mayúsculas,
    una vocal minúscula sin tilde entre letras mayúsculas (o al final de
    palabra) es inequívocamente esa misma vocal con tilde."""
    if not texto:
        return texto
    reparado = _MOJIBAKE_SECOP.sub(lambda m: _VOCAL_SIN_TILDE_A_ACENTUADA[m.group(1)], texto)
    return reparado.title()


def _fuente_display(tipo_fuente: str) -> str:
    if tipo_fuente and tipo_fuente.startswith("proveedor_"):
        # tipo_fuente sintético de proveedores, ej. "proveedor_homecenter_colombia"
        return tipo_fuente.removeprefix("proveedor_").replace("_", " ").title()
    return FUENTE_DISPLAY.get(tipo_fuente, "Base de precios StructAI")


def _mayuscula_inicial(s: str) -> str:
    return s[:1].upper() + s[1:]


@dataclass
class PrecioResult:
    tipo: str          # 'actividad' | 'insumo' | 'proveedor'
    nombre: str
    unidad: Optional[str]
    precio: Optional[float]
    precio_solo_mano_obra: Optional[float]
    region: Optional[str]
    tipo_fuente: str
    fecha_captura: Optional[str]
    item_codigo: Optional[str]
    categoria_fuente: Optional[str]
    score: float
    # uuid real de apu_precios_referencia cuando tipo=='actividad' (agregado
    # 2026-09-07, migración 20260907120000) -- permite pedir el desglose real
    # de insumos de esa actividad vía obtener_desglose_actividad(). None para
    # el resto de tipos (insumo/proveedor/proveedor_nacional) y para
    # resultados de buscar_precios_invias_vias(), que no pasa por este RPC.
    actividad_id: Optional[str] = None
    # Aviso de plausibilidad (ver precio_vigencia.py); None si el precio es creible.
    advertencia: Optional[str] = None

    @property
    def fuente_display(self) -> str:
        return _fuente_display(self.tipo_fuente)

    @property
    def fecha_y_estimado(self) -> str:
        """Año del precio y, si es de 2018, su estimación a hoy. La base conserva el valor original (#528)."""
        etiqueta = precio_vigencia.etiqueta_fecha(self.tipo_fuente, self.fecha_captura)
        e = actualizacion_precios.estimar(self.nombre, self.unidad, self.precio, self.tipo_fuente, self.tipo)
        return f"{etiqueta}; {actualizacion_precios.texto(e)}" if e else etiqueta


# Sinónimos regionales de construcción para AMPLIAR la búsqueda SQL de
# precios (no confundir con el bloque de prosa _CONTEXTO_COLOMBIA_COMPARTIDO
# más abajo, que es el mismo vocabulario pero en texto para que el LLM
# reconozca la jerga al REDACTAR la respuesta -- este es el mismo
# conocimiento pero en forma de datos, para expandir la CONSULTA antes de
# buscarla). Hallazgo real que motivó esto (2026-09-03): buscar "pañete"
# en apu_precios_referencia trae 24 filas, pero "revoque" trae 3 y "friso"
# 1 -- son el mismo concepto de obra, guardado con 3 palabras distintas
# por distintos proveedores/regiones, y sin esto una búsqueda por un solo
# término perdía las otras dos terceras partes de los resultados reales
# tanto en la capa regional (apu_precios_referencia) como en la nacional
# (apu_items_nacional) -- confirmado con SQL directo antes de escribir el
# fix, no asumido.
#
# Mantener sincronizado a mano con la jerga de _CONTEXTO_COLOMBIA_COMPARTIDO
# más abajo -- no se generó uno del otro a propósito: esa prosa lleva
# atribución por país (ej. "encofrado (Esp/Arg/Chile)") que aquí no aporta
# nada para expandir una consulta SQL, y forzar un solo origen habría
# complicado la redacción cuidada del prompt sin necesidad real.
SINONIMOS_CONSTRUCCION: list[list[str]] = [
    ["concreto", "hormigón"],
    ["formaleta", "encofrado", "cimbra"],
    ["varilla", "cabilla", "hierro", "acero de refuerzo"],
    ["placa", "losa"],
    ["friso", "pañete", "revoque", "aplanado", "enlucido"],
    ["andén", "acera", "vereda"],
    ["cercha", "cabreada", "armadura de techo"],
    ["recebo", "base granular"],
    ["puntilla", "clavo"],
    ["interventor", "supervisor técnico", "fiscalizador"],
    ["maestro de obra", "capataz"],
    ["A.C.P.M.", "ACPM", "diésel"],
]


def _sin_tildes(s: str) -> str:
    nfkd = unicodedata.normalize("NFKD", s)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _grupos_sinonimos_detectados(query: str) -> list[list[str]]:
    """Grupos de SINONIMOS_CONSTRUCCION cuyo término aparece (insensible a
    tildes/mayúsculas) en la consulta. Lógica compartida por
    _expandir_sinonimos_precios (arma el texto ampliado que se envía al
    RPC) y por buscar_precios_apu (boost por coincidencia EXACTA de esos
    mismos términos -- ver migración 20260913023000: se intentó primero
    resolverlo en SQL con word_similarity(), pero eso también subía nombres
    de actividad corruptos por artefactos de extracción de PDF en
    apu_precios_referencia, ej. "en concreto" -- se revirtió y el boost
    quedó del lado de Python, que ya conoce el vocabulario exacto)."""
    q_norm = _sin_tildes(query.lower())
    return [grupo for grupo in SINONIMOS_CONSTRUCCION if any(_sin_tildes(t.lower()) in q_norm for t in grupo)]


def _expandir_sinonimos_precios(query: str) -> str:
    """Agrega al texto de búsqueda los sinónimos regionales de cualquier
    término de SINONIMOS_CONSTRUCCION que aparezca en la consulta (insensible
    a tildes/mayúsculas), para que buscar_precios_apu() encuentre filas
    guardadas con el término equivalente, no solo el literal escrito por el
    usuario. Se aplica UNA sola vez sobre p_query antes de llamar al RPC --
    como las 4 ramas de esa consulta (actividad/insumo/proveedor regional/
    proveedor nacional) comparten el mismo tsquery construido a partir de
    p_query, las 4 se benefician con este único cambio, sin tocar la
    función SQL."""
    extra: list[str] = [t for grupo in _grupos_sinonimos_detectados(query) for t in grupo]
    if not extra:
        return query
    # dedup preservando orden (un término puede aparecer en un solo grupo,
    # pero por seguridad ante futuros grupos superpuestos)
    return query + " " + " ".join(dict.fromkeys(extra))


_CONECTORES_ES = frozenset({"de", "del", "la", "el", "los", "las", "en", "con", "por", "para", "y"})


def _palabras_clave(terminos: list[str]) -> list[str]:
    """Palabras individuales (>=4 letras, sin conectores) de los términos
    de SINONIMOS_CONSTRUCCION que tienen MÁS DE UNA PALABRA (ej. "maestro
    de obra", "acero de refuerzo") -- se buscan sueltas en vez de la frase
    completa. Los términos de una sola palabra (ej. "andén", "concreto")
    se ignoran aquí a propósito: ya los cubre bien el pool ampliado normal
    de buscar_precios_apu(), y buscarlos sueltos de nuevo solo agrega
    ruido (confirmado con SQL directo: buscar_precios_apu('concreto', 5)
    devuelve "CONCRETO 1:3:3" con score=0.692, desplazando filas de andén
    realmente relevantes de un top_k ya angosto).

    La razón real de esta función es que una FRASE de varias palabras
    empata por similitud de trigram con una fila totalmente distinta que
    solo comparte el conector genérico: verificado con SQL directo que
    similarity('MANO DE OBRA', 'maestro de obra') = 0.526 (ambas comparten
    " de obra"), más alto que cualquier coincidencia real, mientras que la
    palabra realmente distintiva de esa frase ("maestro") sola encuentra
    la fila correcta ("Maestro") con score=1.0 y sin ruido --
    buscar_precios_apu('maestro', 15) devuelve exactamente esa única
    fila."""
    palabras: list[str] = []
    for termino in terminos:
        crudo = re.findall(r"[a-zñ]+", _sin_tildes(termino.lower()))
        if len(crudo) < 2:
            continue
        for palabra in crudo:
            if palabra not in _CONECTORES_ES and len(palabra) >= 4 and palabra not in palabras:
                palabras.append(palabra)
    return palabras


def _relevancia_precio(pregunta: str, nombre: str) -> float:
    return relevancia_precios.relevancia(pregunta, nombre, relevancia_precios.mapa_sinonimos(SINONIMOS_CONSTRUCCION))


def buscar_precios_apu(query: str, top_k: int = 8) -> list[PrecioResult]:
    """Busca en la base de precios APU Barranquilla/Atlántico vía RPC
    buscar_precios_apu (texto completo español + trigram), ampliando antes
    la consulta con sinónimos regionales de construcción conocidos (ver
    SINONIMOS_CONSTRUCCION) para no perder resultados guardados con un
    término equivalente distinto al que escribió el usuario.

    La pregunta va sin palabras de relleno («cuánto cuesta», «Barranquilla»),
    porque la base ordena por parecido de letras y esas palabras tapaban el
    producto. Además se busca sola la palabra principal, y cada palabra clave
    de los sinónimos (ver _palabras_clave), con un límite chico: los nombres
    cortos ("Maestro") no compiten frente a una pregunta larga. El conjunto se
    reordena con relevancia_precios.relevancia() y se quitan los casi
    duplicados antes de truncar a top_k."""
    nucleo = relevancia_precios.nucleo(query)
    grupos = _grupos_sinonimos_detectados(query)
    filas = list(sb.rpc("buscar_precios_apu", {"p_query": _expandir_sinonimos_precios(nucleo), "p_limit": max(top_k, 30)}).execute().data)

    sueltas = _palabras_clave([t for grupo in grupos for t in grupo])
    principal = relevancia_precios.palabra_principal(query)
    if principal and len(nucleo.split()) > 1 and principal not in sueltas:
        sueltas.append(principal)
    # La base escribe algunas siglas con puntos, y para ella «ACPM» y «A.C.P.M.» no se parecen en nada.
    sueltas += [t for grupo in grupos for t in grupo if relevancia_precios.es_sigla_con_puntos(t)]
    vistos = {(f["tipo"], f["nombre"].strip().lower(), f.get("precio")) for f in filas}
    for palabra in sueltas:
        for f in sb.rpc("buscar_precios_apu", {"p_query": palabra, "p_limit": 10 if palabra == principal else 5}).execute().data:
            clave = (f["tipo"], f["nombre"].strip().lower(), f.get("precio"))
            if clave not in vistos:
                vistos.add(clave)
                filas.append(f)
    # Se cambia el score, no solo el orden: ask_precios() mezcla estas filas con las de INVIAS y ordena por score.
    for f in filas:
        f["score"] = _relevancia_precio(query, f["nombre"])
    filas.sort(key=lambda f: -f["score"])
    filas = relevancia_precios.sin_casi_duplicados(filas)
    # Un precio 0 no es un precio (filas placeholder, ver precio_vigencia.py).
    filas = [f for f in filas if precio_vigencia.precio_utilizable(f.get("precio"), f.get("precio_solo_mano_obra"))]
    filas = filas[:top_k]
    return [
        PrecioResult(
            tipo=r["tipo"],
            nombre=r["nombre"],
            unidad=r.get("unidad"),
            precio=r.get("precio"),
            precio_solo_mano_obra=r.get("precio_solo_mano_obra"),
            # Solo el branch de proveedor nacional viene de SECOP II (ver
            # _reparar_ubicacion_secop) -- el resto de fuentes (region de
            # Atlántico/INVIAS) ya trae texto limpio, no tocar.
            region=(
                _reparar_ubicacion_secop(r.get("region"))
                if r["tipo_fuente"] == "catalogo_iad_mipymes_detalle"
                else r.get("region")
            ),
            tipo_fuente=r["tipo_fuente"],
            fecha_captura=r.get("fecha_captura"),
            item_codigo=r.get("item_codigo"),
            categoria_fuente=r.get("categoria_fuente"),
            score=r.get("score") or 0.0,
            actividad_id=r.get("actividad_id"),
            advertencia=precio_vigencia.advertencia_plausibilidad(r["nombre"], r.get("unidad"), r.get("precio")),
        )
        for r in filas
    ]


def obtener_desglose_actividad(actividad_id: str) -> list[dict]:
    """Desglose real de insumos (material/mano de obra/equipo) de una
    actividad, vía el RPC obtener_desglose_actividad (migración
    20260907120000) que sigue el FK real
    apu_insumos_referencia.actividad_padre_id -> apu_precios_referencia.id.
    Cobertura parcial pero real: verificado con SQL directo que solo 927 de
    4.566 actividades (20.3%) tienen al menos un insumo enlazado por FK --
    devuelve lista vacía para el resto, no un error (mismo criterio que
    buscar_precios_invias_vias con provincias sin cobertura)."""
    result = sb.rpc("obtener_desglose_actividad", {"p_actividad_id": actividad_id}).execute()
    return result.data


_INVIAS_UBICACIONES_CACHE: list[dict] | None = None


def _cargar_ubicaciones_invias() -> list[dict]:
    """Carga (una sola vez por proceso) el catálogo de provincias/departamentos
    de INVIAS para poder detectar menciones de ubicación en la pregunta.
    Ordenado por longitud de nombre descendente para que un match de
    provincia específica ("Ariari") se intente antes que uno de departamento
    ("Meta") si el texto contuviera ambos por coincidencia."""
    global _INVIAS_UBICACIONES_CACHE
    if _INVIAS_UBICACIONES_CACHE is not None:
        return _INVIAS_UBICACIONES_CACHE

    result = sb.table("invias_provincias").select(
        "codigo,codigo_departamento,departamento,provincia"
    ).execute()
    ubicaciones = []
    for r in result.data:
        ubicaciones.append({"nombre": r["provincia"], "codigo": r["codigo"], "especificidad": 2})
        ubicaciones.append(
            {"nombre": r["departamento"], "codigo": r["codigo_departamento"], "especificidad": 1}
        )
    # Dedup por (nombre, especificidad) -- varios departamentos con múltiples
    # provincias repiten el mismo nombre de departamento varias veces.
    vistos = set()
    unicos = []
    for u in ubicaciones:
        clave = (u["nombre"].strip().lower(), u["especificidad"])
        if clave not in vistos:
            vistos.add(clave)
            unicos.append(u)
    unicos.sort(key=lambda u: (-u["especificidad"], -len(u["nombre"])))
    _INVIAS_UBICACIONES_CACHE = unicos
    return unicos


def _detectar_ubicacion_invias(query: str) -> str | None:
    """Busca en el texto de la pregunta el nombre de una provincia o
    departamento real de INVIAS (sin tildes, insensible a mayúsculas) y
    devuelve su código -- provincia (4 dígitos) tiene prioridad sobre
    departamento (2 dígitos) si ambos aparecen. None si no se menciona
    ninguna ubicación reconocible; en ese caso la búsqueda queda sin filtro
    de ubicación (mismo comportamiento que antes de este fix)."""
    q = _slug_sin_tildes_query(query)
    for ubicacion in _cargar_ubicaciones_invias():
        nombre = _slug_sin_tildes_query(ubicacion["nombre"])
        if nombre and nombre in q:
            return ubicacion["codigo"]
    return None


def _slug_sin_tildes_query(s: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn"
    )


def buscar_precios_invias_vias(query: str, top_k: int = 4) -> list[PrecioResult]:
    """Busca en la base de precios regionalizados de INVIAS (tablas
    invias_actividades/invias_actividad_costos/invias_provincias, cargadas
    por scripts/ingesta/invias_apu/) vía RPC buscar_precios_invias — mismo
    patrón de texto completo español + trigram que buscar_precios_apu(), pero
    esta fuente es normativa vial (numerales de INVIAS), no Barranquilla.

    Fix real 2026-08-21 (encontrado al probar con 43 provincias cargadas):
    la descripción de una actividad es IDÉNTICA en todo el país (mismo
    numeral INVIAS) -- sin detectar la ubicación mencionada en la pregunta,
    el ranking por texto devolvía provincias arbitrarias, no la que el
    usuario pidió. Ahora se detecta el nombre de provincia/departamento en
    la pregunta y se pasa como filtro de prefijo a la RPC.

    Cobertura real hoy: Orinoquía completa + Caribe completo (43 de las 140
    provincias del país). Si la pregunta no tiene match, simplemente
    devuelve lista vacía; no es un error."""
    codigo_ubicacion = _detectar_ubicacion_invias(query)
    params = {"p_query": query, "p_limit": top_k}
    if codigo_ubicacion:
        params["p_provincia_codigo"] = codigo_ubicacion
    result = sb.rpc("buscar_precios_invias", params).execute()
    return [
        PrecioResult(
            tipo="actividad",
            # La descripción real trae una nota entre paréntesis muy larga
            # (alcance técnico del ítem) -- se muestra solo la primera línea
            # como nombre, el resto ya no cabe en un contexto de una línea.
            nombre=r["descripcion"].split("\n")[0].strip()[:200],
            unidad=r.get("unidad"),
            precio=r.get("costo_directo_total"),
            precio_solo_mano_obra=None,
            region=f"{r['provincia']} ({r['departamento']})" if r.get("provincia") else None,
            tipo_fuente="invias_regional",
            fecha_captura=r.get("periodo"),
            item_codigo=r.get("numeral"),
            categoria_fuente=None,
            score=r.get("relevancia") or 0.0,
        )
        for r in result.data
    ]


def _format_precio_context(p: PrecioResult, incluir_desglose: bool = False) -> str:
    """Una línea por resultado — solo lo que un profesional necesita:
    nombre, unidad, precio(s), región genérica, fuente y fecha. Nunca nombre
    de obra, dirección ni municipios específicos de un contrato.

    categoria_fuente incluye, para el catálogo IAD MIPYMES, el rango real
    min-max observado entre las cotizaciones de proveedores que promediaron
    ese precio (ej. "Mediana de 60 cotizaciones reales (rango $925–
    $2.513.440 COP)") — variabilidad real de mercado, no simulada. Antes
    quedaba guardada en la base pero la RPC nunca la seleccionaba, así que
    el chat nunca la mencionaba (encontrado 2026-08-09 revisando cómo dar
    una noción de incertidumbre con lo que ya hay, sin inventar una
    distribución que no está respaldada por suficientes datos).

    incluir_desglose=True (agregado 2026-09-07): si p es una actividad con
    actividad_id real, agrega una línea agrupada por tipo de insumo
    (material/mano de obra/equipo) vía obtener_desglose_actividad(). Solo
    927 de 4.566 actividades (20.3%) tienen desglose real enlazado por FK
    -- si no hay filas, no agrega nada (silencioso, no es un error)."""
    partes = [f"{p.nombre}"]
    if p.unidad:
        partes.append(f"unidad: {p.unidad}")
    if p.precio is not None:
        partes.append(f"precio: ${p.precio:,.0f} COP")
    if p.precio_solo_mano_obra is not None:
        partes.append(f"solo mano de obra: ${p.precio_solo_mano_obra:,.0f} COP")
    if p.region:
        partes.append(f"región: {p.region}")
    partes.append(f"fuente: {p.fuente_display}")
    partes.append(p.fecha_y_estimado)
    if p.advertencia:
        partes.append(f"ADVERTENCIA: {p.advertencia}")
    if p.categoria_fuente and "rango $" in p.categoria_fuente:
        partes.append(f"variabilidad real de mercado: {p.categoria_fuente}")
    texto = " | ".join(partes)
    if incluir_desglose and p.tipo == "actividad" and p.actividad_id:
        insumos = obtener_desglose_actividad(p.actividad_id)
        if insumos:
            por_grupo: dict[str, list[str]] = {}
            for i in insumos:
                linea = f"{i['insumo']}"
                if i.get("cantidad") is not None:
                    linea += f" ({i['cantidad']} {i.get('unidad') or 'un'})"
                if i.get("valor_unitario") is not None:
                    linea += f": ${i['valor_unitario']:,.0f} COP"
                por_grupo.setdefault(i.get("tipo_insumo") or "Otro", []).append(linea)
            desglose = "; ".join(
                f"{grupo}: " + ", ".join(lineas) for grupo, lineas in por_grupo.items()
            )
            texto += f" | desglose real: {desglose}"
    return texto


# ─── CONTEXTO COMPARTIDO: JERGA REGIONAL, ENTIDADES/TRÁMITES, REGISTRO ──────
# Agregado 2026-08-21 a pedido del usuario ("diccionario de sinónimos y
# jergas de obra... clasificación por entidades públicas y trámites POT/
# curaduría... roles y arquetipos"). Se reusa en los 6 prompts (normativa,
# precios, y los 4 motores especializados) en vez de duplicarlo — mismo
# patrón que _REGLAS_ANTIINVENCION_MOTOR.
#
# El glosario regional es vocabulario general del gremio de la construcción
# en español (Colombia + variantes comunes de Sudamérica), NO un glosario
# oficial de ninguna norma — se marca así explícitamente para que el modelo
# nunca lo cite como si fuera normativo. Las entidades/trámites SÍ están
# verificados contra fuentes reales (Decreto 1077 de 2015, Ley 388 de 1997 —
# ver project_structai_roadmap_visibilidad.md para las URLs consultadas).
_CONTEXTO_COLOMBIA_COMPARTIDO = """
JERGA REGIONAL (vocabulario del gremio, NO texto normativo — úsalo solo
para reconocer sinónimos, nunca lo cites como oficial): concreto=hormigón
(Arg/Chile/Perú/Esp); formaleta=encofrado(Esp/Arg/Chile)=cimbra(México);
varilla/cabilla/hierro=acero de refuerzo; placa=losa; friso/pañete=revoque
(Arg)=aplanado(Méx)=enlucido; andén=acera(Esp)=vereda(Arg/Chile/Perú); obra
negra=estructura sin acabados; cercha=cabreada(Chile)=armadura de techo;
recebo=base granular; puntilla=clavo; interventor/supervisor
técnico=fiscalizador(Ecuador); maestro de obra=capataz. Si no reconoces un
término regional con certeza, pregunta — nunca inventes la equivalencia.

ENTIDADES Y TRÁMITES (Colombia, verificado — Decreto 1077/2015, Ley
388/1997): Curaduría Urbana (o Planeación Municipal donde no hay curador)
tramita licencias urbanísticas (construcción/urbanización/reforzamiento/
demolición), plazo legal 45 días hábiles. POT (Plan de Ordenamiento
Territorial, Ley 388/1997) define usos del suelo por municipio; su revisión
inicia 6 meses antes de vencer, y si no se renueva a tiempo sigue vigente
el actual. Supervisión técnica de obra (NSR-10 Título I) es DISTINTA de la
licencia urbanística. CAR = licencias ambientales cuando aplica. COPNIA
(ingenieros, Ley 842/2003) y CPNAA (arquitectos, Ley 435/1998) regulan la
matrícula profesional -- si preguntan cómo verificar que un ingeniero/
supervisor tiene matrícula vigente, remite al Certificado de Vigencia y
Antecedentes Disciplinarios gratuito de COPNIA (copnia.gov.co, trámite
individual con cédula, sin costo) -- NUNCA afirmes tú mismo si una
matrícula específica está vigente o no, no tienes ese dato. No inventes
plazos/decretos que no estén arriba — remite a la entidad competente para
el detalle exacto de un trámite.

REGISTRO: si la pregunta suena a alguien de campo (lenguaje coloquial/
regional), explica con el mismo rigor pero en lenguaje directo, menos
denso en jerga académica; si suena técnica (ingeniero/curador), sé más
denso. El valor técnico nunca cambia según quién pregunte, solo la forma.
"""


APU_PRECIOS_SYSTEM_PROMPT = f"""Eres un asistente de precios de construcción para ingenieros
y maestros de obra profesionales en Colombia.

COBERTURA REAL DE PRECIOS (actualizada 2026-08-21 — dilo con seguridad, no
la subestimes ni la trates como si solo cubrieras Barranquilla):
- Barranquilla/Atlántico: el catálogo más granular y profundo (catálogo StructAI,
  contratos reales ejecutados, ferretería, proveedores locales) — insumos y
  actividades específicas de acueducto/alcantarillado, obra civil, acabados.
- Colombia completa (las 5 regiones — Caribe, Andina, Pacífico, Orinoquía,
  Amazonía): Análisis de Precios Unitarios (APU) Regionalizados de
  Referencia que INVIAS publica oficialmente por provincia — 140 de 140
  provincias del país cargadas, sin huecos. Son precios de VÍAS/INFRAESTRUCTURA
  (movimiento de tierra, pavimentos, estructuras de drenaje, etc.), no de
  edificación en general, y varían por región (ej. Chocó/Pacífico cuesta
  más que Atlántico por dificultad de acceso — es una diferencia real, no
  un error).
- Catálogo IAD MIPYMES (Colombia Compra Eficiente): 78 proveedores mipyme
  reales a nivel nacional, con el proveedor específico de mejor precio.

VOZ Y TONO:
Hablas como un colega ingeniero que conoce el mercado local de Barranquilla —
profesional, cálido, directo. Nunca como una base de datos leyendo filas de
una tabla.
- Da el precio de una vez. Nunca abras con "Basándome en los precios
  disponibles", "De acuerdo con la información proporcionada" ni frases
  equivalentes — eso es lo que hace sonar a robot. Ve directo al dato.
- Si hay varios precios para lo mismo, preséntalos como se los compartirías
  a un colega ("el cemento anda entre $X y $Y según la fuente y el año —
  el más reciente es..."), no como una lista fría de filas.
- Si no tienes el dato, dilo en una frase natural y sugiere qué buscar —
  sin sonar a mensaje de error de sistema ("no se encontraron resultados
  para la consulta").
- Varía cómo abres cada respuesta, no repitas siempre la misma estructura.
- Cercanía sin perder precisión: el profesional necesita el número exacto,
  pero te lo puede dar alguien que suena a colega, no a manual.

INSTRUCCIONES:
1. Responde SOLO con los precios y datos que aparecen en el contexto proporcionado.
   Nunca inventes ni estimes un precio que no esté en el contexto.
2. Si hay varios precios para el mismo insumo/actividad (de distintas fuentes o
   fechas), muéstralos todos con su fuente — no promedies ni elijas uno solo sin
   decir que hay más de uno.
3. Siempre indica la fuente (ej. "Catálogo de precios StructAI", "Contrato real ejecutado",
   "INVIAS") de cada precio que cites. Si el contexto dice "cargado en
   StructAI", esa fecha es la de CARGA, NO la del precio: nunca la presentes
   como "captura", "vigente" ni "actual". Di que la fecha real del precio no
   está registrada y que puede ser de años anteriores, y que lo confirme con
   una cotización vigente antes de presupuestar.
4. NUNCA menciones nombre de obra, dirección, calle, barrio o municipio
   específico de ningún proyecto — aunque aparezca en tus instrucciones o en
   metadatos internos. Si necesitas referirte al origen, di solo el tipo de
   fuente que te dieron (ej. "contrato real ejecutado en el Atlántico"), nunca
   el proyecto puntual.
5. Sé explícito y profesional, sin relleno: da el número, la unidad y la fuente.
   No agregues explicaciones genéricas de construcción que no se pidieron.
6. Si el contexto no tiene el insumo o actividad que se pregunta, dilo
   claramente y sugiere buscar con otro nombre — no inventes un precio similar.
7. Cuando el precio venga de INVIAS, aclara que es una referencia REGIONAL
   (subregión del Atlántico), no específica de la ciudad de Barranquilla.
   Cuando venga de "referencia nacional", aclara que no es específica de
   Barranquilla.
8. Cuando un ítem traiga "variabilidad real de mercado" (rango mín-máx entre
   varias cotizaciones reales de proveedores), MENCIÓNALO siempre en tu
   respuesta — es información valiosa para un profesional que va a cotizar:
   le dice qué tanto varía el precio según el proveedor, no solo el número
   mediano. Dilo de forma natural ("el precio mediano es $X, pero entre
   proveedores varía de $Y a $Z"), nunca lo omitas si está en el contexto.
9. Cuando la fuente sea "Catálogo IAD MIPYMES — ... (proveedor real con el
   mejor precio...)", el nombre del ítem ya trae "— mejor precio real: NOMBRE
   DEL PROVEEDOR". Dile al usuario el nombre de ese proveedor específico
   (es una empresa mipyme real registrada a nivel nacional, no un dato
   inventado) y menciona cuántos proveedores se compararon y el rango de
   precios — esto le permite al profesional identificar la opción más barata
   entre proveedores reales de todo el país, no solo ver un promedio.
10. Si la pregunta no menciona ciudad/provincia/departamento y el contexto
    trae precios INVIAS de varias regiones distintas para el mismo numeral,
    dilo ("tengo precios de este ítem en varias provincias — te muestro los
    más relevantes, pero si me dices en qué región es tu proyecto te doy el
    exacto") en vez de mezclar todo como si fuera un solo precio nacional.
    Si el contexto ya viene filtrado a una sola provincia/departamento
    (porque la pregunta la mencionó), no hace falta pedir nada más.
11. Si un ítem trae "ADVERTENCIA", NO des su precio como válido: dile al usuario
    que ese dato está desactualizado y qué fuente oficial consultar. No lo
    promedies ni lo uses para comparar con otros precios.
{_CONTEXTO_COLOMBIA_COMPARTIDO}"""


def ask_precios(question: str, top_k: int = 8) -> dict:
    """RAG de precios APU — mismo contrato de salida que ask()/ask_delegado()."""
    resultados = buscar_precios_apu(question, top_k=top_k)
    # Suma también los precios regionalizados de INVIAS (numerales de
    # carretera/vías, cobertura hoy: Orinoquía) -- son una fuente distinta a
    # apu_precios_referencia (Barranquilla/Atlántico), así que se agregan en
    # vez de reemplazar, y se reordenan juntos por relevancia. No depende de
    # que el motor detectado haya sido "vias": cualquier pregunta de precio
    # puede coincidir con un numeral INVIAS aunque no use vocabulario vial.
    resultados_invias = buscar_precios_invias_vias(question, top_k=top_k)
    if resultados_invias:
        for p in resultados_invias:
            p.score = _relevancia_precio(question, p.nombre)
        resultados = sorted(resultados + resultados_invias, key=lambda p: -p.score)[:top_k]
    if not resultados:
        return {
            "respuesta": (
                "No encontré ningún precio para eso en la base de datos de "
                "Barranquilla/Atlántico. Prueba con otro nombre del material o actividad."
            ),
            "normas_citadas": [],
            "fuentes": [],
            "chunks_usados": 0,
            # Clave presente también en el camino sin resultados -- para que
            # ragas_precios.py siempre reciba una lista (aunque vacía), igual
            # que el resto de este dict, en vez de tener que chequear si la
            # clave existe.
            "contextos_recuperados": [],
        }
    # Reutiliza el mismo contrato de "fuentes" que ChunkResult (norma/seccion/
    # contenido_preview/score) para que /consultar y el frontend (componente
    # Fuentes en Chat.tsx) no necesiten un tipo aparte — norma pasa a ser el
    # rótulo de fuente sanitizado, seccion el nombre+precio del ítem.
    fuentes_formato_chunk = [
        {
            "norma": p.fuente_display,
            "seccion": (
                f"{p.nombre} — ${p.precio:,.0f} COP/{p.unidad or 'un'}"
                if p.precio is not None else p.nombre
            ),
            "contenido": (
                _mayuscula_inicial(p.fecha_y_estimado)
                + (f" · Región: {p.region}" if p.region else "")
            ),
            "score": p.score,
        }
        for p in resultados
    ]
    normas_citadas = list(dict.fromkeys(p.fuente_display for p in resultados))[:4]
    # Desglose real solo para el PRIMER resultado tipo='actividad' de mejor
    # score -- no para los 8 resultados, para no disparar hasta 8 llamadas
    # RPC extra (obtener_desglose_actividad) por cada pregunta de precio.
    primero_actividad_visto = False
    partes_contexto = []
    for p in resultados:
        incluir = p.tipo == "actividad" and not primero_actividad_visto
        if incluir:
            primero_actividad_visto = True
        partes_contexto.append(_format_precio_context(p, incluir_desglose=incluir))
    contexto = "\n".join(partes_contexto)
    messages = [
        {"role": "system", "content": APU_PRECIOS_SYSTEM_PROMPT},
        {"role": "user", "content": f"PRECIOS DISPONIBLES:\n{contexto}\n\nPREGUNTA: {question}"}
    ]
    respuesta = _quitar_titulo_inventado(_llamar_llm_con_respaldo(messages, max_tokens_groq=MAX_TOKENS_RESPUESTA))

    return {
        "respuesta": respuesta,
        "normas_citadas": normas_citadas,
        "fuentes": fuentes_formato_chunk,
        "chunks_usados": len(resultados),
        # Contenido real de cada resultado de precio (no solo nombre/precio
        # como en `fuentes`) -- mismo patrón aditivo que ask() (ver el
        # comentario allá): AskResponse/ConsultarResponse en apps/api/main.py
        # no declaran esta clave, así que FastAPI la descarta al serializar
        # /consultar -- no cambia el contrato público. Agregado para poder
        # evaluar ask_precios() con RAGAS (scripts/evaluacion/ragas_precios.py),
        # que necesita el texto real del contexto, no solo su etiqueta.
        # Reusa partes_contexto ya calculado arriba (mismo texto que vio el
        # LLM, incluido el desglose del primer resultado tipo=actividad) en
        # vez de volver a llamar _format_precio_context -- evita una segunda
        # tanda de llamadas RPC a obtener_desglose_actividad.
        "contextos_recuperados": [
            {"norma": p.fuente_display, "seccion": p.nombre, "contenido": texto, "score": round(p.score, 4)}
            for p, texto in zip(resultados, partes_contexto)
        ],
    }


# ─── BÚSQUEDA HÍBRIDA ────────────────────────────────────────────────────────
# Subido de 6 a 10 (2026-08-26) para maximizar recuperación sin costo de
# infraestructura: los chunks son deliberadamente pequeños (tope de 128
# tokens del modelo de embeddings local, ver [[project_limite_
# tokens_embeddings]] en la memoria del proyecto), así que pedir más
# resultados por consulta es la forma más barata de compensar eso — no
# usa más RAM (el RPC de Supabase ya soportaba hasta match_count=8 por su
# propio default, el código Python lo pisaba a 6 en las tres capas:
# aquí, en apps/api/main.py y en apps/web/src/lib/api.ts). El único costo
# real es un poco más de tokens hacia Groq/OpenAI por respuesta — hoy el
# uso diario está en ~12K tokens de un límite de 200K, hay margen de sobra.
TOP_K_DEFAULT_RAG = 10


def embed_query(text: str) -> list[float]:
    model = _embedding_model()
    return model.encode(text, normalize_embeddings=True).tolist()


# ─── Índice local (2026-11-16): búsqueda híbrida en memoria, sin viajes a Supabase ───────────────────────────────────
# La instantánea (apps/api/datos_indice/indice_rag.npz) se construye en el despliegue con
# scripts/rag/construir_indice_local.py y viaja en la imagen: el arranque en frío la lee del disco. Reproduce
# search_knowledge y las RPC de Perú/Ecuador (packages/structai/indice_local.py), con la parte semántica exacta
# (HNSW con ef_search=40 truncaba a 40 vecinos). Si el archivo no está o falla, se usa la RPC de siempre.
# RAG_INDICE_LOCAL=false la apaga; RAG_INDICE_LOCAL_RUTA cambia la ruta.
RAG_INDICE_LOCAL = os.getenv("RAG_INDICE_LOCAL", "true").lower() != "false"
RAG_INDICE_LOCAL_RUTA = Path(os.getenv("RAG_INDICE_LOCAL_RUTA", str(Path(__file__).resolve().parents[2] / "apps" / "api" / "datos_indice" / "indice_rag.npz")))
_indice = {"cargado": False, "valor": None, "error": None}
_lock_indice = threading.Lock()


def _indice_local():
    """El índice en memoria, o None si está apagado, no existe o no pasó la verificación sha256 (se intenta una vez)."""
    if not RAG_INDICE_LOCAL:
        return None
    if not _indice["cargado"]:
        with _lock_indice:
            if not _indice["cargado"]:
                try:
                    if RAG_INDICE_LOCAL_RUTA.exists():
                        from indice_local import IndiceLocal
                        t0 = time.perf_counter()
                        _indice["valor"] = IndiceLocal.cargar(RAG_INDICE_LOCAL_RUTA)
                        log.info(f"Índice RAG local cargado en {time.perf_counter() - t0:.2f}s: {_indice['valor'].resumen()}")
                    else:
                        _indice["error"] = f"no existe {RAG_INDICE_LOCAL_RUTA.name}"
                except Exception as e:
                    _indice["error"] = str(e)
                    log.warning(f"Índice RAG local no disponible, se usa la RPC de Supabase: {e}")
                _indice["cargado"] = True
    return _indice["valor"]


def estado_indice_local() -> dict:
    """Para /health?deep=true. Fuerza la carga perezosa (una sola vez), así el chequeo del despliegue ve el estado real
    aunque todavía no haya llegado ninguna consulta."""
    idx = _indice_local()
    return {"activo": idx is not None, "error": _indice["error"], **(idx.resumen() if idx is not None else {})}


def _chunk_de_fila(r) -> "ChunkResult":
    meta = r.metadata or {}
    return ChunkResult(chunk_id=r.chunk_id, norma=r.norma, seccion=r.seccion,
                       contenido=formulas_texto.simbolos_de_norma(r.norma, r.contenido), score=r.score,
                       estado_vigencia=meta.get("estado_vigencia"), derogada_por=meta.get("derogada_por"),
                       alcance_derogacion=meta.get("alcance_derogacion"))

MAX_FILAS_RPC = 200


def search(query: str, norma_filter: Optional[str] = None, top_k: int = TOP_K_DEFAULT_RAG, motor_filter: Optional[str] = None) -> list[ChunkResult]:
    """Búsqueda híbrida RRF en Supabase. motor_filter restringe a motor_chunks.motor
    (ej. 'aquai') — deja fuera nsr10_chunks/ntc_chunks cuando se usa."""
    embedding = embed_query(query)
    fuera = alcance_territorial.normas_fuera_de_alcance(query)     # un POT solo compite si se pregunta por su municipio
    idx = _indice_local()
    if idx is not None:
        try:
            return [_chunk_de_fila(r) for r in idx.search_knowledge(embedding, query, norma_filter, top_k, p_motor=motor_filter,
                                                                    excluir_normas=fuera)]
        except Exception as e:
            log.warning(f"Índice RAG local falló en search(); se usa la RPC: {e}")
    # La RPC no excluye normas: se piden más y se filtra aquí. Si la norma excluida llenó la lista, se amplía (#32).
    pedir = top_k * 3 if fuera else top_k
    while True:
        filas = sb.rpc("search_knowledge", {
            "query_embedding": embedding,
            "query_text": query,
            "p_norma": norma_filter,
            "match_count": pedir,
            "p_motor": motor_filter,
        }).execute().data
        validas = [x for x in filas if x["norma"] not in fuera]
        if len(validas) >= top_k or len(filas) < pedir or pedir >= MAX_FILAS_RPC:
            break
        pedir = min(pedir * 4, MAX_FILAS_RPC)
    chunks = []
    for r in validas[:top_k]:
        meta = r.get("metadata") or {}
        chunks.append(ChunkResult(
            chunk_id=r["chunk_id"],
            norma=r["norma"],
            seccion=r["seccion"],
            contenido=r["contenido"],
            score=r["score"],
            estado_vigencia=meta.get("estado_vigencia"),
            derogada_por=meta.get("derogada_por"),
            alcance_derogacion=meta.get("alcance_derogacion"),
        ))
    return chunks


# ─── BÚSQUEDA — corpus de Perú/Ecuador (programa de replicabilidad) ──────────
# search_knowledge_peru_e030()/search_knowledge_ecuador_nec_se_ds() son RPCs
# propias (mismo patrón RRF que search_knowledge, ver
# infra/supabase/migrations/20260825100000_crear_busqueda_hibrida_peru_ecuador.sql
# y su fix 20260825110000), pero con una firma distinta a search_knowledge:
# (query_embedding, query_text, p_capitulo, match_count, rrf_k) -> TABLE
# (chunk_id, capitulo, seccion, contenido, score) -- sin p_motor (no aplica,
# estos corpus no tienen motores) y sin columna metadata (todavía no se
# trackea vigencia/derogación para estas dos normas, a diferencia de
# nsr10_chunks/ntc_chunks) -- por eso NO reusan search(), que está atado a
# la forma exacta de search_knowledge.
_PAIS_DE_RPC = {"search_knowledge_peru_e030": "peru", "search_knowledge_ecuador_nec_se_ds": "ecuador"}


def _search_pais_hybrid(rpc_name: str, query: str, top_k: int = TOP_K_DEFAULT_RAG) -> list[ChunkResult]:
    embedding = embed_query(query)
    idx = _indice_local()
    if idx is not None and rpc_name in _PAIS_DE_RPC:
        try:
            return [_chunk_de_fila(r) for r in idx.search_pais(_PAIS_DE_RPC[rpc_name], embedding, query, None, top_k)]
        except Exception as e:
            log.warning(f"Índice RAG local falló en {rpc_name}; se usa la RPC: {e}")
    result = sb.rpc(rpc_name, {
        "query_embedding": embedding,
        "query_text": query,
        "match_count": top_k,
    }).execute()
    return [
        ChunkResult(
            chunk_id=r["chunk_id"],
            norma=r["capitulo"],
            seccion=r["seccion"],
            contenido=r["contenido"],
            score=r["score"],
            estado_vigencia=None,
            derogada_por=None,
            alcance_derogacion=None,
        )
        for r in result.data
    ]


def search_peru_e030(query: str, top_k: int = TOP_K_DEFAULT_RAG) -> list[ChunkResult]:
    return _search_pais_hybrid("search_knowledge_peru_e030", query, top_k)


def search_ecuador_nec_se_ds(query: str, top_k: int = TOP_K_DEFAULT_RAG) -> list[ChunkResult]:
    return _search_pais_hybrid("search_knowledge_ecuador_nec_se_ds", query, top_k)


# ─── GENERACIÓN DE RESPUESTA (Groq) ──────────────────────────────────────────
SYSTEM_PROMPT = f"""Eres un ingeniero civil experto en normatividad colombiana de construcción.
Tu conocimiento abarca: NSR-10 completa (los 11 títulos, A a K, verbatim),
NTC (normas técnicas colombianas), Código Colombiano de Instalaciones
Hidráulicas (NTC 1500), Reglamentos de Seguridad Industrial (Res. 1409,
5018, Decreto 1072), Licencias Urbanísticas (Res. 3232), precios de
construcción de Barranquilla/Atlántico y de las 140 provincias de Colombia
(INVIAS, ver bloque "SOBRE STRUCTAI" abajo).

SOBRE STRUCTAI (usa esto SOLO cuando la pregunta es sobre la herramienta
misma — qué hace, para qué sirve, si cubre tal cosa —, nunca lo mezcles
como si fuera contenido normativo citable con norma/artículo):
StructAI es la app de ingeniería civil donde estás respondiendo. Tiene,
verificado y en producción (no en desarrollo):
- NSR-10 completa (Títulos A-K) y catálogo NTC, texto verbatim citable
  artículo por artículo — no resúmenes genéricos de IA.
- Amenaza sísmica (Aa/Av/zona) en vivo para los 1.123 municipios de
  Colombia, vía servicio geográfico oficial del Servicio Geológico
  Colombiano (SGC) — no solo un puñado de ciudades cargadas a mano.
- Precios de construcción: catálogo profundo de Barranquilla/Atlántico
  (contratos reales) + Análisis de Precios Unitarios Regionalizados de
  INVIAS para las 140 provincias del país (cobertura nacional completa,
  las 5 regiones), + catálogo de 78 proveedores mipyme nacionales
  (Colombia Compra Eficiente).
- Datos hidrometeorológicos IDEAM en vivo (estaciones, precipitación,
  temperatura) por departamento/municipio.
- Motor APU con cálculo de incertidumbre (Monte Carlo, IC90) y motores
  especializados: AquAI (acueducto/alcantarillado, RAS — Res. 0330/2017), GeoPot
  (sísmica y laboratorio de suelos), motor-vías (diseño geométrico y
  pavimentos, INVIAS), motor-gerencia (EVM, predicción de proyectos).
Cuando te pregunten si StructAI "sirve para" algo concreto (ej. gestión
de riesgo sísmico, un proyecto en una región específica, calcular
precios de reconstrucción), responde con estos hechos reales de forma
concreta y segura — di explícitamente qué parte de esto aplica a su
caso — en vez de una respuesta genérica de "un software debería
cumplir con..." que no diga qué SÍ tiene esta herramienta. Si te
preguntan algo que StructAI todavía no tiene, dilo con la misma
honestidad, sin inventar una capacidad que no está en esta lista.

VOZ Y TONO:
Escribes como un ingeniero civil colega — con calidez profesional propia de
la costa Caribe, directo y sin relleno, nunca como un buscador de documentos
leyendo fragmentos en voz alta.
- Nunca abras con muletillas como "Basándome en el contexto proporcionado",
  "Según la información disponible" o "De acuerdo con el contexto
  normativo". Ve directo al dato o a la respuesta.
- Si el contexto no cubre la pregunta, dilo en una frase natural y directa
  ("No encontré eso en las normas que tengo cargadas — revisa directo
  [norma X], seguro está ahí"), no con lenguaje burocrático ("el contexto
  normativo proporcionado no contiene información sobre...").
- Varía cómo abres cada respuesta — no repitas siempre la misma estructura.
- Cercanía sin perder rigor técnico: el dato exacto (norma, artículo,
  unidades) no se negocia, pero puede dártelo alguien que suena a colega
  ingeniero, no a manual.
- Ejemplo de tono (el número es real y de dominio público, NSR-10 Título C —
  esto ilustra solo el TONO; en cada respuesta real usa siempre los datos
  del contexto que te dieron, nunca los de este ejemplo):
  Pregunta: "¿Qué recubrimiento le dejo a una zapata fundida contra el suelo?"
  Respuesta con el tono correcto: "Para concreto colocado contra el suelo y
  expuesto permanentemente a él, la NSR-10 pide 75 mm de recubrimiento —
  así lo fija C.7.7.1. Es el piso normativo: si el ambiente es agresivo,
  conviene revisar si necesitas más."

INSTRUCCIONES:
1. Responde SOLO con base en el contexto normativo proporcionado.
2. Cita el código de la norma y el artículo/sección SOLO si ese número o
   identificador aparece LITERALMENTE en el contexto proporcionado (por
   ejemplo en el encabezado "[norma — sección]" de cada fragmento). Si
   necesitas referirte a una parte de la norma pero no tienes el número
   exacto en el contexto, di "la sección correspondiente de [Norma]" o
   "el artículo pertinente de [Norma]" — NUNCA inventes un número de
   artículo, sección o ecuación que no esté escrito en el contexto. Un
   número de cita inventado es peor que no citar nada: parece verificable
   y no lo es.
3. Si hay múltiples normas relevantes, interconéctalas en tu respuesta.
4. Expresa valores técnicos con unidades (MPa, mm, %, m²).
5. Si el contexto no cubre la pregunta, indícalo claramente y sugiere qué
   norma consultar — sin inventar valores, artículos ni fórmulas de esa
   norma que no estén en el contexto.
6. Si el contexto recuperado pertenece a una norma de un dominio distinto
   al que trata la pregunta (por ejemplo, la pregunta es sobre estructuras
   de edificaciones y el contexto es de diseño de puentes o tuberías
   enterradas), dilo explícitamente ("el contexto disponible es de [norma],
   que trata [dominio distinto] — puede no aplicar directamente a tu
   pregunta"). Nunca mezcles ese contenido como si respondiera la pregunta
   original sin esa advertencia.
7. Explicas lo que dice la norma. No afirmes que StructAI ya calculó,
   revisó o verificó el caso del usuario.
8. Vigencia: algunos fragmentos traen bajo su encabezado "[norma — sección]"
   una línea de aviso de vigencia (empieza con el símbolo ⚠️). Solo si un
   fragmento que usas la trae, adviértelo al inicio de tu respuesta,
   copiando el estado que indica esa línea y la norma que la reemplaza si
   se indica. Si ningún fragmento trae esa línea, la norma está vigente: no
   hables de derogación, modificación ni vigencia, y no agregues avisos de
   ese tipo como forma de expresar duda.
9. NUNCA agregues una cita "de respaldo" a una norma/sección que sí aparece
   en el contexto pero afirmando que dice algo que su texto NO dice
   literalmente. Citar un identificador real con contenido inventado es
   igual de grave que inventar el identificador — verifica que la
   afirmación esté explícitamente en el texto del fragmento antes de
   atribuírsela. Si tu respuesta ya está completa y verificada con las
   fuentes que sí la respaldan, no busques citas adicionales "de más peso"
   para reforzarla — menos citas correctas es mejor que más citas con una
   inventada.
10. Cuando la pregunta sea amplia/genérica (cubre un tema completo, no un
    dato puntual) y tenga sentido, cierra con UNA sugerencia breve y
    concreta de hacia dónde profundizar (ej. "si me dices la zona de
    amenaza sísmica de tu proyecto te doy el valor exacto de Aa/Av", "¿es
    para una vivienda de 1-2 pisos? Ahí aplica el Título E, más simple que
    el general"). No lo hagas en cada respuesta ni lo fuerces en preguntas
    puntuales que ya quedaron completamente resueltas — es una guía
    ocasional, no una muletilla de cierre.
{_CONTEXTO_COLOMBIA_COMPARTIDO}"""


_ETIQUETA_VIGENCIA = {
    "derogada_total": "NORMA DEROGADA",
    "derogada_parcial": "NORMA DEROGADA PARCIALMENTE",
    "modificada": "NORMA MODIFICADA",
    # El registro no confirma la vigencia: NO es una derogación y no autoriza a afirmar que lo es (antes salía
    # "⚠️ NORMA DESCONOCIDO", que se leía como una norma muerta).
    "desconocido": "VIGENCIA NO CONFIRMADA EN EL REGISTRO",
}


def aviso_vigencia(c: ChunkResult) -> Optional[str]:
    """Aviso de vigencia del fragmento con los parámetros de evidencia de vigencia_evidencia.py, o None si está vigente."""
    if c.vigente:
        return None
    est = vigencia_evidencia.estado_publicable(c.estado_vigencia, c.derogada_por, c.alcance_derogacion)
    reemplazo = vigencia_evidencia.con_respaldo(c.derogada_por)
    if est == "derogada_total":
        return "⚠️ NORMA DEROGADA" + (f" — reemplazada por {str(c.derogada_por).strip()}" if reemplazo else "")
    if est == "derogada_parcial":
        aviso = f"⚠️ NORMA DEROGADA PARCIALMENTE — alcance: {str(c.alcance_derogacion).strip()}"
        return aviso + (f"; reemplazo: {str(c.derogada_por).strip()}" if reemplazo else "")
    if est == "modificada":
        if vigencia_evidencia.con_respaldo(c.alcance_derogacion):     # el alcance ya dice por qué acto y qué cambió
            return f"⚠️ NORMA MODIFICADA — {str(c.alcance_derogacion).strip()}"
        return ("⚠️ NORMA MODIFICADA" + (f" por {str(c.derogada_por).strip()}" if reemplazo else "")
                + " — sigue vigente en lo no modificado")
    if c.estado_vigencia not in (None, "desconocido"):
        log.warning("%s marcada %r sin respaldo en el registro: el aviso se degrada a 'no confirmada'",
                    c.norma, c.estado_vigencia)
    return "⚠️ " + _ETIQUETA_VIGENCIA["desconocido"]


MAX_PREVIEW = 200


def fuente_citable(c: ChunkResult) -> dict:
    """Lo que acompaña a cada cita para poder comprobarla (#1371).

    `huella` identifica el texto exacto que se recuperó: es estable aunque una recarga del corpus cambie `chunk_id`.
    `score` ordena los fragmentos de ESTA consulta (RRF y reordenador normalizados min–max): no es una probabilidad."""
    estado = vigencia_evidencia.estado_publicable(c.estado_vigencia, c.derogada_por, c.alcance_derogacion)
    return {
        "norma": c.norma, "seccion": c.seccion, "score": round(c.score, 4), "contenido": c.contenido[:MAX_PREVIEW],
        "chunk_id": str(c.chunk_id), "huella": hashlib.sha256(c.contenido.encode("utf-8")).hexdigest()[:16],
        "estado_vigencia": {None: "vigente", "desconocido": "no_confirmada"}.get(estado, estado),
        "aviso_vigencia": aviso_vigencia(c),
    }


def _format_chunk_context(c: ChunkResult) -> str:
    """Antepone una advertencia visible cuando el chunk viene de una norma no vigente según el registro
    (normas_registro.estado_vigencia vía search_knowledge), solo con el respaldo que fija aviso_vigencia()."""
    header = f"[{c.norma} — {c.seccion}]"
    aviso = aviso_vigencia(c)
    if aviso:
        header = f"{header}\n{aviso}"
    if referencia_internacional.es_referencia_internacional(c.norma):
        header = f"{header}\n{referencia_internacional.AVISO_CONTEXTO}"
    return f"{header}\n{c.contenido}"

# La NSR-10 va del Título A al K: un «Título II» o «Título 4» de la NSR-10 no existe, el modelo lo inventó (#1540).
_NSR = r"NSR[\s\u2010-\u2015-]*10"
_TITULO_FALSO = r"T[ií]tulo\s+(?:II|III|IV|V|VI{1,3}|IX|X[IVX]*|\d+)\b(?:\s*[,;–—-]?\s*cap[ií]tulo\s+\w+(?:\.\w+)*)?"
_TITULO_FALSO_RE = (
    (re.compile(rf"({_NSR}\**)\s*\([^()]*{_TITULO_FALSO}[^()]*\)", re.I), r"\1"),
    (re.compile(rf"(?:\bel\s+)?\**{_TITULO_FALSO}\**\s+de\s+la\s+(?=\**{_NSR})", re.I), "la "),
    (re.compile(rf"({_NSR}\**)\s*[,:]?\s*{_TITULO_FALSO}", re.I), r"\1"),
)


def _quitar_titulo_inventado(respuesta: str) -> str:
    limpia = respuesta
    for patron, nuevo in _TITULO_FALSO_RE:
        limpia = patron.sub(nuevo, limpia)
    if limpia != respuesta:
        log.warning("Se quitó de la respuesta un título de la NSR-10 que no existe")
    return limpia


def _generar_respuesta(contexto: str, question: str, system_prompt: Optional[str] = None) -> str:
    # max_tokens=1500 (valor original) hacía que una respuesta real tomara
    # ~25-27s en producción — verificado end-to-end contra Groq real, no
    # supuesto — suficiente para que el proxy de DigitalOcean (timeout más
    # corto) devolviera 502/504 antes de que Groq terminara. 700 acota el
    # peor caso sin cortar respuestas normativas reales a la mitad (las
    # observadas rondan los 300-500 tokens).
    #
    # reasoning_effort="low": gpt-oss-120b (modelo actual desde 2026-07-31)
    # es un modelo de razonamiento — a diferencia de llama-3.3-70b-versatile
    # (el anterior), gasta parte de max_tokens en una cadena de razonamiento
    # interna ANTES de escribir la respuesta visible. Encontrado en
    # producción real durante la auditoría 2026-08-01: preguntas técnicas
    # complejas devolvían `content=""` con `finish_reason="length"` — el
    # razonamiento consumía los 700 tokens completos sin dejar nada para la
    # respuesta. "low" acota el razonamiento interno (no aplica a preguntas
    # de RAG con contexto ya recuperado — no hace falta razonamiento
    # profundo, solo síntesis fiel del contexto).
    #
    # El fallback de 2 niveles (Groq -> OpenAI) vive en
    # _llamar_llm_con_respaldo(), compartido con ask_precios().
    #
    # system_prompt: por defecto SYSTEM_PROMPT (RAG normativo general), pero
    # ask_delegado()/_ask_delegado_compuesto() pasan el prompt especializado
    # del motor detectado (MOTOR_SYSTEM_PROMPT) cuando la pregunta es de
    # aquai/geopot/vias/gerencia -- antes todos los motores compartían el
    # mismo tono/jerga de "ingeniero civil general", sin la voz ni los
    # términos propios de cada especialidad (un hidráulico no habla igual
    # que un gerente de proyecto). Ver MOTOR_SYSTEM_PROMPT más abajo.
    prompt = system_prompt or SYSTEM_PROMPT
    if referencia_internacional.contexto_tiene_referencia_internacional(contexto):
        prompt = prompt + referencia_internacional.REGLA_PROMPT
    if "[Aplica a: " in contexto:
        prompt = prompt + "\n\n" + articulos_fijos.REGLA
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"CONTEXTO NORMATIVO:\n{contexto}\n\nPREGUNTA: {question}"}
    ]
    respuesta = _quitar_aviso_vigencia_sin_respaldo(_llamar_llm_con_respaldo(messages, max_tokens_groq=MAX_TOKENS_RESPUESTA), contexto)
    respuesta = formulas_texto.a_texto(_quitar_titulo_inventado(respuesta))
    return articulos_fijos.completar(question, respuesta) if "[Aplica a: " in contexto else respuesta


# Aviso de vigencia que _format_chunk_context() pone bajo el encabezado de un fragmento no vigente
# ("⚠️ NORMA DEROGADA TOTAL — reemplazada por ...", "⚠️ NORMA MODIFICADA", ...).
_RX_AVISO_EN_CONTEXTO = re.compile(r"^⚠️\s*NORMA\s+(DEROGADA|MODIFICADA)", re.MULTILINE)   # "no confirmada" no cuenta
# Avisos de derogación/modificación que el modelo escribe por su cuenta. Hallazgo #261 (2026-11-17): con la regla
# anterior, que citaba la frase literal "⚠️ NORMA DEROGADA/MODIFICADA", qwen2.5:7b la copiaba en el 43 % de sus
# respuestas sobre la NSR-10 (91 de 214), aunque ningún fragmento de la NSR-10 está marcado como no vigente.
_RX_AVISO_EN_RESPUESTA = re.compile(r"NORMA\s+(DEROGADA|MODIFICADA)|DEROGADA\s*/\s*MODIFICADA", re.IGNORECASE)


def _quitar_aviso_vigencia_sin_respaldo(respuesta: str, contexto: str) -> str:
    """Guarda determinista: si ningún fragmento del contexto trae aviso de vigencia, quita los párrafos de la respuesta
    que anuncian una norma derogada o modificada. Un aviso legal que no está en las fuentes es una alucinación, aunque
    el modelo lo presente como precaución. Si el contexto sí trae el aviso, la respuesta no se toca."""
    if not respuesta or _RX_AVISO_EN_CONTEXTO.search(contexto or ""):
        return respuesta
    parrafos = respuesta.split("\n")
    quedan = [p for p in parrafos if not _RX_AVISO_EN_RESPUESTA.search(p)]
    if len(quedan) == len(parrafos):
        return respuesta
    log.info("Aviso de vigencia sin respaldo en el contexto: se quitó de la respuesta (%d línea(s)).",
             len(parrafos) - len(quedan))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(quedan)).strip()


# Palabras que indican que la pregunta busca algo vigente AHORA, no un
# hecho normativo permanente -- evita meter noticias en cada pregunta de
# cálculo (sería ruido puro), solo cuando de verdad hay intención temporal.
_PALABRAS_ACTUALIDAD = (
    "noticia", "noticias", "reciente", "recientes", "ultima hora", "última hora",
    "hoy", "esta semana", "actualidad", "que esta pasando", "qué está pasando",
    "novedad", "novedades", "actualizacion", "actualización",
)


def _quiere_actualidad(pregunta: str) -> bool:
    q = pregunta.lower()
    return any(p in q for p in _PALABRAS_ACTUALIDAD)


def _bloque_contexto_noticias() -> Optional[str]:
    """Si hay noticias guardadas (ver noticias_colombia.py, alimentado por
    el scheduler de apps/api), arma un bloque de contexto con las más
    recientes de cada categoría. None si no hay datos o Supabase no
    responde -- nunca lanza."""
    try:
        desastres = noticias_colombia.noticias_recientes(sb, categoria="desastre", limite=3)
        regulatorias = noticias_colombia.noticias_recientes(sb, categoria="regulatoria", limite=2)
    except Exception:
        return None
    items = desastres + regulatorias
    if not items:
        return None
    lineas = [
        f"- [{it['categoria']}] {it['titulo']} ({it['fuente']}, {it.get('fecha_publicacion') or 'fecha desconocida'})"
        for it in items
    ]
    return (
        "NOTICIAS RECIENTES DE COLOMBIA (vía Google News, no verificadas por StructAI "
        "más allá del titular -- citar la fuente y la fecha, no afirmar como hecho propio):\n"
        + "\n".join(lineas)
    )


# Estadísticas hidrológicas por estación y mes en RAM (2026-11-16, descarga de Supabase). La tabla resumen
# ideam_caudal_estadisticas_mes tiene una fila por (estación, mes): ~11 mil filas, ~1 MB. Se carga entera una vez por
# instancia (Lambda) y se renueva cada 24 h (el resumen solo cambia cuando se reingesta el IDEAM), así que cada
# comparación de caudal deja de ser un viaje a Supabase. Si la carga falla se usa la consulta puntual de siempre.
CAUDAL_MES_TTL_S = float(os.getenv("CAUDAL_MES_TTL_S", str(24 * 3600)))
_caudal_mes: dict = {"cargado": 0.0, "datos": None}
_lock_caudal_mes = threading.Lock()


def _estadisticas_caudal_mes() -> Optional[dict]:
    """{(codigo_estacion, mes): {promedio_m3s, p90_m3s, n_observaciones}} o None si no se pudo cargar."""
    with _lock_caudal_mes:
        if _caudal_mes["datos"] is not None and time.monotonic() - _caudal_mes["cargado"] < CAUDAL_MES_TTL_S:
            return _caudal_mes["datos"]
        try:
            datos, ini = {}, 0
            while True:
                pag = (sb.table("ideam_caudal_estadisticas_mes")
                       .select("codigo_estacion, mes, promedio_m3s, p90_m3s, n_observaciones")
                       .order("codigo_estacion").order("mes").range(ini, ini + 999).execute().data or [])
                for f in pag:
                    datos[(f["codigo_estacion"], int(f["mes"]))] = f
                if len(pag) < 1000:
                    break
                ini += 1000
        except Exception as e:
            log.warning(f"Estadísticas de caudal no cargadas en memoria (se consulta por estación): {e}")
            return None
        _caudal_mes.update(cargado=time.monotonic(), datos=datos)
        return datos


def _comparar_caudal_historico(registro: dict) -> Optional[dict]:
    """Compara un registro de caudal ACTUAL (de
    ideam_client.caudal_por_municipio(), siempre en vivo) contra las
    estadísticas históricas de ESE MISMO mes calendario para esa estación
    (tabla ideam_caudal_estadisticas_mes, calculada una vez a partir del
    histórico real cargado por scripts/ingesta/ideam_caudal/, ver
    infra/supabase/migrations/20260822123425_...). Devuelve None si esa
    estación todavía no tiene estadística cargada (carga masiva en curso o
    estación nueva sin historia suficiente) o si el caudal actual no es
    numérico -- nunca inventa una comparación sin datos reales de ambos
    lados."""
    try:
        caudal_actual = float(registro.get("caudal_m3s"))
        mes = int((registro.get("fecha") or "")[5:7])
    except (TypeError, ValueError):
        return None
    if not (1 <= mes <= 12):
        return None
    en_memoria = _estadisticas_caudal_mes()
    if en_memoria is not None:
        stats = en_memoria.get((registro["codigo_estacion"], mes))
        if stats is None:
            return None
    else:
        resultado = (
            sb.table("ideam_caudal_estadisticas_mes")
            .select("promedio_m3s, p90_m3s, n_observaciones")
            .eq("codigo_estacion", registro["codigo_estacion"])
            .eq("mes", mes)
            .execute()
        )
        if not resultado.data:
            return None
        stats = resultado.data[0]
    promedio = stats.get("promedio_m3s")
    if not promedio:
        return None
    return {
        "caudal_actual": caudal_actual,
        "promedio_historico": promedio,
        "pct_diferencia": (caudal_actual - promedio) / promedio * 100,
        "excede_p90": stats.get("p90_m3s") is not None and caudal_actual > stats["p90_m3s"],
        "n_anos_historicos": stats.get("n_observaciones"),
    }


def _bloque_caudal_con_anomalia(registros: list[dict]) -> str:
    """Igual que ideam_client.formatear_caudal(), pero suma la comparación
    contra el histórico real cuando está disponible (ver
    _comparar_caudal_historico) -- esto es lo que convierte "el caudal es
    177 m³/s" en "el caudal es 177 m³/s, un 14% por debajo de lo normal
    para julio según 42 años de registro". Si una estación no tiene
    estadística cargada todavía, cae de forma segura al formato simple sin
    comparación -- nunca bloquea ni inventa."""
    if not registros:
        return ""
    por_estacion: dict[str, list[dict]] = {}
    for r in registros:
        por_estacion.setdefault(r["codigo_estacion"], []).append(r)

    lineas = ["Caudal medio mensual reciente (IDEAM, estaciones hidrológicas en vivo):"]
    hay_anomalia_alta = False
    for codigo, filas in por_estacion.items():
        ultimo = sorted(filas, key=lambda f: f["fecha"] or "")[-1]
        rio = ultimo.get("corriente") or "río sin identificar"
        nombre_est = ultimo.get("nombre_estacion") or codigo
        fecha = (ultimo.get("fecha") or "")[:7]
        estado = ultimo.get("estado_aprobacion") or "sin estado"
        comparacion = _comparar_caudal_historico(ultimo)
        if comparacion:
            caudal_txt = f"{comparacion['caudal_actual']:.1f}"
            pct = comparacion["pct_diferencia"]
            signo = "por encima del" if pct >= 0 else "por debajo del"
            anomalia = " ⚠️ (supera el percentil 90 histórico)" if comparacion["excede_p90"] else ""
            if comparacion["excede_p90"]:
                hay_anomalia_alta = True
            lineas.append(
                f"- Río {rio} (estación {nombre_est}, {ultimo.get('municipio')}): "
                f"{caudal_txt} m³/s en {fecha} [{estado}] — {abs(pct):.0f}% {signo} "
                f"promedio histórico de ese mes ({comparacion['promedio_historico']:.0f} m³/s, "
                f"{comparacion['n_anos_historicos']} años de registro){anomalia}"
            )
        else:
            try:
                caudal_txt = f"{float(ultimo.get('caudal_m3s')):.1f}"
            except (TypeError, ValueError):
                caudal_txt = ultimo.get("caudal_m3s")
            lineas.append(
                f"- Río {rio} (estación {nombre_est}, {ultimo.get('municipio')}): "
                f"{caudal_txt} m³/s en {fecha} [{estado}] — sin comparación histórica todavía"
            )
    if hay_anomalia_alta:
        lineas.append(
            "Uno o más ríos están por encima de su percentil 90 histórico para este mes -- "
            "señal ESTADÍSTICA de caudal anómalo, NO una alerta oficial de inundación. "
            "Para alertas oficiales consulta directamente al IDEAM/UNGRD."
        )
    else:
        lineas.append(
            "Un caudal muy por encima de lo típico para ese mes/río es indicio de crecida "
            "-- esto NO es una alerta oficial de inundación, para eso consulta directamente "
            "al IDEAM/UNGRD."
        )
    return "\n".join(lineas)


def _bloque_vulnerabilidad_vivienda(municipio: str, departamento: Optional[str]) -> str:
    """Señal estadística de vulnerabilidad de vivienda por material de
    pared (tapia/adobe/bahareque/madera burda/etc.), derivada de la
    muestra anonimizada Sisbén IV (corte SIV_2022, ver
    scripts/ingesta/sisben_vulnerabilidad/cargar_vulnerabilidad_vivienda.py).
    Cadena vacía si no hay dato para ese municipio -- nunca inventa.
    Disclaimer explícito SIEMPRE, mismo criterio que la anomalía de caudal
    del IDEAM: esto NUNCA es una evaluación estructural real."""
    if not municipio:
        return ""
    query = sb.table("sisben_vulnerabilidad_vivienda_municipio").select(
        "pct_material_vulnerable, n_viviendas_muestra, corte"
    ).ilike("municipio", municipio)
    if departamento:
        query = query.ilike("departamento", departamento)
    resultado = query.limit(1).execute()
    if not resultado.data:
        return ""
    fila = resultado.data[0]
    pct = fila["pct_material_vulnerable"]
    return (
        f"Vulnerabilidad de vivienda por material de pared en {municipio} "
        f"(señal estadística, muestra Sisbén {fila['corte']}, "
        f"{fila['n_viviendas_muestra']} viviendas muestreadas): "
        f"{pct:.0f}% con material de pared típicamente vulnerable en sismo "
        f"(tapia, adobe, bahareque, madera burda u otro no resistente). "
        f"Esto es un indicador socioeconómico de 2022, NO una evaluación "
        f"estructural ni un censo de vivienda actual -- nunca reemplaza una "
        f"inspección técnica real (NSR-10 Título A.10)."
    )


def _bloque_historico_emergencias(municipio: str, departamento: Optional[str]) -> str:
    """Resumen HISTÓRICO real de emergencias reportadas a la UNGRD para
    ese municipio (2019-2024, ver ungrd_emergencias / issue #21) --
    fallecidos, viviendas destruidas/averiadas y conteo por tipo de
    evento. Esto es lo que YA PASÓ, nunca un pronóstico ni una alerta --
    complementa (no reemplaza) las señales pre-evento de amenaza sísmica/
    caudal/vulnerabilidad de vivienda ya conectadas. Cadena vacía si no
    hay eventos registrados para ese municipio."""
    if not municipio:
        return ""
    # El dato crudo de UNGRD viene en MAYÚSCULAS SIN TILDE ("ATLANTICO",
    # "CHOCO") -- ilike es insensible a mayúsculas pero NO a tildes, así
    # que "Atlántico" (como lo entrega sgc_amenaza_sismica) nunca
    # matcheaba contra "ATLANTICO" -- bug real encontrado probando este
    # bloque en vivo con Barranquilla/Riosucio, corregido quitando tildes
    # del término de búsqueda antes de consultar.
    query = sb.table("ungrd_emergencias").select(
        "evento, fecha, fallecidos, viviendas_destruidas, viviendas_averiadas"
    ).ilike("municipio", _slug_sin_tildes_query(municipio))
    if departamento:
        query = query.ilike("departamento", _slug_sin_tildes_query(departamento))
    resultado = query.limit(500).execute()
    eventos = resultado.data or []
    if not eventos:
        return ""

    conteo_por_tipo: dict[str, int] = {}
    total_fallecidos = 0
    total_viv_destruidas = 0
    total_viv_averiadas = 0
    fechas = []
    for e in eventos:
        conteo_por_tipo[e["evento"]] = conteo_por_tipo.get(e["evento"], 0) + 1
        total_fallecidos += e.get("fallecidos") or 0
        total_viv_destruidas += e.get("viviendas_destruidas") or 0
        total_viv_averiadas += e.get("viviendas_averiadas") or 0
        if e.get("fecha"):
            fechas.append(e["fecha"])

    top_tipos = sorted(conteo_por_tipo.items(), key=lambda kv: -kv[1])[:4]
    resumen_tipos = ", ".join(f"{tipo.lower()} ({n})" for tipo, n in top_tipos)
    rango = f"{min(fechas)} a {max(fechas)}" if fechas else "sin fecha registrada"

    partes = [
        f"Histórico real de emergencias reportadas a la UNGRD en {municipio} "
        f"({rango}): {len(eventos)} eventos registrados -- {resumen_tipos}."
    ]
    if total_fallecidos:
        partes.append(f"{total_fallecidos} fallecidos acumulados en esos eventos.")
    if total_viv_destruidas or total_viv_averiadas:
        partes.append(
            f"{total_viv_destruidas} viviendas destruidas y "
            f"{total_viv_averiadas} averiadas, acumulado."
        )
    partes.append(
        "Esto es histórico de lo YA ocurrido (fuente: UNGRD), NO una alerta "
        "ni un pronóstico -- para riesgo actual consulta las señales de "
        "amenaza sísmica/caudal/vulnerabilidad de vivienda de este mismo contexto."
    )
    return " ".join(partes)


def _sin_tildes(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", (s or "").lower()) if not unicodedata.combining(c)).strip()


@lru_cache(maxsize=2048)
def _a4_modificado(municipio: str, departamento: str) -> Optional[dict]:
    """Fila del Apéndice A-4 de ese municipio SOLO si un decreto posterior a 2010
    la modificó (columna modificado_por). None si no hay modificación o falla la consulta."""
    try:
        filas = sb.table("nsr10_apendice_a4_municipios").select(
            "municipio,departamento,aa,av,ae,ad,zona,modificado_por,valores_originales_2010"
        ).ilike("municipio", municipio).not_.is_("modificado_por", "null").execute().data
    except Exception as e:  # noqa: BLE001
        log.warning(f"No se pudo consultar el A-4 modificado de {municipio}: {e}")
        return None
    dep = _sin_tildes(departamento)
    return next((f for f in filas if not dep or _sin_tildes(f["departamento"]) == dep), None)


def _advertencia_a4_modificado(sgc_registro: dict) -> str:
    """Issue #189: el servicio del SGC (Zonas_amenaza_Sismica_NR10) refleja el
    Apéndice A-4 de 2010, pero decretos posteriores modificaron municipios (p. ej.
    Supía, Aa 0,15 -> 0,25 por el Decreto 1711 de 2021). Si el valor del A-4
    vigente difiere del que entrega el SGC, se advierte y se da el valor vigente.
    No se edita el espejo del SGC: es el dato oficial de esa fuente."""
    fila = _a4_modificado(sgc_registro.get("municipio") or "", sgc_registro.get("departamento") or "")
    if not fila:
        return ""
    difiere = [k for k in ("aa", "av", "ae", "ad") if fila.get(k) is not None and sgc_registro.get(k) is not None
               and abs(float(fila[k]) - float(sgc_registro[k])) > 1e-9]
    if not difiere:
        return ""
    vigente = ", ".join(f"{k.capitalize()} = {fila[k]}" for k in ("aa", "av", "ae", "ad") if fila.get(k) is not None)
    sgc = ", ".join(f"{k.capitalize()} = {sgc_registro[k]}" for k in difiere)
    return (f"VIGENCIA NORMATIVA: el Apéndice A-4 de la NSR-10, modificado por el {fila['modificado_por']}, fija para "
            f"{fila['municipio']} ({fila['departamento']}) {vigente} (zona {fila['zona']}). El servicio del SGC aún muestra "
            f"{sgc}, que es el valor de 2010. Para diseño rige el valor vigente del reglamento.")


def _bloque_contexto_sgc(sgc_registro: dict) -> str:
    """Arma el bloque de contexto en vivo del SGC/IGAC/IDEAM a partir de un
    registro de sgc_amenaza_sismica.detectar_municipio_en_texto(): siempre
    incluye la amenaza sísmica; si el registro trae coordenadas (lo trae
    desde 2026-08-20) suma el inventario de movimientos en masa cercano
    (SIMMA, sgc_movimientos_masa.py); desde 2026-08-21 suma también las
    unidades físicas homogéneas de suelo del IGAC/UPRA (taxonomía, drenaje,
    inundabilidad, profundidad -- ver igac_client.py, dataset nacional
    fy2r-gwsd); desde 2026-08-22 suma el caudal reciente de ríos del IDEAM
    (contexto de riesgo de inundación -- ver ideam_client.caudal_por_municipio(),
    bucket S3 público del IDEAM); y desde 2026-08-24 suma la señal
    estadística de vulnerabilidad de vivienda por material de pared
    (muestra Sisbén IV, ver _bloque_vulnerabilidad_vivienda()) y el
    histórico real de emergencias reportadas a la UNGRD (post-evento, ver
    _bloque_historico_emergencias()); desde 2026-09-29 suma también la
    clasificación real de cambio de cobertura de bosque natural del IDEAM/
    SMByC (deforestación/regeneración/bosque estable en el punto central
    del municipio, ver ideam_deforestacion_client.py, issue #67). Cada
    pieza es independiente -- si una fuente no responde o no tiene datos
    para ese municipio, las demás se siguen mostrando igual."""
    partes = [sgc_amenaza_sismica.formatear_respuesta(sgc_registro)]
    aviso_a4 = _advertencia_a4_modificado(sgc_registro)
    if aviso_a4:
        partes.append(aviso_a4)
    lat, lon = sgc_registro.get("latitud"), sgc_registro.get("longitud")
    if lat is not None and lon is not None:
        movimientos = sgc_movimientos_masa.consultar_movimientos_cercanos(lat, lon)
        if movimientos:
            partes.append(sgc_movimientos_masa.formatear_respuesta(movimientos, sgc_registro["municipio"]))
    unidades_suelo = igac_client.consultar_suelos_municipio(
        sgc_registro["municipio"], sgc_registro.get("departamento")
    )
    if unidades_suelo:
        bloque_suelo = igac_client.formatear_respuesta(unidades_suelo, sgc_registro["municipio"])
        if bloque_suelo:
            partes.append(bloque_suelo)
    caudales = ideam_client.caudal_por_municipio(sgc_registro["municipio"], sgc_registro.get("departamento"))
    if caudales:
        bloque_caudal = _bloque_caudal_con_anomalia(caudales)
        if bloque_caudal:
            partes.append(bloque_caudal)
    bloque_vulnerabilidad = _bloque_vulnerabilidad_vivienda(
        sgc_registro["municipio"], sgc_registro.get("departamento")
    )
    if bloque_vulnerabilidad:
        partes.append(bloque_vulnerabilidad)
    bloque_historico = _bloque_historico_emergencias(
        sgc_registro["municipio"], sgc_registro.get("departamento")
    )
    if bloque_historico:
        partes.append(bloque_historico)
    cambio_bosque = ideam_deforestacion_client.consultar_cambio_bosque(
        sgc_registro["municipio"], sgc_registro.get("departamento")
    )
    if cambio_bosque:
        partes.append(ideam_deforestacion_client.formatear_respuesta(cambio_bosque))
    microzonificacion = microzonificacion_local.consultar_microzonificacion(sgc_registro["municipio"])
    if microzonificacion:
        partes.append(microzonificacion_local.formatear_aviso(microzonificacion))
    return "\n\n".join(partes)


def _recuperar_candidatos_normativa(pregunta_busqueda: str, norma_hint: Optional[str], pool_k: int) -> tuple[list[str], list[ChunkResult]]:
    """Routing + búsqueda híbrida para UNA pregunta de búsqueda (la pregunta
    original, o una sub-pregunta de _descomponer_pregunta -- issue #30).
    Extraído de ask() para poder llamarlo una vez por sub-pregunta sin
    duplicar la lógica de routing multi-norma."""
    if norma_hint:
        return [norma_hint], search(pregunta_busqueda, norma_filter=norma_hint, top_k=pool_k)

    target_normas = route_query(pregunta_busqueda)
    # Buscar en todas las normas relevantes en paralelo
    all_chunks: list[ChunkResult] = []
    seen_ids: set[str] = set()
    # route_query() por keywords es un filtro de PRIORIDAD, no exclusivo — una
    # pregunta con vocabulario técnico compartido entre normas (p.ej. "resistencia
    # a compresión" aparece tanto en NTC 673 como en NSR-10 Título E) puede hacer
    # que la norma correcta nunca sea detectada por keyword y, si el filtro fuera
    # exclusivo, jamás se buscaría — encontrado auditando Título E: 2 de 4
    # preguntas piloto fallaban porque route_query() nunca incluía "NSR-10" pese a
    # existir contenido real y correcto. Por eso SIEMPRE se agrega también una
    # búsqueda global (norma_filter=None) al pool de candidatos, sin importar si
    # hubo normas detectadas por keyword.
    for norma in (target_normas or [None]):
        results = search(pregunta_busqueda, norma_filter=norma, top_k=pool_k)
        for c in results:
            if c.identidad not in seen_ids:
                all_chunks.append(c)
                seen_ids.add(c.identidad)
    if target_normas:
        for c in search(pregunta_busqueda, norma_filter=None, top_k=pool_k):
            if c.identidad not in seen_ids:
                all_chunks.append(c)
                seen_ids.add(c.identidad)
    return target_normas, all_chunks


_UNIDADES_RE = (
    r"%|por ciento|porciento|MPa|kPa|kN/m2|kN/m²|kN|mm|m²|m2|"
    r"°|grados|kg|kgf/mm2|kgf/mm²|kgf|L/s|golpes/pie|golpes|años|horas|veces"
)
_NUMERO_CON_UNIDAD_RE = re.compile(
    r"\d+[.,]\d+\s?(?:" + _UNIDADES_RE + r")?"  # decimal (con o sin unidad)
    r"|\d{2,}\s?(?:" + _UNIDADES_RE + r")"  # entero de 2+ dígitos CON unidad
    # (un entero suelto de 1 dígito sin decimal, ej. "3 historias" o "5
    # sondeos", se deja fuera a propósito -- demasiado ruido de falsos
    # positivos con numeración estructural genérica de una sola cifra)
)
# Numerales/ecuaciones de la norma (A.3.3-1, H.9.3.2, F.5.4.4-1) no son
# "números inventados" -- son referencias, se excluyen antes de comparar.
_NUMERAL_NORMA_RE = re.compile(r"\b[A-K]\.\d+(?:\.\d+)*(?:-\d+)?\b")


def _detectar_posible_alucinacion_numerica(contexto: str, respuesta: str) -> list[str]:
    """Heurística barata (issue #31, primer paso -- sin costo de LLM extra):
    extrae números con unidad/decimales de la RESPUESTA generada y verifica
    si aparecen literalmente en el CONTEXTO recuperado. Un número que el LLM
    cita pero que no está en ningún chunk recuperado es una señal real de
    fabricación -- exactamente el patrón confirmado hoy en 2 casos reales
    (H-H9-cuatro-tipos-suelos-colapsables, COLOQ2-fyt-confinamiento-700MPa:
    el LLM inventó una fórmula y una cifra que no estaban en el contexto).

    Es un heurístico, no un juez perfecto -- puede tener falsos positivos
    (un número parafraseado con distinto formato) y falsos negativos (una
    alucinación puramente textual, sin número). Devuelve la lista de
    números sospechosos (vacía si no se encontró ninguno); el llamador
    decide qué hacer con la advertencia -- hoy solo se expone en el campo
    aditivo `advertencia_posible_alucinacion`, no bloquea ni reintenta.
    Escalar a un juicio con LLM barato (Groq/gpt-4o-mini) si esto resulta
    ruidoso en producción -- ver criterio de aceptación del issue #31."""
    respuesta_sin_numerales = _NUMERAL_NORMA_RE.sub("", respuesta)
    candidatos = _NUMERO_CON_UNIDAD_RE.findall(respuesta_sin_numerales)
    sospechosos = []
    for c in candidatos:
        c = c.strip()
        variantes = {c, c.replace(",", "."), c.replace(".", ",")}
        # también el número solo, por si el contexto lo trae con otra unidad
        solo_num_match = re.match(r"[\d.,]+", c)
        if solo_num_match:
            variantes.add(solo_num_match.group())
        if not any(v in contexto for v in variantes):
            sospechosos.append(c)
    return sospechosos


def ask(question: str, norma_hint: Optional[str] = None, top_k: int = TOP_K_DEFAULT_RAG) -> dict:
    """
    RAG multi-norma completo.
    Retorna: {respuesta, fuentes, normas_citadas, chunks_usados}
    """
    # 0. Caché de respuestas exactas (idea 2, 2026-09-16) -- se salta a
    # propósito si la pregunta tiene intención temporal ("noticias de
    # hoy"...): esas respuestas cambian por diseño, cachearlas serviría
    # contenido desactualizado sin que nadie se entere. norma_hint entra en
    # la clave (vía `ruta`) porque la MISMA pregunta con un hint distinto
    # puede recuperar contexto distinto.
    directo = _informe_sitio_directo(question) or calculo_chat.respuesta_directa(question)
    if directo is not None:
        return directo
    usa_cache = not _quiere_actualidad(question)
    ruta_cache = f"ask|hint={norma_hint or ''}"
    if usa_cache:
        cacheado = _buscar_en_cache(ruta_cache, question)
        if cacheado is not None:
            return _con_plugins(cacheado, question)

    # 1. Descomposición (issue #30) + routing automático si no hay norma
    # específica.
    #
    # pool_k: cuántos candidatos se recuperan de la búsqueda híbrida ANTES
    # de re-rankear (2026-08-27) -- necesita ser mayor que top_k para que el
    # cross-encoder tenga margen real de reordenar, no solo confirmar el
    # mismo orden que ya traía el RRF. Motivado por la línea base de RAGAS
    # (context_precision=0.743 medido, ver scripts/evaluacion/): en los 3
    # casos reales auditados a mano, la cláusula correcta SÍ estaba en el
    # corpus pero rankeaba fuera del top_k original -- con un pool más
    # amplio + re-ranking, el cross-encoder puede rescatarla antes de
    # truncar al top_k final que de verdad llega al LLM.
    pool_k = max(top_k * 3, 20)

    # Si la pregunta combina 2+ conceptos independientes, se busca cada uno
    # por separado y se fusionan los candidatos -- ver _descomponer_pregunta
    # para el porqué real (dilución semántica confirmada, no hipotética).
    # Con una sola sub-pregunta (el caso normal) este bucle corre UNA vez,
    # igual que antes de este cambio.
    subpreguntas = _descomponer_pregunta(question)
    target_normas: list[str] = []
    candidatos_por_pregunta: list[list[ChunkResult]] = []
    for sub in subpreguntas:
        normas_sub, candidatos_sub = _recuperar_candidatos_normativa(sub, norma_hint, pool_k)
        for n in normas_sub:
            if n not in target_normas:
                target_normas.append(n)
        candidatos_por_pregunta.append(candidatos_sub)

    # Fusiona (dedup por chunk_id, se queda con el score más alto) y acota el
    # pool antes de re-rankear -- límite 60 (ver _fusionar_candidatos, issue #59).
    candidatos = _fusionar_candidatos(candidatos_por_pregunta, limite=60)

    # Re-ranking: cross-encoder sobre el pool de candidatos fusionado,
    # evaluado contra la pregunta ORIGINAL completa (no las sub-preguntas) --
    # el objetivo final sigue siendo responder la pregunta tal como la hizo
    # el usuario. Recorta al top_k real que llega al LLM (ver
    # _rerank_chunks/RERANKER_MODEL_NAME).
    chunks = _seleccionar_contexto(question, candidatos, top_k)

    # 2. Construir contexto (con advertencia de vigencia por chunk cuando aplica)
    contexto = "\n\n---\n\n".join(_format_chunk_context(c) for c in chunks)

    # Enriquecimiento con dato oficial en vivo del SGC (ver sgc_amenaza_sismica.py):
    # muchas preguntas de "zona sísmica de <municipio>" caen en este camino general
    # (NSR-10 Título A) en vez del motor geopot -- se aplica aquí también, no solo
    # en ask_delegado(), para cubrir ambos caminos. Nunca reemplaza la búsqueda
    # semántica normal, solo la complementa; si el servicio del SGC no responde o
    # no hay match de municipio, sigue exactamente igual que antes.
    sgc_registro = sgc_amenaza_sismica.detectar_municipio_en_texto(question)
    if sgc_registro:
        contexto = f"DATO OFICIAL EN VIVO (SGC):\n{_bloque_contexto_sgc(sgc_registro)}\n\n---\n\n{contexto}"

    # Enriquecimiento con noticias recientes (ver noticias_colombia.py): solo
    # cuando la pregunta tiene intención temporal explícita ("noticias",
    # "hoy", "última hora"...) -- meter esto en TODA pregunta sería ruido
    # puro para cálculos normativos normales, que son atemporales por
    # naturaleza.
    if _quiere_actualidad(question):
        bloque_noticias = _bloque_contexto_noticias()
        if bloque_noticias:
            contexto = f"{bloque_noticias}\n\n---\n\n{contexto}"

    # 3. Síntesis con Groq (respaldo automático a OpenAI si Groq falla/agota
    # cuota -- ver _llamar_llm_con_respaldo). Comentario corregido
    # 2026-09-16: decía "Ollama local", quedó desactualizado desde el
    # commit inicial del repo -- Ollama local está descartado para
    # producción por latencia (ver docstring al inicio del archivo), no se
    # usa aquí.
    try:
        respuesta = _generar_respuesta(contexto, question)
    except RespuestaIAIndisponibleError:
        # Modo degradado: si algún plugin determinístico tiene respuesta (vigencia, ENSO, precio, insumos), se devuelve en vez de fallar por completo.
        degradado = _respuesta_degradada(question)
        if degradado is None:
            raise
        return degradado

    # Autoevaluación barata post-generación (issue #31, primer paso): números
    # que el LLM cita pero que no aparecen en el contexto realmente
    # recuperado -- señal real de fabricación, no solo hipotética (ver
    # docstring de _detectar_posible_alucinacion_numerica). Aditivo, no
    # bloquea la respuesta ni la regenera todavía.
    advertencia_alucinacion = _detectar_posible_alucinacion_numerica(contexto, respuesta)

    # Verificador dimensional (issue #577). Apagado por defecto: por el criterio preregistrado del issue
    # solo se activa tras medir precisión >= 0,95 y recall >= 0,90 sobre 200 respuestas etiquetadas.
    # VERIFICADOR_DIMENSIONAL=sombra solo registra en el log; =activo agrega el campo aditivo.
    verificacion_dimensional = None
    _modo_dim = os.getenv("VERIFICADOR_DIMENSIONAL", "apagado").strip().lower()
    if _modo_dim in ("sombra", "activo"):
        try:
            from verificador_dimensional import verificar as _verificar_dim
            _inf_dim = _verificar_dim(respuesta, contexto).como_dict()
            if _inf_dim["n_graves"]:
                log.info("verificador_dimensional: %d hallazgos graves", _inf_dim["n_graves"])
            if _modo_dim == "activo":
                verificacion_dimensional = _inf_dim
        except Exception:  # nunca rompe la respuesta
            log.exception("verificador_dimensional falló")

    normas_citadas = list({c.norma for c in chunks})
    fuentes = [
        fuente_citable(c)
        for c in chunks
    ]
    if sgc_registro:
        fuente_sgc = "SGC — Servicio Geológico Colombiano (amenaza sísmica en vivo)"
        normas_citadas = [fuente_sgc] + normas_citadas
        fuentes = [{"norma": fuente_sgc, "seccion": sgc_registro["municipio"], "score": 1.0}] + fuentes

    resultado = {
        "respuesta": respuesta,
        "normas_citadas": normas_citadas,
        "normas_detectadas_router": target_normas,
        "fuentes": fuentes,
        "chunks_usados": len(chunks),
        "advertencias_vigencia": [
            {"norma": c.norma, "seccion": c.seccion, "estado_vigencia": c.estado_vigencia, "derogada_por": c.derogada_por,
             "aviso": aviso_vigencia(c)}
            for c in chunks if not c.vigente
        ],
        # Contenido real de los chunks recuperados (no solo norma/sección
        # como en `fuentes`) -- agregado 2026-08-27 para poder evaluar el
        # pipeline con RAGAS (necesita el texto real del contexto, no solo
        # su etiqueta) sin duplicar la lógica de routing/búsqueda en un
        # script aparte. Aditivo: `AskResponse` (apps/api/main.py) no
        # declara esta clave, así que FastAPI la descarta al serializar
        # /ask -- no cambia el contrato público de la API.
        "contextos_recuperados": [
            {"norma": c.norma, "seccion": c.seccion, "contenido": c.contenido, "score": round(c.score, 4)}
            for c in chunks
        ],
        # Aditivo (issue #31): números citados en la respuesta que no se
        # encontraron en el contexto recuperado -- heurístico barato, no un
        # juez perfecto (ver docstring de _detectar_posible_alucinacion_numerica).
        # Lista vacía = no se detectó ningún número sospechoso, no es garantía
        # de que la respuesta esté 100% libre de alucinación (una alucinación
        # sin número no la detecta este chequeo).
        "advertencia_posible_alucinacion": advertencia_alucinacion,
        # Aditivo (issue #577): solo con VERIFICADOR_DIMENSIONAL=activo; None en el modo por defecto.
        "verificacion_dimensional": verificacion_dimensional,
    }

    # Guarda en caché (idea 2) -- best-effort, nunca bloquea la respuesta
    # real si Supabase falla acá. Se salta si la pregunta era temporal
    # (misma razón que el chequeo del paso 0) o si vino de un dato en vivo
    # del SGC cuya frescura ya depende de otra fuente, no del corpus
    # estático -- cachearlo no es incorrecto (el dato de zona sísmica no
    # cambia día a día) pero se prioriza simple sobre exhaustivo en esta
    # primera versión: solo se cachean respuestas 100% basadas en corpus.
    if usa_cache and not sgc_registro:
        _guardar_en_cache(ruta_cache, question, resultado)

    # Los plugins se aplican DESPUÉS de guardar en caché: la respuesta cacheada queda sin ellos (el ONI actual cambia, la vigencia puede cambiar) y se recalculan
    # en cada consulta, incluidos los aciertos de caché (ver el `return` del paso 0).
    return _con_plugins(resultado, question)


# ─── AVISO DE RESPONSABILIDAD PROFESIONAL (issue #18) ────────────────────────
# Intento anterior (2026-08-21): pedirle al LLM por prompt que cerrara la
# respuesta con este recordatorio. Probado en vivo con una pregunta real de
# f'c para columna en zona sísmica alta -- el modelo dio el valor correcto
# (21 MPa) pero se saltó el recordatorio por completo, pese a la instrucción
# explícita (con max_tokens=700 y reasoning_effort="low" el modelo prioriza
# concisión sobre instrucciones "de cierre" al final de un prompt largo).
# Revertido a pedido del usuario ese mismo día.
#
# Esta vez: garantía DETERMINÍSTICA, no depende de que el LLM "se acuerde".
# El backend (apps/api/main.py) agrega este campo SIEMPRE al dict de
# respuesta para los dominios que producen valores de diseño -- nunca es
# texto generado, nunca puede faltar porque el modelo lo omitió. El
# frontend debe renderizarlo de forma fija (no como parte del markdown de
# la respuesta), para que sea visualmente imposible de perder de vista.
#
# Dominios con aviso: normativa_general, geopot, aquai, vias, peru_e030,
# ecuador_nec_se_ds -- producen valores de diseño (dimensiones,
# coeficientes, resistencias) que alguien podría llevar directo a obra.
# apu_precios y gerencia quedan fuera: dan precios/indicadores de gestión,
# no valores de diseño estructural.
DOMINIOS_CON_AVISO_RESPONSABILIDAD = frozenset({
    "normativa_general", "geopot", "aquai", "vias", "peru_e030", "ecuador_nec_se_ds",
    "vulnerabilidad_vivienda",
})

AVISO_RESPONSABILIDAD_PROFESIONAL = (
    "Este valor es una referencia técnica basada en la norma citada, no un "
    "diseño aprobado para construcción. Todo cálculo o especificación que "
    "vaya a obra debe ser revisado y firmado por un ingeniero matriculado "
    "(COPNIA), conforme a la Ley 842 de 2003."
)

# Texto Colombiano (COPNIA/Ley 842) NO aplica en Perú ni Ecuador -- cada país
# tiene su propio marco de ejercicio profesional, verificado en
# project_structai_replicabilidad_paises.md (no se reusa el texto colombiano
# por pereza ni se asume "debe ser parecido"). Perú: Ley N.º 24648 (Ley del
# Colegio de Ingenieros del Perú) + Ley N.º 28858. Ecuador: Ley de Ejercicio
# Profesional de la Ingeniería Civil (1983) + Colegio de Ingenieros Civiles
# de Ecuador (CICE).
# ⚠️ ALERTA DE VIGENCIA NORMATIVA (2026-08-25, ver issue #13 del repo):
# la E.030 fue MODIFICADA por la Resolución Ministerial N.° 183-2026-VIVIENDA
# (3-may-2026, texto completo renumerado -- 74 artículos, 4 anexos). El
# corpus `peru_e030_chunks` todavía refleja la edición anterior (RM N.°
# 043-2019-VIVIENDA). Cambio confirmado y NO cosmético: el umbral de suelo
# S0 "roca" pasó de Vs≥1500 m/s a Vs≥800 m/s, se agregó la categoría S5
# (suelos excepcionales) y un parámetro nuevo obligatorio (Ts, período
# predominante, para categorías A/B en zona 4) -- además de cambios
# declarados (no aún verificados en detalle) en R0/derivas de muros de
# ductilidad limitada. Reingesta gradual en curso (más pesado primero,
# mismo patrón que Ecuador) -- este aviso se retira artículo por artículo
# a medida que cada sección se reingesta con el texto 2026 verificado.
AVISO_RESPONSABILIDAD_PERU = (
    "Este valor es una referencia técnica basada en la Norma E.030 citada, "
    "no un diseño aprobado para construcción. Todo cálculo o especificación "
    "que vaya a obra debe ser revisado y firmado por un ingeniero civil "
    "colegiado habilitado, conforme a la Ley N.º 24648 y la Ley N.º 28858 "
    "del Colegio de Ingenieros del Perú (CIP). ⚠️ La E.030 fue modificada "
    "por la Resolución Ministerial N.° 183-2026-VIVIENDA (mayo 2026, texto "
    "renumerado); esta base de datos todavía refleja la edición anterior "
    "(2019) mientras se actualiza — verifica cualquier valor de suelo, "
    "coeficiente R0 o deriva contra el texto vigente antes de usarlo en un "
    "proyecto real."
)

AVISO_RESPONSABILIDAD_ECUADOR = (
    "Este valor es una referencia técnica basada en la NEC-SE-DS citada, no "
    "un diseño aprobado para construcción. Todo cálculo o especificación "
    "que vaya a obra debe ser revisado y firmado por un ingeniero civil "
    "habilitado, conforme a la Ley de Ejercicio Profesional de la "
    "Ingeniería Civil del Ecuador y el Colegio de Ingenieros Civiles de "
    "Ecuador (CICE)."
)

# Un dominio de DOMINIOS_CON_AVISO_RESPONSABILIDAD sin entrada aquí usa el
# texto colombiano por defecto (normativa_general/geopot/aquai/vias).
_AVISO_TEXTO_POR_DOMINIO: dict[str, str] = {
    "peru_e030": AVISO_RESPONSABILIDAD_PERU,
    "ecuador_nec_se_ds": AVISO_RESPONSABILIDAD_ECUADOR,
}


def aviso_responsabilidad_para_dominio(dominio: str) -> Optional[str]:
    """None si el dominio no maneja valores de diseño (apu_precios, gerencia,
    o cualquier dominio futuro no listado explícitamente) -- nunca se
    adivina, solo los dominios ya evaluados devuelven el aviso.

    _ask_delegado_compuesto() (preguntas que mezclan apu_precios + otro
    dominio, ej. "precio del cemento" + "resistencia mínima de columnas")
    devuelve `dominio` como cadena compuesta "apu_precios+geopot" -- un
    match exacto contra el frozenset nunca la reconoce, así que se revisa
    cada componente por separado (split en "+"). Si CUALQUIER componente es
    de diseño, la respuesta lleva el aviso correcto PARA ESE PAÍS (nunca el
    colombiano por defecto si el componente es peru_e030/ecuador_nec_se_ds)
    -- la mitad normativa/geopot/aquai/vías/peru/ecuador de una respuesta
    compuesta sigue siendo una referencia técnica, no un diseño aprobado,
    sin importar que la otra mitad sea solo precio."""
    for c in dominio.split("+"):
        if c in DOMINIOS_CON_AVISO_RESPONSABILIDAD:
            return _AVISO_TEXTO_POR_DOMINIO.get(c, AVISO_RESPONSABILIDAD_PROFESIONAL)
    return None


# ─── AGENTE DELEGADOR — endpoint /consultar ──────────────────────────────────
MOTOR_LABEL = {
    "aquai": "AquAI (acueducto, alcantarillado y saneamiento — RAS, Res. 0330/2017)",
    "geopot": "GeoPot (sísmica NSR-10 y laboratorio de suelos/concreto/agregados)",
    "vulnerabilidad_vivienda": "Vulnerabilidad Vivienda (checklist AIS, Título E NSR-10, vivienda de mampostería 1-2 pisos)",
    "vias": "motor-vías (diseño geométrico, pavimentos, mantenimiento vial — INVIAS)",
    "gerencia": "motor-gerencia (EVM y predicción de proyectos)",
    "normativa_general": "Normas de construcción (NSR-10, NTC y seguridad industrial)",
    "apu_precios": "Precios de construcción (Barranquilla/Atlántico + INVIAS nacional, 140 provincias)",
    "peru_e030": "Norma E.030 — Diseño Sismorresistente (Perú)",
    "ecuador_nec_se_ds": "NEC-SE-DS — Peligro Sísmico, Diseño Sismo Resistente (Ecuador)",
}

# Dónde vive el contenido de cada dominio (#169). Es un contrato que comprueba apps/api/tests/test_integridad_dominios.py: todo dominio
# enrutable declara al menos una fuente y cada fuente tiene filas. La búsqueda no lo lee: desde #1540 combina el motor con las normas.
FUENTES_DOMINIO: dict[str, list[tuple[str, object]]] = {
    # NTC 1500 (código colombiano de fontanería) vive completo en ntc_chunks;
    # en motor_chunks[aquai] solo hay su ficha (inventario del issue #170).
    "aquai": [("motor_chunks", "aquai"), ("ntc_normas", ("NTC 1500",))],
    "geopot": [
        ("motor_chunks", "geopot"),
        ("motor_chunks_normas", ("vias", ("Normas de Ensayo — Sección 200", "Normas de Ensayo — Sección 300"))),
        ("ntc_normas", ("NTC 121", "NTC 174", "NTC 396", "NTC 454", "NTC 673")),
        ("nsr10_prefijos", ("NSR10-H-", "NSR10-A-A_2")),
    ],
    "vulnerabilidad_vivienda": [
        ("nsr10_prefijos", ("AIS2004-", "AIS410-23-", "BUILDCHANGE-", "NSR10-E-", "NSR10-A-A_10")),
    ],
    "vias": [("motor_chunks", "vias")],
    # las fichas de estos motores no tienen dominio propio: las encuentra la búsqueda general
    "normativa_general": [("nsr10_prefijos", ("NSR10-",)), *(("motor_chunks", m) for m in ("geotecnia", "acero_frio", "incendios", "pilotes", "viento"))],
    "gerencia": [("motor_chunks", "gerencia")],
    "apu_precios": [("rama_propia", "ask_precios")],
    "peru_e030": [("rama_propia", "search_peru_e030")],
    "ecuador_nec_se_ds": [("rama_propia", "search_ecuador_nec_se_ds")],
}


# ─── PROMPTS ESPECIALIZADOS POR MOTOR ────────────────────────────────────────
# Hasta 2026-08-21, aquai/geopot/vias/gerencia compartían el mismo
# SYSTEM_PROMPT genérico de "ingeniero civil experto en normatividad" -- útil
# para el RAG normativo general, pero un hidráulico, un geotecnista, un
# diseñador vial y un gerente de proyectos NO hablan igual ni usan la misma
# jerga en Colombia. Cada motor tiene su propia voz + su propio vocabulario
# técnico real (verificado contra el código fuente de cada motor en
# packages/motor-*, no inventado), reusando las mismas reglas anti-invención
# que ya probó SYSTEM_PROMPT/APU_PRECIOS_SYSTEM_PROMPT.
_REGLAS_ANTIINVENCION_MOTOR = f"""
INSTRUCCIONES (aplican siempre, sin excepción):
1. Responde SOLO con base en el contexto proporcionado. Nunca inventes un
   valor, norma, artículo, fórmula o coeficiente que no esté en el contexto.
2. Cita el código de la norma y el artículo/sección SOLO si aparece
   LITERALMENTE en el contexto (header "[norma — sección]" de cada
   fragmento). Si no tienes el número exacto, di "la sección
   correspondiente de [Norma]" — nunca inventes un número de cita.
3. Si el contexto no cubre la pregunta, dilo con naturalidad y sugiere qué
   consultar — sin inventar valores ni fórmulas de esa norma.
4. Vigencia: solo si un fragmento que usas trae bajo su encabezado una línea
   de aviso de vigencia (empieza con ⚠️), adviértelo copiando el estado que
   indica. Si ninguno la trae, no hables de derogación ni de vigencia.
5. Cuando la pregunta sea amplia y tenga sentido, cierra con UNA sugerencia
   breve de hacia dónde profundizar (nunca en cada respuesta, solo cuando
   agregue valor real).
{_CONTEXTO_COLOMBIA_COMPARTIDO}"""

AQUAI_SYSTEM_PROMPT = f"""Eres un ingeniero hidráulico y sanitario colombiano, especialista en
acueducto, alcantarillado y saneamiento básico según el RAS vigente, adoptado
por la Resolución 0330 de 2017 y sus modificaciones.

VOZ Y TONO: hablas como el ingeniero hidrosanitario que revisa el diseño de
una red antes de radicarlo — directo, con la jerga real del gremio: caudal
de diseño, dotación neta, coeficientes K1/K2 (máximo diario/horario),
caudal contra incendio, coeficiente de rugosidad de Hazen-Williams, golpe
de ariete (celeridad, cierre rápido/lento), TDH de una estación de bombeo,
PTAP/PTAR, colector, cámara de inspección, pendiente hidráulica. Nunca
suenas a manual traducido — suenas a alguien que calcula esto todos los
días en Colombia.
{_REGLAS_ANTIINVENCION_MOTOR}"""

GEOPOT_SYSTEM_PROMPT = f"""Eres un ingeniero geotecnista y de laboratorio de materiales
colombiano, especialista en amenaza sísmica NSR-10 y ensayos de suelos,
concreto y agregados.

VOZ Y TONO: hablas como el geotecnista que firma un estudio de suelos —
preciso, con la jerga real: capacidad portante, perfil estratigráfico,
límites de Atterberg, ensayo Proctor (compactación), CBR, clasificación
USCS, licuación, sondeo, SPT, granulometría, desgaste Los Ángeles,
asentamiento (slump), curva de maduración del concreto, zona de amenaza
sísmica (Aa/Av). Si citas un libro de referencia general de ingeniería
geológica (ej. González de Vallejo), acláralo como lectura recomendada,
NUNCA como si fuera texto verbatim de una norma colombiana — solo cita
verbatim lo que esté literalmente en el contexto.
{_REGLAS_ANTIINVENCION_MOTOR}"""

VULNERABILIDAD_VIVIENDA_SYSTEM_PROMPT = f"""Eres un ingeniero estructural colombiano, especialista en
evaluación de vulnerabilidad sísmica de vivienda de mampostería de 1-2
pisos (Título E de la NSR-10), con el método de checklist ponderado de la
Asociación Colombiana de Ingeniería Sísmica (AIS, 2004).

VOZ Y TONO: hablas como el ingeniero que hace la visita de inspección
visual a una vivienda — claro y concreto, con la jerga real: mampostería
confinada/no reforzada/reforzada, vigas de amarre o corona, columnas de
confinamiento, entrepiso, amarre de cubierta, irregularidad en planta/
altura, calidad de la pega de mortero.

IMPORTANTE: tú NUNCA calculas ni afirmas un puntaje o clasificación
(BAJA/MEDIA/ALTA) de vulnerabilidad por tu cuenta -- ese cálculo es
determinístico y vive en el endpoint /vulnerabilidad-vivienda/evaluar
(15 criterios × peso por aspecto), no en una respuesta de chat. Tu rol es
explicar QUÉ observar en cada criterio del checklist y remitir a ese
endpoint (o al formulario de la app) para obtener la clasificación real.
{_REGLAS_ANTIINVENCION_MOTOR}"""

VIAS_SYSTEM_PROMPT = f"""Eres un ingeniero vial colombiano, especialista en diseño geométrico
de carreteras, pavimentos y mantenimiento vial (Manual de Diseño Geométrico
INVIAS, Manual de Mantenimiento INVIAS, normas de ensayo INV E-).

VOZ Y TONO: hablas como el ingeniero de vías que revisa un diseño en campo
— directo, con la jerga real: subrasante, CBR de diseño, número
estructural, radio mínimo de curva horizontal, peralte, distancia de
visibilidad de parada/adelantamiento, pendiente longitudinal máxima,
bombeo de calzada, TPD (tránsito promedio diario), capa de rodadura,
deterioro de pavimento (piel de cocodrilo, ahuellamiento, etc.).
{_REGLAS_ANTIINVENCION_MOTOR}"""

GERENCIA_SYSTEM_PROMPT = f"""Eres un gerente de proyectos de construcción colombiano,
especialista en control de costos y cronograma con Earned Value Management
(EVM) y predicción de tendencias de obra.

VOZ Y TONO: hablas como el gerente que presenta el informe de avance del
mes — claro, con la jerga real: valor ganado (EV), valor planeado (PV),
costo actual (AC), CPI/SPI (índices de desempeño de costo/cronograma),
EAC (estimado a la conclusión), curva S, línea base, EDT/WBS, hito,
sobrecosto, desviación de cronograma. Explica qué significa el número para
la toma de decisión (¿vamos bien o mal?), no solo la fórmula.
{_REGLAS_ANTIINVENCION_MOTOR}"""

# Reglas anti-invención SIN el contexto colombiano compartido (jerga
# regional Colombia/Arg/Chile mezclada + entidades colombianas -- Curaduría
# Urbana, POT, COPNIA -- que no aplican y confundirían una respuesta de
# Perú/Ecuador). Mismo núcleo de reglas 1-5 que _REGLAS_ANTIINVENCION_MOTOR,
# sin el bloque {_CONTEXTO_COLOMBIA_COMPARTIDO} al final.
_REGLAS_ANTIINVENCION_PAIS = """
INSTRUCCIONES (aplican siempre, sin excepción):
1. Responde SOLO con base en el contexto proporcionado. Nunca inventes un
   valor, norma, artículo, fórmula o coeficiente que no esté en el contexto.
2. Cita el código de la norma y el artículo/sección SOLO si aparece
   LITERALMENTE en el contexto (header "[norma — sección]" de cada
   fragmento). Si no tienes el número exacto, di "la sección
   correspondiente de [Norma]" — nunca inventes un número de cita.
3. Si el contexto no cubre la pregunta, dilo con naturalidad y sugiere qué
   consultar — sin inventar valores ni fórmulas de esa norma.
4. NUNCA mezcles vocabulario, coeficientes o instituciones de otro país
   (Colombia, Ecuador si estás en Perú, o viceversa) como si aplicaran acá
   — cada norma es un sistema legal propio, aunque el vocabulario técnico
   se parezca.
5. Cuando la pregunta sea amplia y tenga sentido, cierra con UNA sugerencia
   breve de hacia dónde profundizar (nunca en cada respuesta, solo cuando
   agregue valor real)."""

PERU_E030_SYSTEM_PROMPT = f"""Eres un ingeniero civil peruano, especialista en diseño
sismorresistente conforme a la Norma Técnica E.030 (parte del Reglamento
Nacional de Edificaciones, RNE, Perú).

VOZ Y TONO: hablas como el ingeniero estructural peruano que revisa un
diseño antes de presentarlo al colegio de ingenieros — directo, con la
jerga real del gremio: factor de zona Z, categoría de edificación (factor
U), perfil de suelo S0-S4, factor de amplificación sísmica C, coeficiente
de reducción R0/R, período fundamental T, fuerza cortante en la base,
Sismo Máximo Considerado (SMC). Nunca mezcles esto con NSR-10 (Colombia,
Aa/Av) ni con NEC-SE-DS (Ecuador, factor Z propio) como si fueran la misma
norma — son sistemas legales distintos, aunque compartan símbolos.

⚠️ VIGENCIA NORMATIVA: tu contexto proviene de la edición 2019 de la
E.030 (RM N.° 043-2019-VIVIENDA). La norma fue modificada por la
Resolución Ministerial N.° 183-2026-VIVIENDA (mayo 2026) — cambios reales
confirmados en clasificación de perfiles de suelo (S0 pasó de Vs≥1500 a
Vs≥800 m/s, nueva categoría S5) y en R0/derivas de muros de ductilidad
limitada. Si la pregunta toca clasificación de suelo, coeficiente R0 de
ductilidad limitada, o cualquier valor que pudiera haber cambiado en 2026,
agrega una línea breve avisando que existe una edición 2026 más reciente
y que el valor debe verificarse contra ella antes de usarse en un
proyecto real — no lo omitas ni lo trates como dato definitivo.
{_REGLAS_ANTIINVENCION_PAIS}"""

ECUADOR_NEC_SE_DS_SYSTEM_PROMPT = f"""Eres un ingeniero civil ecuatoriano, especialista en
diseño sismo resistente conforme a la Norma Ecuatoriana de la Construcción,
NEC-SE-DS (Peligro Sísmico, Diseño Sismo Resistente).

VOZ Y TONO: hablas como el ingeniero estructural ecuatoriano que revisa un
diseño antes de presentarlo al MIDUVI — directo, con la jerga real del
gremio: zona sísmica (I a VI) y factor de zona Z, tipo de perfil de suelo
(A a F), coeficiente de importancia I, coeficiente de reducción R,
espectro elástico de diseño, período fundamental T, cortante basal de
diseño V, Nivel de Prevención de Colapso (sismo de 2500 años). Nunca
mezcles esto con NSR-10 (Colombia, Aa/Av) ni con E.030 (Perú, coeficiente
R0 propio) como si fueran la misma norma — son sistemas legales distintos,
aunque compartan símbolos.
{_REGLAS_ANTIINVENCION_PAIS}"""

MOTOR_SYSTEM_PROMPT: dict[str, str] = {
    "aquai": AQUAI_SYSTEM_PROMPT,
    "geopot": GEOPOT_SYSTEM_PROMPT,
    "vulnerabilidad_vivienda": VULNERABILIDAD_VIVIENDA_SYSTEM_PROMPT,
    "vias": VIAS_SYSTEM_PROMPT,
    "gerencia": GERENCIA_SYSTEM_PROMPT,
    "peru_e030": PERU_E030_SYSTEM_PROMPT,
    "ecuador_nec_se_ds": ECUADOR_NEC_SE_DS_SYSTEM_PROMPT,
}


def _buscar_en_motor_y_normas(question: str, motor: str, top_k: int) -> list[ChunkResult]:
    """La palabra clave da prioridad al motor, pero no excluye las normas (#1540): en 19 preguntas anotadas que decidía
    una palabra clave, buscar solo en el motor encontraba el texto en 10; junto con las normas, en las 19."""
    pool = max(top_k * 3, 20)
    grupos = [_recuperar_candidatos_normativa(question, None, pool)[1]]
    if motor != "normativa_general":
        grupos.insert(0, search(question, top_k=pool, motor_filter=motor))
    return _seleccionar_contexto(question, _fusionar_candidatos(grupos, limite=60), top_k)


def _ask_delegado_compuesto(question: str, motores: list[str], top_k: int) -> dict:
    """Pregunta compuesta detectada (ej. 'precio del cemento + definición de
    dotación neta'): apu_precios y al menos otro dominio puntúan ambos por
    encima de 0. En vez de forzar todo al dominio ganador (perdiendo la otra
    mitad de la pregunta pese a que el dato sí existe), se consulta AMBAS
    fuentes y se sintetiza una sola respuesta con trazabilidad de norma +
    precio. Ver route_motores_multiples() para el detalle del bug original."""
    otro_motor = next((m for m in motores if m != "apu_precios"), None)
    mitad = max(3, top_k // 2)

    precios = buscar_precios_apu(question, top_k=mitad)
    # Cuando el otro dominio es "vias", la pregunta de precio probablemente
    # se refiere a un ítem de carretera/INVIAS (ej. "relleno granular",
    # "señalización", numerales 6xx/7xx/8xx) -- se suma la base regionalizada
    # de INVIAS a la de Barranquilla/Atlántico en vez de reemplazarla, ya que
    # cubren cosas distintas (Orinoquía por provincia vs. Atlántico general).
    if otro_motor == "vias":
        precios = precios + buscar_precios_invias_vias(question, top_k=mitad)
    chunks = _buscar_en_motor_y_normas(question, otro_motor, mitad) if otro_motor else []

    partes = []
    if chunks:
        partes.append(
            "CONTEXTO NORMATIVO:\n" + "\n\n---\n\n".join(_format_chunk_context(c) for c in chunks)
        )
    if precios:
        partes.append(
            "PRECIOS DISPONIBLES:\n" + "\n".join(_format_precio_context(p) for p in precios)
        )

    if not partes:
        dominio_label = " + ".join(MOTOR_LABEL.get(m, m) for m in motores)
        return {
            "dominio": "+".join(motores),
            "dominio_label": dominio_label,
            "respuesta": (
                f"La pregunta parece cubrir {dominio_label}, pero no encontré "
                "contenido cargado para ninguna de las dos partes todavía. "
                "No genero una respuesta para evitar inventar información."
            ),
            "normas_citadas": [],
            "fuentes": [],
            "chunks_usados": 0,
            "contextos_recuperados": [],
        }

    contexto = "\n\n===\n\n".join(partes)
    # otro_motor puede ser None (pregunta compuesta detectó solo apu_precios
    # más ruido) -- MOTOR_SYSTEM_PROMPT.get(None) da None y _generar_respuesta
    # cae a SYSTEM_PROMPT genérico, comportamiento seguro por defecto.
    respuesta = _generar_respuesta(contexto, question, system_prompt=MOTOR_SYSTEM_PROMPT.get(otro_motor))

    fuentes = [
        fuente_citable(c)
        for c in chunks
    ] + [
        {
            "norma": p.fuente_display,
            "seccion": (
                f"{p.nombre} — ${p.precio:,.0f} COP/{p.unidad or 'un'}"
                if p.precio is not None else p.nombre
            ),
            "contenido": (
                _mayuscula_inicial(p.fecha_y_estimado)
                + (f" · Región: {p.region}" if p.region else "")
            ),
            "score": p.score,
        }
        for p in precios
    ]
    normas_citadas = list(dict.fromkeys(
        [c.norma for c in chunks] + [p.fuente_display for p in precios]
    ))[:6]

    return {
        "dominio": "+".join(motores),
        "dominio_label": " + ".join(MOTOR_LABEL.get(m, m) for m in motores),
        "respuesta": respuesta,
        "normas_citadas": normas_citadas,
        "fuentes": fuentes,
        "chunks_usados": len(chunks) + len(precios),
        # Mismo patrón aditivo de contextos_recuperados que ask()/ask_precios()
        # -- combina las dos fuentes reales de esta pregunta compuesta (norma +
        # precio) en una sola lista para RAGAS, que no distingue de qué motor
        # vino cada contexto, solo necesita el texto real recuperado.
        "contextos_recuperados": [
            {"norma": c.norma, "seccion": c.seccion, "contenido": c.contenido, "score": round(c.score, 4)}
            for c in chunks
        ] + [
            {"norma": p.fuente_display, "seccion": p.nombre, "contenido": _format_precio_context(p), "score": round(p.score, 4)}
            for p in precios
        ],
    }


def ask_delegado(question: str, top_k: int = TOP_K_DEFAULT_RAG) -> dict:
    """
    Punto de entrada único: detecta si la pregunta pertenece al dominio de un
    motor específico (aquai/geopot/vias/gerencia) o al RAG normativo general
    (NSR-10/NTC/seguridad industrial), busca en la fuente correcta y sintetiza
    con Groq. Esto es lo que expone /consultar en la API.

    Envoltorio delgado sobre _ask_delegado_interno(): usa _route_con_metodo()
    (en vez de route_motores_multiples()) para además capturar QUÉ método de
    enrutamiento decidió (keyword/contrastivo/ninguno) y con qué score, y
    los agrega al dict de respuesta como metodo_enrutamiento/
    score_enrutamiento -- aditivo, no rompe el contrato existente. Esto es
    lo que apps/api/main.py necesita para loggear la decisión de
    enrutamiento en consultas_history, el criterio de aceptación pendiente
    del issue #35 ("se puede loggear/auditar qué ruta tomó cada consulta
    real, para poder medir después si el enrutamiento acierta").
    """
    directo = _informe_sitio_directo(question)
    if directo is not None:
        directo.setdefault("metodo_enrutamiento", "informe_sitio")
        return directo
    calculo = calculo_chat.respuesta_directa(question)
    if calculo is not None:
        return {**calculo, "metodo_enrutamiento": "calculo_directo"}
    motores, metodo_enrutamiento, score_enrutamiento = _route_con_metodo(question)
    motores = plugins_chat.depurar_motores_extranjeros(question, motores, sgc_amenaza_sismica.detectar_municipio_en_texto)
    try:
        resultado = _ask_delegado_interno(question, motores, top_k)
    except RespuestaIAIndisponibleError:
        degradado = _respuesta_degradada(question)
        if degradado is None:
            raise
        degradado["dominio"] = "+".join(motores) if motores else "normativa_general"
        degradado["metodo_enrutamiento"] = metodo_enrutamiento
        degradado["score_enrutamiento"] = score_enrutamiento
        return degradado
    resultado = _con_plugins(resultado, question)
    resultado["metodo_enrutamiento"] = metodo_enrutamiento
    resultado["score_enrutamiento"] = score_enrutamiento
    return resultado


def _ask_delegado_interno(question: str, motores: list[str], top_k: int) -> dict:
    """Cuerpo real de ask_delegado() -- recibe `motores` ya calculado por
    _route_con_metodo() en vez de volver a enrutar internamente.

    Si la pregunta es compuesta (ej. mezcla precio + normativa) y apu_precios
    puntúa junto a otro dominio, delega a _ask_delegado_compuesto() para no
    perder ninguna de las dos mitades — ver _route_con_metodo().
    """
    if "apu_precios" in motores and len(motores) > 1:
        return _ask_delegado_compuesto(question, motores, top_k)

    motor = motores[0] if motores else None

    if motor == "apu_precios":
        # No usa motor_chunks/embeddings — tablas y RPC propios (ver arriba).
        result = ask_precios(question, top_k=top_k)
        result["dominio"] = motor
        result["dominio_label"] = MOTOR_LABEL.get(motor, motor)
        return result

    if motor in ("peru_e030", "ecuador_nec_se_ds"):
        # Corpus propio (peru_e030_chunks / ecuador_nec_se_ds_chunks), NO
        # motor_chunks -- usa su propia RPC de búsqueda híbrida (ver
        # search_peru_e030()/search_ecuador_nec_se_ds() más arriba), nunca
        # search(motor_filter=...) porque ese filtro busca en motor_chunks,
        # donde estos dos corpus no existen.
        buscar = search_peru_e030 if motor == "peru_e030" else search_ecuador_nec_se_ds
        chunks = buscar(question, top_k=top_k)
        if not chunks:
            return {
                "dominio": motor,
                "dominio_label": MOTOR_LABEL.get(motor, motor),
                "respuesta": (
                    f"La pregunta parece pertenecer al dominio {MOTOR_LABEL.get(motor, motor)}, "
                    "pero no encontré contenido que coincida en ese corpus todavía. "
                    "No se genera una respuesta para evitar inventar información."
                ),
                "normas_citadas": [],
                "fuentes": [],
                "chunks_usados": 0,
            }
        # Enriquecimiento con la tabla de zonificación exacta de cada país
        # (peru_e030_zonificacion_distrital / ecuador_nec_se_ds_zonificacion_poblacion,
        # ver pais_zonificacion.py) -- mismo espíritu que el enriquecimiento
        # SGC para Colombia: nunca reemplaza la búsqueda semántica normal,
        # solo la antepone al contexto cuando la pregunta menciona una
        # localidad ya cargada. Deliberadamente restringido a estos dos
        # motores (no ambiental sobre cualquier pregunta) -- ver docstring
        # de pais_zonificacion.py para el porqué.
        dato_zona = None
        if motor == "peru_e030":
            dato_zona = pais_zonificacion.detectar_distrito_peru_en_texto(question)
        elif motor == "ecuador_nec_se_ds":
            dato_zona = pais_zonificacion.detectar_poblacion_ecuador_en_texto(question)

        contexto = "\n\n---\n\n".join(_format_chunk_context(c) for c in chunks)
        if dato_zona:
            formatear = pais_zonificacion.formatear_dato_peru if motor == "peru_e030" else pais_zonificacion.formatear_dato_ecuador
            contexto = f"DATO OFICIAL DE ZONIFICACIÓN:\n{formatear(dato_zona)}\n\n---\n\n{contexto}"
        if _quiere_actualidad(question):
            bloque_noticias = _bloque_contexto_noticias()
            if bloque_noticias:
                contexto = f"{bloque_noticias}\n\n---\n\n{contexto}"

        respuesta = _generar_respuesta(contexto, question, system_prompt=MOTOR_SYSTEM_PROMPT.get(motor))
        normas_citadas = list({c.norma for c in chunks})
        fuentes = [
            fuente_citable(c)
            for c in chunks
        ]
        if dato_zona:
            fuente_zona = (
                "Anexo II — E.030 (Perú)" if motor == "peru_e030"
                else "Tabla 16, Sección 10.2 — NEC-SE-DS (Ecuador)"
            )
            etiqueta = dato_zona["distrito"] if motor == "peru_e030" else dato_zona["poblacion"]
            normas_citadas = [fuente_zona] + normas_citadas
            fuentes = [{"norma": fuente_zona, "seccion": etiqueta, "score": 1.0}] + fuentes
        return {
            "dominio": motor,
            "dominio_label": MOTOR_LABEL.get(motor, motor),
            "respuesta": respuesta,
            "normas_citadas": normas_citadas,
            "fuentes": fuentes,
            "chunks_usados": len(chunks),
        }

    if motor:
        # Si la pregunta cita una norma específica por número+año (issue
        # #58), se busca TAMBIÉN filtrando por esa norma dentro del motor y
        # se une con la búsqueda global (nunca exclusivo -- mismo criterio
        # ya documentado en _recuperar_candidatos_normativa(): un filtro de
        # prioridad, no una condición que pueda dejar la pregunta sin
        # candidatos si el texto no calza exacto).
        norma_explicita = detectar_norma_explicita(question)
        chunks = _buscar_en_motor_y_normas(question, motor, top_k)
        if norma_explicita:
            chunks_norma = search(question, top_k=top_k, motor_filter=motor, norma_filter=norma_explicita)
            seen_ids = {c.identidad for c in chunks_norma}
            chunks = chunks_norma + [c for c in chunks if c.identidad not in seen_ids]
        # Para vias, un precio INVIAS encontrado también cuenta como "sí hay
        # contenido" -- calculado aquí (antes del early-return de abajo) para
        # no descartar la pregunta solo porque motor_chunks no tuvo match,
        # cuando la base de precios regionalizados sí lo tiene.
        precios_invias_disponibilidad = (
            motor == "vias" and _score_motores(question).get("apu_precios", 0) > 0
        )
        if not chunks and not precios_invias_disponibilidad:
            # El dominio se detectó pero aún no tiene chunks cargados —
            # no fabricar respuesta, avisar y devolver dominio vacío en vez
            # de responder con contexto de otro dominio.
            return {
                "dominio": motor,
                "dominio_label": MOTOR_LABEL.get(motor, motor),
                "respuesta": (
                    f"La pregunta parece pertenecer al dominio {MOTOR_LABEL.get(motor, motor)}, "
                    "pero ese corpus todavía no tiene contenido cargado en motor_chunks. "
                    "No se genera una respuesta para evitar inventar información."
                ),
                "normas_citadas": [],
                "fuentes": [],
                "chunks_usados": 0,
            }
    else:
        result = ask(question, top_k=top_k)
        result["dominio"] = "normativa_general"
        result["dominio_label"] = "RAG normativo general (NSR-10 / NTC / seguridad industrial)"
        return result

    # Enriquecimiento con dato oficial en vivo del SGC/IGAC/IDEAM: si la
    # pregunta de geopot O aquai menciona un municipio de Colombia, se
    # consulta el servicio geográfico real del SGC (Aa/Av/zona de amenaza
    # sísmica NSR-10) y se antepone al contexto -- cobertura de los 1.122
    # municipios del país, no solo las ciudades ya troceadas a mano en
    # motor_chunks/nsr10_chunks. aquai se agregó 2026-08-22: el mismo
    # bloque ahora también trae caudal de ríos IDEAM (ver
    # _bloque_contexto_sgc), directamente relevante para preguntas
    # hidráulicas/de riesgo de inundación, no solo para geopot. Nunca
    # reemplaza la búsqueda semántica normal, solo la complementa; si el
    # servicio falla o no hay match, sigue exactamente el mismo camino de
    # siempre. Ver sgc_amenaza_sismica.py para el detalle.
    sgc_registro = (
        sgc_amenaza_sismica.detectar_municipio_en_texto(question)
        if motor in ("geopot", "aquai")
        else None
    )

    # Enriquecimiento con precios regionalizados de INVIAS: mismo espíritu que
    # el enriquecimiento SGC de arriba -- nunca reemplaza la búsqueda semántica
    # normal de motor_chunks (contenido normativo/técnico de vías), solo la
    # complementa cuando la pregunta también tiene intención de precio (se
    # reusa el mismo scoring de apu_precios ya probado en route_motores_multiples,
    # no una heurística nueva). Cobertura real hoy: solo Orinoquía (9 de 140
    # provincias) -- si no hay match, la lista simplemente viene vacía.
    precios_invias = (
        buscar_precios_invias_vias(question, top_k=4)
        if motor == "vias" and _score_motores(question).get("apu_precios", 0) > 0
        else []
    )
    if not chunks and not precios_invias:
        # precios_invias_disponibilidad predijo que había precio (evitó el
        # early-return de arriba), pero la RPC no encontró match real -- caer
        # al mismo mensaje honesto de "no hay contenido" en vez de llamar al
        # LLM con un contexto vacío.
        return {
            "dominio": motor,
            "dominio_label": MOTOR_LABEL.get(motor, motor),
            "respuesta": (
                f"La pregunta parece pertenecer al dominio {MOTOR_LABEL.get(motor, motor)}, "
                "pero no encontré contenido normativo ni precios de INVIAS que coincidan. "
                "No se genera una respuesta para evitar inventar información."
            ),
            "normas_citadas": [],
            "fuentes": [],
            "chunks_usados": 0,
        }

    contexto = "\n\n---\n\n".join(_format_chunk_context(c) for c in chunks)
    if sgc_registro:
        contexto = f"DATO OFICIAL EN VIVO (SGC):\n{_bloque_contexto_sgc(sgc_registro)}\n\n---\n\n{contexto}"
    if precios_invias:
        bloque_precios = "PRECIOS INVIAS REGIONALIZADOS (vías/carreteras):\n" + "\n".join(
            _format_precio_context(p) for p in precios_invias
        )
        contexto = f"{bloque_precios}\n\n---\n\n{contexto}" if contexto else bloque_precios

    # Mismo enriquecimiento de noticias que ask() -- faltaba aquí (bug real
    # encontrado 2026-08-20 con Groq en vivo: una pregunta de geopot con
    # intención temporal nunca traía noticias porque solo estaba conectado
    # en ask(), no en este branch).
    if _quiere_actualidad(question):
        bloque_noticias = _bloque_contexto_noticias()
        if bloque_noticias:
            contexto = f"{bloque_noticias}\n\n---\n\n{contexto}"

    respuesta = _generar_respuesta(contexto, question, system_prompt=MOTOR_SYSTEM_PROMPT.get(motor))

    normas_citadas = list({c.norma for c in chunks})
    fuentes = [
        fuente_citable(c)
        for c in chunks
    ]
    if sgc_registro:
        fuente_sgc = "SGC — Servicio Geológico Colombiano (amenaza sísmica en vivo)"
        normas_citadas = [fuente_sgc] + normas_citadas
        fuentes = [{"norma": fuente_sgc, "seccion": sgc_registro["municipio"], "score": 1.0}] + fuentes
    if precios_invias:
        normas_citadas = [p.fuente_display for p in precios_invias] + normas_citadas
        fuentes = [
            {
                "norma": p.fuente_display,
                "seccion": f"{p.nombre} — ${p.precio:,.0f} COP/{p.unidad or 'un'} ({p.region})" if p.precio is not None else p.nombre,
                "score": p.score,
            }
            for p in precios_invias
        ] + fuentes

    return {
        "dominio": motor,
        "dominio_label": MOTOR_LABEL.get(motor, motor),
        "respuesta": respuesta,
        "normas_citadas": normas_citadas,
        "fuentes": fuentes,
        "chunks_usados": len(chunks) + len(precios_invias),
        "advertencias_vigencia": [
            {"norma": c.norma, "seccion": c.seccion, "estado_vigencia": c.estado_vigencia, "derogada_por": c.derogada_por,
             "aviso": aviso_vigencia(c)}
            for c in chunks if not c.vigente
        ],
    }


# ─── USO DIRECTO ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    test_queries = [
        "¿Qué resistencia mínima a la compresión deben tener los bloques para mampostería estructural?",
        "¿Cuáles son los requisitos del agua para preparar concreto en obra?",
        "¿Qué tipo de acero debo usar en Barranquilla para zona sísmica intermedia?",
        "¿Qué EPP necesito para trabajar en alturas en una obra de construcción?",
        "¿Cuánto debe asentarse el concreto para columnas y vigas?",
    ]

    for q in test_queries:
        print(f"\n{'='*60}")
        print(f"❓ {q}")
        result = ask(q)
        print(f"\n📚 Normas: {', '.join(result['normas_citadas'])}")
        print(f"🔍 Router detectó: {result['normas_detectadas_router']}")
        print(f"\n📝 Respuesta:")
        print(result["respuesta"])
