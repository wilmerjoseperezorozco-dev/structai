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


def test_flujo_f2(cliente):
    r = cliente.post("/suelos/permeametro", json={"tipo": "carga_constante", "longitud_muestra_m": 0.2,
                                                  "area_muestra_m2": 0.01, "tiempo_s": 300, "volumen_recogido_m3": 5e-4,
                                                  "carga_m": 0.5, "fuente_datos": "lab"})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["permeabilidad_m_s"] == pytest.approx(6.6667e-5, rel=1e-4)
    est = {"espesor_m": 2, "permeabilidad_vertical_m_s": 1e-4, "permeabilidad_horizontal_m_s": 1e-4,
           "peso_especifico_saturado_kn_m3": 20, "fuente_datos": "caso"}
    r = cliente.post("/suelos/filtracion", json={"estratos": [est], "lamina_agua_superior_m": 0,
                                                 "carga_piezometrica_base_m": 4.5, "peso_especifico_agua_kn_m3": 9.81})
    assert r.status_code == 200 and r.json()["valor"]["sifonamiento"] is True
    red = {"espesor_estrato_m": 10, "ancho_aguas_arriba_m": 30, "ancho_aguas_abajo_m": 30, "hincado_m": 5,
           "carga_aguas_arriba_m": 4, "carga_aguas_abajo_m": 0, "permeabilidad_horizontal_m_s": 1e-5,
           "permeabilidad_vertical_m_s": 1e-5, "peso_especifico_saturado_kn_m3": 20, "peso_especifico_agua_kn_m3": 9.81}
    r = cliente.post("/suelos/red-flujo", json=red)
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["carga_punta_m"] == pytest.approx(2.0, abs=1e-6)
    assert cliente.post("/suelos/red-flujo", json={**red, "hincado_m": 10}).status_code == 422


def test_empujes_f2(cliente):
    est = {"espesor_m": 6, "peso_especifico_natural_kn_m3": 18, "peso_especifico_saturado_kn_m3": 18,
           "angulo_friccion_grados": 30, "cohesion_kn_m2": 0, "fuente_datos": "caso"}
    r = cliente.post("/suelos/empuje-rankine", json={"estado": "activo", "estratos": [est], "sobrecarga_kn_m2": 10,
                                                     "peso_especifico_agua_kn_m3": 9.81})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["empuje_total_kn_m"] == pytest.approx(128)
    co = {"estado": "activo", "altura_m": 6, "peso_especifico_kn_m3": 18, "angulo_friccion_grados": 30,
          "friccion_muro_grados": 20, "inclinacion_trasdos_grados": 0, "inclinacion_relleno_grados": 0,
          "sobrecarga_kn_m2": 0, "fuente_datos": "caso"}
    r = cliente.post("/suelos/empuje-coulomb", json=co)
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["coeficiente"] == pytest.approx(0.2973, abs=1e-4)
    assert cliente.post("/suelos/empuje-coulomb", json={**co, "friccion_muro_grados": 35}).status_code == 422


def test_consolidacion_y_resistencia_f3(cliente):
    con = {"espesor_m": 4, "subcapas": 1, "indice_vacios_inicial": 1.0, "indice_compresion": 0.4,
           "indice_recompresion": 0.05, "esfuerzo_efectivo_inicial_superior_kn_m2": 100,
           "peso_especifico_sumergido_kn_m3": 0, "presion_preconsolidacion_superior_kn_m2": 100,
           "preconsolidacion": "constante_ocr", "incremento_superior_kn_m2": 100, "incremento_inferior_kn_m2": 100,
           "coeficiente_consolidacion_m2_s": 1e-7, "drenaje": "doble", "tiempos_s": [1e7], "fuente_datos": "caso"}
    r = cliente.post("/suelos/consolidacion", json=con)
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["asentamiento_primario_m"] == pytest.approx(0.24082, abs=1e-5)
    r = cliente.post("/suelos/trayectoria", json={"condicion": "drenado", "esfuerzo_consolidacion_kn_m2": 100,
                                                  "angulo_friccion_grados": 30, "cohesion_kn_m2": 0, "fuente_datos": "caso"})
    assert r.status_code == 200 and r.json()["valor"]["desviador_falla_kn_m2"] == pytest.approx(200)
    uno = {"ensayos": [{"sigma1_efectivo_kn_m2": 300, "sigma3_efectivo_kn_m2": 100, "identificador": "T1"}],
           "cohesion_nula_declarada": False, "fuente_datos": "caso"}
    assert cliente.post("/suelos/envolvente", json=uno).status_code == 422
