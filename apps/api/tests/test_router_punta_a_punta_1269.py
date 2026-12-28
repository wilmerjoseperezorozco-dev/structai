"""#1269: /orquestador/portico-punta-a-punta encadena diseño por pisos, análisis final, cartilla y despiece."""
import json
import os
import sys

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")  # valores de prueba locales: no se contacta ningún servicio
os.environ.setdefault("SUPABASE_JWT_SECRET", "secreto-de-prueba-local")

from auth import AuthenticatedUser, get_current_user  # noqa: E402
from rate_limit import limiter  # noqa: E402
from routers.orquestador_api import router  # noqa: E402

RUTA = "/orquestador/portico-punta-a-punta"
PORT = {"luces_m": [5.0], "alturas_piso_m": [3.0, 3.0], "carga_muerta_kn_m": 20.0, "carga_viva_kn_m": 8.0,
        "calidad_concreto": "4000", "perfil_suelo": "D", "municipio": "Barranquilla", "departamento": "Atlántico",
        "columnas_mm": [400, 500], "bases_mm": [300], "alturas_viga_mm": [450, 550], "precio_acero_cop_kg": 5000}


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def test_punta_a_punta_completo_con_cartilla_y_compra(cliente):
    r = cliente.post(RUTA, json=PORT)
    assert r.status_code == 200, r.text
    v = r.json()["valor"]
    assert v["completo"] is True and v["fase_detenida"] is None
    assert [f["fase"] for f in v["fases"]] == ["diseno_por_pisos", "analisis_final", "cartilla", "despiece"]
    assert all(c["equilibrio"]["cierra"] for c in v["analisis"]["casos"])
    assert {x["marca"][:2] for x in v["cartilla"]} == {"A-", "V1", "V2", "C1", "C2"}     # A-: arranques (#1295)
    assert v["arranque"]["altura_minima_cimentacion_mm"] > v["arranque"]["embebido_mm"]
    assert v["despiece"]["por_diametro"] and all(d["cop_ilp"] > 0 for d in v["despiece"]["por_diametro"])
    assert v["por_pisos"]["optimalidad"]["optimo_global_demostrado"] is False


@pytest.mark.parametrize("cambio", [{"longitudes_comerciales_m": [2.0]}, {"precio_acero_cop_kg": -1},
                                    {"alturas_piso_m": [3.0] * 11}, {"campo_inventado": 1}])
def test_punta_a_punta_422(cliente, cambio):
    assert cliente.post(RUTA, json={**PORT, **cambio}).status_code == 422


@pytest.mark.parametrize("ruta", ["portico-integral", "portico-pareto", "portico-por-pisos", "portico-punta-a-punta"])
def test_un_municipio_mal_escrito_dice_cual_es_el_error(cliente, ruta):
    """Antes respondía 500 «Error interno del servidor»: MunicipioNoEncontrado no era ValueError."""
    with open(os.path.join(os.path.dirname(__file__), "datos", "solicitudes_validas.json"), encoding="utf-8") as f:
        datos = json.load(f)
    limiter.reset()
    r = cliente.post(f"/orquestador/{ruta}", json={**datos[f"/orquestador/{ruta}"][0], "municipio": "Pereiraa"})
    assert r.status_code == 422 and "Pereiraa" in r.text
