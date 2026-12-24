"""Router /estatica (#1238): salida tipada, abstención tipada con 200 y 422 ante datos inconsistentes."""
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
from routers.estatica import router  # noqa: E402

P = lambda x, y: {"x": x, "y": y}  # noqa: E731
VIGA = {"cuerpos": [{"id": "AB", "puntos": [P(0, 0), P(6, 0)]}],
        "apoyos": [{"id": "A", "cuerpo": "AB", "tipo": "articulacion", "punto": P(0, 0)},
                   {"id": "B", "cuerpo": "AB", "tipo": "rodillo", "punto": P(6, 0), "angulo_grados": 90}],
        "distribuidas": [{"cuerpo": "AB", "desde": P(0, 0), "hasta": P(6, 0), "q_inicio_kn_m": 10, "q_fin_kn_m": 10,
                          "angulo_grados": -90}]}
TRIANGULO = {"nudos": [P(0, 0), P(4, 0), P(2, 2)], "barras": [{"i": 0, "j": 1}, {"i": 0, "j": 2}, {"i": 1, "j": 2}],
             "apoyos": [{"nudo": 0, "tipo": "articulacion"}, {"nudo": 1, "tipo": "rodillo", "angulo_grados": 90}],
             "cargas": [{"nudo": 2, "fx_kn": 0, "fy_kn": -10}]}


@pytest.fixture()
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def test_viga_simple(cliente):
    r = cliente.post("/estatica/cuerpos-rigidos", json=VIGA)
    assert r.status_code == 200, r.text
    v = r.json()["valor"]
    assert v["determinacion"]["clasificacion"] == "isostatica"
    assert [x["ry_kn"] for x in v["reacciones"]] == pytest.approx([30, 30])
    assert v["diagramas"][0]["m_max_kn_m"] == pytest.approx(45) and v["equilibrio"]["cierra"]
    assert v["pasos"] and r.json()["aviso_responsabilidad_profesional"]


def test_hiperestatica_responde_200_con_abstencion_y_sin_numeros(cliente):
    s = {**VIGA, "apoyos": [{"id": "A", "cuerpo": "AB", "tipo": "empotramiento", "punto": P(0, 0)},
                            {"id": "B", "cuerpo": "AB", "tipo": "empotramiento", "punto": P(6, 0)}]}
    v = cliente.post("/estatica/cuerpos-rigidos", json=s).json()["valor"]
    assert v["abstencion"]["regla"] == "hiperestatica" and v["determinacion"]["grado_hiperestaticidad"] == 3
    assert v["reacciones"] is None and v["diagramas"] is None


@pytest.mark.parametrize("cambio", [
    {"apoyos": [{"id": "B", "cuerpo": "AB", "tipo": "rodillo", "punto": P(6, 0)}]},          # rodillo sin dirección
    {"apoyos": [{"id": "A", "cuerpo": "XX", "tipo": "articulacion", "punto": P(0, 0)}]},     # cuerpo inexistente
    {"cargas_puntuales": [{"cuerpo": "AB", "punto": P(3, 2), "fx_kn": 0, "fy_kn": -1}]},     # fuera del cuerpo
    {"cargas_puntuales": [{"cuerpo": "AB", "punto": P(3, 0), "fx_kn": True, "fy_kn": -1}]},  # booleano no es fuerza
    {"extra": 1},
])
def test_entradas_invalidas_son_422(cliente, cambio):
    assert cliente.post("/estatica/cuerpos-rigidos", json={**VIGA, **cambio}).status_code == 422


def test_armadura(cliente):
    r = cliente.post("/estatica/armadura", json=TRIANGULO)
    assert r.status_code == 200, r.text
    b = r.json()["valor"]["barras"]
    assert b[0]["fuerza_kn"] == pytest.approx(5) and b[1]["estado"] == "compresion"


def test_armadura_mecanismo_y_nudo_inexistente(cliente):
    s = {**TRIANGULO, "barras": [{"i": 0, "j": 1}, {"i": 0, "j": 2}]}
    assert cliente.post("/estatica/armadura", json=s).json()["valor"]["abstencion"]["regla"] == "mecanismo"
    s = {**TRIANGULO, "cargas": [{"nudo": 7, "fx_kn": 0, "fy_kn": -1}]}
    assert cliente.post("/estatica/armadura", json=s).status_code == 422


# ───────────── F3 ─────────────
def test_cable_parabolico(cliente):
    r = cliente.post("/estatica/cable", json={"modo": "parabolico", "apoyo_a": P(0, 0), "apoyo_b": P(100, 0),
                                              "w_kn_m": 20, "flecha_m": 10})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["tension_horizontal_kn"] == pytest.approx(2500)


def test_cable_modo_desconocido_es_422(cliente):
    assert cliente.post("/estatica/cable", json={"modo": "otro", "apoyo_a": P(0, 0), "apoyo_b": P(1, 0)}).status_code == 422


def test_seccion_rectangular(cliente):
    r = cliente.post("/estatica/seccion", json={"partes": [{"forma": "rectangulo", "centro": P(0, 0), "b_m": 0.3,
                                                            "h_m": 0.5, "hueco": False}]})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["ix_m4"] == pytest.approx(0.3 * 0.5 ** 3 / 12)


def test_cuerpo_3d_voladizo(cliente):
    V = lambda x, y, z: {"x": x, "y": y, "z": z}  # noqa: E731
    r = cliente.post("/estatica/cuerpo-3d", json={"apoyos": [{"id": "E", "tipo": "empotramiento", "punto": V(0, 0, 0)}],
                                                  "fuerzas": [{"punto": V(2, 1, 0), "fuerza_kn": V(0, 0, -10)}]})
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["reacciones"][0]["momento_knm"] == pytest.approx([10, -20, 0])


def test_friccion_bloque_y_banda(cliente):
    r = cliente.post("/estatica/friccion", json={"modo": "bloque", "peso_kn": 10, "base_m": 1, "altura_m": 2,
                                                 "altura_fuerza_m": 1.5, "mu_estatico": 0.4, "angulo_plano_grados": 0})
    assert r.status_code == 200 and r.json()["valor"]["falla"] == "vuelca"
    r = cliente.post("/estatica/friccion", json={"modo": "banda", "tension_floja_kn": 1, "mu_estatico": 0.3,
                                                 "angulo_contacto_grados": 180})
    assert r.status_code == 200 and r.json()["valor"]["razon_tensiones"] > 2.5


def test_armadura_espacial_tripode(cliente):
    import math
    base = [{"x": 3 * math.cos(a), "y": 3 * math.sin(a), "z": 0} for a in (0, 2 * math.pi / 3, 4 * math.pi / 3)]
    r = cliente.post("/estatica/armadura-espacial", json={
        "nudos": base + [{"x": 0, "y": 0, "z": 4}], "barras": [{"i": k, "j": 3} for k in range(3)],
        "apoyos": [{"nudo": k, "tipo": "rotula"} for k in range(3)],
        "cargas": [{"nudo": 3, "fx_kn": 0, "fy_kn": 0, "fz_kn": -12}]})
    assert r.status_code == 200, r.text
    assert [b["fuerza_kn"] for b in r.json()["valor"]["barras"]] == pytest.approx([-5, -5, -5])


def test_cuna_y_catenaria_desnivelada(cliente):
    r = cliente.post("/estatica/friccion", json={"modo": "cuna", "peso_bloque_kn": 10, "peso_cuna_kn": 0,
                                                 "angulo_cuna_grados": 10, "mu_pared": 0, "mu_cuna_bloque": 0,
                                                 "mu_piso": 0})
    assert r.status_code == 200 and r.json()["valor"]["p_subir_kn"] == pytest.approx(10 * 0.17632698, rel=1e-6)
    r = cliente.post("/estatica/cable", json={"modo": "catenaria", "apoyo_a": {"x": 0, "y": 0},
                                              "apoyo_b": {"x": 100, "y": 30}, "w0_kn_m": 1.5, "longitud_m": 130})
    assert r.status_code == 200, r.text
    v = r.json()["valor"]
    assert v["reaccion_b"]["tension_kn"] - v["reaccion_a"]["tension_kn"] == pytest.approx(45, rel=1e-9)
