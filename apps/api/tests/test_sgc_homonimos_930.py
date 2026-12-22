"""#930: un municipio homónimo sin departamento ya no se resuelve por el orden de las filas (sin red: caché falso)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

API_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_DIR))
sys.path.insert(0, str(API_DIR.parents[1] / "packages" / "construdata"))

import sgc_amenaza_sismica as sgc  # noqa: E402

CAND_VALLE = {"municipio": "Candelaria", "departamento": "Valle del Cauca", "aa": 0.25, "av": 0.25, "zona": "Alta"}
CAND_ATL = {"municipio": "Candelaria", "departamento": "Atlántico", "aa": 0.10, "av": 0.10, "zona": "Baja"}
TUCHIN = {"municipio": "Tuchín", "departamento": "Córdoba", "aa": 0.15, "av": 0.20, "zona": "Intermedia"}


@pytest.fixture(autouse=True)
def cache_falso(monkeypatch):
    monkeypatch.setattr(sgc, "_cache", sgc._agrupar([CAND_VALLE, CAND_ATL, TUCHIN]))


def test_homonimo_sin_departamento_no_elige_por_orden():
    assert sgc.detectar_municipio_en_texto("vivienda en Candelaria") is None
    b = sgc.buscar_municipio_en_texto("vivienda en Candelaria")
    assert b["estado"] == "ambiguo" and b["registro"] is None
    assert {o["departamento"].lower() for o in b["opciones"]} == {"valle del cauca", "atlántico"}


@pytest.mark.parametrize("texto,depto", [("Candelaria, Atlántico", "Atlántico"),
                                         ("candelaria valle del cauca", "Valle del Cauca")])
def test_con_departamento_se_resuelve(texto, depto):
    r = sgc.detectar_municipio_en_texto(texto)
    assert r is not None and r["departamento"].lower() == depto.lower()


def test_nombre_unico_no_cambia():
    assert sgc.detectar_municipio_en_texto("municipio de Tuchín, Córdoba")["municipio"] == "Tuchín"
    assert sgc.buscar_municipio_en_texto("Tuchín")["estado"] == "unico"


def test_endpoint_publico_responde_422_con_opciones(monkeypatch):
    import os
    os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")
    os.environ.setdefault("SUPABASE_JWT_SECRET", "secreto-de-prueba-local")
    main = pytest.importorskip("main")
    if not getattr(main, "SGC_AVAILABLE", False):
        pytest.skip("SGC no disponible en este entorno")
    from fastapi.testclient import TestClient
    r = TestClient(main.app).get("/amenaza-sismica", params={"municipio": "Candelaria"})
    assert r.status_code == 422 and "Atlántico" in r.json()["detail"] and "valle del cauca" in r.json()["detail"].lower()


@pytest.mark.servicio
def test_divipola_homonimo_sin_departamento_es_none():
    import divipola
    assert divipola.resolver_municipio("san luis") is None                 # Antioquia y Tolima
    assert divipola.resolver_municipio("san luis", "tolima")["departamento"].lower().startswith("tolima")
    assert divipola.resolver_municipio("repelon", "atlantico") is not None


def test_sin_divipola_no_se_pierden_los_municipios(monkeypatch):
    """datos.gov.co caído: se conservan los municipios con el departamento del SGC y solo se intenta una vez."""
    intentos = []

    def _caido(nombre):
        intentos.append(nombre)
        raise RuntimeError("503 Service Unavailable")
    monkeypatch.setattr(sgc.divipola, "resolver_departamento", _caido)
    cache = sgc._agrupar([CAND_VALLE, CAND_ATL, TUCHIN])
    assert {r["departamento"] for v in cache.values() for r in v} == {"Valle del Cauca", "Atlántico", "Córdoba"}
    assert len(intentos) == 1
    monkeypatch.setattr(sgc, "_cache", cache)
    assert sgc.detectar_municipio_en_texto("Candelaria, Atlántico")["aa"] == 0.10
