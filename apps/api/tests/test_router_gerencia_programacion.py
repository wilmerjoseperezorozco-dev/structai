"""Router /gerencia/programacion (#446): la respuesta es exactamente la salida tipada del motor."""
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
from routers.gerencia import motor_gerencia as mg, router  # noqa: E402

RED = dict(actividades=[
    dict(id="A", nombre="Excavación", duracion_dias=3),
    dict(id="B", duracion_dias=4, predecesoras=[dict(predecesora="A")]),
    dict(id="C", duracion_dias=6, predecesoras=[dict(predecesora="A", tipo="CC", desfase_dias=1)]),
    dict(id="D", duracion_dias=2, predecesoras=[dict(predecesora="B"), dict(predecesora="C", tipo="FF", desfase_dias=1)]),
])
CON_CAL = {**RED, "calendario": dict(fecha_inicio="2026-03-16", festivos_adicionales=["2026-03-18"])}


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


@pytest.mark.parametrize("entrada", [RED, CON_CAL])
def test_cpm_igual_al_motor(cliente, entrada):
    limiter.reset()
    r = cliente.post("/gerencia/programacion/cpm", json=entrada)
    assert r.status_code == 200, r.text
    assert r.json() == mg.programar(mg.SolicitudProgramacion(**entrada)).model_dump(mode="json")


def test_ciclo_da_422_nombrandolo(cliente):
    limiter.reset()
    ciclo = dict(actividades=[dict(id="A", duracion_dias=1, predecesoras=[dict(predecesora="B")]),
                              dict(id="B", duracion_dias=1, predecesoras=[dict(predecesora="A")])])
    r = cliente.post("/gerencia/programacion/cpm", json=ciclo)
    assert r.status_code == 422 and "ciclo" in r.text


def test_festivos(cliente):
    limiter.reset()
    r = cliente.get("/gerencia/programacion/festivos/2026")
    assert r.status_code == 200 and len(r.json()["festivos"]) == 18
    assert cliente.get("/gerencia/programacion/festivos/1900").status_code == 422
