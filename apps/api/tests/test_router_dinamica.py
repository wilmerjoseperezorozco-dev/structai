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


NSR = {"aa": 0.1, "av": 0.1, "fa": 1.6, "fv": 2.4, "coef_importancia": 1.0}


def test_edificio_cortante(cliente):
    r = cliente.post("/dinamica/edificio-cortante", json={"masas_kg": [1000, 1000], "rigideces_n_m": [1e5, 1e5],
                                                           "razon_amortiguamiento": 0.05, "nsr10": NSR})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["modos"][0]["factor_participacion"] == pytest.approx(1.170820, abs=1e-6)


def test_cqc_coincide_con_el_modal_3d_existente():
    """Verificación cruzada con motor-analisis (modal3d.cqc, que usa /analisis/edificio-3d/espectral)."""
    pytest.importorskip("scipy")
    import numpy as np
    import routers.analisis  # noqa: F401  (registra el paquete motor_analisis)
    from motor_analisis import modal3d
    from motor_dinamica import edificio as edi
    w = np.array([9.0, 25.0, 41.0, 44.0])
    v = np.array([0.03, -0.004, 0.002, 0.0015])
    rho = edi.rho_cqc(w, 0.05)
    assert float(np.sqrt(v @ rho @ v)) == pytest.approx(modal3d.cqc(v, w, 0.05), rel=1e-12)


def test_elastoplastico(cliente):
    r = cliente.post("/dinamica/elastoplastico", json={
        "sistema": {**SIS, "razon_amortiguamiento": 0}, "acelerograma": {**ACEL, "paso_s": 0.001, "unidad": "m/s2",
                                                                          "valores": [1.0] * 1501},
        "resistencia": "factor_reduccion", "factor_reduccion": 1.5, "rigidez_post_fluencia_relativa": 0})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["ductilidad"] == pytest.approx(2.0, rel=5e-3)


@pytest.mark.parametrize("ruta,datos", [
    ("/dinamica/edificio-cortante", {"masas_kg": [1, 1], "rigideces_n_m": [1], "razon_amortiguamiento": 0.05}),
    ("/dinamica/elastoplastico", {"sistema": {**SIS, "razon_amortiguamiento": 1}, "acelerograma": ACEL,
                                  "resistencia": "factor_reduccion", "factor_reduccion": 2,
                                  "rigidez_post_fluencia_relativa": 0}),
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
