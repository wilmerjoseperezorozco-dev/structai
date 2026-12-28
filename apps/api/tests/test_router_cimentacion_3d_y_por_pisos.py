"""#1202 oleada 1: /orquestador/edificio-3d/cimentacion (MEDICIÓN, no diseño) y /orquestador/portico-por-pisos (solución
factible acotada). Las dos llevan su alcance en campos literales tipados (decisión de Wilmer, 2026-12-16)."""
import math
import os
import sys

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")  # valores de prueba locales: no se contacta ningún servicio
os.environ.setdefault("SUPABASE_JWT_SECRET", "secreto-de-prueba-local")

from auth import AuthenticatedUser, get_current_user  # noqa: E402
from routers.orquestador_api import router  # noqa: E402

EDIF = {"luces_x_m": [6, 6, 6], "luces_y_m": [5, 5], "alturas_piso_m": [3] * 5, "columnas_mm": [750] * 5,
        "vigas_mm": [[400, 650]] * 5, "carga_muerta_kpa": 6, "carga_viva_kpa": 1.8, "aa": 0.25, "av": 0.25,
        "perfil_suelo": "D", "divipola": "08001"}
CIM = "/orquestador/edificio-3d/cimentacion"
PISOS = "/orquestador/portico-por-pisos"
PORT = {"luces_m": [6.0, 6.0], "alturas_piso_m": [3.2, 3.0, 3.0], "carga_muerta_kn_m": 22.0, "carga_viva_kn_m": 8.0,
        "municipio": "Pereira", "departamento": "Risaralda", "perfil_suelo": "D", "capacidad": "DES",
        "columnas_mm": [400, 500, 600], "bases_mm": [300], "alturas_viga_mm": [500, 600, 700]}


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


@pytest.fixture(scope="module")
def cim(cliente):
    r = cliente.post(CIM, json={**EDIF, "q_adm_kpa": 300})
    assert r.status_code == 200, r.text
    return r.json()


def test_cimentacion_declara_que_es_medicion(cim):
    a = cim["valor"]["alcance"]
    assert a["es_herramienta_de_medicion"] is True and a["es_diseno_de_cimentacion"] is False
    assert a["sustituye_diseno_geotecnico"] is False and a["sustituye_diseno_estructural"] is False
    assert "no sustituye" in a["texto"].lower() and a["no_revisa"]
    assert cim["advertencias"][0] == a["texto"]


def test_cimentacion_una_zapata_por_columna_y_totales(cim):
    v = cim["valor"]
    assert len(v["zapatas"]) == 4 * 3                       # (3 + 1) × (2 + 1) ejes
    for k in ("volumen_m3", "acero_kg", "encofrado_m2"):
        assert v["totales_aisladas"][k] == pytest.approx(sum(z[k] for z in v["zapatas"]))
    for z in v["zapatas"]:
        if z["cumple"]:
            assert z["lado_mm"] >= max(z["lado_minimo_portante_mm"], z["lado_minimo_nucleo_mm"]) - 1e-6


def test_cimentacion_cota_a_mano_columna_interior(cim):
    """Columna interior: área aferente 6 × 5 = 30 m², 5 pisos, D + L = 7,8 kPa → P_serv ≥ 1 170 kN sin pesos propios.
    Con q_adm = 300 kPa la zapata necesita al menos √(1 170/300) = 1,975 m de lado."""
    assert max(z["lado_mm"] for z in cim["valor"]["zapatas"] if z["cumple"]) >= math.sqrt(1170 / 300) * 1000


def test_cimentacion_suelo_blando_mide_la_transicion(cliente):
    r = cliente.post(CIM, json={**EDIF, "q_adm_kpa": 60})
    assert r.status_code == 200, r.text
    v = r.json()["valor"]
    assert v["no_caben"] + v["sin_solucion"] > 0 and v["transicion"] is not None
    assert v["transicion"]["solucion"] in ("rectangulares", "losa", "sin_solucion")
    assert r.json()["en_borde_dominio"] is True


@pytest.mark.parametrize("cambio", [{"q_adm_kpa": 0}, {"q_adm_kpa": 5000}, {"desplante_m": 0.1},
                                    {"columnas_y_mm": [600] * 5}, {"q_adm_kpa": 300, "otro": 1}])
def test_cimentacion_422(cliente, cambio):
    datos = {**EDIF, "q_adm_kpa": 300, **cambio}
    assert cliente.post(CIM, json=datos).status_code == 422


@pytest.fixture(scope="module")
def pisos(cliente):
    r = cliente.post(PISOS, json=PORT)
    assert r.status_code == 200, r.text
    return r.json()


def test_por_pisos_declara_solucion_factible_acotada(pisos):
    o = pisos["valor"]["optimalidad"]
    assert o["tipo"] == "solucion_factible_acotada" and o["optimo_global_demostrado"] is False
    assert "factible acotada" in o["texto"].lower()
    assert pisos["advertencias"][0] == o["texto"]


def test_por_pisos_verificado_y_no_peor_que_el_uniforme(pisos):
    v = pisos["valor"]
    a, u = v["asignacion"], v["uniforme"]
    assert a is not None and a["factible"] and len(a["pisos"]) == 3
    if u is not None:
        assert a["costo_cop"] <= u["costo_cop"] + 1e-6
        assert v["ahorro_frente_uniforme_pct"] == pytest.approx(100 * (u["costo_cop"] - a["costo_cop"]) / u["costo_cop"])
    assert a["costo_cop"] == pytest.approx(sum(x["costo_viga_cop"] + x["costo_columna_cop"] for x in a["pisos"]))
    cols = [x["columna_mm"] for x in a["pisos"]]
    assert all(b <= c for c, b in zip(cols, cols[1:]))       # la columna no crece hacia arriba
    assert all(x["deriva"] is None or x["deriva"] <= 0.010 + 1e-9 for x in a["pisos"])      # A.6.4.1: 1,0 %
    assert v["biblioteca"] == 3 * 1 * 3 and v["capacidad"] == "DES"


@pytest.mark.parametrize("cambio", [{"alturas_piso_m": [3.0]}, {"alturas_piso_m": [3.0] * 11},
                                    {"columnas_mm": [400] * 5}, {"capacidad": None, "municipio": None, "departamento": None},
                                    {"calidad_concreto": "9999"}, {"perfil_suelo": "F"}])
def test_por_pisos_422(cliente, cambio):
    assert cliente.post(PISOS, json={**PORT, **cambio}).status_code == 422
