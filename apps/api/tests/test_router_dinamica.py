"""Router /dinamica (#1241): salida tipada con verificación independiente y 422 en abstenciones y datos inválidos."""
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
from routers.dinamica import router  # noqa: E402

SIS = {"masa_kg": 1000, "rigidez_n_m": 1e5, "razon_amortiguamiento": 0.05}
TN = 2 * math.pi / 10


@pytest.fixture()
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def test_vibracion_libre(cliente):
    r = cliente.post("/dinamica/vibracion-libre", json={"sistema": SIS, "desplazamiento_inicial_m": 0.01,
                                                         "velocidad_inicial_m_s": 0, "duracion_s": 1, "puntos": 101})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["decremento_logaritmico"] == pytest.approx(0.314552, abs=1e-6)


def test_armonica(cliente):
    r = cliente.post("/dinamica/armonica", json={"sistema": SIS, "excitacion": "fuerza", "frecuencia_excitacion_rad_s": 10,
                                                  "amplitud_fuerza_n": 1000})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["factor_amplificacion_desplazamiento"] == pytest.approx(10)


def test_carga_general(cliente):
    r = cliente.post("/dinamica/carga-general", json={"sistema": {**SIS, "razon_amortiguamiento": 0}, "tipo": "escalon",
                                                       "amplitud_n": 1000, "duracion_s": TN, "puntos": 201})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["factor_respuesta_dinamica"] == pytest.approx(2, rel=1e-6)


ACEL = {"paso_s": 0.01, "valores": [0.1] * 201, "unidad": "g", "fuente": "registro sintético de prueba"}


def test_integracion(cliente):
    r = cliente.post("/dinamica/integracion", json={
        "sistema": {**SIS, "razon_amortiguamiento": 0}, "metodo": "newmark_promedio", "paso_s": TN / 100,
        "duracion_s": TN, "excitacion": "fuerza", "carga_tabulada": [{"t_s": 0, "p_n": 1000}, {"t_s": 5, "p_n": 1000}],
        "desplazamiento_inicial_m": 0, "velocidad_inicial_m_s": 0})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["desplazamiento_max_abs_m"] == pytest.approx(0.02, rel=1e-3)


def test_espectro(cliente):
    r = cliente.post("/dinamica/espectro", json={"acelerograma": ACEL, "razon_amortiguamiento": 0,
                                                  "periodos_s": [0.2, 0.5, 1.0]})
    assert r.status_code == 200, r.text
    assert [p["psa_g"] for p in r.json()["valor"]["puntos"]] == pytest.approx([0.2] * 3, rel=1e-9)


@pytest.mark.parametrize("ruta,datos", [
    ("/dinamica/integracion", {"sistema": SIS, "metodo": "diferencia_central", "paso_s": 0.25, "duracion_s": 2.5,
                               "excitacion": "fuerza", "carga_tabulada": [{"t_s": 0, "p_n": 1}, {"t_s": 1, "p_n": 1}],
                               "desplazamiento_inicial_m": 0, "velocidad_inicial_m_s": 0}),
    ("/dinamica/espectro", {"acelerograma": {**ACEL, "unidad": None}, "razon_amortiguamiento": 0.05, "periodos_s": [1]}),
    ("/dinamica/carga-general", {"sistema": {**SIS, "razon_amortiguamiento": 1}, "tipo": "escalon", "amplitud_n": 1,
                                 "duracion_s": 1, "puntos": 11}),
    ("/dinamica/armonica", {"sistema": {**SIS, "razon_amortiguamiento": 0}, "excitacion": "fuerza",
                            "frecuencia_excitacion_rad_s": 10, "amplitud_fuerza_n": 1}),
    ("/dinamica/vibracion-libre", {"sistema": SIS, "desplazamiento_inicial_m": 0.01, "velocidad_inicial_m_s": 0,
                                   "duracion_s": 1000, "puntos": 11}),
    ("/dinamica/vibracion-libre", {"sistema": SIS, "desplazamiento_inicial_m": 0.01, "velocidad_inicial_m_s": 0,
                                   "duracion_s": 1, "puntos": 11, "campo_inventado": 1}),
])
def test_422(cliente, ruta, datos):
    assert cliente.post(ruta, json=datos).status_code == 422
