"""Router /concreto/despiece (#1202, oleada 1): corte 1D contra un caso resuelto a mano y traslapo de C.12.15."""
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

RUTA = "/concreto/despiece"
KG_M_5 = math.pi / 4 * 15.9 ** 2 * 1e-6 * 7850.0                    # barra #5: 1,559 kg/m


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def test_ilp_gana_al_primer_ajuste_en_el_caso_a_mano(cliente):
    """Piezas 3,0 / 2,4 / 2,4 / 1,8 / 1,2 / 1,2 m con barras de 6 m (12 m útiles).
    Primer ajuste: [3,0 + 2,4], [2,4 + 1,8 + 1,2], [1,2] → 3 barras = 18 m.
    Óptimo: [3,0 + 1,8 + 1,2] y [2,4 + 2,4 + 1,2] → 2 barras = 12 m, sin desperdicio."""
    barras = [{"barra": "5", "largo_m": x} for x in (3.0, 2.4, 2.4, 1.8, 1.2, 1.2)]
    r = cliente.post(RUTA, json={"barras": barras, "longitudes_comerciales_m": [6.0], "precio_acero_cop_kg": 4000})
    assert r.status_code == 200, r.text
    d = r.json()["valor"]["por_diametro"][0]
    assert d["longitud_util_m"] == pytest.approx(12.0)
    assert d["comprada_ffd_m"] == pytest.approx(18.0) and d["comprada_ilp_m"] == pytest.approx(12.0)
    assert d["compra_ilp"] == [{"longitud_m": 6.0, "cantidad": 2}] and d["optimo_probado"]
    assert d["desperdicio_ilp"] == pytest.approx(0.0, abs=1e-9) and d["desperdicio_ffd"] == pytest.approx(1 / 3)
    assert d["kg_ahorrados"] == pytest.approx(6.0 * KG_M_5, rel=1e-6)
    assert d["cop_ahorrados"] == pytest.approx(6.0 * KG_M_5 * 4000, rel=1e-6)


def test_traslapo_clase_b_de_c1215_a_mano(cliente):
    """#5, f'c 28, fy 420: ℓd = fy/(1,4·√f'c)·db = 420/(1,4·5,2915)·15,9 = 901 mm (C.12.2.2); clase B: 1,3·ℓd = 1 172 mm.
    Una barra continua de 15 m con barras de 12 m: un empalme → piezas 12 m y 15 + 1,172 − 12 = 4,172 m."""
    ld = 420 / (1.4 * math.sqrt(28)) * 15.9
    tr = 1.3 * ld / 1000
    r = cliente.post(RUTA, json={"barras": [{"barra": "5", "largo_m": 15.0}], "longitudes_comerciales_m": [12.0]})
    assert r.status_code == 200, r.text
    d = r.json()["valor"]["por_diametro"][0]
    assert d["traslapo_m"] == pytest.approx(tr, rel=1e-9)
    assert d["piezas"] == 2
    assert d["longitud_util_m"] == pytest.approx(15.0 + tr, abs=0.011)      # piezas redondeadas al centímetro
    assert any("clase B" in a for a in r.json()["advertencias"])


def test_traslapo_declarado_reemplaza_al_normativo(cliente):
    r = cliente.post(RUTA, json={"barras": [{"barra": "5", "largo_m": 15.0}], "longitudes_comerciales_m": [12.0],
                                 "traslapo_m": {"5": 0.8}})
    assert r.json()["valor"]["por_diametro"][0]["traslapo_m"] == pytest.approx(0.8)


def test_cantidad_multiplica_y_varios_diametros(cliente):
    r = cliente.post(RUTA, json={"barras": [{"barra": "4", "largo_m": 2.9, "cantidad": 10},
                                            {"barra": "6", "largo_m": 5.5, "cantidad": 4}], "longitudes_comerciales_m": [6.0]})
    v = r.json()["valor"]
    assert [d["barra"] for d in v["por_diametro"]] == ["4", "6"]
    d4 = v["por_diametro"][0]
    assert d4["comprada_ilp_m"] == pytest.approx(30.0)                    # dos piezas de 2,9 m por barra de 6 m
    assert v["kg_comprados_ilp"] == pytest.approx(sum(d["kg_comprados_ilp"] for d in v["por_diametro"]))


@pytest.mark.parametrize("cuerpo", [
    {"barras": [{"barra": "14", "largo_m": 5}]},                           # #14 no se traslapa en tracción
    {"barras": [{"barra": "5", "largo_m": 5, "cantidad": 5000}]},
    {"barras": [{"barra": "5", "largo_m": 5}], "longitudes_comerciales_m": [2.0]},
    {"barras": [{"barra": "5", "largo_m": 5}], "campo": 1},
    {"barras": []},
])
def test_entradas_invalidas_son_422(cliente, cuerpo):
    assert cliente.post(RUTA, json=cuerpo).status_code == 422


def test_exceso_de_barras_es_422(cliente):
    r = cliente.post(RUTA, json={"barras": [{"barra": "5", "largo_m": 5, "cantidad": 1000}] * 5})
    assert r.status_code == 422 and "4000" in r.text


def test_traslapo_superior_usa_psi_t_1_3(cliente):
    """#1299 (C.12.2.4(a)): misma barra #5 de 15 m, inferior y superior. Clase B: 1,3·ℓd contra 1,3·1,3·ℓd."""
    ld = 420 / (1.4 * math.sqrt(28)) * 15.9 / 1000
    r = cliente.post(RUTA, json={"barras": [{"barra": "5", "largo_m": 15.0, "cantidad": 2},
                                            {"barra": "5", "largo_m": 15.0, "cantidad": 2, "superior": True}],
                                 "longitudes_comerciales_m": [12.0], "fc_mpa": 28, "fy_mpa": 420})
    assert r.status_code == 200, r.text
    d = r.json()["valor"]["por_diametro"][0]
    assert d["traslapo_m"] == pytest.approx(1.3 * ld) and d["traslapo_superior_m"] == pytest.approx(1.69 * ld)
    # 4 barras de 15 m con un empalme cada una: 12 + (3 + t) con t según su posición
    assert d["longitud_util_m"] == pytest.approx(4 * 15 + 2 * 1.3 * ld + 2 * 1.69 * ld)
    assert d["piezas"] == 8


def test_sin_barras_superiores_advierte(cliente):
    r = cliente.post(RUTA, json={"barras": [{"barra": "5", "largo_m": 5.0}]})
    assert r.status_code == 200 and r.json()["valor"]["por_diametro"][0]["traslapo_superior_m"] is None
    assert any("ψt = 1,3" in a for a in r.json()["advertencias"])
