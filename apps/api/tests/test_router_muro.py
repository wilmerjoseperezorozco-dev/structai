"""/concreto/muro-contencion por HTTP: salida tipada, 422 con el motivo y sismo como dato obligatorio."""
import os
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")  # valores de prueba locales: no se contacta ningún servicio
os.environ.setdefault("SUPABASE_JWT_SECRET", "secreto-de-prueba-local")

from auth import AuthenticatedUser, get_current_user  # noqa: E402
from routers.concreto import router  # noqa: E402

RUTA = "/concreto/muro-contencion"
MURO = {"altura_pantalla_m": 3, "gamma_relleno_kn_m3": 18, "phi_relleno_deg": 30, "sobrecarga_kpa": 10, "phi_apoyo_deg": 28,
        "q_adm_kpa": 150, "a_max_g": 0.15, "fc_mpa": 28, "fy_mpa": 420}


@pytest.fixture(scope="module")
def app():
    a = FastAPI()
    a.include_router(router)
    return a


@pytest.fixture()
def cliente(app):
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_muro_por_http(cliente):
    r = cliente.post(RUTA, json=MURO)
    assert r.status_code == 200, r.text
    v = r.json()["valor"]
    assert v["cumple"] and v["sismo_revisado"] and v["kh"] == pytest.approx(0.8 * 0.15)
    assert v["ka"] == pytest.approx(1 / 3)


def test_sin_solucion_es_422_con_motivo(cliente):
    r = cliente.post(RUTA, json={**MURO, "altura_pantalla_m": 8, "q_adm_kpa": 20})
    assert r.status_code == 422 and "sigue sin cumplir" in r.json()["detail"]


def test_exige_declarar_el_sismo(cliente):
    assert cliente.post(RUTA, json={k: v for k, v in MURO.items() if k != "a_max_g"}).status_code == 422


def test_exige_sesion(app):
    assert TestClient(app).post(RUTA, json=MURO).status_code in (401, 403)
