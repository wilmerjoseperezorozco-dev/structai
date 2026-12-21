"""Router /suelos (#1243): salida tipada con verificación independiente y 422 ante datos fuera de dominio."""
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
from routers.suelos import router  # noqa: E402

FASES = {"gravedad_especifica_solidos": 2.65, "indice_vacios": 0.65, "contenido_agua": 0.2,
         "peso_especifico_agua_kn_m3": 9.81, "fuente_datos": "ejemplo a mano"}
EST = {"espesor_m": 2, "peso_especifico_natural_kn_m3": 18, "peso_especifico_saturado_kn_m3": 20,
       "fuente_datos": "ejemplo a mano"}


@pytest.fixture()
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def test_fases(cliente):
    r = cliente.post("/suelos/fases", json=FASES)
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["peso_especifico_seco_kn_m3"] == pytest.approx(15.755, abs=1e-3)


def test_perfil(cliente):
    r = cliente.post("/suelos/perfil", json={"estratos": [EST], "puntos_profundidad_m": [2], "profundidad_freatico_m": 1,
                                             "peso_especifico_agua_kn_m3": 9.81, "sobrecarga_superficie_kn_m2": 0})
    assert r.status_code == 200, r.text
    p = r.json()["valor"]["puntos"][0]
    assert p["esfuerzo_total_kn_m2"] == pytest.approx(38) and p["esfuerzo_efectivo_kn_m2"] == pytest.approx(28.19)


@pytest.mark.parametrize("ruta,datos", [("/suelos/fases", {**FASES, "contenido_agua": 0.5}),
                                        ("/suelos/fases", {**FASES, "campo_inventado": 1}),
                                        ("/suelos/perfil", {"estratos": [EST], "puntos_profundidad_m": [3],
                                                            "profundidad_freatico_m": 1, "peso_especifico_agua_kn_m3": 9.81,
                                                            "sobrecarga_superficie_kn_m2": 0})])
def test_422(cliente, ruta, datos):
    assert cliente.post(ruta, json=datos).status_code == 422
