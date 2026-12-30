"""
══════════════════════════════════════════════════════════════
STRUCTAI API — FastAPI Unificado
Sprint 1: Backend que wirea RAG NTC + Motor APU + YOLO Detection
══════════════════════════════════════════════════════════════
Endpoints:
  POST /ask              → RAG multi-norma (NTC + NSR-10 + Seg.Industrial)
  POST /detect           → YOLO detección elementos estructurales (imagen)
  POST /apu/calculate    → Cálculo APU con Monte Carlo
  GET  /apu/list         → Catálogo de APUs disponibles
  GET  /health           → Health check + versión

Wiring:
  packages/structai/rag_multi_norma.py  → /ask
  packages/motor-apu/src/catalogue.py     → /apu/*
  packages/yolo/model.onnx (entrenar con packages/yolo/train_rfdetr.py, RF-DETR Apache-2.0) → /detect
    — la inferencia real (_load_onnx_model/_detect_onnx) vive en este mismo
    archivo, no en un módulo separado; corre en modo stub si el .onnx no
    existe todavía (ver packages/yolo/README.md)
"""

# NOTA: sin "from __future__ import annotations" a propósito. Con esa
# importación (PEP 563, anotaciones diferidas como strings), el decorador
# @limiter.limit() de slowapi rompe la resolución de forward-refs de
# Pydantic — el wrapper interno de slowapi no expone los globals de este
# módulo, así que FastAPI no encuentra AskRequest/ConsultarRequest al
# registrar las rutas (NameError). Reproducido y confirmado en un venv
# limpio con las versiones exactas pineadas (fastapi==0.115.5,
# pydantic==2.9.2) antes de quitarla — es la causa raíz real, no una
# corrección especulativa.

import asyncio
import io
import json
import math
import os
# #1268: OpenBLAS reparte cada solve entre todos los núcleos; con los sistemas pequeños de los pórticos (decenas a cientos de
# GDL) los hilos se estorban y el solve tarda 50 veces más (0,19 s frente a 0,004 s). Debe fijarse antes de importar numpy.
# No toca torch (embeddings), que usa sus propios hilos. Un valor explícito en el entorno manda.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import sys
import logging
import time
import zipfile
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Dict, Literal, Optional, Union

# OpenCV acepta por defecto imágenes de hasta 2^30 píxeles (unos 3 GB decodificada a color). Una foto de obra cabe
# holgada en 100 MP; el tope se fija antes de que cualquier módulo importe cv2.
os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", str(100_000_000))

# ── Path setup: permite imports de packages/ desde apps/api ───────────────────
ROOT = Path(__file__).resolve().parents[2]          # monorepo/
sys.path.insert(0, str(ROOT / "packages" / "structai"))
sys.path.insert(0, str(ROOT / "packages" / "contrato-motor"))

from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent / ".env")

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from openai import APIConnectionError, APIStatusError, InternalServerError, RateLimitError
from pydantic import BaseModel, ConfigDict, Field
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from starlette.concurrency import run_in_threadpool

import voz
from auth import get_current_user, AuthenticatedUser
from contrato_motor import ResultadoMotor
from contrato_motor.huella import huella as _huella_solicitud
from cache import TTLCache
from version_motores import versiones as _versiones_motores
from clave_pregunta import clave_pregunta
from rate_limit import limiter
import apu_excel

from json_logging import setup_logging

setup_logging(level=logging.INFO)
log = logging.getLogger("structai.api")

# ── Sentry: captura de errores en producción ───────────────────────────────
# Se activa solo si SENTRY_DSN está seteado (no rompe dev local sin cuenta
# configurada). traces_sample_rate bajo (10%) porque el plan free de Sentry
# tiene cuota mensual de eventos — con 100 usuarios piloto no hace falta
# tracear el 100% de requests para detectar errores, solo una muestra
# representativa de performance.
#
# _filtrar_ruido_llm_con_respaldo: hallazgo real 2026-08-28 (issues
# PYTHON-FASTAPI-5 y -6) -- Sentry auto-instrumenta el cliente `openai`, y
# Groq reutiliza esa misma clase (rag_multi_norma.py: groq_client =
# OpenAI(base_url="https://api.groq.com/...")). Eso significa que un 429
# (RateLimitError) o 413 (APIStatusError) de GROQ se reporta como error
# ANTES de que _llamar_llm_con_respaldo() lo atrape y resuelva con el
# respaldo OpenAI -- verificado en vivo contra consultas_history: ambas
# veces el usuario sí recibió una respuesta real, segundos después. Mismo
# criterio exacto que ese except (tipo + status_code 413), restringido a
# errores de groq.com por el contenido del mensaje -- si el respaldo
# OpenAI mismo falla algún día, esa excepción NO tiene "groq.com" en el
# mensaje y sigue reportándose sin filtrar (eso sí sería una caída real).
def _filtrar_ruido_llm_con_respaldo(event, hint):
    exc_info = hint.get("exc_info")
    if not exc_info:
        return event
    exc = exc_info[1]
    if "groq.com" not in str(exc):
        return event
    if isinstance(exc, (RateLimitError, APIConnectionError, InternalServerError)):
        return None
    if isinstance(exc, APIStatusError) and getattr(exc, "status_code", None) == 413:
        return None
    return event


_SENTRY_DSN = os.getenv("SENTRY_DSN", "").strip()
if _SENTRY_DSN:
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration
    from sentry_sdk.integrations.starlette import StarletteIntegration

    sentry_sdk.init(
        dsn=_SENTRY_DSN,
        integrations=[StarletteIntegration(), FastApiIntegration()],
        environment=os.getenv("SENTRY_ENVIRONMENT", "production"),
        traces_sample_rate=0.1,
        send_default_pii=False,
        before_send=_filtrar_ruido_llm_con_respaldo,
    )
    log.info("✓ Sentry inicializado")
else:
    log.warning("✗ SENTRY_DSN no configurado — errores no se reportan a Sentry")

# ── Registro de uso real ───────────────────────────────────────────────────
# Antes del lanzamiento piloto (2026-08) NO existía captura automática de
# uso: solo quedaba rastro de lo que un usuario guardaba manualmente en
# "Proyectos". Con 100 usuarios de prueba entrando hoy, eso significa cero
# evidencia real de uso salvo que cada quien guarde a mano.
#
# `apu_calculations` y `consultas_history` ya existían en el esquema real
# de Supabase (verificado con list_tables — 0 filas en ambas) con columnas
# que calzan casi 1:1 con APUDesglose y AskResponse: diseñadas para esto
# exactamente, pero nunca conectadas desde el backend. Se usan esas en vez
# de crear una tabla nueva redundante.
#
# Ambas funciones son best-effort y nunca bloquean una respuesta real: si
# el insert falla, se loguea y se sigue — la trazabilidad de uso no puede
# tumbar un cálculo del usuario.
try:
    from supabase import create_client as _create_supabase_client
    _uso_sb = _create_supabase_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
except Exception as e:
    _uso_sb = None
    log.warning(f"✗ registro de uso no disponible: {e}")


def registrar_consulta(
    user_id: str, pregunta: str, respuesta: str,
    normas_citadas: Optional[list] = None, normas_detectadas: Optional[list] = None,
    chunks_usados: int = 0, latencia_ms: int = 0, norma_hint: Optional[str] = None,
    dominio_enrutado: Optional[str] = None, metodo_enrutamiento: Optional[str] = None,
    score_enrutamiento: Optional[float] = None,
) -> Optional[str]:
    """Retorna el `id` real de la fila insertada, o None si el insert falló
    -- agregado 2026-09-16 (idea 7, feedback cerrado): antes esta función no
    devolvía nada, así que /ask y /consultar no tenían forma de decirle al
    frontend a qué consulta exacta atar un 👍/👎 después. Best-effort igual
    que antes: un fallo acá sigue sin tumbar la respuesta real, solo deja
    sin id de feedback a esa consulta puntual.

    dominio_enrutado/metodo_enrutamiento/score_enrutamiento agregados
    2026-09-28 (issue #35, criterio de aceptación pendiente: "se puede
    loggear/auditar qué ruta tomó cada consulta real"). Vienen de
    ask_delegado() (result['metodo_enrutamiento']/['score_enrutamiento']) --
    /ask usa ask() directo, sin enrutamiento de motor, así que quedan None
    para esas consultas, lo cual es correcto (nunca pasaron por el router)."""
    if _uso_sb is None:
        return None
    try:
        res = _uso_sb.table("consultas_history").insert({
            "user_id": user_id, "pregunta": pregunta[:2000], "respuesta": (respuesta or "")[:4000],
            "normas_citadas": normas_citadas or [], "normas_detectadas": normas_detectadas or [],
            "chunks_usados": chunks_usados, "latencia_ms": latencia_ms, "norma_hint": norma_hint,
            "dominio_enrutado": dominio_enrutado, "metodo_enrutamiento": metodo_enrutamiento,
            "score_enrutamiento": score_enrutamiento,
        }).execute()
        return res.data[0]["id"] if res.data else None
    except Exception as e:
        log.warning(f"No se pudo registrar consulta en consultas_history: {e}")
        return None


def _construir_registro_apu(
    user_id: str, actividad_id: str, cantidad: float, d: "APUDesglose",
    proyecto_nombre: Optional[str] = None,
) -> dict:
    return {
        "user_id": user_id, "uuid_trazabilidad": d.uuid_trazabilidad, "actividad_id": actividad_id,
        "descripcion": d.descripcion, "unidad": d.unidad, "capitulo": d.capitulo, "cantidad": cantidad,
        "costo_materiales": d.costo_materiales, "costo_mano_obra": d.costo_mano_obra,
        "costo_equipo": d.costo_equipo, "costo_directo": d.costo_directo, "aiu": d.aiu,
        "precio_unitario": d.precio_unitario, "pu_p05": d.pu_p05, "pu_p95": d.pu_p95, "pu_std": d.pu_std,
        "norma_ref": d.norma_ref, "proyecto_nombre": proyecto_nombre,
    }


def registrar_apu_calculo(
    user_id: str, actividad_id: str, cantidad: float, d: "APUDesglose",
    proyecto_nombre: Optional[str] = None,
) -> None:
    if _uso_sb is None:
        return
    try:
        _uso_sb.table("apu_calculations").insert(
            _construir_registro_apu(user_id, actividad_id, cantidad, d, proyecto_nombre)
        ).execute()
    except Exception as e:
        log.warning(f"No se pudo registrar cálculo en apu_calculations: {e}")


def registrar_apu_calculos_lote(registros: list[dict]) -> None:
    """Inserta muchos cálculos de una sola vez (batch de Excel) — una única
    llamada de red a Supabase en vez de una por fila. Con un lote de 200
    filas, insertar una por una era el verdadero cuello de botella (el
    cálculo en sí toma ~1-3ms/fila, medido en vivo; 200 llamadas de red
    secuenciales a Supabase pesan muchísimo más que eso)."""
    if _uso_sb is None or not registros:
        return
    try:
        _uso_sb.table("apu_calculations").insert(registros).execute()
    except Exception as e:
        log.warning(f"No se pudo registrar lote de {len(registros)} cálculos en apu_calculations: {e}")


# ── Límite freemium: proyectos simultáneos ──────────────────────────────────
# Encontrado el 2026-08-02 auditando /proyectos: la página agrupa cálculos
# por apu_calculations.proyecto_nombre, pero ningún endpoint del backend
# escribía ese campo nunca — todo cálculo quedaba con proyecto_nombre=NULL,
# así que "Mis proyectos" nunca podía agrupar nada aunque el usuario
# pensara que estaba usando la función. Igual que el límite de APU/mes,
# "1 proyecto" del plan free (apps/web/src/lib/freemium.ts) estaba en la UI
# pero no se hacía cumplir en ningún lado.
LIMITE_PROYECTOS_FREE = 1


def verificar_limite_proyectos(user_id: str, proyecto_nombre: Optional[str]) -> None:
    """Lanza 402 si un usuario free intenta crear un proyecto NUEVO (nombre
    distinto a los que ya tiene) por encima del límite. Agregar más cálculos
    a un proyecto YA existente (mismo nombre) siempre se permite — el límite
    es sobre proyectos simultáneos, no sobre cálculos dentro de uno.
    Sin nombre de proyecto (cálculo suelto, no asignado) no cuenta contra el
    límite — solo los proyectos nombrados explícitamente se consideran.
    """
    if _uso_sb is None or not proyecto_nombre:
        return
    try:
        if _plan_usuario(user_id) != "free":
            return

        existentes = _uso_sb.table("apu_calculations").select("proyecto_nombre") \
            .eq("user_id", user_id).execute()
        nombres = {r["proyecto_nombre"] for r in (existentes.data or []) if r.get("proyecto_nombre")}
        if proyecto_nombre in nombres:
            return
    except Exception as e:
        log.warning(f"No se pudo verificar límite de proyectos (se deja pasar): {e}")
        return

    if len(nombres) >= LIMITE_PROYECTOS_FREE:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                f"El plan gratis permite {LIMITE_PROYECTOS_FREE} proyecto simultáneo. "
                "Activa Pro en /pricing para proyectos ilimitados."
            ),
        )


# ── Límite freemium: APU/mes ────────────────────────────────────────────────
# Encontrado el 2026-08-01, auditando qué tan "terminado" está el SaaS: el
# límite de "5 APU/mes" del plan gratis está definido en
# apps/web/src/lib/freemium.ts (PLANES.free.apu_por_mes) y se MUESTRA en la
# UI, pero nunca se hace cumplir aquí — cualquiera con el token de un
# usuario free puede llamar /apu/calculate sin límite. Debe mantenerse en
# sync manualmente con ese archivo hasta que exista una fuente única de
# verdad (ej. una tabla de planes en Supabase).
LIMITE_APU_MES_FREE = 5


def _plan_usuario(user_id: str) -> str:
    """Plan vigente: un período pagado que ya venció cuenta como Gratis (#210)."""
    # "*" y no las columnas: plan_vence no existe hasta aplicar la migración 20261223090000.
    perfil = _uso_sb.table("profiles").select("*").eq("id", user_id).maybe_single().execute()
    datos = (perfil.data or {}) if perfil else {}
    vence = datos.get("plan_vence")
    if vence and datetime.fromisoformat(vence) <= datetime.now(timezone.utc):
        return "free"
    return datos.get("plan", "free")


class CupoNoVerificable(Exception):
    """Supabase no respondió: no se sabe el plan del usuario ni cuánto cupo le queda."""


def _reservar_cupo_estricto(user_id: str, recurso: str, cantidad: int) -> Optional[int]:
    """Como reservar_cupo, pero lanza CupoNoVerificable en vez de dejar pasar."""
    if _uso_sb is None:
        raise CupoNoVerificable("cliente de Supabase no disponible")
    try:
        limite = LIMITES_MES[recurso][_plan_usuario(user_id)]
        if limite is None:
            return None
        res = _uso_sb.rpc("reservar_cupo", {
            "p_user": user_id, "p_recurso": recurso, "p_limite": limite, "p_cantidad": cantidad,
        }).execute()
        return int(res.data)
    except Exception as e:
        raise CupoNoVerificable(str(e)) from e


def reservar_cupo(user_id: str, recurso: str, cantidad: int = 1) -> Optional[int]:
    """Reserva hasta `cantidad` unidades del cupo mensual del plan y devuelve cuántas otorgó (0 = sin cupo).

    None = sin límite en ese plan, o Supabase no disponible. Solo para cálculos, que no cuestan por uso: ante una
    caída se dejan pasar. El chat paga por token y usa la versión estricta (#1378).

    La reserva es atómica (función reservar_cupo en Postgres, migración 20261214120000): bloquea la fila del
    contador del mes, así que dos peticiones simultáneas ya no pueden gastar el mismo saldo. Antes se contaban las
    filas del mes, se calculaba y se registraba al final. Si el trabajo falla, liberar_cupo() devuelve lo reservado.
    """
    try:
        return _reservar_cupo_estricto(user_id, recurso, cantidad)
    except CupoNoVerificable as e:
        log.warning(f"No se pudo reservar cupo de {recurso} (se deja pasar): {e}")
        return None


def liberar_cupo(user_id: str, recurso: str, cantidad: int) -> None:
    """Devuelve unidades reservadas que no se usaron. Best-effort: si falla, el usuario pierde esas unidades del mes."""
    if _uso_sb is None or cantidad <= 0:
        return
    try:
        _uso_sb.rpc("liberar_cupo", {"p_user": user_id, "p_recurso": recurso, "p_cantidad": cantidad}).execute()
    except Exception as e:
        log.warning(f"No se pudo liberar cupo de {recurso}: {e}")


def _devolver_cupo(reservado: bool, user_id: str, recurso: str) -> None:
    if reservado:
        liberar_cupo(user_id, recurso, 1)


def verificar_limite_apu_mes(user_id: str) -> bool:
    """Reserva un cálculo de APU del cupo del mes; lanza 402 si el plan ya lo agotó.
    Devuelve True si quedó una unidad reservada, que hay que devolver con _devolver_cupo si el cálculo falla."""
    otorgado = reservar_cupo(user_id, "apu", 1)
    if otorgado == 0:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                f"Alcanzaste el límite de {LIMITE_APU_MES_FREE} cálculos de APU "
                "del plan gratis este mes. Activa Pro en /pricing para cálculos ilimitados."
            ),
        )
    return otorgado == 1


# ── Límite freemium: consultas de chat/mes ──────────────────────────────────
# Agregado 2026-09-01: hasta ahora /ask y /consultar (el gancho principal del
# producto) no tenían NINGÚN límite por plan -- solo el rate limit genérico
# de 10/minuto, igual para free/pro/anónimo. Decisión explícita del usuario:
# 10 consultas/mes en el plan gratis (mismo patrón de reset mensual que ya
# usa APU) -- alcanza para evaluar el producto en un par de sesiones reales,
# pero un uso profesional diario lo agota en una semana. Reusa
# consultas_history (ya existía, cada /ask y /consultar hace un insert ahí
# vía registrar_consulta) en vez de crear una tabla nueva. Desde 2026-12-14
# esas filas solo siembran el contador atómico del mes (ver reservar_cupo).
LIMITE_CHAT_MES_FREE = 10
# Tope de Pro decidido el 2026-12-22 (#210): toda la plataforma comparte la cuota diaria del modelo de lenguaje, así que «sin
# límite» no se podía cumplir. Los mismos valores que apps/web/src/lib/freemium.ts (test_pagos_wompi.py los compara).
LIMITE_CHAT_MES_PRO = 300
# Cupo mensual por recurso y plan; None = sin límite.
LIMITES_MES: Dict[str, Dict[str, Optional[int]]] = {
    "apu": {"free": LIMITE_APU_MES_FREE, "pro": None, "enterprise": None},
    "chat": {"free": LIMITE_CHAT_MES_FREE, "pro": LIMITE_CHAT_MES_PRO, "enterprise": None},
    # La cuota de audio de Groq es por organización: 100 notas al día entre todos los usuarios.
    "voz": {"free": 20, "pro": 200, "enterprise": None},
}


def verificar_limite_chat_mes(user_id: str) -> bool:
    """Reserva una consulta de chat del cupo del mes; lanza 402 si el plan ya lo agotó.
    Si Supabase no responde, el chat se pausa con 503 (decisión de 2026-12-22, #1378): cada respuesta cuesta dinero y
    sin contador no habría tope. Devuelve True si quedó una unidad reservada."""
    try:
        otorgado = _reservar_cupo_estricto(user_id, "chat", 1)
    except CupoNoVerificable as e:
        log.warning(f"Chat en pausa: no se pudo verificar el cupo: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El chat está en pausa por unos minutos: no podemos consultar tu cuenta. Los cálculos siguen disponibles.",
        )
    if otorgado == 0:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                f"Ya usaste las consultas de chat de tu plan este mes (Gratis: {LIMITE_CHAT_MES_FREE}; Pro: {LIMITE_CHAT_MES_PRO}). "
                "El conteo vuelve a cero el primer día del mes. Los planes están en /pricing."
            ),
        )
    return otorgado == 1


# ── Rol de administrador (2026-08-26) ───────────────────────────────────────
# profiles.role ('user'/'admin') es un campo aparte de profiles.plan
# (free/pro/enterprise) — el rol gobierna acceso a endpoints administrativos
# del backend, el plan gobierna límites freemium. Se lee siempre con
# _uso_sb (service_role, bypassa RLS) — nunca desde el cliente con la clave
# anónima, mismo patrón que verificar_limite_proyectos/verificar_limite_apu_mes.
def require_admin(request: Request) -> AuthenticatedUser:
    """Como get_current_user(), pero además exige profiles.role = 'admin'.

    401 si no hay token válido (delega en get_current_user). 403 si el
    usuario es válido pero no es admin, o si _uso_sb no está disponible
    (fail-closed: sin poder verificar el rol, se niega el acceso en vez de
    dejarlo pasar — a diferencia de los límites freemium, que sí dejan
    pasar en best-effort porque ahí el costo de fallar es solo negocio, acá
    es acceso administrativo).
    """
    user = get_current_user(request)
    if _uso_sb is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Verificación de rol no disponible")
    try:
        perfil = _uso_sb.table("profiles").select("role").eq("id", user.id).maybe_single().execute()
        role = (perfil.data or {}).get("role", "user") if perfil else "user"
    except Exception as e:
        log.warning(f"No se pudo verificar rol de admin (se deniega por defecto): {e}")
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Verificación de rol no disponible")
    if role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Requiere rol de administrador")
    return user

# ── Importaciones lazy para no fallar si falta algún paquete ──────────────────
# `except Exception` (no solo ImportError): rag_multi_norma.py lee credenciales
# con os.environ["..."] a nivel de módulo, que lanza KeyError si falta alguna
# env var — un KeyError sin capturar tumbaría todo el proceso FastAPI, no solo
# el RAG. Con Exception el resto de la API sigue viva y /ask queda en 503.
try:
    from rag_multi_norma import ask as rag_ask, route_query, ask_delegado
    from rag_multi_norma import sb as supabase_client, groq_client
    from rag_multi_norma import RespuestaIAIndisponibleError
    from rag_multi_norma import uso_groq_hoy as _uso_groq_hoy_fn
    from rag_multi_norma import uso_openai_hoy as _uso_openai_hoy_fn
    from politica_llm import uso_hoy as _uso_llm_hoy_fn
    from rag_multi_norma import uso_cache_hoy as _uso_cache_hoy_fn
    from rag_multi_norma import estado_indice_local as _estado_indice_local_fn
    from rag_multi_norma import AVISO_RESPONSABILIDAD_PROFESIONAL, aviso_responsabilidad_para_dominio
    RAG_AVAILABLE = True
    log.info("✓ rag_multi_norma cargado")
except Exception as e:
    RAG_AVAILABLE = False
    log.warning(f"✗ rag_multi_norma no disponible: {e}")

try:
    # Independiente de RAG_AVAILABLE: no necesita Supabase ni Groq, solo el
    # servicio geográfico del SGC (con su propio manejo de errores interno,
    # ver sgc_amenaza_sismica.py / sgc_movimientos_masa.py — ninguno lanza).
    import sgc_amenaza_sismica
    import sgc_movimientos_masa
    import sitio_territorial
    SGC_AVAILABLE = True
    log.info("✓ sgc_amenaza_sismica + sgc_movimientos_masa cargados")
except Exception as e:
    SGC_AVAILABLE = False
    log.warning(f"✗ sgc_amenaza_sismica/sgc_movimientos_masa no disponible: {e}")

try:
    # Requiere Supabase (RAG_AVAILABLE trae supabase_client) para guardar/leer
    # noticias_relevantes, pero no depende de Groq -- solo Google News RSS.
    import noticias_colombia
    NOTICIAS_AVAILABLE = RAG_AVAILABLE
    if NOTICIAS_AVAILABLE:
        log.info("✓ noticias_colombia cargado")
    else:
        log.warning("✗ noticias_colombia cargado pero RAG_AVAILABLE=False (necesita supabase_client)")
except Exception as e:
    NOTICIAS_AVAILABLE = False
    log.warning(f"✗ noticias_colombia no disponible: {e}")

try:
    # motor-apu usa imports relativos internos (from .models import ...), por
    # eso se carga como paquete real vía importlib en vez de sys.path — mismo
    # patrón que motor-deformacion, evita "attempted relative import with no
    # known parent package".
    import importlib.util as _ilu_apu
    _apu_init = ROOT / "packages" / "motor-apu" / "src" / "__init__.py"
    _spec_apu = _ilu_apu.spec_from_file_location("motor_apu", _apu_init, submodule_search_locations=[str(_apu_init.parent)])
    motor_apu = _ilu_apu.module_from_spec(_spec_apu)
    sys.modules["motor_apu"] = motor_apu
    _spec_apu.loader.exec_module(motor_apu)
    get_apu = motor_apu.get_apu
    from motor_apu.contrato_api import ResultadosAPU as _ResultadosAPU, resultados_con_contrato as _apu_con_contrato
    listar_actividades = motor_apu.listar_actividades
    CATALOGO_APU = motor_apu.CATALOGO_APU
    from motor_apu.cantidades import (
        Estribos,
        GeometriaElementoConcreto,
        RefuerzoLongitudinal,
        TipoElementoConcreto,
        calcular_apu_dinamico,
    )
    from motor_apu import aligerante as _alig
    from motor_apu.catalogue import P as _PRECIOS_APU, apu_placa_aligerada
    APU_AVAILABLE = True
    log.info(f"✓ motor-apu cargado — {len(CATALOGO_APU)} APUs en catálogo")
except Exception as e:
    APU_AVAILABLE = False
    _ResultadosAPU = dict
    log.warning(f"✗ motor-apu no disponible: {e}")

try:
    import numpy as np
    # cv2 (opencv-python-headless) + onnxruntime pesan ~200-300MB residentes
    # combinados, y hoy /detect corre en modo stub (no existe un .onnx
    # entrenado real, ver packages/yolo/README.md) — cargarlos igual en una
    # instancia de 2GB es gastar RAM en una función que todavía no entrega
    # valor real. ENABLE_YOLO=true (default false) los prende cuando el
    # modelo esté entrenado o la instancia suba a 4GB+. Mismo patrón que
    # ENABLE_ESTRUCTURAL más abajo.
    if os.getenv("ENABLE_YOLO", "false").lower() == "true":
        import cv2
        import onnxruntime as ort
        YOLO_DEPS = True
    else:
        YOLO_DEPS = False
        log.info("○ YOLO desactivado (ENABLE_YOLO=false) — libera RAM, /detect en modo stub")
except ImportError:
    YOLO_DEPS = False
    log.warning("✗ onnxruntime/cv2 no instalados — /detect en modo stub")

try:
    # motor-deformacion usa imports relativos internos (from .models import ...),
    # por eso se carga como paquete real vía importlib en vez de sys.path — así
    # no colisiona con el nombre genérico "src" de otros packages del monorepo.
    import importlib.util as _ilu
    _md_init = ROOT / "packages" / "motor-deformacion" / "src" / "__init__.py"
    _spec = _ilu.spec_from_file_location("motor_deformacion", _md_init, submodule_search_locations=[str(_md_init.parent)])
    motor_deformacion = _ilu.module_from_spec(_spec)
    sys.modules["motor_deformacion"] = motor_deformacion
    _spec.loader.exec_module(motor_deformacion)
    from motor_deformacion.contrato_api import analizar_con_contrato as _deform_con_contrato
    DEFORM_AVAILABLE = True
    log.info("✓ motor-deformacion cargado")
except Exception as e:
    DEFORM_AVAILABLE = False
    log.warning(f"✗ motor-deformacion no disponible: {e}")

try:
    # routers/aquai.py carga motor-aquai como paquete real vía importlib
    # (mismo patrón que motor-apu/motor-deformacion) y expone un APIRouter
    # ya armado — se monta abajo con app.include_router.
    from routers.aquai import router as aquai_router
    AQUAI_AVAILABLE = True
    log.info("✓ motor-aquai cargado")
except Exception as e:
    AQUAI_AVAILABLE = False
    log.warning(f"✗ motor-aquai no disponible: {e}")

try:
    from routers.geopot import router as geopot_router
    GEOPOT_AVAILABLE = True
    log.info("✓ motor-geopot cargado")
except Exception as e:
    GEOPOT_AVAILABLE = False
    log.warning(f"✗ motor-geopot no disponible: {e}")

try:
    from routers.vulnerabilidad_vivienda import router as vulnerabilidad_vivienda_router
    VULNERABILIDAD_VIVIENDA_AVAILABLE = True
    log.info("✓ motor-vulnerabilidad-vivienda cargado")
except Exception as e:
    VULNERABILIDAD_VIVIENDA_AVAILABLE = False
    log.warning(f"✗ motor-vulnerabilidad-vivienda no disponible: {e}")

try:
    from routers.priorizacion import router as priorizacion_router
    PRIORIZACION_AVAILABLE = True
    log.info("✓ motor-priorizacion cargado")
except Exception as e:
    PRIORIZACION_AVAILABLE = False
    log.warning(f"✗ motor-priorizacion no disponible: {e}")

try:
    from routers.cargas import router as cargas_router
    CARGAS_AVAILABLE = True
    log.info("✓ motor-cargas cargado")
except Exception as e:
    CARGAS_AVAILABLE = False
    log.warning(f"✗ motor-cargas no disponible: {e}")

try:
    from routers.escombros import router as escombros_router
    ESCOMBROS_AVAILABLE = True
    log.info("✓ motor-escombros cargado")
except Exception as e:
    ESCOMBROS_AVAILABLE = False
    log.warning(f"✗ motor-escombros no disponible: {e}")

try:
    from routers.apu_parejas import router as apu_parejas_router
    APU_PAREJAS_AVAILABLE = True
except Exception as e:
    APU_PAREJAS_AVAILABLE = False
    log.warning(f"✗ parejas críticas del APU no disponibles: {e}")

try:
    from routers.numerico import router as numerico_router
    NUMERICO_AVAILABLE = True
    log.info("✓ motor-numerico cargado")
except Exception as e:
    NUMERICO_AVAILABLE = False
    log.warning(f"✗ motor-numerico no disponible: {e}")

try:
    from routers.existentes import router as existentes_router
    EXISTENTES_AVAILABLE = True
    log.info("✓ motor-existentes cargado")
except Exception as e:
    EXISTENTES_AVAILABLE = False
    log.warning(f"✗ motor-existentes no disponible: {e}")

try:
    from routers.geometria import router as geometria_router
    GEOMETRIA_AVAILABLE = True
    log.info("✓ motor-geometria cargado")
except Exception as e:
    GEOMETRIA_AVAILABLE = False
    log.warning(f"✗ motor-geometria no disponible: {e}")

try:
    from routers.estatica import router as estatica_router
    ESTATICA_AVAILABLE = True
    log.info("✓ motor-estatica cargado")
except Exception as e:
    ESTATICA_AVAILABLE = False
    log.warning(f"✗ motor-estatica no disponible: {e}")

try:
    from routers.suelos import router as suelos_router
    SUELOS_AVAILABLE = True
    log.info("✓ motor-suelos cargado")
except Exception as e:
    SUELOS_AVAILABLE = False
    log.warning(f"✗ motor-suelos no disponible: {e}")

try:
    from routers.fluidos import router as fluidos_router
    FLUIDOS_AVAILABLE = True
    log.info("✓ motor-fluidos cargado")
except Exception as e:
    FLUIDOS_AVAILABLE = False
    log.warning(f"✗ motor-fluidos no disponible: {e}")

try:
    from routers.dinamica import router as dinamica_router
    DINAMICA_AVAILABLE = True
    log.info("✓ motor-dinamica cargado")
except Exception as e:
    DINAMICA_AVAILABLE = False
    log.warning(f"✗ motor-dinamica no disponible: {e}")

try:
    from routers.resistencia import router as resistencia_router
    RESISTENCIA_AVAILABLE = True
    log.info("✓ motor-resistencia cargado")
except Exception as e:
    RESISTENCIA_AVAILABLE = False
    log.warning(f"✗ motor-resistencia no disponible: {e}")

try:
    from routers.vias import router as vias_router
    VIAS_AVAILABLE = True
    log.info("✓ motor-vias cargado")
except Exception as e:
    VIAS_AVAILABLE = False
    log.warning(f"✗ motor-vias no disponible: {e}")

try:
    from routers.concreto import router as concreto_router
    CONCRETO_AVAILABLE = True
    log.info("✓ motor-concreto cargado")
except Exception as e:
    CONCRETO_AVAILABLE = False
    log.warning(f"✗ motor-concreto no disponible: {e}")

try:
    from routers.analisis import router as analisis_router
    ANALISIS_AVAILABLE = True
    log.info("✓ motor-analisis cargado")
except Exception as e:
    ANALISIS_AVAILABLE = False
    log.warning(f"✗ motor-analisis no disponible: {e}")

try:
    from routers.geotecnia import router as geotecnia_router
    GEOTECNIA_AVAILABLE = True
    log.info("✓ motor-geotecnia cargado")
except Exception as e:
    GEOTECNIA_AVAILABLE = False
    log.warning(f"✗ motor-geotecnia no disponible: {e}")

try:
    from routers.pilotes import router as pilotes_router
    PILOTES_AVAILABLE = True
    log.info("✓ motor-pilotes cargado")
except Exception as e:
    PILOTES_AVAILABLE = False
    log.warning(f"✗ motor-pilotes no disponible: {e}")

try:
    from routers.exploracion import router as exploracion_router
    EXPLORACION_AVAILABLE = True
    log.info("✓ motor-exploracion cargado")
except Exception as e:
    EXPLORACION_AVAILABLE = False
    log.warning(f"✗ motor-exploracion no disponible: {e}")

try:
    from routers.viento import router as viento_router
    VIENTO_AVAILABLE = True
    log.info("✓ motor-viento cargado")
except Exception as e:
    VIENTO_AVAILABLE = False
    log.warning(f"✗ motor-viento no disponible: {e}")

try:
    from routers.topovia import router as topovia_router
    TOPOVIA_AVAILABLE = True
    log.info("✓ motor-topovia cargado")
except Exception as e:
    TOPOVIA_AVAILABLE = False
    log.warning(f"✗ motor-topovia no disponible: {e}")

try:
    from routers.licuacion import router as licuacion_router
    LICUACION_AVAILABLE = True
    log.info("✓ motor-licuacion cargado")
except Exception as e:
    LICUACION_AVAILABLE = False
    log.warning(f"✗ motor-licuacion no disponible: {e}")

try:
    from routers.incendios import router as incendios_router
    INCENDIOS_AVAILABLE = True
    log.info("✓ motor-incendios (solo hidráulica) cargado")
except Exception as e:
    INCENDIOS_AVAILABLE = False
    log.warning(f"✗ motor-incendios no disponible: {e}")

try:
    from routers.acero_frio import router as acero_frio_router
    ACERO_FRIO_AVAILABLE = True
    log.info("✓ motor-acero-frio cargado")
except Exception as e:
    ACERO_FRIO_AVAILABLE = False
    log.warning(f"✗ motor-acero-frio no disponible: {e}")

try:
    from routers.redes import router as redes_router
    REDES_AVAILABLE = True
    log.info("✓ motor-redes cargado")
except Exception as e:
    REDES_AVAILABLE = False
    log.warning(f"✗ motor-redes no disponible: {e}")

try:
    from routers.proyecto import router as proyecto_router
    PROYECTO_AVAILABLE = True
    log.info("✓ dag-proyecto cargado")
except Exception as e:
    PROYECTO_AVAILABLE = False
    log.warning(f"✗ dag-proyecto no disponible: {e}")

try:
    from routers.orquestador_api import router as orquestador_router
    ORQUESTADOR_AVAILABLE = True
    log.info("✓ orquestador cargado")
except Exception as e:
    ORQUESTADOR_AVAILABLE = False
    log.warning(f"✗ orquestador no disponible: {e}")

try:
    from pagos import router as pagos_router
    PAGOS_AVAILABLE = True
    log.info("✓ pagos cargado")
except Exception as e:
    PAGOS_AVAILABLE = False
    log.warning(f"✗ pagos no disponible: {e}")

try:
    from routers.gerencia import router as gerencia_router
    GERENCIA_AVAILABLE = True
    log.info("✓ motor-gerencia cargado")
except Exception as e:
    GERENCIA_AVAILABLE = False
    log.warning(f"✗ motor-gerencia no disponible: {e}")

# motor-estructural (InfraCortex) carga ifcopenshell + opencv + scipy en
# memoria además de lo que ya carga el resto de la API. Corrección real
# 2026-08-26 (la versión anterior de este comentario decía "torch +
# ifcopenshell + opencv + scipy... 1-1.5GB", atribuyéndole a este motor
# el costo completo de torch): torch YA es una dependencia dura de
# sentence-transformers (requirements.txt, siempre instalado para el RAG)
# -- se carga igual con ENABLE_ESTRUCTURAL=false. Este motor traía además
# una PINN de PyTorch que nunca se usaba para nada real (eliminada, ver
# infracortex_core.py), así que ya ni siquiera importa torch por su
# cuenta. El costo marginal real de prender este motor es más chico de lo
# que decía este comentario, pero sigue sumando sobre una instancia ya
# ajustada de RAM (rag_multi_norma + los demás motores) -- se mantiene
# apagado por defecto (ENABLE_ESTRUCTURAL=true para prenderlo) hasta medir
# ese costo real y decidir si vale la pena con la RAM disponible hoy.
if os.getenv("ENABLE_ESTRUCTURAL", "false").lower() == "true":
    try:
        from routers.estructural import router as estructural_router
        ESTRUCTURAL_AVAILABLE = True
        log.info("✓ motor-estructural (Infracortex) cargado")
    except Exception as e:
        ESTRUCTURAL_AVAILABLE = False
        log.warning(f"✗ motor-estructural no disponible: {e}")
else:
    ESTRUCTURAL_AVAILABLE = False
    log.info("○ motor-estructural desactivado (ENABLE_ESTRUCTURAL=false) — libera RAM para el resto de la API")


# ════════════════════════════════════════════════════════════════════════════════
# APP
# ════════════════════════════════════════════════════════════════════════════════

@asynccontextmanager
async def _lifespan(_app: FastAPI):
    """Reemplaza a @app.on_event("startup") (deprecado, y roto de plano en
    Starlette 1.x -- el Router ya no acepta on_startup/on_shutdown, solo
    lifespan). Migrado el 2026-08-26 al subir fastapi/starlette para
    parchar las vulnerabilidades reales de Dependabot (starlette DoS/SSRF,
    ver requirements.txt). Los nombres que referencia (_load_onnx_model,
    NOTICIAS_AVAILABLE, etc.) se resuelven en el namespace del módulo recién
    al INVOCARSE esta función -- no antes, cuando de hecho ninguno de ellos
    existe todavía aquí arriba -- exactamente el mismo comportamiento que ya
    tenía el @app.on_event("startup") que este lifespan reemplaza, solo con
    otra sintaxis."""
    global _onnx_session
    _onnx_session = _load_onnx_model()

    # En AWS Lambda la CPU se congela entre invocaciones: un ciclo en segundo plano no corre solo, corre DENTRO de la
    # consulta del siguiente usuario (visto el 2026-12-11: ~10 s de Google News dentro de un /consultar). Allí las
    # noticias las actualiza la invocación programada de EventBridge (POST /events, ver evento_programado()).
    if NOTICIAS_AVAILABLE and not _EN_LAMBDA:
        asyncio.create_task(_ciclo_noticias())

    # asyncio.to_thread(), NO awaited: deja el event loop libre para
    # responder /health de inmediato mientras el modelo se carga en
    # paralelo en un hilo aparte. En la instancia anterior de 1GB RAM esto
    # causó un ciclo real de caídas (memoria insuficiente para sostener
    # torch+sentence-transformers junto al resto de la API, confirmado en
    # logs de producción: 3 reinicios consecutivos). Tras subir a
    # apps-s-1vcpu-2gb (2026-07-30), memoria disponible verificada vía
    # /health?deep=true: 1635MB libres (antes 611MB) — margen suficiente.
    #
    # A propósito NO se precalienta aquí el modelo de re-ranking
    # (rag_multi_norma._reranker_model(), agregado 2026-08-27): medido en
    # vivo, agrega ~300MB reales de RSS sobre lo que ya usa el modelo de
    # embeddings -- con el margen actual (1635MB) hay espacio, pero
    # precalentar DOS modelos pesados en paralelo al arranque es más riesgo
    # de lo que vale la pena ahora mismo. Queda con carga perezosa
    # (@lru_cache, igual que _embedding_model): el primer /ask real paga
    # ese costo una sola vez (~unos segundos), no cada request.
    if RAG_AVAILABLE:
        asyncio.create_task(asyncio.to_thread(_prewarm_embeddings_blocking))

    log.info("StructAI API lista ✓")
    yield
    # Sin lógica de shutdown por ahora -- el @app.on_event("startup") viejo
    # tampoco tenía un @app.on_event("shutdown") que reemplazar.


# Versión pública de la API: coincide con el tag del monorepo (docs/VERSIONES.md). Se actualiza en cada release.
API_VERSION = "1.17.0"

from entrada_estricta import decir_supuestos, sin_booleanos_como_numero  # noqa: E402

app = FastAPI(
    title="StructAI API",
    version=API_VERSION,
    description="Backend unificado: RAG normativo NTC/NSR-10, Motor APU y detección estructural YOLO",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=_lifespan,
    dependencies=[Depends(sin_booleanos_como_numero), Depends(decir_supuestos)],  # en un solo sitio para todas las rutas (#1507, #1508)
)

# allow_origins=["*"] + allow_credentials=True es una combinación insegura
# real (cualquier sitio puede hacer peticiones autenticadas con las cookies/
# headers del usuario) — encontrado en la auditoría de seguridad 2026-08-01,
# el comentario original ya decía "en producción: dominio específico" pero
# nunca se hizo. CORS_ORIGINS (coma-separado) permite ajustar sin tocar
# código si se agrega un dominio propio más adelante.
#
# Bug real encontrado el 2026-08-03: el default solo traía el dominio largo
# (...-wilmer-perez-s-projects.vercel.app). El proyecto de Vercel expone 3
# dominios (verificado vía API de Vercel: get_project sobre
# prj_BiuMRQKMMo5MJuKxk3jBbvyYGyXg) y el usuario entra por el alias corto
# structai-pi.vercel.app, que no estaba en la lista — cada llamada a la API
# desde ese dominio se rechazaba en el preflight CORS ("Failed to fetch" en
# el navegador, sin ningún log de error en el backend porque la petición
# nunca llega a la ruta).
_CORS_ORIGINS = [
    o.strip() for o in os.getenv(
        "CORS_ORIGINS",
        "https://structai-pi.vercel.app,"
        "https://structai-wilmer-perez-s-projects.vercel.app,"
        "https://structai-git-master-wilmer-perez-s-projects.vercel.app,"
        "http://localhost:3000",
    ).split(",") if o.strip()
]
# Con allow_credentials=True, un "*" en CORS_ORIGINS abriría la API a cualquier origen con credenciales: se descarta.
if "*" in _CORS_ORIGINS:
    log.error("CORS_ORIGINS contiene '*'; se ignora. Use orígenes explícitos.")
    _CORS_ORIGINS = [o for o in _CORS_ORIGINS if o != "*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-StructAI-Huella", "X-StructAI-Motores", "X-StructAI-Supuestos"],
)


# ── Cabeceras de seguridad HTTP ───────────────────────────────────────────────
# Brecha real encontrada en la auditoría de seguridad 2026-08-26 (triage de
# la checklist de 18 ítems que pidió el usuario): no existía ningún
# middleware seteando estas cabeceras. HTTPS ya lo fuerza la plataforma
# (Vercel/hosting), pero HSTS, X-Frame-Options, etc. son responsabilidad de
# la app y no venían puestos.
@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response

@app.middleware("http")
async def huella_middleware(request: Request, call_next):
    """#1246: cada POST lleva la huella canónica de su solicitud (método, ruta sin /v1, versión de la API y cuerpo JSON
    canónico). Misma huella → misma respuesta y misma abstención; sirve para reproducir y reportar un resultado."""
    if request.method != "POST":
        return await call_next(request)
    cuerpo = await request.body()
    response = await call_next(request)
    response.headers["X-StructAI-Huella"] = _huella_solicitud(request.method, request.url.path, API_VERSION, cuerpo)
    # #1608: la versión sale del mismo proceso que calculó; preguntarla aparte a /health podía responderla otro despliegue.
    response.headers["X-StructAI-Motores"] = json.dumps(_versiones_motores(), separators=(",", ":"))
    return response

# ── Rate limiting por usuario (o IP si no hay sesión) ────────────────────────
# Comentario histórico corregido en la auditoría de seguridad 2026-08-26:
# este bloque decía "la API no valida usuario, el único identificador es la
# IP" -- desactualizado desde que se agregó verificación real de JWT de
# Supabase (auth.py, get_current_user/require_admin) en main.py y los
# routers de motores. Ver el comentario real y vigente de key_func más abajo
# (línea ~586): agrupa por user_id cuando hay JWT válido, cae a IP si no.
# Esto protege infraestructura/costo (Groq se paga por token, un scraper
# podría agotar el presupuesto en minutos) — NO reemplaza el límite freemium
# de "5 APU/mes" por usuario (ver test_freemium_limite.py, que sí corre en
# el servidor desde entonces).
#
# Backend en memoria (default de slowapi): correcto para una sola
# instancia — que es el plan actual (AWS Lambda, 1 proceso por instancia). Si en
# el futuro se escala a múltiples instancias, cada una llevaría su propio
# contador y el límite real efectivo se multiplicaría por el número de
# instancias — en ese punto hace falta un backend compartido (Redis) vía
# `storage_uri="redis://..."` en el Limiter.
#
# key_func=rate_limit_key (auth.py): agrupa por user_id si el request trae
# un JWT válido de Supabase, y cae a IP (ip_cliente.py, #403: detrás del proxy la
# última entrada de X-Forwarded-For, no la del proxy) si no — así el
# límite es real "por usuario" para quien está logueado, no solo por IP.
#
# limiter importado desde rate_limit.py (no creado acá): los routers de los
# motores (aquai/geopot/vias/gerencia/estructural) también necesitan esta
# misma instancia para poder decorar sus propios endpoints con
# @limiter.limit(...) — main.py los importa ANTES de este punto, así que
# crear el Limiter acá y que los routers hicieran `from main import limiter`
# sería un import circular contra un módulo a medio inicializar.
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
from fastapi.exceptions import RequestValidationError as _RequestValidationError  # noqa: E402
from validacion_handler import manejar_validacion  # noqa: E402
app.add_exception_handler(_RequestValidationError, manejar_validacion)   # NaN/Infinity en el cuerpo: 422, no 500


# ── Manejador global de excepciones ────────────────────────────────────────
# Antes de esto: una excepción no prevista en cualquier endpoint devolvía el
# 500 crudo de Starlette (o, en el peor caso, dejaba el traceback sin
# loguear con contexto). Con --workers 1 (ver Dockerfile) un solo proceso
# sirve toda la API, así que un error mal manejado en un endpoint no debería
# nunca tumbar el proceso completo — este handler evita que una excepción
# no capturada escale más allá del request que la disparó, y la deja
# logueada con el path/método para poder diagnosticarla. Sentry (si está
# configurado) ya captura el evento automáticamente vía su integración de
# Starlette; este handler es lo que ve el CLIENTE (JSON limpio, sin
# traceback filtrado) y lo que queda en logs si Sentry no está activo.
@app.exception_handler(Exception)
async def _unhandled_exception_handler(request: Request, exc: Exception):
    log.error(
        f"Excepción no manejada en {request.method} {request.url.path}: {exc}",
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={"error": "Error interno del servidor", "detail": str(exc) if os.getenv("DEBUG") == "true" else None},
    )

# Cada router se monta dos veces: en su ruta original (ej. /aquai/...) y de
# nuevo bajo /v1 (ej. /v1/aquai/...) — mismo objeto router, FastAPI permite
# incluir el mismo router más de una vez con prefijos distintos sin duplicar
# lógica ni romper nada de lo que ya llama a la ruta sin prefijo. Ver nota de
# versionado /v1 arriba de /health.
if AQUAI_AVAILABLE:
    app.include_router(aquai_router)
    app.include_router(aquai_router, prefix="/v1")
if GEOPOT_AVAILABLE:
    app.include_router(geopot_router)
    app.include_router(geopot_router, prefix="/v1")
if VULNERABILIDAD_VIVIENDA_AVAILABLE:
    app.include_router(vulnerabilidad_vivienda_router)
    app.include_router(vulnerabilidad_vivienda_router, prefix="/v1")
if PRIORIZACION_AVAILABLE:
    app.include_router(priorizacion_router)
    app.include_router(priorizacion_router, prefix="/v1")
if CARGAS_AVAILABLE:
    app.include_router(cargas_router)
    app.include_router(cargas_router, prefix="/v1")
if ESCOMBROS_AVAILABLE:
    app.include_router(escombros_router)
    app.include_router(escombros_router, prefix="/v1")
if EXISTENTES_AVAILABLE:
    app.include_router(existentes_router)
    app.include_router(existentes_router, prefix="/v1")

if APU_PAREJAS_AVAILABLE:
    app.include_router(apu_parejas_router)
    app.include_router(apu_parejas_router, prefix="/v1")
if NUMERICO_AVAILABLE:
    app.include_router(numerico_router)
    app.include_router(numerico_router, prefix="/v1")
if GEOMETRIA_AVAILABLE:
    app.include_router(geometria_router)
    app.include_router(geometria_router, prefix="/v1")
if ESTATICA_AVAILABLE:
    app.include_router(estatica_router)
    app.include_router(estatica_router, prefix="/v1")
if SUELOS_AVAILABLE:
    app.include_router(suelos_router)
    app.include_router(suelos_router, prefix="/v1")
if FLUIDOS_AVAILABLE:
    app.include_router(fluidos_router)
    app.include_router(fluidos_router, prefix="/v1")
if DINAMICA_AVAILABLE:
    app.include_router(dinamica_router)
    app.include_router(dinamica_router, prefix="/v1")
if RESISTENCIA_AVAILABLE:
    app.include_router(resistencia_router)
    app.include_router(resistencia_router, prefix="/v1")
if VIAS_AVAILABLE:
    app.include_router(vias_router)
    app.include_router(vias_router, prefix="/v1")
if CONCRETO_AVAILABLE:
    app.include_router(concreto_router)
    app.include_router(concreto_router, prefix="/v1")
if ANALISIS_AVAILABLE:
    app.include_router(analisis_router)
    app.include_router(analisis_router, prefix="/v1")
if GEOTECNIA_AVAILABLE:
    app.include_router(geotecnia_router)
    app.include_router(geotecnia_router, prefix="/v1")
if PILOTES_AVAILABLE:
    app.include_router(pilotes_router)
    app.include_router(pilotes_router, prefix="/v1")

if EXPLORACION_AVAILABLE:
    app.include_router(exploracion_router)
    app.include_router(exploracion_router, prefix="/v1")

if VIENTO_AVAILABLE:
    app.include_router(viento_router)
    app.include_router(viento_router, prefix="/v1")

if TOPOVIA_AVAILABLE:
    app.include_router(topovia_router)
    app.include_router(topovia_router, prefix="/v1")

if LICUACION_AVAILABLE:
    app.include_router(licuacion_router)
    app.include_router(licuacion_router, prefix="/v1")
if INCENDIOS_AVAILABLE:
    app.include_router(incendios_router)
    app.include_router(incendios_router, prefix="/v1")
if ACERO_FRIO_AVAILABLE:
    app.include_router(acero_frio_router)
    app.include_router(acero_frio_router, prefix="/v1")
if REDES_AVAILABLE:
    app.include_router(redes_router)
    app.include_router(redes_router, prefix="/v1")
if PROYECTO_AVAILABLE:
    app.include_router(proyecto_router)
    app.include_router(proyecto_router, prefix="/v1")
if ORQUESTADOR_AVAILABLE:
    app.include_router(orquestador_router)
    app.include_router(orquestador_router, prefix="/v1")
if PAGOS_AVAILABLE:
    app.include_router(pagos_router)
    app.include_router(pagos_router, prefix="/v1")
if GERENCIA_AVAILABLE:
    app.include_router(gerencia_router)
    app.include_router(gerencia_router, prefix="/v1")
if ESTRUCTURAL_AVAILABLE:
    app.include_router(estructural_router)
    app.include_router(estructural_router, prefix="/v1")


# ════════════════════════════════════════════════════════════════════════════════
# SCHEMAS
# ════════════════════════════════════════════════════════════════════════════════

class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pregunta: str = Field(..., description="Pregunta en lenguaje natural del ingeniero civil")
    norma_hint: Optional[str] = Field(None, description="Filtro de norma explícito, ej: 'NTC 673'")
    top_k: int = Field(10, ge=1, le=20, description="Chunks a recuperar por norma")

class FuenteChunk(BaseModel):
    norma: str
    seccion: str
    contenido_preview: str
    score: float = Field(description="Orden relativo dentro de esta consulta; no es una probabilidad ni se compara entre consultas")
    # #1371: con qué comprobar la cita. None en las fuentes que no salen del corpus (precios, consultas en vivo, plugins)
    # y en respuestas guardadas en caché antes del 2026-12-22.
    chunk_id: Optional[str] = Field(None, description="Id del fragmento en el corpus; puede cambiar si la norma se vuelve a cargar")
    huella: Optional[str] = Field(None, description="Primeros 16 hex del SHA-256 del fragmento completo recuperado")
    estado_vigencia: Optional[Literal["vigente", "no_confirmada", "modificada", "derogada_parcial", "derogada_total"]] = Field(
        None, description="Según el registro de normas; «no_confirmada» no afirma ni niega la vigencia")
    aviso_vigencia: Optional[str] = Field(None, description="Aviso para mostrar junto a la fuente; None si está vigente")

    @classmethod
    def de_resultado(cls, f: dict) -> "FuenteChunk":
        return cls(norma=f.get("norma", ""), seccion=f.get("seccion", ""), contenido_preview=(f.get("contenido") or "")[:200],
                   score=round(float(f.get("score", 0.0)), 4),
                   **{k: f.get(k) for k in ("chunk_id", "huella", "estado_vigencia", "aviso_vigencia")})

class AskResponse(BaseModel):
    respuesta: str
    normas_citadas: list[str]
    normas_detectadas_router: list[str]
    fuentes: list[FuenteChunk]
    chunks_usados: int
    latencia_ms: int
    # Garantía determinística (issue #18) -- SIEMPRE presente en /ask (todo
    # su corpus es normativa_general), nunca generado por el LLM. Ver
    # rag_multi_norma.AVISO_RESPONSABILIDAD_PROFESIONAL.
    aviso_responsabilidad: Optional[str] = None
    # id real de la fila en consultas_history (idea 7, 2026-09-16) -- None
    # si registrar_consulta() falló (best-effort). El frontend lo necesita
    # para poder mandar POST /consultas/{consulta_id}/feedback sobre ESTA
    # respuesta específica, no una genérica.
    consulta_id: Optional[str] = None


class ConsultarRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pregunta: str = Field(..., description="Pregunta en lenguaje natural, de cualquier dominio de ingeniería")
    top_k: int = Field(10, ge=1, le=20, description="Chunks a recuperar")

class ConsultarResponse(BaseModel):
    dominio: str
    dominio_label: str
    respuesta: str
    normas_citadas: list[str]
    fuentes: list[FuenteChunk]
    chunks_usados: int
    latencia_ms: int
    # Garantía determinística (issue #18) -- solo para dominios de diseño
    # (normativa_general/geopot/aquai/vias), None para apu_precios/gerencia.
    # Nunca generado por el LLM. Ver rag_multi_norma.aviso_responsabilidad_para_dominio().
    aviso_responsabilidad: Optional[str] = None
    # Ver AskResponse.consulta_id -- mismo propósito, mismo patrón (idea 7).
    consulta_id: Optional[str] = None


class APUItem(BaseModel):
    id: str
    descripcion: str
    unidad: str
    capitulo: str
    precio_unitario: float
    # #751: nombre histórico; NO es un intervalo de confianza sino la banda P05–P95 de la distribución simulada
    ic90_inf: float = Field(..., description="P05 de la distribución simulada del PU (Monte Carlo); el nombre es histórico: "
                                             "no es un intervalo de confianza (#751)")
    ic90_sup: float = Field(..., description="P95 de la distribución simulada del PU (Monte Carlo); el nombre es histórico: "
                                             "no es un intervalo de confianza (#751)")
    incertidumbre_pct: float
    norma_ref: Optional[str] = None

class APUDesglose(BaseModel):
    actividad_id: str
    descripcion: str
    unidad: str
    capitulo: str
    costo_materiales: float
    costo_mano_obra: float
    costo_equipo: float
    costo_directo: float
    aiu: float
    precio_unitario: float
    pu_p05: float = Field(..., description="P05 de la distribución simulada del PU (no es un límite de confianza, #751)")
    pu_p95: float = Field(..., description="P95 de la distribución simulada del PU (no es un límite de confianza, #751)")
    pu_std: float
    norma_ref: Optional[str] = None
    uuid_trazabilidad: str
    timestamp: str
    resultados: Optional[_ResultadosAPU] = Field(
        None, description="Costo directo y precio unitario con contrato uniforme (fuente de precios, AIU, IC90 y "
                          "advertencias). Los campos de arriba se mantienen por compatibilidad. No se guarda en "
                          "apu_calculations.")

class RefuerzoLongitudinalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    numero_barras: int = Field(..., gt=0, description="Número de barras longitudinales")
    diametro_pulg: str = Field(..., description="Clave del diámetro: 3, 4, 5, 6, 7 u 8 (octavos de pulgada)")

class EstribosRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    diametro_pulg: str = Field(..., description="Clave del diámetro del estribo")
    espaciamiento_m: float = Field(..., gt=0, description="Separación entre estribos (m)")
    gancho_desarrollo_m: float = Field(0.10, ge=0, description="Longitud extra por los 2 ganchos a 135°")
    longitud_ganchos_m: float = Field(0.0, ge=0, le=10_000, description="Longitud total de ganchos suplementarios (ramas interiores) de TODO el elemento (m), según el despiece")

class APUCantidadesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    tipo: str = Field(..., description="'columna' o 'viga'")
    base_m: float = Field(..., gt=0, description="Base de la sección (m)")
    altura_m: float = Field(..., gt=0, description="Altura de la sección (m)")
    longitud_m: float = Field(..., gt=0, description="Longitud del elemento (m)")
    recubrimiento_m: float = Field(0.04, gt=0, description="Recubrimiento libre NSR-10 C.7.7 (m)")
    calidad_concreto: str = Field("3000", description="2000, 2500, 3000 o 4000 (PSI)")
    refuerzo_longitudinal: Optional[RefuerzoLongitudinalRequest] = None
    estribos: Optional[EstribosRequest] = None
    incluye_cara_superior_formaleta: bool = Field(
        False, description="True si la viga es aislada (se forman las 4 caras)"
    )
    concreto_origen: Literal["premezclado", "mezclado_en_obra"] = Field(
        "premezclado", description="Fija el desperdicio del concreto: premezclado 3 %, mezclado en obra 7,5 %. No cambia el precio del m³"
    )
    acero_origen: Literal["figurado_en_planta", "cortado_en_obra"] = Field(
        "figurado_en_planta", description="Fija el desperdicio del acero: figurado en planta 3 %, cortado a mano en obra 10 %. No cambia el precio del kg"
    )
    proyecto_nombre: Optional[str] = Field(None, description="Nombre opcional del proyecto para agrupar en /proyectos")

class CasetonIcopor(BaseModel):
    """Se compra y se pierde en una sola losa: se cobra entero."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    material: Literal["icopor"]

class CasetonGuadua(BaseModel):
    """Se compra y se reutiliza: a cada losa le toca precio / usos."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    material: Literal["guadua"]
    usos: float = Field(4.0, ge=1, le=20, description="Losas en que se reparte la compra. En obra, de 3 a 5")
    precio_compra_cop_m3: float = Field(141_250, gt=0, le=10_000_000, description="Por m³ de casetón. Equivale a 56.500 COP/m² de losa con 0,40 m³/m²")
    mantenimiento: float = Field(0.0, ge=0, le=1, description="Desmoldante y reparación, como fracción de la cuota de cada uso")

class CasetonTriplex(CasetonGuadua):
    material: Literal["triplex"]
    usos: float = Field(6.0, ge=1, le=20, description="Losas en que se reparte la compra. En obra, de 5 a 7")
    precio_compra_cop_m3: float = Field(281_250, gt=0, le=10_000_000, description="Por m³ de casetón. Equivale a 112.500 COP/m² de losa con 0,40 m³/m²")
    mantenimiento: float = Field(0.10, ge=0, le=1, description="Desmoldante y reparación, como fracción de la cuota de cada uso")

class CasetonPlastico(BaseModel):
    """Se alquila por vaciado: entra como equipo."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    material: Literal["plastico"]
    alquiler_cop_m2: float = Field(..., gt=0, le=1_000_000, description="Tarifa por m² de losa y por vaciado. El catálogo no la trae")

class APULosaAligeradaRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    espesor_total_m: float = Field(..., ge=0.12, le=1.0, description="Espesor total de la losa, con la torta y el casetón")
    volumen_caseton_m3_m2: float = Field(..., gt=0, lt=1.0, description="Volumen geométrico del casetón por m² de losa. Descuenta concreto; no fija el cobro")
    calidad_concreto: Literal["2000", "2500", "3000", "4000"] = Field("3000", description="PSI")
    aligerante: Annotated[Union[CasetonIcopor, CasetonGuadua, CasetonTriplex, CasetonPlastico], Field(discriminator="material")]
    proyecto_nombre: Optional[str] = Field(None, description="Nombre opcional del proyecto para agrupar en /proyectos")

class CobroAligerante(BaseModel):
    model_config = ConfigDict(extra="forbid")

    volumen_concreto_m3_m2: float = Field(..., description="Espesor total − volumen del casetón")
    volumen_caseton_m3_m2: float
    concreto_ahorrado_cop_m2: float = Field(..., description="Volumen del casetón × precio del concreto con su desperdicio")
    modalidad: Literal["compra_un_uso", "compra_amortizada", "alquiler"]
    usos: Optional[float] = Field(None, description="Losas en que se reparte la compra; null si se alquila")
    costo_aligerante_cop_m2: float
    advertencias: list[str]

class APULosaAligerada(APUDesglose):
    aligerante: CobroAligerante

class DeteccionElemento(BaseModel):
    clase: str
    confianza: float
    bbox: list[float]           # [x1, y1, x2, y2] normalizadas
    apu_sugerido_id: Optional[str] = None
    apu_descripcion: Optional[str] = None
    alerta_seguridad: Optional[str] = None
    norma_ref_seguridad: Optional[str] = None

class DetectResponse(BaseModel):
    elementos_detectados: list[DeteccionElemento]
    imagen_ancho: int
    imagen_alto: int
    modelo_version: str
    latencia_ms: int
    modo: str                   # "onnx" | "stub"


class CargaInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    tipo: str = Field(..., description="'puntual' o 'distribuida_uniforme'")
    magnitud: float = Field(..., gt=0, description="N (puntual) o N/m (distribuida)")
    posicion: Optional[float] = Field(None, ge=0, le=1, description="Fracción 0..1 de la luz (solo puntual)")
    cov_carga: float = Field(0.15, ge=0, le=1, description="Coeficiente de variación de la carga")
    grupo_correlacion: Optional[str] = Field(
        None, min_length=1, max_length=40,
        description="Cargas con el mismo grupo comparten el factor aleatorio en Monte Carlo (correlación perfecta, "
                    "ρ = 1). Sin grupo, la carga es independiente de las demás (#783).")
    descripcion: str = Field("", description="Texto libre. En una columna, «momento» indica que la magnitud es un momento en N·m; "
                             "las demás cargas son axiales de compresión simultáneas y se suman (#1622)")


class DeformRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    clase: str = Field(..., description="Clase detectada por /detect: columna, viga, placa_aligerada, muro_bloque_15, muro_bloque_10, muro_concreto")
    cargas: list[CargaInput] = Field(..., min_length=1, max_length=100)
    longitud: Optional[float] = Field(None, gt=0, description="Luz/altura libre en metros (si no se envía, usa el valor típico de catálogo)")
    run_montecarlo: bool = True


class DeformResponse(BaseModel):
    elemento_id: str
    tipo_analisis: str
    deflexion_max_mm: float
    deflexion_admisible_mm: float
    cumple_deflexion: bool
    momento_max_Nm: float
    cortante_max_N: float
    esfuerzo_flexion_max_MPa: float
    esfuerzo_cortante_max_MPa: float
    factor_seguridad: Optional[float] = Field(None, description="null si no hay solicitación (infinito) (#879)")
    cumple_esfuerzo: bool
    carga_critica_pandeo_kN: Optional[float] = None
    esfuerzo_p05_MPa: Optional[float] = Field(None, description="null sin Monte Carlo y en columnas (#883)")
    esfuerzo_p95_MPa: Optional[float] = Field(None, description="null sin Monte Carlo y en columnas (#883)")
    indice_confiabilidad: Optional[float] = Field(
        None, description="β del estado límite de RESISTENCIA; null si no se simuló o si no hay dispersión (en ese caso mire probabilidad_falla)")
    probabilidad_falla: Optional[float] = Field(
        None, description="Probabilidad aproximada Φ(−β) de superar la RESISTENCIA; null si no se simuló")
    indice_confiabilidad_deflexion: Optional[float] = Field(None, description="β de la deflexión admisible, solo vigas (#884)")
    probabilidad_falla_deflexion: Optional[float] = Field(
        None, description="Probabilidad aproximada de superar la deflexión admisible, solo vigas; puede gobernar sobre la resistencia (#884)")
    notas: list[str]
    resultados: Optional[Dict[str, ResultadoMotor]] = Field(
        None, description="Los mismos resultados con contrato uniforme (unidad, ecuación, referencia, supuestos y "
                          "advertencias). Los campos de arriba se mantienen por compatibilidad.")


# ════════════════════════════════════════════════════════════════════════════════
# YOLO DETECTOR (ONNX o stub)
# ════════════════════════════════════════════════════════════════════════════════

# Mapa clase → APU sugerido. Solo columna/viga/acero_refuerzo tienen match
# 1:1 con el modelo real (packages/yolo/, ver abajo) — el resto son clases
# de un catálogo más amplio que no tiene todavía elemento entrenado
# correspondiente (placa_aligerada/zapata/excavación) o son deliberadamente
# ambiguas desde una foto sola (muro_bloque_15 vs muro_concreto: el material
# exacto no se puede inferir de una imagen, ver CLASES_MODELO/"muro").
CLASE_APU_MAP: dict[str, tuple[str, str]] = {
    "columna":          ("C.COL.40X30",  "Columna estructural 40×30 cm"),
    "viga":             ("C.VIG.30X40",  "Viga estructural 30×40 cm"),
    "placa_aligerada":  ("C.PLA.ALIG",   "Placa aligerada h=60 cm"),
    "muro_bloque_15":   ("D.MUR.BLQ15",  "Muro bloque concreto e=15 cm"),
    "muro_bloque_10":   ("D.MUR.BLQ10",  "Muro bloque concreto e=10 cm"),
    "muro_concreto":    ("C.MUR.10",     "Muro concreto 10 cm"),
    "zapata":           ("C.ZAP.120",    "Zapata aislada 120×120×45 cm"),
    "acero_refuerzo":   ("C.ACE.G60",    "Acero corrugado G-60"),
    "excavacion":       ("H.EXC.MAN",    "Excavación manual"),
}

# Modelo de elementos estructurales (packages/yolo/) — 7 clases, dataset real
# de obra (18/59 fotos etiquetadas al momento de escribir esto, ver
# packages/yolo/README.md para el estado exacto y cómo completar el resto).
# El orden de CLASES_MODELO DEBE coincidir exactamente con el orden de
# clases de packages/yolo/dataset/data.yaml (índices 0-6) — un desajuste de
# orden hace que el modelo "acierte" internamente pero el backend etiquete
# mal la clase. Verificar contra el data.yaml real antes de activar el
# modelo entrenado.
CLASES_MODELO = [
    "acero_refuerzo",
    "viga",
    "columna",
    "muro",
    "formaleta",
    "tuberia",
    "trabajador",
]

# Descripción legible para clases sin match de costo en CLASE_APU_MAP
# (material/uso ambiguo desde una sola foto — no se fuerza un id de APU).
CLASE_DESCRIPCION_SIN_APU: dict[str, str] = {
    "muro":     "Muro (verificar material y espesor en sitio)",
    "formaleta": "Formaleta / encofrado",
    "tuberia":  "Tubería (verificar diámetro y uso en sitio)",
}

# Recordatorios de seguridad — deliberadamente formulados como "verificar",
# no como afirmación de cumplimiento: el modelo detecta la presencia del
# elemento, no si cumple la norma (p.ej. "trabajador" no distingue si trae
# EPP puesto). Ver origen de la funcionalidad: idea inicial de la app era
# documentar precauciones de obra con fotos.
NOTAS_SEGURIDAD: dict[str, tuple[str, str]] = {
    "trabajador": (
        "Trabajador detectado — verificar EPP visible (casco, arnés, chaleco)",
        "Resolución 0312 de 2019 — EPP mínimo obligatorio",
    ),
    "acero_refuerzo": (
        "Acero de refuerzo visible — verificar protección contra empalamiento si hay tránsito de personal cerca",
        "Resolución 0312 de 2019 — riesgos de punción/empalamiento",
    ),
}

# Clases del modelo stub (reemplazar con labels del modelo real)
STUB_CLASES = list(CLASE_APU_MAP.keys())

_onnx_session: Optional["ort.InferenceSession"] = None  # type: ignore[name-defined]

def _load_onnx_model() -> Optional["ort.InferenceSession"]:  # type: ignore[name-defined]
    """Carga el modelo ONNX si existe en packages/yolo/model.onnx (RF-DETR o YOLO heredado, ver _detect_onnx)."""
    if not YOLO_DEPS:
        return None
    model_path = ROOT / "packages" / "yolo" / "model.onnx"
    if not model_path.exists():
        log.warning(f"Modelo YOLO no encontrado en {model_path} — usando stub")
        return None
    try:
        session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
        log.info(f"✓ Modelo YOLO ONNX cargado desde {model_path}")
        return session
    except Exception as e:
        log.error(f"Error cargando modelo ONNX: {e}")
        return None


def _decodificador_vision():
    """packages/yolo/src/decodificar.py cargado como módulo propio (sin sys.path: evita choques con otros "src")."""
    global _mod_decodificar
    if _mod_decodificar is None:
        import importlib.util as _ilu_v
        ruta = ROOT / "packages" / "yolo" / "src" / "decodificar.py"
        spec = _ilu_v.spec_from_file_location("structai_vision_decodificar", ruta)
        _mod_decodificar = _ilu_v.module_from_spec(spec)
        spec.loader.exec_module(_mod_decodificar)
    return _mod_decodificar


_mod_decodificar = None


def _version_modelo_vision() -> str:
    """Versión que reporta /detect: sale de packages/yolo/model.json (lo escribe train_rfdetr.py) para no anunciar una
    arquitectura que no es la cargada. Sin model.json → 'onnx-sin-metadatos'."""
    import json as _json_v
    try:
        meta = _json_v.loads((ROOT / "packages" / "yolo" / "model.json").read_text(encoding="utf-8"))
        arq = str(meta.get("arquitectura", "onnx")).lower().replace(" ", "-")
        return f"{arq}-structai-{meta.get('fecha', 's-f')}"
    except (OSError, ValueError):
        return "onnx-sin-metadatos"


def _detect_onnx(img_bytes: bytes, session: "ort.InferenceSession") -> list[DeteccionElemento]:  # type: ignore[name-defined]
    """Inferencia real con el ONNX en packages/yolo/model.onnx (issue #217).

    El formato se detecta por las salidas del grafo: RF-DETR (dets + labels, Apache-2.0, sin NMS) o el YOLOv8/v11
    heredado (un tensor [1, 4+nc, N], con NMS). El pre/posproceso vive en packages/yolo/src/decodificar.py, con pruebas."""
    import numpy as np
    import cv2

    arr = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    cajas = _decodificador_vision().inferir(session, rgb, umbral=0.4, clase_fondo=-1)

    detecciones: list[DeteccionElemento] = []
    for x1, y1, x2, y2, conf, class_id in cajas:
        clase = (
            CLASES_MODELO[class_id]
            if class_id < len(CLASES_MODELO)
            else f"clase_{class_id}"
        )
        apu_id, apu_desc = CLASE_APU_MAP.get(clase, (None, CLASE_DESCRIPCION_SIN_APU.get(clase)))
        alerta, norma_ref = NOTAS_SEGURIDAD.get(clase, (None, None))

        detecciones.append(DeteccionElemento(
            clase=clase,
            confianza=round(conf, 3),
            bbox=[round(x1, 4), round(y1, 4), round(x2, 4), round(y2, 4)],
            apu_sugerido_id=apu_id,
            apu_descripcion=apu_desc,
            alerta_seguridad=alerta,
            norma_ref_seguridad=norma_ref,
        ))

    return sorted(detecciones, key=lambda d: d.confianza, reverse=True)


def _detect_stub(img_bytes: bytes) -> tuple[list[DeteccionElemento], int, int]:
    """Stub deterministico para desarrollo sin modelo ONNX."""
    import hashlib
    import struct

    # Dimensiones placeholder
    img_w, img_h = 640, 480

    # Genera detecciones pseudo-aleatorias basadas en hash de la imagen
    h = hashlib.md5(img_bytes).digest()
    seed = struct.unpack("<I", h[:4])[0]

    import random
    rng = random.Random(seed)

    n = rng.randint(1, 3)
    detecciones: list[DeteccionElemento] = []
    clases_muestra = CLASES_MODELO

    for i in range(n):
        clase = clases_muestra[i % len(clases_muestra)]
        conf = round(rng.uniform(0.62, 0.94), 3)
        x1 = round(rng.uniform(0.05, 0.4), 4)
        y1 = round(rng.uniform(0.05, 0.4), 4)
        x2 = round(min(x1 + rng.uniform(0.1, 0.35), 0.95), 4)
        y2 = round(min(y1 + rng.uniform(0.1, 0.35), 0.95), 4)
        apu_id, apu_desc = CLASE_APU_MAP.get(clase, (None, CLASE_DESCRIPCION_SIN_APU.get(clase)))
        alerta, norma_ref = NOTAS_SEGURIDAD.get(clase, (None, None))
        detecciones.append(DeteccionElemento(
            clase=clase, confianza=conf,
            bbox=[x1, y1, x2, y2],
            apu_sugerido_id=apu_id,
            apu_descripcion=apu_desc,
            alerta_seguridad=alerta,
            norma_ref_seguridad=norma_ref,
        ))

    return sorted(detecciones, key=lambda d: d.confianza, reverse=True), img_w, img_h


# ════════════════════════════════════════════════════════════════════════════════
# STARTUP
# ════════════════════════════════════════════════════════════════════════════════

def _prewarm_embeddings_blocking() -> None:
    # _embedding_model() es @lru_cache — la primera vez que se llama importa
    # sentence_transformers/torch desde cero, lo cual toma ~17s reales
    # dentro de un proceso que ya cargó FastAPI + Supabase + los 6 motores.
    # Sin precalentar, esa demora caía sobre la PRIMERA consulta real de un
    # usuario a /ask. Función síncrona a propósito: debe invocarse via
    # asyncio.to_thread() para no bloquear el event loop (ver startup()).
    t0 = time.perf_counter()
    try:
        from rag_multi_norma import embed_query
        embed_query("precalentamiento")
        log.info(f"✓ Modelo de embeddings precalentado en {time.perf_counter() - t0:.1f}s")
    except Exception as e:
        log.warning(f"✗ No se pudo precalentar el modelo de embeddings: {e}")


_EN_LAMBDA = bool(os.getenv("AWS_LAMBDA_FUNCTION_NAME"))
_INTERVALO_NOTICIAS_SEGUNDOS = 3 * 3600  # cada 3 horas -- suficiente para "en vivo"
# real sin golpear Google News RSS con una frecuencia que parezca abuso


_ultima_actualizacion_noticias = {"t": None}


@app.post("/events", include_in_schema=False)
@limiter.limit("12/minute")
def evento_programado(request: Request) -> dict:
    """Invocación programada (EventBridge cada 5 min, infra/aws/mantener_caliente.sh). Lambda Web Adapter entrega aquí
    todo evento que no es HTTP (AWS_LWA_PASS_THROUGH_PATH, por defecto /events).

    Mantiene caliente un contenedor: carga el modelo de embeddings, el índice RAG local y el enrutador contrastivo,
    que en un arranque en frío sumaban ~100 s DENTRO de la primera consulta de un usuario (2026-12-11; Groq tardaba 2 s).
    También actualiza las noticias, a lo sumo cada _INTERVALO_NOTICIAS_SEGUNDOS. Es idempotente y no devuelve datos:
    si alguien la llama por la URL pública, solo calienta (lo ya cargado cuesta milisegundos)."""
    t0 = time.perf_counter()
    estado: dict = {}
    if RAG_AVAILABLE:
        try:
            import rag_multi_norma as rag
            rag.embed_query("precalentamiento")
            estado["indice_local"] = rag._indice_local() is not None
            import motor_router_contrastivo
            motor_router_contrastivo.route_motores_contrastivo("precalentamiento")
            # El reordenador también: sin esto lo cargaba la primera pregunta de cada contenedor. La memoria no sube:
            # ese contenedor lo tendría cargado igual tras su primera consulta.
            rag._reranker_model().predict([("precalentamiento", "precalentamiento")])
            estado["modelos"] = True
        except Exception as e:  # el calentamiento nunca debe tumbar la función
            log.warning(f"Calentamiento incompleto: {e}")
            estado["modelos"] = False
    ultima = _ultima_actualizacion_noticias["t"]
    if NOTICIAS_AVAILABLE and (ultima is None or time.monotonic() - ultima >= _INTERVALO_NOTICIAS_SEGUNDOS):
        _ultima_actualizacion_noticias["t"] = time.monotonic()
        try:
            log.info(f"Noticias Colombia actualizadas: {noticias_colombia.actualizar_noticias(supabase_client)}")
            estado["noticias"] = True
        except Exception as e:
            log.warning(f"Actualización de noticias falló, se reintenta en el próximo intervalo: {e}")
            estado["noticias"] = False
    estado["segundos"] = round(time.perf_counter() - t0, 2)
    log.info(f"Evento programado: {estado}")
    return {"ok": True, **estado}


async def _ciclo_noticias():
    """Loop en background que actualiza noticias_relevantes cada
    _INTERVALO_NOTICIAS_SEGUNDOS. asyncio.create_task() en vez de un cron
    externo -- no agrega infraestructura nueva (nada de APScheduler ni un
    job separado en DigitalOcean), vive dentro del mismo proceso que ya
    está corriendo 24/7. httpx (síncrono) se corre en un hilo aparte vía
    asyncio.to_thread() para no bloquear el event loop mientras trae los
    9 feeds RSS."""
    while True:
        try:
            resumen = await asyncio.to_thread(noticias_colombia.actualizar_noticias, supabase_client)
            log.info(f"Noticias Colombia actualizadas: {resumen}")
        except Exception as e:
            log.warning(f"Ciclo de noticias falló, se reintenta en el próximo intervalo: {e}")
        await asyncio.sleep(_INTERVALO_NOTICIAS_SEGUNDOS)


# ════════════════════════════════════════════════════════════════════════════════
# ENDPOINTS
# ════════════════════════════════════════════════════════════════════════════════

# ── Health ────────────────────────────────────────────────────────────────────
# Distinción liveness/readiness: GET /health (sin parámetros) es barato y
# rápido — solo confirma que el proceso está vivo y qué módulos cargaron al
# arrancar (útil para un liveness probe que se llama cada pocos segundos).
# GET /health?deep=true hace chequeos ACTIVOS contra dependencias externas
# reales (Supabase, Groq, RAM) — más lento y con costo real (una consulta,
# una llamada al LLM), pensado para un readiness probe o un dashboard de
# monitoreo que se consulta con menor frecuencia, no en cada health check.

def _check_supabase_latencia() -> dict:
    """Ping real a Supabase (no solo '¿se importó el cliente?') — mide latencia."""
    if not RAG_AVAILABLE:
        return {"disponible": False, "error": "módulo RAG no cargado (revisar SUPABASE_URL/SUPABASE_SERVICE_KEY)"}
    t0 = time.perf_counter()
    try:
        supabase_client.table("motor_chunks").select("id").limit(1).execute()
        return {"disponible": True, "latencia_ms": round((time.perf_counter() - t0) * 1000, 1)}
    except Exception as e:
        log.error(f"Health check Supabase falló: {e}")
        return {"disponible": False, "error": str(e)}


def _check_llm_provider() -> dict:
    """
    Verifica que Groq responda, sin gastar una llamada de chat completo
    (cara/lenta): lista modelos, que es barato, con timeout corto explícito
    para que un LLM caído no cuelgue el propio health check.
    """
    if not RAG_AVAILABLE:
        return {"disponible": False, "error": "módulo RAG no cargado (revisar GROQ_API_KEY)"}
    t0 = time.perf_counter()
    try:
        groq_client.models.list(timeout=3.0)
        return {"disponible": True, "latencia_ms": round((time.perf_counter() - t0) * 1000, 1)}
    except Exception as e:
        log.error(f"Health check Groq falló: {e}")
        return {"disponible": False, "error": str(e)}


def _check_memoria() -> dict:
    """
    RAM del proceso, comparada contra el límite real de la instancia.

    Encontrado el 2026-08-01: tanto psutil.virtual_memory() como la lectura
    directa de /sys/fs/cgroup/memory.max reportan memoria del host
    compartido en DigitalOcean App Platform, no del contenedor real (el
    panel oficial de DO mostraba 58% de uso mientras esto marcaba 97%,
    verificado dos veces) — el runtime de contenedores de DO no expone el
    límite real por ninguna de las dos vías estándar. En vez de seguir
    adivinando rutas de cgroup sin poder verificarlas contra el contenedor
    real, se usa proceso_rss_mb (consistente y confiable en todas las
    mediciones) comparado contra RAM_INSTANCIA_MB, que el operador configura
    a mano con el tamaño real del plan (ej. 4096 para el límite de --memory
    configurado en el servicio, visible en el panel de Cloud Run). Sin esa
    env var, no se afirma "critico" — mejor no dar una señal que reportar
    una falsa otra vez.
    """
    try:
        import psutil
        proceso = psutil.Process(os.getpid())
        proceso_rss_mb = round(proceso.memory_info().rss / (1024 * 1024), 1)

        limite_mb = os.getenv("RAM_INSTANCIA_MB")
        if limite_mb:
            limite_mb = float(limite_mb)
            pct_usado = round(proceso_rss_mb / limite_mb * 100, 1)
            critico = pct_usado > 85
        else:
            pct_usado = None
            critico = False

        return {
            "proceso_rss_mb": proceso_rss_mb,
            "ram_instancia_mb": limite_mb,
            "pct_usado": pct_usado,
            "critico": critico,
        }
    except Exception as e:
        return {"error": str(e)}


# ── Versionado /v1 ────────────────────────────────────────────────────────────
# Cada endpoint queda registrado dos veces: en su ruta original (sin prefijo,
# la que ya usa apps/web hoy — nunca se toca, cero riesgo de romper el
# frontend actual) y en /v1/<misma-ruta> (para el día en que haya que romper
# un contrato y necesitemos poder mover clientes nuevos a /v1 mientras /v2
# se estabiliza, sin tumbar a nadie que siga en la ruta vieja). Apilar varios
# decoradores @app.X(...) sobre la misma función es el mismo patrón que ya
# usaba /health con GET+HEAD — FastAPI registra rutas adicionales apuntando
# al mismo handler, no crea una copia ni cambia el comportamiento.
# Gap real de DDoS encontrado en la auditoría de seguridad del 2026-08-26:
# este endpoint es público sin auth (correcto, lo necesita cualquier monitor
# externo) pero no tenía rate limit -- ?deep=true dispara llamadas EXTERNAS
# reales (Groq models.list(), latencia de Supabase), así que sin límite
# alguien podía forzar al servidor a hacer llamadas salientes repetidas en
# loop. 20/minuto es generoso de sobra para monitoreo real (UptimeRobot
# pinguea cada 1-5 min) pero cierra el abuso.
@app.get("/health", tags=["Sistema"])
@app.head("/health", tags=["Sistema"])
@app.get("/v1/health", tags=["Sistema"])
@app.head("/v1/health", tags=["Sistema"])
@limiter.limit("20/minute")
def health(request: Request, deep: bool = False):
    """
    Health check con estado de cada módulo.

    - `?deep=true` agrega chequeos activos: latencia real de Supabase,
      disponibilidad del proveedor LLM (Groq) y uso de RAM. Úsalo para
      monitoreo/alertas, no como liveness probe de alta frecuencia — cada
      llamada con deep=true golpea servicios externos de verdad.
    - También responde HEAD (no solo GET): UptimeRobot y la mayoría de
      monitores HTTP usan HEAD por defecto, no GET — encontrado el
      2026-08-01, causaba 405 en cada chequeo y 4 "incidentes" falsos en
      24h (37.8% uptime reportado, sitio real nunca estuvo caído).
    """
    modulos = {
        "rag_multi_norma":   RAG_AVAILABLE,
        "motor_apu":         APU_AVAILABLE,
        "motor_deformacion": DEFORM_AVAILABLE,
        "motor_aquai":       AQUAI_AVAILABLE,
        "motor_geopot":      GEOPOT_AVAILABLE,
        "motor_vulnerabilidad_vivienda": VULNERABILIDAD_VIVIENDA_AVAILABLE,
        "motor_vias":        VIAS_AVAILABLE,
        "motor_gerencia":    GERENCIA_AVAILABLE,
        "motor_estructural": ESTRUCTURAL_AVAILABLE,
        "yolo_onnx":         _onnx_session is not None,
        "yolo_deps":         YOLO_DEPS,
    }

    resultado = {
        "status": "ok",
        "version": API_VERSION,
        "modulos": modulos,
        "motores": _versiones_motores(),
        "apu_count": len(CATALOGO_APU) if APU_AVAILABLE else 0,
    }

    if not deep:
        return resultado

    supabase_check = _check_supabase_latencia()
    llm_check = _check_llm_provider()
    memoria_check = _check_memoria()
    uso_groq = _uso_groq_hoy_fn() if RAG_AVAILABLE else {"error": "rag_multi_norma no disponible"}
    # Costo real del respaldo pago -- agregado junto con el tracker en
    # rag_multi_norma.py (idea 2 del roadmap de costos, 2026-09-16). Antes
    # de esto no había ninguna forma de ver, en vivo, cuánto costaba el día
    # sin ir a buscarlo al dashboard de OpenAI.
    uso_openai = _uso_openai_hoy_fn() if RAG_AVAILABLE else {"error": "rag_multi_norma no disponible"}
    uso_cache = _uso_cache_hoy_fn() if RAG_AVAILABLE else {"error": "rag_multi_norma no disponible"}

    resultado["dependencias"] = {
        "supabase": supabase_check,
        "llm_groq": llm_check,
        "memoria": memoria_check,
        "uso_groq_hoy": uso_groq,
        "uso_openai_hoy": uso_openai,
        # #255: llamadas, tokens y costo por proveedor, con el tope diario.
        "uso_llm_hoy": _uso_llm_hoy_fn() if RAG_AVAILABLE else {"error": "rag_multi_norma no disponible"},
        "uso_cache_hoy": uso_cache,
        # Búsqueda híbrida en memoria (2026-11-16): fecha y tamaño de la instantánea que viaja en la imagen.
        "indice_rag_local": _estado_indice_local_fn() if RAG_AVAILABLE else {"error": "rag_multi_norma no disponible"},
    }

    # "degraded" si algo activo falló pero el proceso sigue vivo y sirviendo;
    # nunca se retorna 5xx aquí — un monitor necesita poder leer el detalle
    # de QUÉ falló, no solo recibir un error genérico.
    fallas = not supabase_check.get("disponible", True) or not llm_check.get("disponible", True)
    if fallas or memoria_check.get("critico"):
        resultado["status"] = "degraded"

    return resultado


# ── /data-status — escala real de datos, público a propósito ────────────────
# Sin auth (Depends(get_current_user)) DELIBERADAMENTE: es para que cualquiera
# (inversor, socio, institución) pueda verificar la escala real del proyecto
# sin pedir acceso — issue #3 (auditoría externa de visibilidad, 2026-08-20).
# Todos los conteos son consultas en vivo contra Supabase (count="exact"),
# nunca cifras hardcodeadas en el código — si un corpus crece o se corrige,
# esto refleja el cambio de inmediato sin necesitar deploy.

def _contar_filas(tabla: str) -> Optional[int]:
    try:
        r = supabase_client.table(tabla).select("id", count="exact").limit(1).execute()
        return r.count
    except Exception as e:
        log.warning(f"/data-status: no se pudo contar '{tabla}': {e}")
        return None


def _ultima_fila(tabla: str) -> Optional[str]:
    try:
        r = (
            supabase_client.table(tabla)
            .select("created_at")
            .order("created_at", desc=True)
            .limit(1)
            .execute()
        )
        return r.data[0]["created_at"] if r.data else None
    except Exception as e:
        log.warning(f"/data-status: no se pudo leer última fecha de '{tabla}': {e}")
        return None


# Mismo gap real que /health: público sin auth a propósito (issue #3), pero
# sin rate limit dispara 8 COUNT + 3 "última fila" contra Supabase EN CADA
# llamada -- vector de amplificación real, no solo hipotético (auditoría
# 2026-08-26).
@app.get("/data-status", tags=["Sistema"])
@app.get("/v1/data-status", tags=["Sistema"])
@limiter.limit("20/minute")
def data_status(request: Request):
    """
    Estado real y verificable de los datos cargados en StructAI — público,
    sin autenticación a propósito, para demostrar escala sin requerir login.

    No reemplaza /health (eso es salud técnica del servicio); esto es
    "cuántos datos normativos/de precios hay realmente cargados y cuándo se
    actualizaron por última vez", pensado para inversores/socios/instituciones.
    """
    if not RAG_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Módulo de datos no disponible. Verificar SUPABASE_URL/SUPABASE_SERVICE_KEY.",
        )

    corpus_normativo = {
        "nsr10_chunks": {
            "descripcion": "NSR-10 — Reglamento colombiano de construcción sismo resistente",
            "chunks": _contar_filas("nsr10_chunks"),
            "ultima_actualizacion": _ultima_fila("nsr10_chunks"),
        },
        "ntc_chunks": {
            "descripcion": "NTC (ICONTEC) + SGSST (Decreto 1072, Ley 1562, Res. 0312)",
            "chunks": _contar_filas("ntc_chunks"),
            "ultima_actualizacion": _ultima_fila("ntc_chunks"),
        },
        "motor_chunks": {
            "descripcion": "Corpus propio por motor: AquAI/RAS (Res. 0330 de 2017), GeoPot, Vías/INVIAS, Gerencia",
            "chunks": _contar_filas("motor_chunks"),
            "ultima_actualizacion": _ultima_fila("motor_chunks"),
        },
    }

    base_de_precios = {
        "apu_precios_referencia": {
            "descripcion": "Actividades de construcción con precio de referencia",
            "filas": _contar_filas("apu_precios_referencia"),
        },
        "apu_insumos_referencia": {
            "descripcion": "Insumos (material/mano de obra/equipo) desglosados por actividad",
            "filas": _contar_filas("apu_insumos_referencia"),
        },
        "apu_proveedores_catalogo": {
            "descripcion": "SKU con precio verificado de proveedores locales (Atlántico)",
            "filas": _contar_filas("apu_proveedores_catalogo"),
        },
        "apu_proveedores_nacional": {
            "descripcion": "Proveedores mipyme reales a nivel nacional (IAD MIPYMES, Colombia Compra Eficiente)",
            "filas": _contar_filas("apu_proveedores_nacional"),
        },
        "apu_precios_nacional_detalle": {
            "descripcion": "Precios individuales por proveedor nacional (permite comparar, no solo mediana)",
            "filas": _contar_filas("apu_precios_nacional_detalle"),
        },
    }

    motores_activos = [
        nombre
        for nombre, disponible in {
            "apu": APU_AVAILABLE,
            "deformacion": DEFORM_AVAILABLE,
            "aquai": AQUAI_AVAILABLE,
            "geopot": GEOPOT_AVAILABLE,
            "vulnerabilidad_vivienda": VULNERABILIDAD_VIVIENDA_AVAILABLE,
            "vias": VIAS_AVAILABLE,
            "gerencia": GERENCIA_AVAILABLE,
            "estructural": ESTRUCTURAL_AVAILABLE,
        }.items()
        if disponible
    ]

    return {
        "fuente": "conteos en vivo contra Supabase — no son cifras fijas en el código",
        "corpus_normativo": corpus_normativo,
        "base_de_precios": base_de_precios,
        "motores_activos": motores_activos,
        "regiones_cubiertas": {
            "detallado": ["Atlántico"],
            "referencia_nacional": ["Colombia (vía IAD MIPYMES / Colombia Compra Eficiente)"],
        },
        "roadmap": "https://github.com/wilmerjoseperezorozco-dev/structai/milestone/1",
    }


# ── /ask — RAG Multi-Norma ───────────────────────────────────────────────────

# Cachea la respuesta COMPLETA de rag_ask() (texto + fuentes + normas
# citadas), no solo el texto — así una pregunta repetida se salta embedding
# + búsqueda híbrida en Supabase + la llamada real a Groq/OpenAI por
# completo, no solo el último paso. TTL de 6h: el contenido normativo que
# respalda la respuesta cambia poco (se actualiza a mano vía scripts de
# ingesta), y esto además reduce consumo real de tokens de Groq — ver
# hallazgo de cuota diaria agotándose con uso real.
_cache_ask = TTLCache(ttl_seconds=6 * 3600, max_size=1000)


def _clave_cache_ask(pregunta: str, norma_hint: Optional[str], top_k: int) -> str:
    # JSON y no un separador: «x|y» + «z» y «x» + «y|z» daban la misma clave (#999)
    return json.dumps([clave_pregunta(pregunta), (norma_hint or "").strip().lower(), top_k], ensure_ascii=False)


@app.post("/ask", response_model=AskResponse, tags=["Normativa"])
@app.post("/v1/ask", response_model=AskResponse, tags=["Normativa"])
@limiter.limit("10/minute")
def ask_norma(request: Request, req: AskRequest):
    """
    Consulta RAG multi-norma.

    Detecta automáticamente qué NTC/NSR-10/Res. aplica a la pregunta,
    busca los chunks relevantes en Supabase (pgvector + BM25 híbrido, embeddings
    locales) y sintetiza la respuesta con Groq (llama-3.3-70b-versatile) citando
    las fuentes — respuestas en 1-3 segundos.

    Ejemplo:
        {"pregunta": "¿Qué resistencia mínima necesito para columnas sísmicas?"}
    """
    user = get_current_user(request)
    reservado = verificar_limite_chat_mes(user.id)

    if not RAG_AVAILABLE:
        _devolver_cupo(reservado, user.id, "chat")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Módulo RAG no disponible. Verificar SUPABASE_URL/SUPABASE_SERVICE_KEY y GROQ_API_KEY."
        )

    clave_cache = _clave_cache_ask(req.pregunta, req.norma_hint, req.top_k)
    result = _cache_ask.get(clave_cache)
    cache_hit = result is not None

    if cache_hit:
        log.info("Consulta /ask (cache hit)", extra={"user_id": user.id, "endpoint": "/ask"})
        latencia = 0
    else:
        log.info("Consulta /ask", extra={"user_id": user.id, "endpoint": "/ask"})
        t0 = time.perf_counter()
        try:
            result = rag_ask(
                question=req.pregunta,
                norma_hint=req.norma_hint,
                top_k=req.top_k,
            )
        except RespuestaIAIndisponibleError as e:
            log.error(f"IA no disponible (Groq + respaldo OpenAI): {e}", extra={"user_id": user.id, "endpoint": "/ask"})
            _devolver_cupo(reservado, user.id, "chat")
            raise HTTPException(status_code=503, detail="Servicio de IA saturado temporalmente. Intenta de nuevo en unos minutos.")
        except Exception as e:
            log.error(f"Error RAG: {e}", exc_info=True, extra={"user_id": user.id, "endpoint": "/ask"})
            _devolver_cupo(reservado, user.id, "chat")
            raise HTTPException(status_code=500, detail="Error interno al responder la consulta. Ya quedó registrado; intenta de nuevo.")

        latencia = int((time.perf_counter() - t0) * 1000)
        _cache_ask.set(clave_cache, result)

    fuentes = [FuenteChunk.de_resultado(f) for f in result.get("fuentes", [])]

    consulta_id = registrar_consulta(
        user.id, req.pregunta, result.get("respuesta", ""),
        normas_citadas=result.get("normas_citadas", []),
        normas_detectadas=result.get("normas_detectadas_router", []),
        chunks_usados=result.get("chunks_usados", 0), latencia_ms=latencia, norma_hint=req.norma_hint,
    )

    return AskResponse(
        respuesta=result.get("respuesta", ""),
        normas_citadas=result.get("normas_citadas", []),
        normas_detectadas_router=result.get("normas_detectadas_router", []),
        fuentes=fuentes,
        chunks_usados=result.get("chunks_usados", 0),
        latencia_ms=latencia,
        # /ask es SIEMPRE normativa_general -- el aviso aplica al 100% de
        # sus respuestas, garantizado aquí, no depende de que el LLM lo
        # mencione (issue #18).
        aviso_responsabilidad=AVISO_RESPONSABILIDAD_PROFESIONAL,
        consulta_id=consulta_id,
    )


# ── /consultar — Agente delegador multi-dominio ──────────────────────────────

_cache_consultar = TTLCache(ttl_seconds=6 * 3600, max_size=1000)


@app.post("/consultar", response_model=ConsultarResponse, tags=["Normativa"], operation_id="consultar")
@app.post("/v1/consultar", response_model=ConsultarResponse, tags=["Normativa"])
@limiter.limit("10/minute")
def consultar_delegado(request: Request, req: ConsultarRequest):
    """
    Punto de entrada único para preguntas de cualquier dominio de ingeniería.

    Detecta si la pregunta pertenece al corpus de un motor específico
    (AquAI, GeoPot, motor-vías, motor-gerencia, precios) o a la norma de
    otro país (E.030 — Perú, NEC-SE-DS — Ecuador, ver
    rag_multi_norma.MOTOR_KEYWORD_MAP) y busca ahí; si no, cae al RAG
    normativo general (NSR-10/NTC/seguridad industrial), el mismo que usa
    /ask.

    Ejemplo:
        {"pregunta": "¿Qué coeficiente C de Hazen-Williams uso para tubería PVC?"}
    """
    user = get_current_user(request)
    reservado = verificar_limite_chat_mes(user.id)

    if not RAG_AVAILABLE:
        _devolver_cupo(reservado, user.id, "chat")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Módulo RAG no disponible. Verificar SUPABASE_URL/SUPABASE_SERVICE_KEY y GROQ_API_KEY."
        )

    clave_cache = _clave_cache_ask(req.pregunta, None, req.top_k)
    result = _cache_consultar.get(clave_cache)
    cache_hit = result is not None

    if cache_hit:
        log.info("Consulta /consultar (cache hit)", extra={"user_id": user.id, "endpoint": "/consultar"})
        latencia = 0
    else:
        log.info("Consulta /consultar", extra={"user_id": user.id, "endpoint": "/consultar"})
        t0 = time.perf_counter()
        try:
            result = ask_delegado(question=req.pregunta, top_k=req.top_k)
        except RespuestaIAIndisponibleError as e:
            log.error(f"IA no disponible (Groq + respaldo OpenAI): {e}", extra={"user_id": user.id, "endpoint": "/consultar"})
            _devolver_cupo(reservado, user.id, "chat")
            raise HTTPException(status_code=503, detail="Servicio de IA saturado temporalmente. Intenta de nuevo en unos minutos.")
        except Exception as e:
            log.error(f"Error en agente delegador: {e}", exc_info=True, extra={"user_id": user.id, "endpoint": "/consultar"})
            _devolver_cupo(reservado, user.id, "chat")
            raise HTTPException(status_code=500, detail="Error interno al responder la consulta. Ya quedó registrado; intenta de nuevo.")

        latencia = int((time.perf_counter() - t0) * 1000)
        _cache_consultar.set(clave_cache, result)

    fuentes = [FuenteChunk.de_resultado(f) for f in result.get("fuentes", [])]

    consulta_id = registrar_consulta(
        user.id, req.pregunta, result.get("respuesta", ""),
        normas_citadas=result.get("normas_citadas", []),
        chunks_usados=result.get("chunks_usados", 0), latencia_ms=latencia,
        dominio_enrutado=result.get("dominio"),
        metodo_enrutamiento=result.get("metodo_enrutamiento"),
        score_enrutamiento=result.get("score_enrutamiento"),
    )

    return ConsultarResponse(
        dominio=result.get("dominio", ""),
        dominio_label=result.get("dominio_label", ""),
        respuesta=result.get("respuesta", ""),
        normas_citadas=result.get("normas_citadas", []),
        fuentes=fuentes,
        chunks_usados=result.get("chunks_usados", 0),
        latencia_ms=latencia,
        # Determinístico por dominio (issue #18) -- None para apu_precios/
        # gerencia, el aviso fijo para normativa_general/geopot/aquai/vias.
        aviso_responsabilidad=aviso_responsabilidad_para_dominio(result.get("dominio", "")),
        consulta_id=consulta_id,
    )


# ── /consultas/{id}/feedback — 👍/👎 sobre una respuesta puntual (idea 7) ────
# MVP deliberado, mismo criterio que /admin/usuarios: solo el botón +
# almacenamiento reales, sin panel de frontend elaborado todavía -- el
# dashboard agregado vive en /admin/feedback más abajo (solo lectura).

class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    util: bool
    comentario: Optional[str] = Field(None, max_length=1000)


@app.post("/consultas/{consulta_id}/feedback", tags=["Normativa"])
@app.post("/v1/consultas/{consulta_id}/feedback", tags=["Normativa"])
def registrar_feedback(request: Request, consulta_id: str, req: FeedbackRequest):
    """Guarda 👍/👎 (+ comentario opcional) sobre una respuesta ya dada,
    identificada por el `consulta_id` que /ask o /consultar devolvieron.
    RLS (consultas_update_own) ya exige auth.uid() = user_id -- el filtro
    explícito de abajo es además defensa en profundidad, no solo RLS."""
    user = get_current_user(request)
    if _uso_sb is None:
        raise HTTPException(status_code=503, detail="Cliente de Supabase no disponible")
    try:
        res = _uso_sb.table("consultas_history").update({
            "feedback_util": req.util,
            "feedback_comentario": req.comentario,
        }).eq("id", consulta_id).eq("user_id", user.id).execute()
    except Exception as e:
        log.warning(f"No se pudo registrar feedback en consultas_history: {e}")
        raise HTTPException(status_code=503, detail="No se pudo guardar el feedback, intenta de nuevo")

    if not res.data:
        # No existe esa fila, o no pertenece a este usuario -- RLS ya lo
        # filtró en silencio (0 filas afectadas, no un error), el 404 acá
        # es para que el frontend sepa que no se guardó nada.
        raise HTTPException(status_code=404, detail="Consulta no encontrada")
    return {"ok": True, "consulta_id": consulta_id}


# ── /voz — dictado ───────────────────────────────────────────────────────────

@app.post("/voz/transcribir", response_model=voz.Transcripcion, tags=["Voz"], summary="Convierte una nota de voz en texto")
@app.post("/v1/voz/transcribir", response_model=voz.Transcripcion, tags=["Voz"], summary="Convierte una nota de voz en texto")
@limiter.limit("6/minute")
async def transcribir_voz(
    request: Request,
    audio: UploadFile = File(..., description="Nota de voz WebM, Ogg, MP4 o WAV, de hasta 4 MB"),
) -> voz.Transcripcion:
    """Transcribe en español con Whisper (Groq). El audio no se guarda en StructAI. El texto puede traer números mal oídos."""
    user = get_current_user(request)
    if not RAG_AVAILABLE:
        raise HTTPException(503, "El dictado no está disponible ahora. Escribe la nota a mano.")
    datos = await audio.read(voz.MAX_BYTES + 1)
    if len(datos) > voz.MAX_BYTES:
        raise HTTPException(413, "La nota de voz es muy larga. Graba hasta 3 minutos por nota.")
    ext = voz.extension(datos)
    if ext is None:
        raise HTTPException(422, "El archivo no es una nota de voz en WebM, Ogg, MP4 o WAV.")
    try:
        otorgado = await run_in_threadpool(_reservar_cupo_estricto, user.id, "voz", 1)
    except CupoNoVerificable as e:
        log.warning(f"Dictado en pausa: no se pudo verificar el cupo: {e}")
        raise HTTPException(503, "El dictado no está disponible ahora. Escribe la nota a mano.")
    if otorgado == 0:
        limites = LIMITES_MES["voz"]
        raise HTTPException(402, f"Ya usaste las notas de voz de tu plan este mes (Gratis: {limites['free']}; Pro: {limites['pro']}). "
                                 "Puedes seguir escribiendo a mano.")
    try:
        return await run_in_threadpool(voz.transcribir, groq_client, datos, ext)
    except voz.SinVoz:
        raise HTTPException(422, "No se oyó ninguna voz. Acerca el micrófono y graba otra vez.")
    except Exception as e:
        # Solo el tipo: el mensaje del proveedor podría traer parte de lo dictado.
        log.warning(f"Falló la transcripción: {type(e).__name__}")
        await run_in_threadpool(_devolver_cupo, otorgado == 1, user.id, "voz")
        raise HTTPException(503, "No se pudo convertir la nota en texto. Inténtalo en unos minutos o escríbela a mano.")


# ── /detect — YOLO Detección Estructural ─────────────────────────────────────

@app.post("/detect", response_model=DetectResponse, tags=["Detección"])
@app.post("/v1/detect", response_model=DetectResponse, tags=["Detección"])
@limiter.limit("10/minute")
async def detect_structural(
    request: Request,
    image: UploadFile = File(..., description="Foto JPG/PNG del elemento estructural"),
):
    """
    Detecta elementos estructurales en obra a partir de una foto: acero de
    refuerzo, viga, columna, muro, formaleta, tubería, trabajador (7 clases,
    ver CLASES_MODELO). Cuando aplica, sugiere el APU de costo correspondiente
    (`apu_sugerido_id`) y/o un recordatorio de seguridad con referencia
    normativa (`alerta_seguridad`, `norma_ref_seguridad`) — el recordatorio
    es una verificación sugerida, no una afirmación de cumplimiento (el
    modelo detecta presencia del elemento, no si cumple la norma).

    Usa el ONNX de packages/yolo/model.onnx (RF-DETR; YOLO heredado aún se lee) cuando el modelo está
    disponible; retorna stub determinístico si aún no se ha entrenado (ver
    packages/yolo/README.md).

    El campo `modo` indica si la respuesta es real (`onnx`) o stub (`stub`)
    — nunca se presenta un stub como si fuera una detección real.
    """
    user = get_current_user(request)
    log.info("Consulta /detect", extra={"user_id": user.id, "endpoint": "/detect"})

    # Validar tipo
    content_type = image.content_type or ""
    if not content_type.startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Se esperaba imagen (image/*), recibido: {content_type}"
        )

    img_bytes = await image.read()
    if len(img_bytes) > 20 * 1024 * 1024:  # 20 MB límite
        raise HTTPException(status_code=413, detail="Imagen demasiado grande (máx 20 MB)")

    t0 = time.perf_counter()

    # run_in_threadpool: la inferencia ONNX (y el stub, aunque es liviano) es
    # trabajo CPU-bound síncrono. Este endpoint es `async def` (necesario
    # para `await image.read()`), así que sin esto el event loop entero
    # queda bloqueado mientras procesa la imagen — no solo esta petición,
    # TODAS las peticiones concurrentes a la API (RAG, APU, health...).
    if _onnx_session is not None:
        try:
            detecciones = await run_in_threadpool(_detect_onnx, img_bytes, _onnx_session)
            import numpy as np, cv2
            arr = np.frombuffer(img_bytes, np.uint8)
            img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            img_h, img_w = img.shape[:2]
            modo = "onnx"
        except Exception as e:
            if "MAX_IMAGE_PIXELS" in str(e):
                raise HTTPException(status_code=422, detail="La imagen tiene demasiados píxeles (máx. 100 megapíxeles).")
            log.error(f"Error inferencia ONNX: {e}", exc_info=True)
            detecciones, img_w, img_h = await run_in_threadpool(_detect_stub, img_bytes)
            modo = "stub_fallback"
    else:
        detecciones, img_w, img_h = await run_in_threadpool(_detect_stub, img_bytes)
        modo = "stub"

    latencia = int((time.perf_counter() - t0) * 1000)

    return DetectResponse(
        elementos_detectados=detecciones,
        imagen_ancho=img_w,
        imagen_alto=img_h,
        modelo_version=_version_modelo_vision() if modo == "onnx" else "stub-v1",
        latencia_ms=latencia,
        modo=modo,
    )


# ── /deform — Motor Deformación (clasificación → análisis estructural) ────────

def _redondeo_finito(x: Optional[float], escala: float = 1.0) -> Optional[float]:
    """None si no se calculó o no es finito: −1 parecía un factor de seguridad y un β reales (#879)."""
    return round(x / escala, 3) if x is not None and math.isfinite(x) else None


@app.post("/deform", response_model=DeformResponse, tags=["Deformación"])
@app.post("/v1/deform", response_model=DeformResponse, tags=["Deformación"])
@limiter.limit("20/minute")
def deform_analyze(request: Request, req: DeformRequest):
    """
    Cierra el pipeline clasificación→deformación: toma la `clase` que
    devolvió /detect (columna, viga, placa_aligerada, muro_bloque_15,
    muro_bloque_10, muro_concreto) y las cargas indicadas, arma un elemento
    estructural con dimensiones típicas de catálogo y calcula deflexión,
    esfuerzo de flexión/cortante o carga crítica de pandeo (según el tipo),
    con simulación Monte Carlo (N=5000) para acotar el margen de error real
    en vez de reportar un único número "exacto".
    """
    user = get_current_user(request)
    log.info("Consulta /deform", extra={"user_id": user.id, "endpoint": "/deform"})

    if not DEFORM_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Módulo motor-deformacion no disponible."
        )

    TipoCarga = motor_deformacion.TipoCarga
    CargaAplicada = motor_deformacion.CargaAplicada

    try:
        cargas = [
            CargaAplicada(
                tipo=TipoCarga.PUNTUAL if c.tipo == "puntual" else TipoCarga.DISTRIBUIDA_UNIFORME,
                magnitud=c.magnitud, posicion=c.posicion, cov_carga=c.cov_carga, descripcion=c.descripcion,
                grupo_correlacion=c.grupo_correlacion,
            )
            for c in req.cargas
        ]
        resultado, resultados_contrato = _deform_con_contrato(
            req.clase, cargas, longitud=req.longitud, run_montecarlo=req.run_montecarlo,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        log.error(f"Error en análisis de deformación ({req.clase}): {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error interno al calcular. Ya quedó registrado; intenta de nuevo.")

    if resultado is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"La clase '{req.clase}' no corresponde a un elemento analizable por deformación. "
                   f"Válidas: columna, viga, placa_aligerada, muro_bloque_15, muro_bloque_10, muro_concreto"
        )

    return DeformResponse(
        elemento_id=resultado.elemento_id,
        tipo_analisis=resultado.tipo_analisis,
        deflexion_max_mm=round(resultado.deflexion_max * 1000, 3),
        deflexion_admisible_mm=round(resultado.deflexion_admisible * 1000, 3),
        cumple_deflexion=resultado.cumple_deflexion,
        momento_max_Nm=round(resultado.momento_max, 1),
        cortante_max_N=round(resultado.cortante_max, 1),
        esfuerzo_flexion_max_MPa=round(resultado.esfuerzo_flexion_max / 1e6, 3),
        esfuerzo_cortante_max_MPa=round(resultado.esfuerzo_cortante_max / 1e6, 3),
        factor_seguridad=_redondeo_finito(resultado.factor_seguridad),
        cumple_esfuerzo=resultado.cumple_esfuerzo,
        carga_critica_pandeo_kN=round(resultado.carga_critica_pandeo / 1e3, 2) if resultado.carga_critica_pandeo else None,
        esfuerzo_p05_MPa=_redondeo_finito(resultado.esfuerzo_p05, 1e6),
        esfuerzo_p95_MPa=_redondeo_finito(resultado.esfuerzo_p95, 1e6),
        indice_confiabilidad=_redondeo_finito(resultado.indice_confiabilidad),
        probabilidad_falla=resultado.probabilidad_falla,
        indice_confiabilidad_deflexion=_redondeo_finito(resultado.indice_confiabilidad_deflexion),
        probabilidad_falla_deflexion=resultado.probabilidad_falla_deflexion,
        notas=resultado.notas,
        resultados=resultados_contrato,
    )


# ── /apu/list — Catálogo APU ──────────────────────────────────────────────────

# listar_actividades() recorre el catálogo completo (29 ítems) y recalcula
# cada uno (incluye Monte Carlo para el IC90) en cada llamada — el catálogo
# es un dict estático en Python, no cambia entre deploys, así que cachearlo
# 1h evita recomputar lo mismo en cada carga del panel de APU sin arriesgar
# servir datos desactualizados por mucho tiempo si algún día sí cambia.
_cache_apu_list = TTLCache(ttl_seconds=3600, max_size=1)


@app.get("/apu/list", response_model=list[APUItem], tags=["APU"])
@app.get("/v1/apu/list", response_model=list[APUItem], tags=["APU"])
def apu_list():
    """
    Lista todos los APUs disponibles en el catálogo de precios StructAI 2026 Barranquilla.

    Incluye precio unitario, IC90 Monte Carlo e incertidumbre porcentual.
    """
    if not APU_AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Módulo motor-apu no disponible."
        )

    cacheado = _cache_apu_list.get("catalogo")
    if cacheado is not None:
        return cacheado

    try:
        items = listar_actividades()
    except Exception as e:
        log.error(f"Error listando APUs: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Error interno al calcular. Ya quedó registrado; intenta de nuevo.")

    resultado = [APUItem(**item) for item in items]
    _cache_apu_list.set("catalogo", resultado)
    return resultado


# ── /apu/calculate — Calcular APU específico ─────────────────────────────────

@app.post("/apu/calculate", response_model=APUDesglose, tags=["APU"])
@app.post("/v1/apu/calculate", response_model=APUDesglose, tags=["APU"])
@limiter.limit("20/minute")
def apu_calculate(
    request: Request,
    actividad_id: str = Form(..., description="ID de la actividad APU, ej: C.COL.40X30"),
    cantidad: float = Form(1.0, ge=0.01, allow_inf_nan=False, description="Cantidad de unidades a calcular"),
    proyecto_nombre: Optional[str] = Form(None, description="Nombre opcional del proyecto para agrupar en /proyectos"),
):
    """
    Calcula el APU completo con desglose Mat + MO + Equipo + AIU.

    Incluye simulación Monte Carlo (N=5000) para IC90 de incertidumbre.
    El campo `uuid_trazabilidad` permite rastrear este cálculo específico
    en el reporte PDF final.

    IDs disponibles: C.COL.40X30, C.COL.M3, C.VIG.30X40, C.ACE.G60,
    C.ZAP.120, C.PLA.ALIG, C.MUR.10, D.MUR.BLQ15, D.MUR.BLQ10,
    H.EXC.MAN, H.EXC.MAQ, SEG.CER.01, SEG.VAL.PMT
    """
    user = get_current_user(request)
    verificar_limite_proyectos(user.id, proyecto_nombre)
    reservado = verificar_limite_apu_mes(user.id)

    if not APU_AVAILABLE:
        _devolver_cupo(reservado, user.id, "apu")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Módulo motor-apu no disponible."
        )

    log.info("Consulta /apu/calculate", extra={"user_id": user.id, "endpoint": "/apu/calculate", "actividad_id": actividad_id})
    result = get_apu(actividad_id)
    if result is None:
        _devolver_cupo(reservado, user.id, "apu")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"APU '{actividad_id}' no encontrado. Use GET /apu/list para ver disponibles."
        )

    try:
        import datetime
        desglose = APUDesglose(
            actividad_id=actividad_id,
            descripcion=result.descripcion,
            unidad=result.unidad.value,
            capitulo=result.capitulo,
            costo_materiales=round(result.costo_materiales * cantidad, 2),
            costo_mano_obra=round(result.costo_mano_obra * cantidad, 2),
            costo_equipo=round(result.costo_equipo * cantidad, 2),
            costo_directo=round(result.costo_directo * cantidad, 2),
            aiu=round(result.aiu_total * cantidad, 2),
            precio_unitario=round(result.precio_unitario, 2),
            pu_p05=round(result.pu_p05, 2),
            pu_p95=round(result.pu_p95, 2),
            pu_std=round(result.pu_std, 2),
            norma_ref=result.norma_ref,
            uuid_trazabilidad=result.uuid_trazabilidad,
            timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
            resultados=_apu_con_contrato(result, cantidad),
        )
    except Exception as e:
        log.error(f"Error calculando APU {actividad_id}: {e}", exc_info=True, extra={"user_id": user.id, "endpoint": "/apu/calculate"})
        _devolver_cupo(reservado, user.id, "apu")
        raise HTTPException(status_code=500, detail="Error interno al calcular. Ya quedó registrado; intenta de nuevo.")

    registrar_apu_calculo(user.id, actividad_id, cantidad, desglose, proyecto_nombre)
    return desglose


# ── /apu/calculate-dinamico — Cantidades desde geometría real (no catálogo) ──

@app.post("/apu/calculate-dinamico", response_model=APUDesglose, tags=["APU"])
@app.post("/v1/apu/calculate-dinamico", response_model=APUDesglose, tags=["APU"])
@limiter.limit("20/minute")
def apu_calculate_dinamico(request: Request, body: APUCantidadesRequest):
    """
    Calcula el APU de una columna o viga de concreto reforzado a partir de
    su geometría real (base, altura, longitud, refuerzo) en vez de un
    tamaño fijo de catálogo — las cantidades de concreto, acero y
    formaleta se calculan con fórmulas geométricas para ESTA sección
    específica.

    No diseña el refuerzo: el número de barras y el espaciamiento de
    estribos ya deben venir definidos (de un diseño estructural propio
    o de /deform). Si se omiten, el cálculo solo incluye concreto y
    formaleta.
    """
    user = get_current_user(request)
    verificar_limite_proyectos(user.id, body.proyecto_nombre)
    reservado = verificar_limite_apu_mes(user.id)

    if not APU_AVAILABLE:
        _devolver_cupo(reservado, user.id, "apu")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Módulo motor-apu no disponible."
        )

    log.info("Consulta /apu/calculate-dinamico", extra={"user_id": user.id, "endpoint": "/apu/calculate-dinamico"})

    try:
        tipo = TipoElementoConcreto(body.tipo)
    except ValueError:
        _devolver_cupo(reservado, user.id, "apu")
        raise HTTPException(
            status_code=422,
            detail=f"tipo debe ser 'columna' o 'viga', recibido: '{body.tipo}'"
        )

    refuerzo = None
    if body.refuerzo_longitudinal is not None:
        refuerzo = RefuerzoLongitudinal(
            numero_barras=body.refuerzo_longitudinal.numero_barras,
            diametro_pulg=body.refuerzo_longitudinal.diametro_pulg,
        )
    estribos = None
    if body.estribos is not None:
        estribos = Estribos(
            diametro_pulg=body.estribos.diametro_pulg,
            espaciamiento_m=body.estribos.espaciamiento_m,
            gancho_desarrollo_m=body.estribos.gancho_desarrollo_m,
            longitud_ganchos_m=body.estribos.longitud_ganchos_m,
        )

    try:
        geo = GeometriaElementoConcreto(
            tipo=tipo,
            base_m=body.base_m,
            altura_m=body.altura_m,
            longitud_m=body.longitud_m,
            recubrimiento_m=body.recubrimiento_m,
            refuerzo_longitudinal=refuerzo,
            estribos=estribos,
            incluye_cara_superior_formaleta=body.incluye_cara_superior_formaleta,
        )
        result = calcular_apu_dinamico(geo, calidad_concreto=body.calidad_concreto,
                                       concreto_origen=body.concreto_origen, acero_origen=body.acero_origen)
    except ValueError as e:
        _devolver_cupo(reservado, user.id, "apu")
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        log.error(
            f"Error calculando APU dinámico: {e}", exc_info=True,
            extra={"user_id": user.id, "endpoint": "/apu/calculate-dinamico"}
        )
        _devolver_cupo(reservado, user.id, "apu")
        raise HTTPException(status_code=500, detail="Error interno al calcular. Ya quedó registrado; intenta de nuevo.")

    desglose = APUDesglose(**_campos_desglose(result))
    registrar_apu_calculo(user.id, result.actividad_id, 1.0, desglose, body.proyecto_nombre)
    return desglose


def _campos_desglose(result) -> dict:
    import datetime
    return dict(
        actividad_id=result.actividad_id,
        descripcion=result.descripcion,
        unidad=result.unidad.value,
        capitulo=result.capitulo,
        costo_materiales=result.costo_materiales,
        costo_mano_obra=result.costo_mano_obra,
        costo_equipo=result.costo_equipo,
        costo_directo=result.costo_directo,
        aiu=result.costo_aiu,
        precio_unitario=result.precio_unitario,
        pu_p05=result.pu_p05,
        pu_p95=result.pu_p95,
        pu_std=result.pu_std,
        norma_ref=result.norma_ref,
        uuid_trazabilidad=result.uuid_trazabilidad,
        timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
        resultados=_apu_con_contrato(result, 1.0),
    )


# ── /apu/losa-aligerada — geometría y cobro del casetón por separado (#528) ──

@app.post("/apu/losa-aligerada", response_model=APULosaAligerada, tags=["APU"])
@app.post("/v1/apu/losa-aligerada", response_model=APULosaAligerada, tags=["APU"])
@limiter.limit("20/minute")
def apu_losa_aligerada(request: Request, body: APULosaAligeradaRequest):
    """
    Precio por m² de una losa aligerada.

    El volumen del casetón solo descuenta concreto (espesor − casetón). El casetón se cobra según cómo se consigue: el icopor entero en
    una losa, la madera repartida en sus usos y el plástico como alquiler por vaciado, dentro de equipo.
    """
    user = get_current_user(request)
    verificar_limite_proyectos(user.id, body.proyecto_nombre)
    reservado = verificar_limite_apu_mes(user.id)
    if not APU_AVAILABLE:
        _devolver_cupo(reservado, user.id, "apu")
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Módulo motor-apu no disponible.")
    a, v = body.aligerante, body.volumen_caseton_m3_m2
    avisos = ["Acero, madera de apoyo y mano de obra son los del catálogo para la placa de 60 cm: no cambian con el espesor."]
    try:
        if isinstance(a, CasetonIcopor):
            elegido, modalidad, usos = _alig.Icopor(), "compra_un_uso", 1.0
        elif isinstance(a, CasetonGuadua):
            elegido = _alig.Madera(a.material, a.usos, a.precio_compra_cop_m3, a.mantenimiento)
            modalidad, usos = "compra_amortizada", elegido.usos
            if "precio_compra_cop_m3" not in a.model_fields_set:
                avisos.append("Precio de compra de referencia de la costa Caribe (criterio de obra, 2026): declare el suyo si lo tiene.")
        else:
            elegido, modalidad, usos = _alig.PlasticoAlquilado(a.alquiler_cop_m2), "alquiler", None
            bajo, alto = _alig.ALQUILER_PLASTICO_COP_M2
            if not bajo <= a.alquiler_cop_m2 <= alto:
                avisos.append(f"El alquiler suele estar entre {bajo} y {alto} COP por m² y vaciado: revise la tarifa o su unidad (por mes o por ciclo).")
        result = apu_placa_aligerada(body.espesor_total_m, v, body.calidad_concreto, elegido)
        concreto = _alig.volumen_concreto_m3_m2(body.espesor_total_m, v)
        materiales, equipos = _alig.cobro(elegido, v)
    except ValueError as e:
        _devolver_cupo(reservado, user.id, "apu")
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        log.error(f"Error calculando la losa aligerada: {e}", exc_info=True, extra={"user_id": user.id, "endpoint": "/apu/losa-aligerada"})
        _devolver_cupo(reservado, user.id, "apu")
        raise HTTPException(status_code=500, detail="Error interno al calcular. Ya quedó registrado; intenta de nuevo.")
    desglose = APULosaAligerada(**_campos_desglose(result), aligerante=CobroAligerante(
        volumen_concreto_m3_m2=concreto, volumen_caseton_m3_m2=v,
        concreto_ahorrado_cop_m2=round(v * 1.03 * _PRECIOS_APU[f"CTO_{body.calidad_concreto}"], 2),
        modalidad=modalidad, usos=usos, costo_aligerante_cop_m2=round(sum(x.subtotal for x in [*materiales, *equipos]), 2),
        advertencias=avisos))
    registrar_apu_calculo(user.id, result.actividad_id, 1.0, desglose, body.proyecto_nombre)
    return desglose


# ── /apu/plantilla y /apu/calculate-batch — APU por lote (Excel) ─────────────
# Reusan get_apu()/calcular_apu_dinamico() exactamente igual que los
# endpoints de arriba — no se tocó /apu/calculate ni /apu/calculate-dinamico,
# esto solo agrega una capa de Excel encima (ver apu_excel.py).

def _calcular_fila_apu(fila: dict) -> tuple[dict, Optional["APUDesglose"]]:
    """Calcula una fila de la plantilla. Nunca lanza — captura cualquier
    error y lo devuelve como resultado 'ERROR' para no tumbar el lote
    completo por una fila mal llenada."""
    import datetime as _dt

    resultado: dict = {k: None for k in apu_excel.COLUMNAS_SALIDA}
    try:
        cantidad = fila["cantidad"]
        # Mismo contrato que POST /apu/calculate (cantidad >= 0,01): un número negativo o no finito daría un presupuesto sin sentido.
        if not (math.isfinite(cantidad) and cantidad >= 0.01):
            raise ValueError("cantidad debe ser un número mayor o igual a 0,01")
        if fila["modo"] == "catalogo":
            actividad_id = fila["actividad_id"]
            result = get_apu(actividad_id)
            if result is None:
                raise ValueError(f"actividad_id '{actividad_id}' no existe en el catálogo (ver hoja Catalogo_APU)")
            desglose = APUDesglose(
                actividad_id=actividad_id,
                descripcion=result.descripcion,
                unidad=result.unidad.value,
                capitulo=result.capitulo,
                costo_materiales=round(result.costo_materiales * cantidad, 2),
                costo_mano_obra=round(result.costo_mano_obra * cantidad, 2),
                costo_equipo=round(result.costo_equipo * cantidad, 2),
                costo_directo=round(result.costo_directo * cantidad, 2),
                aiu=round(result.aiu_total * cantidad, 2),
                precio_unitario=round(result.precio_unitario, 2),
                pu_p05=round(result.pu_p05, 2),
                pu_p95=round(result.pu_p95, 2),
                pu_std=round(result.pu_std, 2),
                norma_ref=result.norma_ref,
                uuid_trazabilidad=result.uuid_trazabilidad,
                timestamp=_dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z"),
            )
            costo_total_fila = round(desglose.precio_unitario * cantidad, 2)
        else:
            tipo = TipoElementoConcreto(fila["tipo"])
            refuerzo = (
                RefuerzoLongitudinal(numero_barras=fila["refuerzo"]["numero_barras"], diametro_pulg=fila["refuerzo"]["diametro_pulg"])
                if fila.get("refuerzo") else None
            )
            estribos = (
                Estribos(
                    diametro_pulg=fila["estribos"]["diametro_pulg"],
                    espaciamiento_m=fila["estribos"]["espaciamiento_m"],
                    gancho_desarrollo_m=fila["estribos"]["gancho_desarrollo_m"],
                    longitud_ganchos_m=fila["estribos"]["longitud_ganchos_m"],
                )
                if fila.get("estribos") else None
            )
            geo = GeometriaElementoConcreto(
                tipo=tipo,
                base_m=fila["base_m"],
                altura_m=fila["altura_m"],
                longitud_m=fila["longitud_m"],
                recubrimiento_m=fila["recubrimiento_m"],
                refuerzo_longitudinal=refuerzo,
                estribos=estribos,
                incluye_cara_superior_formaleta=fila["incluye_cara_superior_formaleta"],
            )
            result = calcular_apu_dinamico(geo, calidad_concreto=fila["calidad_concreto"])
            desglose = APUDesglose(
                actividad_id=result.actividad_id,
                descripcion=result.descripcion,
                unidad=result.unidad.value,
                capitulo=result.capitulo,
                costo_materiales=result.costo_materiales,
                costo_mano_obra=result.costo_mano_obra,
                costo_equipo=result.costo_equipo,
                costo_directo=result.costo_directo,
                aiu=result.costo_aiu,
                precio_unitario=result.precio_unitario,
                pu_p05=result.pu_p05,
                pu_p95=result.pu_p95,
                pu_std=result.pu_std,
                norma_ref=result.norma_ref,
                uuid_trazabilidad=result.uuid_trazabilidad,
                timestamp=_dt.datetime.now(_dt.timezone.utc).isoformat().replace("+00:00", "Z"),
            )
            costo_total_fila = round(desglose.precio_unitario * fila["cantidad"], 2)

        resultado.update({
            "estado": "OK",
            "descripcion": desglose.descripcion,
            "unidad": desglose.unidad,
            "capitulo": desglose.capitulo,
            "costo_materiales": desglose.costo_materiales,
            "costo_mano_obra": desglose.costo_mano_obra,
            "costo_equipo": desglose.costo_equipo,
            "costo_directo": desglose.costo_directo,
            "aiu": desglose.aiu,
            "precio_unitario": desglose.precio_unitario,
            "costo_total_fila": costo_total_fila,
            "pu_p05": desglose.pu_p05,
            "pu_p95": desglose.pu_p95,
            "pu_std": desglose.pu_std,
            "norma_ref": desglose.norma_ref,
            "uuid_trazabilidad": desglose.uuid_trazabilidad,
        })
        return resultado, desglose
    except (ValueError, KeyError, TypeError) as e:
        resultado["estado"] = "ERROR"
        resultado["error_detalle"] = str(e)
        return resultado, None
    except Exception as e:
        log.error(f"Error inesperado calculando fila de lote APU: {e}", exc_info=True)
        resultado["estado"] = "ERROR"
        resultado["error_detalle"] = "Error interno al calcular esta fila. Ya quedó registrado."
        return resultado, None


@app.get("/apu/plantilla", tags=["APU"])
@app.get("/v1/apu/plantilla", tags=["APU"])
@limiter.limit("10/minute")
def apu_plantilla(request: Request):
    """Descarga la plantilla .xlsx para calcular APU en lote (catálogo y/o geometría dinámica)."""
    user = get_current_user(request)
    if not APU_AVAILABLE:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Módulo motor-apu no disponible.")
    log.info("Descarga /apu/plantilla", extra={"user_id": user.id, "endpoint": "/apu/plantilla"})
    catalogo = listar_actividades()
    xlsx_bytes = apu_excel.generar_plantilla(catalogo)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=plantilla_apu_structai.xlsx"},
    )


@app.post("/apu/calculate-batch", tags=["APU"])
@app.post("/v1/apu/calculate-batch", tags=["APU"])
@limiter.limit("5/minute")
def apu_calculate_batch(
    request: Request,
    archivo: UploadFile = File(..., description="Plantilla .xlsx llenada (ver GET /apu/plantilla)"),
):
    """
    Calcula APU para todas las filas de una plantilla Excel subida (hasta
    200 filas, catálogo y/o geometría dinámica mezclados) y devuelve un
    .xlsx con el presupuesto completo: costos, AIU, IC90, trazabilidad
    normativa por fila, y una fila de total al final.

    Una fila con error (actividad_id inválido, geometría inconsistente)
    no tumba el lote — queda marcada en rojo con el detalle del error, el
    resto de filas se calculan igual. Si el plan gratis se queda sin cupo
    mensual a mitad del archivo, las filas restantes quedan marcadas
    "OMITIDO" (no se calculan ni se cobran) en vez de bloquear el archivo
    completo — el usuario recibe igual su Excel con lo que sí alcanzó a
    calcular y ve exactamente cuántas filas quedaron pendientes.
    """
    user = get_current_user(request)
    if not APU_AVAILABLE:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Módulo motor-apu no disponible.")

    filename = archivo.filename or ""
    if not filename.lower().endswith(".xlsx"):
        raise HTTPException(status_code=422, detail="Se esperaba un archivo .xlsx")

    file_bytes = archivo.file.read()
    if len(file_bytes) > 5 * 1024 * 1024:  # 5 MB — una plantilla de 200 filas pesa unos KB
        raise HTTPException(status_code=413, detail="Archivo demasiado grande (máx 5 MB)")

    log.info("Consulta /apu/calculate-batch", extra={"user_id": user.id, "endpoint": "/apu/calculate-batch"})

    try:
        filas = apu_excel.leer_filas(file_bytes)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except zipfile.BadZipFile:
        # load_workbook() lanza esto (no ValueError) cuando el archivo no es
        # un .xlsx real -- ej. un usuario sube un .csv renombrado, un archivo
        # corrupto, o un .doc. Encontrado sin manejar el 2026-08-04 (crash
        # real reportado por Sentry): un archivo no-xlsx tumbaba el endpoint
        # con 500 en vez de un 422 claro.
        raise HTTPException(
            status_code=422,
            detail="El archivo no es un .xlsx válido — descargue la plantilla desde 'Descargar plantilla' y no cambie su formato al guardarlo.",
        )

    # None = plan pro (sin límite). int = cupo real restante del plan free
    # este mes — hallazgo de la auditoría de seguridad 2026-08-02: antes se
    # chequeaba el límite UNA vez antes del lote completo, así que subir 200
    # filas de un tirón daba 200 cálculos reales sin importar el plan.
    # Desde 2026-12-14 la reserva es atómica: se piden tantas unidades como filas y se devuelven al final las que no
    # se calcularon (filas con error o vacías), así dos lotes simultáneos no pueden gastar el mismo saldo.
    cupo_restante = reservar_cupo(user.id, "apu", max(len(filas), 1))

    # Cálculo síncrono CPU-bound (Monte Carlo N=5000 por fila) — este
    # endpoint no es async, FastAPI ya lo corre en threadpool automáticamente
    # (a diferencia de /detect, que es async def y necesita run_in_threadpool
    # explícito porque await bloquearía el loop entero). Medido en vivo:
    # ~1-3ms/fila, 200 filas es <1s de cómputo — el cuello de botella real
    # era escribir a Supabase fila por fila (ver registrar_apu_calculos_lote).
    resultados: list[dict] = []
    registros_para_insertar: list[dict] = []
    calculadas = 0
    for fila in filas:
        if cupo_restante is not None and calculadas >= cupo_restante:
            resultado = {k: None for k in apu_excel.COLUMNAS_SALIDA}
            resultado["estado"] = "OMITIDO"
            resultado["error_detalle"] = (
                f"Límite de {LIMITE_APU_MES_FREE} cálculos/mes del plan gratis alcanzado "
                f"({calculadas} calculados en este archivo). Activa Pro en /pricing para "
                "procesar el resto de este archivo sin límite."
            )
            resultados.append(resultado)
            continue

        resultado, desglose = _calcular_fila_apu(fila)
        resultados.append(resultado)
        if desglose is not None:
            cantidad_registrada = fila.get("cantidad", 1.0)
            registros_para_insertar.append(
                _construir_registro_apu(user.id, desglose.actividad_id, cantidad_registrada, desglose)
            )
            calculadas += 1

    if cupo_restante is not None:
        liberar_cupo(user.id, "apu", cupo_restante - calculadas)
    registrar_apu_calculos_lote(registros_para_insertar)

    out_bytes = apu_excel.generar_resultado(filas, resultados)
    log.info(
        f"/apu/calculate-batch: {len(filas)} filas, "
        f"{sum(1 for r in resultados if r['estado'] == 'OK')} OK, "
        f"{sum(1 for r in resultados if r['estado'] == 'ERROR')} con error, "
        f"{sum(1 for r in resultados if r['estado'] == 'OMITIDO')} omitidas por límite del plan",
        extra={"user_id": user.id, "endpoint": "/apu/calculate-batch"},
    )
    return Response(
        content=out_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=presupuesto_apu_structai.xlsx"},
    )


# ── /amenaza-sismica — dato en vivo del SGC por municipio ─────────────────────
# Endpoint público (sin auth, sin Groq) para el diagnóstico de vulnerabilidad
# y cualquier otro uso que necesite Aa/Av/zona de un municipio sin pasar por
# el chat completo. Ver packages/structai/sgc_amenaza_sismica.py.

@app.get("/amenaza-sismica", tags=["GeoPot"])
@app.get("/v1/amenaza-sismica", tags=["GeoPot"])
@limiter.limit("30/minute")
def amenaza_sismica_municipio(request: Request, municipio: str = Query(..., max_length=200)):
    """Busca el municipio mencionado en `municipio` (texto libre, ej. 'Sincelejo'
    o 'Tuchín, Córdoba') contra el servicio geográfico del SGC y devuelve
    Aa/Av/Ae/Ad/zona de amenaza sísmica NSR-10, más (si hay coordenadas)
    el inventario de movimientos en masa cercano (SIMMA, radio 15 km) en
    `movimientos_masa`. 404 si no hay match de municipio o el servicio del
    SGC no respondió -- nunca 500, ninguno de los dos módulos lanza."""
    if not SGC_AVAILABLE:
        raise HTTPException(status_code=503, detail="Servicio de amenaza sísmica no disponible")
    busqueda = sgc_amenaza_sismica.buscar_municipio_en_texto(municipio)
    if not busqueda:
        raise HTTPException(status_code=404, detail=f"No se encontró un municipio de Colombia en '{municipio}'")
    if busqueda["estado"] == "ambiguo":   # #930: homónimo sin departamento → no se elige por orden de filas
        opciones = "; ".join(f"{o['municipio']} ({o['departamento']})" for o in busqueda["opciones"])
        raise HTTPException(status_code=422, detail=f"'{municipio}' existe en varios departamentos: {opciones}. "
                                                    "Agregue el departamento (p. ej. 'Candelaria, Atlántico').")
    registro = busqueda["registro"]

    resultado = dict(registro)
    lat, lon = registro.get("latitud"), registro.get("longitud")
    if lat is not None and lon is not None:
        resultado["movimientos_masa"] = sgc_movimientos_masa.consultar_movimientos_cercanos(lat, lon)
    return resultado


# ── /sitio — ficha territorial y pre-diseño de la exploración geotécnica (#273) ──
# POST con la coordenada en el cuerpo, no en la URL: la línea de acceso de uvicorn y
# los registros de producción (CloudWatch en Lambda) guardan la URL completa, y la ubicación es dato personal
# (Ley 1581). El cliente debe redondear a 0,01° antes de enviar; el servidor redondea
# otra vez antes de cualquier consulta externa y nunca la registra.

class SitioRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    lat: float = Field(..., ge=-4.3, le=13.6, description="Latitud WGS84; se redondea a 0,01° (~1 km)")
    lon: float = Field(..., ge=-82.0, le=-66.8, description="Longitud WGS84; se redondea a 0,01° (~1 km)")


def _ficha_sitio_o_error(**kwargs):
    if not SGC_AVAILABLE or _uso_sb is None:
        raise HTTPException(status_code=503, detail="Base de datos no disponible")
    try:
        ficha = sitio_territorial.ficha_sitio(_uso_sb, **kwargs)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    if ficha.get("municipio") is None and ficha["estado_fuentes"].get("sgc_municipio") == sitio_territorial.ERROR:
        raise HTTPException(status_code=503, detail="No se pudo consultar el mapa de municipios del SGC. Intente de nuevo o escoja el municipio")
    if ficha.get("municipios_candidatos"):          # la celda toca varios municipios (#1102): escoge el usuario
        return ficha
    if ficha.get("municipio") is None or (ficha.get("punto") is None and ficha.get("sismo_nsr10") is None):
        raise HTTPException(status_code=404, detail="No se encontró un municipio de Colombia para esa ubicación o código")
    return ficha


@app.post("/sitio", tags=["GeoPot"])
@app.post("/v1/sitio", tags=["GeoPot"])
@limiter.limit("20/minute")
def sitio_por_coordenada(request: Request, body: SitioRequest):
    """Ficha territorial de la ubicación (por ejemplo, el GPS del celular): municipio y amenaza sísmica (SGC y
    NSR-10 A-4), suelos IGAC, emergencias UNGRD, vulnerabilidad Sisbén, estación IDEAM más cercana, movimientos en
    masa cercanos y recomendaciones de exploración geotécnica. Orientativa: no reemplaza el estudio geotécnico."""
    return _ficha_sitio_o_error(lat=body.lat, lon=body.lon)


@app.get("/sitio", tags=["GeoPot"])
@app.get("/v1/sitio", tags=["GeoPot"])
@limiter.limit("20/minute")
def sitio_por_municipio(request: Request, codigo_municipio: str = Query(..., max_length=10)):
    """La misma ficha por código DIVIPOLA (5 dígitos), sin ubicación del usuario. Sin coordenada no se consultan la
    estación IDEAM ni los movimientos en masa cercanos."""
    return _ficha_sitio_o_error(codigo_municipio=codigo_municipio)


# ── /noticias — noticias recientes de Colombia (desastres/regulatorio) ────────

@app.get("/noticias", tags=["Noticias"])
@app.get("/v1/noticias", tags=["Noticias"])
@limiter.limit("30/minute")
def noticias(request: Request, categoria: Optional[str] = None, limite: int = 10):
    """Lee las noticias ya guardadas en noticias_relevantes (actualizadas
    cada 3h por el ciclo en background, ver _ciclo_noticias()) -- esto NO
    consulta Google News en vivo por request, solo lee lo último guardado.
    `categoria` opcional: 'desastre' o 'regulatoria'. Sin filtro, trae
    ambas mezcladas por fecha."""
    if not NOTICIAS_AVAILABLE:
        raise HTTPException(status_code=503, detail="Servicio de noticias no disponible")
    if categoria not in (None, "desastre", "regulatoria"):
        raise HTTPException(status_code=422, detail="categoria debe ser 'desastre' o 'regulatoria'")
    return noticias_colombia.noticias_recientes(supabase_client, categoria=categoria, limite=max(1, min(limite, 50)))


# ── /ask/route — Debug: ver qué normas detecta el router ──────────────────────

@app.get("/ask/route", tags=["Debug"])
@app.get("/v1/ask/route", tags=["Debug"])
@limiter.limit("30/minute")
def debug_route(request: Request, q: str = Query(..., max_length=500)):
    """
    Muestra qué normas detectaría el router para una query dada.
    Útil para calibrar el KEYWORD_MAP.
    """
    if not RAG_AVAILABLE:
        raise HTTPException(status_code=503, detail="RAG no disponible")
    normas = route_query(q)
    return {"query": q, "normas_detectadas": normas, "total": len(normas)}


# ── /admin/usuarios — primer endpoint administrativo (2026-08-26) ────────────
# MVP deliberado: solo lectura, sin panel en el frontend todavía. El objetivo
# de hoy era que el rol de admin existiera y tuviera un efecto real y
# verificable (no solo una columna sin usar) — un panel completo (cambiar
# plan de un usuario a mano, revocar acceso, etc.) es trabajo aparte cuando
# haya volumen real de estudiantes que lo justifique.

@app.get("/admin/usuarios", tags=["Admin"])
@app.get("/v1/admin/usuarios", tags=["Admin"])
def admin_listar_usuarios(request: Request):
    """Lista todos los perfiles (email, plan, rol, fecha de registro).
    Requiere profiles.role = 'admin' — ver require_admin()."""
    require_admin(request)
    if _uso_sb is None:
        raise HTTPException(status_code=503, detail="Cliente de Supabase no disponible")
    res = _uso_sb.table("profiles") \
        .select("id, email, nombre, plan, role, consultas_mes, created_at") \
        .order("created_at", desc=False) \
        .execute()
    usuarios = res.data or []
    return {
        "total": len(usuarios),
        "por_plan": {p: sum(1 for u in usuarios if u.get("plan") == p) for p in ("free", "pro", "enterprise")},
        "usuarios": usuarios,
    }


# ── /admin/feedback — dashboard agregado del 👍/👎 (idea 7, 2026-09-16) ──────
# Mismo criterio MVP que /admin/usuarios: solo lectura agregada, sin panel
# de frontend todavía. El objetivo real (loop feedback -> chunk sospechoso
# -> auditoría -> re-ingesta verbatim) es un proceso manual apoyado en este
# endpoint, no una automatización -- con 47 consultas históricas totales
# hoy, automatizar ese loop sería resolver un problema que no existe
# todavía a este volumen.

@app.get("/admin/feedback", tags=["Admin"])
@app.get("/v1/admin/feedback", tags=["Admin"])
def admin_feedback(request: Request, limite: int = Query(50, ge=1, le=500, description="Preguntas por página")):
    """Preguntas con feedback negativo (más recientes primero) + conteo
    agregado util/no-útil/sin-feedback. Requiere profiles.role = 'admin'."""
    require_admin(request)
    if _uso_sb is None:
        raise HTTPException(status_code=503, detail="Cliente de Supabase no disponible")

    negativas = _uso_sb.table("consultas_history") \
        .select("id, pregunta, respuesta, normas_citadas, norma_hint, created_at, feedback_comentario") \
        .eq("feedback_util", False) \
        .order("created_at", desc=True) \
        .limit(limite) \
        .execute()

    # count="exact" con head=True -- pide solo el conteo (HEAD request, cero
    # filas transferidas).
    total = _uso_sb.table("consultas_history").select("id", count="exact", head=True).execute()
    utiles = _uso_sb.table("consultas_history").select("id", count="exact", head=True).eq("feedback_util", True).execute()
    no_utiles = _uso_sb.table("consultas_history").select("id", count="exact", head=True).eq("feedback_util", False).execute()

    total_n = total.count or 0
    utiles_n = utiles.count or 0
    no_utiles_n = no_utiles.count or 0
    return {
        "total_consultas": total_n,
        "con_feedback_util": utiles_n,
        "con_feedback_no_util": no_utiles_n,
        "sin_feedback": total_n - utiles_n - no_utiles_n,
        "peor_valoradas": negativas.data or [],
    }


# ════════════════════════════════════════════════════════════════════════════════
# MCP SERVER (issue #78) -- opcional, mismo patron que ENABLE_YOLO/ENABLE_ESTRUCTURAL.
# Debe montarse aqui, DESPUES de que todas las rutas de arriba ya esten
# registradas -- fastapi_mcp introspecciona app.routes al construirse.
# ════════════════════════════════════════════════════════════════════════════════

ENABLE_MCP = os.environ.get("ENABLE_MCP", "false").lower() == "true"
if ENABLE_MCP:
    from mcp_server import montar_mcp
    montar_mcp(app)
    log.info("✓ MCP server habilitado (ENABLE_MCP=true) — /mcp")
else:
    log.info("○ MCP server desactivado (ENABLE_MCP=false)")


# ════════════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ════════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        reload=os.getenv("ENV", "production") == "development",
        log_level="info",
    )
