"""Router /viento: contrato uniforme, 422 con la norma citada (regla 1) y autenticación."""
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
from rate_limit import limiter  # noqa: E402
from routers.viento import router  # noqa: E402

CAMPOS = ("unidad_si", "ecuacion", "referencia_normativa", "supuestos", "en_borde_dominio", "aviso_responsabilidad_profesional")
SOLICITUD = dict(v_m_s=28.0, exposicion="C", altura_media_m=6.0, pendiente_deg=20.0, kzt=1.0, grupo_uso="II",
                 cerramiento="cerrado", superficies=[dict(tipo="cubierta", zona="3", area_efectiva_m2=2.0),
                                                     dict(tipo="muro", zona="4", area_efectiva_m2=5.0)])


@pytest.fixture()
def cliente():
    limiter.reset()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def test_salud_declara_lo_no_expuesto(cliente):
    r = cliente.get("/viento/salud")
    assert r.status_code == 200
    assert any("municipio" in x for x in r.json()["no_expuesto"])


def test_responde_con_el_contrato_uniforme(cliente):
    r = cliente.post("/viento/presiones-componentes", json=SOLICITUD)
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert set(cuerpo) == {"qh", "superficie_1_cubierta_zona_3", "superficie_2_muro_zona_4"}
    for nombre, res in cuerpo.items():
        for campo in CAMPOS:
            assert campo in res, f"{nombre} sin {campo}"
    assert cuerpo["superficie_1_cubierta_zona_3"]["valor"]["succion_neta_pa"] < 0


def test_v_y_region_a_la_vez_responde_422_con_la_norma(cliente):
    r = cliente.post("/viento/presiones-componentes", json={**SOLICITUD, "region": 3})
    assert r.status_code == 422
    assert "B.6.4-1" in r.text


def test_edificio_alto_fuera_de_alcance(cliente):
    r = cliente.post("/viento/presiones-componentes", json={**SOLICITUD, "altura_media_m": 30.0})
    assert r.status_code == 422


def test_requiere_autenticacion():
    limiter.reset()
    app = FastAPI()
    app.include_router(router)
    r = TestClient(app).post("/viento/presiones-componentes", json=SOLICITUD)
    assert r.status_code in (401, 403)
