"""Contrato entre la pantalla de cimentaciones y los motores: las solicitudes que arma el formulario (comprobadas en
apps/web/e2e/cimentaciones.spec.ts) se responden y dan lo mismo que la respuesta guardada con que se prueba la pantalla."""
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
from routers import concreto, pilotes  # noqa: E402

DATOS = Path(__file__).resolve().parents[2] / "web" / "e2e" / "datos" / "cimentaciones.json"
CASOS = json.loads(DATOS.read_text(encoding="utf-8"))


def _igual(a, b, donde="valor"):
    if isinstance(b, dict):
        assert set(a) == set(b), donde
        for k in b:
            _igual(a[k], b[k], f"{donde}.{k}")
    elif isinstance(b, list):
        assert len(a) == len(b), donde
        for i, (x, y) in enumerate(zip(a, b)):
            _igual(x, y, f"{donde}[{i}]")
    elif isinstance(b, float) and not isinstance(a, bool):
        assert a == pytest.approx(b, rel=1e-6, abs=1e-9), donde
    else:
        assert a == b, donde


@pytest.mark.parametrize("nombre", sorted(CASOS))
def test_la_respuesta_guardada_es_la_del_motor(nombre):
    app = FastAPI()
    app.include_router(concreto.router)
    app.include_router(pilotes.router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    caso = CASOS[nombre]
    r = TestClient(app).post(caso["ruta"], json=caso["solicitud"])
    assert r.status_code == 200, r.text
    _igual(r.json()["valor"], caso["respuesta"]["valor"])
