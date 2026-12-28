"""Rutas de los modelos numéricos: catálogo y un caso por familia."""
import json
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
from routers.numerico import router  # noqa: E402

CASOS = json.loads((Path(__file__).parent / "datos" / "solicitudes_validas.json").read_text(encoding="utf8"))["/numerico/caso"]


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


@pytest.mark.parametrize("caso", CASOS, ids=lambda c: c["problema"]["familia"])
def test_cada_familia_resuelve_su_caso(cliente, caso):
    r = cliente.post("/numerico/caso", json=caso)
    assert r.status_code == 200, r.text
    v = r.json()["valor"]
    assert v["fiable"] and v["convergencia"][-1]["error_porcentaje"] <= v["tolerancia_porcentaje"]
    assert cliente.post("/numerico/caso", json={"problema": {**caso["problema"], "inventado": 1}}).status_code == 422


def test_catalogo_y_error_entendible(cliente):
    c = cliente.get("/numerico/familias").json()
    assert len(c["familias"]) == 7 and {x["problema"]["familia"] for x in CASOS} == {f["familia"] for f in c["familias"]}
    mal = next(x for x in CASOS if x["problema"]["familia"] == "diferencias_finitas")
    r = cliente.post("/numerico/caso", json={"problema": {**mal["problema"], "tiempo_anos": 400}})
    assert r.status_code == 422 and "Tv" in r.text
