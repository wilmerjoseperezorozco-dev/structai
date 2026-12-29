"""Oleada 2 de #1202: /concreto/pedestal, /concreto/figuras-acero y /concreto/transporte-acero contra cálculo a mano."""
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

A = lambda d: math.pi / 4 * d ** 2  # noqa: E731


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def _post(c, ruta, datos, codigo=200):
    r = c.post(ruta, json=datos)
    assert r.status_code == codigo, r.text
    return r.json()


def test_pedestal_a_mano(cliente):
    """c = 500, Pu = 2 000 kN, f'c = 28: ρ ≥ 1 % → Ast ≥ 2 500 mm². Candidatos: 16#5 = 3 177, 12#6 = 3 438, 8#7 = 3 097:
    gana 8#7. φPn,max = 0,65·0,75·[0,85·28·(250 000 − 3 097) + 420·3 097]/1000 = 3 498 kN; aplastamiento
    0,65·0,85·28·250 000 = 3 867,5 kN; ℓdc = máx(0,24·420·22,2/√28; 0,043·420·22,2; 200) = 422,9 mm ≤ 600 − 75."""
    r = _post(cliente, "/concreto/pedestal", {"lado_mm": 500, "altura_libre_mm": 600, "pu_kn": 2000, "fc_mpa": 28,
                                              "h_zapata_mm": 600})
    v = r["valor"]
    ast = 8 * A(22.2)
    assert v["cumple"] and v["barras"] == "8#7" and v["as_mm2"] == pytest.approx(ast)
    assert v["phi_pn_max_kn"] == pytest.approx(0.65 * 0.75 * (0.85 * 28 * (250000 - ast) + 420 * ast) / 1000)
    assert v["phi_aplastamiento_kn"] == pytest.approx(0.65 * 0.85 * 28 * 250000 / 1000)
    assert v["ld_compresion_mm"] == pytest.approx(0.24 * 420 * 22.2 / math.sqrt(28))
    assert v["esbeltez"] == pytest.approx(600 / 150)


def test_pedestal_que_no_cabe_lo_dice(cliente):
    r = _post(cliente, "/concreto/pedestal", {"lado_mm": 300, "altura_libre_mm": 600, "pu_kn": 2000, "fc_mpa": 21,
                                              "h_zapata_mm": 500})
    assert not r["valor"]["cumple"] and "C.10.14.1" in r["valor"]["motivo_fallo"]      # 0,65·0,85·21·90 000 = 1 044 kN < Pu
    assert r["advertencias"][0].startswith("NO CUMPLE")


def test_figuras_a_mano(cliente):
    """#5, f'c = 21: ld = 420/(1,4·√21)·15,9 = 1 040,9 mm; B = 1,3·ld = 1 353 mm; compresión 0,071·420·15,9 = 474,1 mm;
    ldh = 0,24·420/√21·15,9 = 349,7 mm; 90° = 12db = 190,8 mm; doblado 6db = 95,4 mm (Tabla C.7.2)."""
    r = _post(cliente, "/concreto/figuras-acero", {"barra": "5", "fc_mpa": 21, "traslapo": {"longitud_mm": 1000},
                                                   "gancho": {"angulo_deg": 90, "extension_mm": 200}})
    n = r["valor"]["normativas"]
    ld = 420 / (1.4 * math.sqrt(21)) * 15.9
    assert n["ld_traccion_mm"] == pytest.approx(ld)
    assert n["traslapo_traccion_b_mm"] == pytest.approx(1.3 * ld) and n["traslapo_traccion_a_mm"] == pytest.approx(ld)
    assert n["traslapo_compresion_mm"] == pytest.approx(0.071 * 420 * 15.9)
    assert n["ldh_mm"] == pytest.approx(0.24 * 420 / math.sqrt(21) * 15.9)
    assert n["extension_90_mm"] == pytest.approx(12 * 15.9) and n["diametro_doblado_mm"] == pytest.approx(6 * 15.9)
    t, g = r["valor"]["hallazgos"]
    assert not t["cumple"] and t["valor_recomendado_mm"] == 1400 and t["norma"] == "C.12.15.1"
    assert g["cumple"] and not r["valor"]["cumple_todo"]


def test_figuras_barra_grande_sin_traslapo(cliente):
    r = _post(cliente, "/concreto/figuras-acero", {"barra": "14", "fc_mpa": 28})
    n = r["valor"]["normativas"]
    assert n["traslapo_traccion_b_mm"] is None and n["extension_135_mm"] is None and n["diametro_doblado_estribo_mm"] is None
    assert any("C.12.14.2.1" in a for a in r["advertencias"])


VEH = {"nombre": "camioneta", "largo_carga_m": 2.0, "capacidad_kg": 500, "rendimiento_km_gal": 25}


def test_transporte_a_mano(cliente):
    """10 piezas #4 de 1,85 m caben en 2 m: corte en tienda. 3 por varilla de 6 m → 4 varillas. Acero 18,5 m × 1,0127 kg/m;
    1 viaje; 20 km/25 km/gal = 0,8 gal; CO₂ = 0,8·10,2765."""
    r = _post(cliente, "/concreto/transporte-acero", {"piezas_m": [1.85] * 10, "barra": "4", "vehiculo": VEH, "km_ida_vuelta": 20})
    v = r["valor"]
    kg_m = A(12.7) * 1e-6 * 7850
    assert v["estrategia"] == "corte en tienda" and v["varillas_compradas"] == 4 and v["viajes"] == 1
    assert v["acero_kg"] == pytest.approx(18.5 * kg_m) and v["galones"] == pytest.approx(0.8)
    assert v["co2_transporte_kg"] == pytest.approx(0.8 * 10.2765) and v["corte_optimo"]


def test_transporte_inviable_sin_empalmes(cliente):
    r = _post(cliente, "/concreto/transporte-acero", {"piezas_m": [3.0], "barra": "4", "vehiculo": VEH, "km_ida_vuelta": 20})
    assert r["valor"]["estrategia"] == "inviable" and r["valor"]["varillas_compradas"] == 0 and r["en_borde_dominio"]


@pytest.mark.parametrize("ruta, datos", [
    ("/concreto/pedestal", {"lado_mm": 500, "altura_libre_mm": 600, "pu_kn": 0, "fc_mpa": 28, "h_zapata_mm": 600}),
    ("/concreto/figuras-acero", {"barra": "12", "fc_mpa": 21}),
    ("/concreto/figuras-acero", {"barra": "5", "fc_mpa": 21, "gancho": {"angulo_deg": 45, "extension_mm": 100}}),
    ("/concreto/transporte-acero", {"piezas_m": [], "barra": "4", "vehiculo": VEH, "km_ida_vuelta": 20}),
    ("/concreto/transporte-acero", {"piezas_m": [1.0], "barra": "4", "vehiculo": {**VEH, "largo_carga_m": 0.2}, "km_ida_vuelta": 20}),
])
def test_422(cliente, ruta, datos):
    _post(cliente, ruta, datos, 422)
