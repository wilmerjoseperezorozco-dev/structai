"""Router /geopot: corte directo y triaxial (#447). La respuesta es exactamente la salida tipada del motor."""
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
from routers.geopot import motor_geopot as mg, router  # noqa: E402

CD = dict(probetas=[dict(sigma_normal_kpa=s, tau_pico_kpa=t, tau_residual_kpa=r)
                    for s, t, r in [(100, 70, 50), (200, 125, 95), (300, 185, 140)]])
CD_NEGATIVA = dict(probetas=[dict(sigma_normal_kpa=s, tau_pico_kpa=t) for s, t in [(100, 30), (200, 110), (300, 200)]])
TX = [
    dict(tipo="UU", ensayos=[dict(sigma3_kpa=50, desviador_falla_kpa=96), dict(sigma3_kpa=100, desviador_falla_kpa=104)]),
    dict(tipo="CU", ensayos=[dict(sigma3_kpa=100, desviador_falla_kpa=150, u_falla_kpa=40),
                             dict(sigma3_kpa=200, desviador_falla_kpa=260, u_falla_kpa=90),
                             dict(sigma3_kpa=300, desviador_falla_kpa=370, u_falla_kpa=140)]),
    dict(tipo="CU", ensayos=[dict(sigma3_kpa=100, desviador_falla_kpa=150), dict(sigma3_kpa=200, desviador_falla_kpa=260)]),
    dict(tipo="CD", ensayos=[dict(sigma3_kpa=100, desviador_falla_kpa=200)], cohesion_nula=True),
]


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


@pytest.mark.parametrize("entrada", [CD, CD_NEGATIVA])
def test_corte_directo_igual_al_motor(cliente, entrada):
    limiter.reset()
    r = cliente.post("/geopot/laboratorio/suelos/corte-directo", json=entrada)
    assert r.status_code == 200, r.text
    assert r.json() == mg.corte_directo(mg.SolicitudCorteDirecto(**entrada)).model_dump(mode="json")


@pytest.mark.parametrize("entrada", TX)
def test_triaxial_igual_al_motor(cliente, entrada):
    limiter.reset()
    r = cliente.post("/geopot/laboratorio/suelos/triaxial", json=entrada)
    assert r.status_code == 200, r.text
    assert r.json() == mg.triaxial(mg.SolicitudTriaxial(**entrada)).model_dump(mode="json")


def test_entradas_imposibles_dan_422(cliente):
    limiter.reset()
    malo_cd = dict(probetas=[dict(sigma_normal_kpa=100, tau_pico_kpa=60)])
    assert cliente.post("/geopot/laboratorio/suelos/corte-directo", json=malo_cd).status_code == 422
    malo_tx = dict(tipo="CD", ensayos=[dict(sigma3_kpa=100, desviador_falla_kpa=200, u_falla_kpa=0)] * 2)
    r = cliente.post("/geopot/laboratorio/suelos/triaxial", json=malo_tx)
    assert r.status_code == 422 and "mismo centro" in r.text
