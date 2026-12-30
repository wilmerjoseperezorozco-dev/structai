"""Router /aquai/hidrologia/caudal-regional (#598): versión 2 por área y lluvia (#1562), con sus abstenciones."""
import os
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "packages" / "structai"))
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
    # ln Q = −6,24473 + 0,64811·ln 100 + 1,016202·ln 2000 → Q = 86,83 m³/s; IC90 = 0,3228·Q a 2,8801·Q
    r = cliente.post(URL, json={"area_km2": 100, "lluvia_media_anual_mm": 2000, "periodo_retorno_anios": 10, "region": "Andina"})
    assert r.status_code == 200
    d = r.json()
    assert d["caudal_m3s"] == pytest.approx(86.83, abs=0.02)
    assert d["ic90_inferior_m3s"] == pytest.approx(28.03, abs=0.02)
    assert d["ic90_superior_m3s"] == pytest.approx(250.09, abs=0.1)
    assert d["uso"] == "tamizaje" and any("no caudal de diseño" in a for a in d["advertencias"])


def test_amazonia_se_abstiene_con_422(cliente):
    r = cliente.post(URL, json={"area_km2": 100, "lluvia_media_anual_mm": 2000, "region": "Amazonia"})
    assert r.status_code == 422
    assert "ABSTENCIÓN" in r.json()["detail"] and "Amazonía" in r.json()["detail"]


@pytest.mark.parametrize("area", [2, 30000])
def test_area_fuera_del_rango_calibrado_da_422(cliente, area):
    assert cliente.post(URL, json={"area_km2": area, "lluvia_media_anual_mm": 2000, "region": "Andina"}).status_code == 422


def test_campo_desconocido_se_rechaza(cliente):
    assert cliente.post(URL, json={"area_km2": 100, "lluvia_media_anual_mm": 2000, "region": "Andina", "factor": 2}).status_code == 422


def test_rio_sin_agua_se_abstiene_con_422(cliente):
    r = cliente.post(URL, json={"area_km2": 100, "lluvia_media_anual_mm": 2000, "region": "Andina", "caudal_medio_m3s": 0.5})
    assert r.status_code == 422 and "captaciones" in r.json()["detail"]
