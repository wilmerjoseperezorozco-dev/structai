"""Arranque en frío en AWS Lambda (2026-12-11).

En producción, las tres consultas lentas del día (70, 92 y 104 s) cayeron en contenedores nuevos: Groq tardaba 2 s y
el resto era cargar torch y el modelo de embeddings DOS veces a la vez (hilo de precalentamiento + primera consulta),
más las noticias corriendo dentro de la consulta. Estas pruebas fijan:
  1. el modelo se carga una sola vez aunque lo pidan dos hilos a la vez;
  2. POST /events (EventBridge) calienta modelo, índice y enrutador, y actualiza noticias como mucho cada 3 h;
  3. en Lambda no arranca el ciclo de noticias en segundo plano.
Sin red ni modelos reales.
"""
from __future__ import annotations

import os
import sys
import threading
import time
from functools import lru_cache
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

os.environ.setdefault("SUPABASE_JWT_SECRET", "test-secret-solo-para-pytest-no-es-real")
API_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_DIR))
sys.path.insert(0, str(API_DIR.parents[1] / "packages" / "construdata"))

import main as main_module  # noqa: E402
import rag_multi_norma as rag  # noqa: E402


def test_dos_hilos_cargan_el_modelo_una_sola_vez(monkeypatch):
    cargas = []

    @lru_cache(maxsize=1)
    def carga_lenta():
        cargas.append(threading.get_ident())
        time.sleep(0.3)  # la carga real tarda decenas de segundos: los dos hilos llegan antes de que termine
        return object()

    monkeypatch.setattr(rag, "_cargar_embedding_model", carga_lenta)
    resultados = []
    hilos = [threading.Thread(target=lambda: resultados.append(rag._embedding_model())) for _ in range(4)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    assert len(cargas) == 1
    assert len({id(r) for r in resultados}) == 1


def test_reranker_tambien_se_carga_una_vez(monkeypatch):
    cargas = []

    @lru_cache(maxsize=1)
    def carga_lenta():
        cargas.append(1)
        time.sleep(0.2)
        return object()

    monkeypatch.setattr(rag, "_cargar_reranker_model", carga_lenta)
    hilos = [threading.Thread(target=rag._reranker_model) for _ in range(3)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    assert cargas == [1]


@pytest.fixture
def evento(monkeypatch):
    llamadas = {"embed": 0, "indice": 0, "router": 0, "noticias": 0}
    monkeypatch.setattr(main_module, "RAG_AVAILABLE", True)
    monkeypatch.setattr(main_module, "NOTICIAS_AVAILABLE", True)
    monkeypatch.setattr(rag, "embed_query", lambda t: llamadas.__setitem__("embed", llamadas["embed"] + 1) or [0.0])
    monkeypatch.setattr(rag, "_indice_local", lambda: llamadas.__setitem__("indice", llamadas["indice"] + 1) or object())
    import motor_router_contrastivo
    monkeypatch.setattr(motor_router_contrastivo, "route_motores_contrastivo",
                        lambda q, top_k=3: llamadas.__setitem__("router", llamadas["router"] + 1) or [])

    class NoticiasFalsas:
        @staticmethod
        def actualizar_noticias(_cliente):
            llamadas["noticias"] += 1
            return {"desastre": 0}

    monkeypatch.setattr(main_module, "noticias_colombia", NoticiasFalsas, raising=False)
    monkeypatch.setattr(main_module, "supabase_client", None, raising=False)
    monkeypatch.setitem(main_module._ultima_actualizacion_noticias, "t", None)
    return llamadas


async def _post_events(cuerpo=None):
    async with AsyncClient(transport=ASGITransport(app=main_module.app), base_url="http://test") as c:
        return await c.post("/events", json=cuerpo or {"source": "aws.events", "detail-type": "Scheduled Event"})


@pytest.mark.asyncio
async def test_evento_programado_calienta_todo(evento):
    r = await _post_events()
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["ok"] is True and cuerpo["modelos"] is True and cuerpo["indice_local"] is True
    assert evento["embed"] == 1 and evento["indice"] == 1 and evento["router"] == 1
    assert evento["noticias"] == 1


@pytest.mark.asyncio
async def test_noticias_como_mucho_cada_intervalo(evento):
    for _ in range(3):
        assert (await _post_events()).status_code == 200
    assert evento["embed"] == 3  # el calentamiento se repite (barato si ya está cargado)
    assert evento["noticias"] == 1  # las noticias no: una vez por intervalo


@pytest.mark.asyncio
async def test_noticias_vuelven_tras_el_intervalo(evento):
    await _post_events()
    main_module._ultima_actualizacion_noticias["t"] = time.monotonic() - main_module._INTERVALO_NOTICIAS_SEGUNDOS - 1
    await _post_events()
    assert evento["noticias"] == 2


@pytest.mark.asyncio
async def test_falla_del_calentamiento_no_tumba_la_funcion(evento, monkeypatch):
    def falla(_t):
        raise RuntimeError("sin modelo")

    monkeypatch.setattr(rag, "embed_query", falla)
    r = await _post_events()
    assert r.status_code == 200 and r.json()["modelos"] is False
    assert evento["noticias"] == 1


@pytest.mark.asyncio
async def test_sin_rag_ni_noticias_responde_igual(evento, monkeypatch):
    monkeypatch.setattr(main_module, "RAG_AVAILABLE", False)
    monkeypatch.setattr(main_module, "NOTICIAS_AVAILABLE", False)
    r = await _post_events({})
    assert r.status_code == 200 and r.json()["ok"] is True
    assert evento["embed"] == 0 and evento["noticias"] == 0


@pytest.mark.asyncio
async def test_evento_no_expone_datos(evento):
    cuerpo = (await _post_events()).json()
    assert set(cuerpo) <= {"ok", "modelos", "indice_local", "noticias", "segundos"}


def test_en_lambda_no_arranca_el_ciclo_de_noticias():
    fuente = (API_DIR / "main.py").read_text(encoding="utf-8")
    assert "if NOTICIAS_AVAILABLE and not _EN_LAMBDA:" in fuente
    assert main_module._EN_LAMBDA is bool(os.getenv("AWS_LAMBDA_FUNCTION_NAME"))
