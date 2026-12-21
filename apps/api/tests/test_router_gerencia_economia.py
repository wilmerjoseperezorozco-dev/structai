"""Router /gerencia/economia (#1244)."""
import os
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")  # valores locales: no se contacta ningún servicio
os.environ.setdefault("SUPABASE_JWT_SECRET", "secreto-de-prueba-local")

from auth import AuthenticatedUser, get_current_user  # noqa: E402
from rate_limit import limiter  # noqa: E402
from routers.gerencia import router  # noqa: E402

ALT = {"nombre": "A", "inversion_inicial": 1000, "ingresos": [500, 500, 500], "costos": [0, 0, 0], "valor_residual": 0}
CASOS = {
    "tasas": {"tasa": {"valor": 0.12, "tipo": "nominal", "periodo": "anio", "capitalizacion": "mes",
                       "modalidad": "vencida"}, "periodo_objetivo": "mes", "numero_periodos": 12},
    "alternativas": {"alternativas": [ALT], "tasa_descuento": 0.1, "periodo": "anio", "base_precios": "corrientes",
                     "permite_no_hacer": True},
    "sensibilidad": {"alternativa": ALT, "tasa_descuento": 0.1, "periodo": "anio", "variaciones": [-0.1, 0.1]},
    "depreciacion": {"metodo": "linea_recta", "costo": 1000, "valor_residual": 100, "vida_periodos": 5},
}


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


@pytest.mark.parametrize("ruta", CASOS)
def test_responde_con_contrato(cliente, ruta):
    limiter.reset()
    r = cliente.post(f"/gerencia/economia/{ruta}", json=CASOS[ruta])
    assert r.status_code == 200, r.text
    assert r.json()["valor"]["pasos"] and r.json()["advertencias"]


def test_vidas_distintas_y_tasa_sin_periodo_dan_422(cliente):
    limiter.reset()
    corta = {**ALT, "nombre": "B", "ingresos": [900], "costos": [0]}
    r = cliente.post("/gerencia/economia/alternativas", json={**CASOS["alternativas"], "alternativas": [ALT, corta]})
    assert r.status_code == 422 and "vidas distintas" in r.text
    sin = {k: v for k, v in CASOS["alternativas"].items() if k != "periodo"}
    assert cliente.post("/gerencia/economia/alternativas", json=sin).status_code == 422
