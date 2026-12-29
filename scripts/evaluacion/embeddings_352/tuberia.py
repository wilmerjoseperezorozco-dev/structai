"""Tubería de recuperación de PRODUCCIÓN (ask_delegado: enrutador → búsqueda híbrida → reranker donde aplica), sin LLM
y sin red. Solo se cambia el índice en memoria y la función que calcula el vector de la consulta.

Captura, en orden, los fragmentos que se formatean para el contexto del LLM (`_format_chunk_context`), y reemplaza la
generación por un texto fijo. La caché de respuestas está apagada (RAG_CACHE_DISABLED) y Supabase tiene credenciales
falsas: si algo intentara ir a la base, fallaría a la vista."""
from __future__ import annotations

import os
import socket


def _sin_red(*a, **k):
    raise OSError("sin red: la medición #352 es local")


socket.create_connection = _sin_red
socket.socket.connect = _sin_red

os.environ.setdefault("SUPABASE_URL", "https://ejemplo.supabase.co")
os.environ.setdefault("SUPABASE_SERVICE_KEY", "eyJhbGciOiJIUzI1NiJ9.e30.ZmFsc2E")
os.environ.setdefault("GROQ_API_KEY", "falsa")
os.environ.setdefault("SUPABASE_JWT_SECRET", "x")
os.environ["RAG_CACHE_DISABLED"] = "true"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["RAG_INDICE_LOCAL"] = "true"

from comun import INSTANTANEA  # noqa: E402

os.environ["RAG_INDICE_LOCAL_RUTA"] = str(INSTANTANEA)

import rag_multi_norma as rag  # noqa: E402

_capturados: list = []
_original_format = rag._format_chunk_context


def _format_capturando(c):
    _capturados.append(c)
    return _original_format(c)


rag._format_chunk_context = _format_capturando
rag._generar_respuesta = lambda contexto, question, system_prompt=None: "respuesta omitida (medición #352)"
rag._guardar_en_cache = lambda *a, **k: None
# La descomposición de preguntas compuestas la hace un LLM en producción; aquí no hay LLM: cada pregunta va tal cual
# (igual para todas las opciones).
rag._descomponer_pregunta = lambda q: [q]


def calentar_enrutador() -> str:
    """El enrutador contrastivo carga perezoso y la primera carga puede fallar en esta PC (DLL de sklearn bloqueada
    por el control de aplicaciones de Windows). Se fuerza la carga antes de medir y se informa el estado."""
    # motor_router_contrastivo hace `from rag_multi_norma import embed_query` al importarse: hay que importarlo AQUÍ,
    # antes de que una opción reemplace embed_query, para que el enrutador quede atado a MiniLM (C-búsqueda).
    # (Error encontrado en la primera corrida de C: la pregunta de calentamiento se enrutaba por palabras clave, el
    # enrutador se importó después del reemplazo y 39 rutas cambiaron.)
    import motor_router_contrastivo as mrc
    for _ in range(2):
        try:
            mrc.route_motores_contrastivo("ensayo de laboratorio de suelos", top_k=1)
        except Exception:
            pass
    assert mrc.embed_query is rag.embed_query, "el enrutador no quedó atado al MiniLM de producción"
    return str(mrc.route_motores_contrastivo("ensayo de laboratorio de suelos", top_k=1)[0])


def usar(indice, embed) -> None:
    """Instala el índice en memoria y la función de vector de consulta de una opción."""
    rag._indice.update({"valor": indice, "cargado": True, "error": None})
    rag.embed_query = embed


def recuperar(pregunta: str, top_k: int = rag.TOP_K_DEFAULT_RAG, delegado: bool = True) -> tuple[list, dict]:
    """Fragmentos que llegarían al LLM, en orden, y el resultado (dominio, método de enrutamiento)."""
    _capturados.clear()
    try:
        res = rag.ask_delegado(pregunta, top_k=top_k) if delegado else rag.ask(pregunta)
    except Exception as e:  # p. ej. apu_precios: va a sus tablas en Supabase, no a motor_chunks; sin red no hay fragmentos
        rutas, metodo, _ = rag._route_con_metodo(pregunta)
        return list(_capturados), {"dominio": "+".join(rutas) or "normativa_general", "metodo_enrutamiento": metodo,
                                   "error": f"{type(e).__name__}: {str(e)[:80]}"}
    return list(_capturados), {k: res.get(k) for k in ("dominio", "metodo_enrutamiento")}
