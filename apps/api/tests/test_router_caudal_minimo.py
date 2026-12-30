"""Router /aquai/hidrologia/caudal-minimo (#1568): CANDIDATA, con abstención y la advertencia de la autoridad ambiental."""
import os
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "packages" / "structai"))
os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")  # valores de prueba locales: no se contacta ningún servicio
os.environ.setdefault("SUPABASE_JWT_SECRET", "secreto-de-prueba-local")

from auth import AuthenticatedUser, get_current_user  # noqa: E402
from rate_limit import limiter  # noqa: E402
from routers import aquai as ra  # noqa: E402

URL = "/aquai/hidrologia/caudal-minimo"
CASO = {"area_km2": 500, "lluvia_mensual_mm": [60, 80, 120, 210, 250, 180, 150, 160, 210, 260, 200, 100], "region": "Andina", "se_seca": False, "regulacion_aguas_arriba": "no"}


@pytest.fixture()
def cliente():
    limiter.reset()
    app = FastAPI()
    app.include_router(ra.router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def test_caso_a_mano(cliente):
    r = cliente.post(URL, json=CASO)
    assert r.status_code == 200
    d = r.json()
    assert d["q95_m3s"] == pytest.approx(3.8979, rel=1e-3) and d["estado_evidencia"] == "CANDIDATA"
    assert "no reemplaza el aforo" in d["advertencias"][0]


def test_rio_que_se_seca_da_abstencion(cliente):
    r = cliente.post(URL, json={**CASO, "se_seca": True})
    assert r.status_code == 422 and "ABSTENCIÓN" in r.json()["detail"]


def test_dato_faltante_o_desconocido_da_422(cliente):
    assert cliente.post(URL, json={k: v for k, v in CASO.items() if k != "se_seca"}).status_code == 422
    assert cliente.post(URL, json={**CASO, "factor": 2}).status_code == 422
