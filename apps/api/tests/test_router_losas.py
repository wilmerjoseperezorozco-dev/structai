"""Rutas de la auditoría de losas: nervada, sobre vigas, colaborante y tuberías embebidas."""
import json
import math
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

CASOS = json.loads((Path(__file__).parent / "datos" / "solicitudes_validas.json").read_text(encoding="utf8"))
RUTAS = ["/concreto/losa-nervada", "/concreto/losa-sobre-vigas", "/concreto/losa-colaborante", "/concreto/embebidos",
         "/concreto/losa-clasificacion", "/concreto/losa-flecha", "/concreto/losa-placa", "/concreto/losa-abertura"]


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


@pytest.mark.parametrize("ruta", RUTAS)
def test_casos_validos_cumplen(cliente, ruta):
    for caso in CASOS[ruta]:
        r = cliente.post(ruta, json=caso)
        assert r.status_code == 200, r.text
        v = r.json()["valor"]
        if ruta != "/concreto/losa-clasificacion":            # esa clasifica; no aprueba ni rechaza
            assert next(v[k] for k in ("factible", "cumple", "factible_resistencia", "permitida_sin_analisis") if k in v) is True, v
        assert r.json()["referencia_normativa"].startswith("NSR-10")


@pytest.mark.parametrize("ruta", RUTAS)
def test_campo_desconocido_o_incompleto_422(cliente, ruta):
    caso = CASOS[ruta][0]
    assert cliente.post(ruta, json={**caso, "inventado": 1}).status_code == 422
    assert cliente.post(ruta, json={}).status_code == 422


def test_nervada_a_mano(cliente):
    v = cliente.post(RUTAS[0], json=CASOS[RUTAS[0]][0]).json()["valor"]
    wu = 1.2 * (23.52 * (0.05 + 0.25 * 0.12 / 0.6) + 0.1 + 2.5) + 1.6 * 1.8
    assert math.isclose(max(f["mu_kn_m"] for f in v["flexion"]), 0.6 * wu * 25 / 10, rel_tol=1e-9)


def test_fuera_de_dominio_422(cliente):
    caso = CASOS[RUTAS[0]][0]
    r = cliente.post(RUTAS[0], json={**caso, "luces_libres_m": [5, 8]})
    assert r.status_code == 422 and "C.13.5.5.3" in r.text


def test_la_misma_losa_cuadrada_cambia_de_direccion_con_los_apoyos(cliente):
    caso = {**CASOS["/concreto/losa-clasificacion"][0], "luz_y_m": 4}
    dos = cliente.post("/concreto/losa-clasificacion", json=caso).json()["valor"]
    una = cliente.post("/concreto/losa-clasificacion", json={**caso, "borde_izquierdo": "libre", "borde_derecho": "libre"}).json()["valor"]
    assert (dos["trabaja_en"], una["trabaja_en"], una["direccion_principal"]) == ("dos_direcciones", "una_direccion", "y")
