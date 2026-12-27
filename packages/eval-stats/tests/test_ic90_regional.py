"""El criterio preregistrado de #1566 y el armado de intervalos, con datos inventados."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts", "hidro"))

import ic90_regional as ic


def _tabla(cob, ancho=1.0):
    return {T: {k: {r: {"cobertura": cob[k], "ancho_mediano": ancho if k != "C" else ancho / 2} for r in ic.DECIDEN} for k in ("N", "R", "C")} for T in ic.TS}


def test_gana_el_mas_angosto_de_los_admisibles():
    assert ic.decidir(_tabla({"N": 0.7, "R": 0.9, "C": 0.86}))["ganador"] == "C"
    assert ic.decidir(_tabla({"N": 0.7, "R": 0.9, "C": 0.84}))["ganador"] == "R"
    assert ic.decidir(_tabla({"N": 0.7, "R": 0.8, "C": 0.84}))["ganador"] is None


def test_un_periodo_por_debajo_del_piso_lo_descarta():
    t = _tabla({"N": 0.7, "R": 0.9, "C": 0.9})
    t[50]["C"]["Caribe"]["cobertura"] = 0.79
    assert ic.decidir(t)["ganador"] == "R"


def test_veredicto_h1():
    assert ic.veredicto_h1({"cobertura": 0.7, "ic95": [0.6, 0.85]}) == "CONFIRMADA"
    assert ic.veredicto_h1({"cobertura": 0.7, "ic95": [0.5, 0.91]}) == "NO_CONCLUYENTE"
    assert ic.veredicto_h1({"cobertura": 0.8, "ic95": [0.7, 0.85]}) == "NO_CONFIRMADA"


def test_una_region_desplazada_falla_con_el_nacional_y_se_corrige_con_el_regional():
    rng = np.random.default_rng(5)
    region = np.array(["A"] * 200 + ["B"] * 60)
    area = np.exp(rng.uniform(2, 8, 260))
    q = area * np.exp(rng.normal(0, 0.5, 260) + np.where(region == "B", -1.5, 0.0))
    v, _ = ic.validar(area, q, region, ~np.eye(260, dtype=bool), {"N": ("N", 0), "R": ("R", 0), "C": ("C", 30.0)})
    b = region == "B"
    assert v["N"]["dentro"][b].mean() < 0.85 < v["R"]["dentro"][b].mean()
    assert v["N"]["bajo"][b].sum() == (~v["N"]["dentro"][b]).sum()


def test_sin_datos_regionales_suficientes_cae_al_nacional_y_lo_cuenta():
    region = np.array(["A"] * 40 + ["B"] * 5)
    area = np.ones(45)
    q = np.exp(np.random.default_rng(6).normal(size=45))
    v, _ = ic.validar(area, q, region, ~np.eye(45, dtype=bool), {"R": ("R", 0)})
    assert v["R"]["respaldo"][40:].all() and not v["R"]["respaldo"][:40].any()


def test_distancia_conocida():
    # Un grado de latitud con radio de 6.371 km: 111,19 km.
    assert abs(ic.distancias_km(np.array([0.0, 1.0]), np.array([0.0, 0.0]))[0, 1] - 111.19) < 0.01
