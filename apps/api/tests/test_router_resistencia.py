"""Router /resistencia (#1239): salida tipada, abstención tipada con 200 y 422 ante datos inconsistentes."""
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
from routers.resistencia import router  # noqa: E402


@pytest.fixture()
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def test_axial_termico(cliente):
    r = cliente.post("/resistencia/axial", json={"apoyos": "empotrado_empotrado", "tramos": [
        {"longitud_m": 2, "area_mm2": 100, "e_mpa": 2e5, "alfa_por_c": 12e-6, "delta_t_c": 50}]})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["tramos"][0]["esfuerzo_mpa"] == pytest.approx(-120)


def test_axial_carga_en_nudo_inexistente_es_422(cliente):
    r = cliente.post("/resistencia/axial", json={"apoyos": "empotrado_libre", "cargas": [{"nudo": 3, "p_kn": 1}],
                                                 "tramos": [{"longitud_m": 1, "area_mm2": 1, "e_mpa": 1}]})
    assert r.status_code == 422


def test_torsion_maciza(cliente):
    r = cliente.post("/resistencia/torsion", json={"seccion": {"tipo": "circular_maciza", "d_mm": 50}, "t_knm": 1,
                                                   "g_mpa": 8e4, "longitud_m": 1})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["tau_max_mpa"] == pytest.approx(40.74, rel=1e-3)


def test_flexion_rectangular(cliente):
    r = cliente.post("/resistencia/flexion", json={"rectangulos": [{"b_mm": 200, "h_mm": 400, "x_mm": 0, "y_mm": 0,
                                                                    "hueco": False}],
                                                   "mx_knm": 50, "my_knm": 0, "n_kn": 0, "vy_kn": 100})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["tau_max_mpa"] == pytest.approx(1.875)


def test_esfuerzos_con_material_ductil(cliente):
    r = cliente.post("/resistencia/esfuerzos", json={"sigma_x_mpa": 80, "sigma_y_mpa": -40, "tau_xy_mpa": 25,
                                                     "material": {"tipo": "ductil", "fy_mpa": 250}})
    assert r.status_code == 200, r.text
    assert {c["criterio"] for c in r.json()["valor"]["criterios"]} == {"tresca", "von_mises"}


def test_recipiente_grueso_se_abstiene(cliente):
    r = cliente.post("/resistencia/recipiente", json={"forma": "cilindrico", "presion_mpa": 2, "radio_interior_mm": 50,
                                                      "espesor_mm": 10})
    assert r.status_code == 200 and r.json()["valor"]["abstencion"]["regla"] == "pared_gruesa"


def test_material(cliente):
    pts = [(0, 0), (0.00125, 250), (0.02, 250), (0.15, 400), (0.2, 380)]
    r = cliente.post("/resistencia/material", json={"puntos": [{"deformacion": e, "esfuerzo_mpa": s} for e, s in pts]})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["fy_mpa"] == pytest.approx(250)


# ───────────── F3 ─────────────
def test_combinada(cliente):
    r = cliente.post("/resistencia/combinada", json={"seccion": {"tipo": "circular_maciza", "d_mm": 60}, "x_mm": 0,
                                                     "y_mm": 30, "n_kn": 0, "mx_knm": 1, "my_knm": 0, "t_knm": 1.5,
                                                     "vx_kn": 0, "vy_kn": 0,
                                                     "material": {"tipo": "ductil", "fy_mpa": 250}})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["estado"]["criterios"][1]["criterio"] == "von_mises"


def test_pandeo(cliente):
    r = cliente.post("/resistencia/pandeo", json={"e_mpa": 2e5, "fy_mpa": 250, "area_mm2": 2000, "inercia_mm4": 2e6,
                                                  "longitud_m": 4, "apoyos": "articulado_articulado", "p_kn": 300})
    assert r.status_code == 200 and r.json()["valor"]["abstencion"]["regla"] == "pandeo"


def test_eje_hiperestatico(cliente):
    t = {"seccion": {"tipo": "circular_maciza", "d_mm": 50}, "g_mpa": 8e4}
    r = cliente.post("/resistencia/eje", json={"tramos": [{"longitud_m": 1, **t}, {"longitud_m": 2, **t}],
                                               "pares": [{"nudo": 1, "t_knm": 3}], "apoyos": "empotrado_empotrado"})
    assert r.status_code == 200, r.text
    assert [x["torsor_knm"] for x in r.json()["valor"]["tramos"]] == pytest.approx([2, -1])
    assert cliente.post("/resistencia/eje", json={"tramos": [{"longitud_m": 1, **t}], "pares": [{"nudo": 4, "t_knm": 1}],
                                                  "apoyos": "empotrado_libre"}).status_code == 422


def test_pandeo_nomograma_acero(cliente):
    r = cliente.post("/resistencia/pandeo", json={"e_mpa": 2e5, "fy_mpa": 250, "area_mm2": 2000, "inercia_mm4": 2e6,
                                                  "longitud_m": 3, "criterio_k": "nomograma", "g_a": 1, "g_b": 1,
                                                  "desplazable": True, "material_columna": "acero"})
    assert r.status_code == 200, r.text
    v = r.json()["valor"]
    assert v["k"] == pytest.approx(1.3173, abs=1e-4) and v["resistencia_acero"]["phi_c"] == 0.9


def test_torsion_rectangular(cliente):
    r = cliente.post("/resistencia/torsion", json={"seccion": {"tipo": "rectangular_maciza", "b_mm": 100, "h_mm": 50},
                                                   "t_knm": 1, "g_mpa": 8e4, "longitud_m": 1})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["alfa_st_venant"] == pytest.approx(0.246, abs=1e-3)
