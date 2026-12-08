"""Router /aquai/hidrologia/caudal-regional (#598): primer motor graduado y VIGENTE (#613), con su abstención."""
import math
import os
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "packages" / "construdata"))
os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")  # valores de prueba locales: no se contacta ningún servicio
os.environ.setdefault("SUPABASE_JWT_SECRET", "secreto-de-prueba-local")

from auth import AuthenticatedUser, get_current_user  # noqa: E402
from rate_limit import limiter  # noqa: E402
from routers import aquai as ra  # noqa: E402

URL = "/aquai/hidrologia/caudal-regional"


@pytest.fixture()
def cliente():
    limiter.reset()
    app = FastAPI()
    app.include_router(ra.router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def test_caso_literal_100_km2_t10(cliente):
    # q_10 = 0,42671 m³/s/km² → Q = 42,67 m³/s; IC90 = Q·e^−1,7087 ≈ 7,73 a Q·e^3,2315 ≈ 1 081 m³/s
    r = cliente.post(URL, json={"area_km2": 100, "periodo_retorno_anios": 10, "region": "Andina"})
    assert r.status_code == 200
    d = r.json()
    assert d["caudal_m3s"] == pytest.approx(42.671354, rel=1e-6)
    assert d["ic90_inferior_m3s"] == pytest.approx(42.671354 * math.exp(-1.708663), rel=1e-5)
    assert d["ic90_superior_m3s"] == pytest.approx(42.671354 * math.exp(3.231511), rel=1e-5)
    assert d["uso"] == "tamizaje" and any("no caudal de diseño" in a for a in d["advertencias"])


def test_amazonia_se_abstiene_con_422(cliente):
    r = cliente.post(URL, json={"area_km2": 100, "region": "Amazonia"})
    assert r.status_code == 422
    assert "ABSTENCIÓN" in r.json()["detail"] and "Amazonía" in r.json()["detail"]


@pytest.mark.parametrize("area", [2, 30000])
def test_area_fuera_del_rango_calibrado_da_422(cliente, area):
    assert cliente.post(URL, json={"area_km2": area, "region": "Andina"}).status_code == 422


def test_campo_desconocido_se_rechaza(cliente):
    assert cliente.post(URL, json={"area_km2": 100, "region": "Andina", "factor": 2}).status_code == 422
