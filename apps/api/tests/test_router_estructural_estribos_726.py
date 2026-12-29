"""#726: /estructural/inspeccion-estribos rechaza imágenes ilegibles y exige escala y límite (sin defaults)."""
import os
import sys
from pathlib import Path

import pytest

cv2 = pytest.importorskip("cv2")               # el router de visión solo se instala con requirements-vision
pytest.importorskip("ifcopenshell")

import numpy as np  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")  # valores de prueba locales: no se contacta ningún servicio
os.environ.setdefault("SUPABASE_JWT_SECRET", "secreto-de-prueba-local")

from auth import AuthenticatedUser, get_current_user  # noqa: E402
from routers.estructural import router  # noqa: E402


@pytest.fixture()
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def _png():
    ok, buf = cv2.imencode(".png", np.full((300, 200, 3), 45, dtype=np.uint8))
    return buf.tobytes()


def _post(cliente, imagen, **form):
    datos = dict(posiciones_y_csv="10,80,150", s_max_diseno_mm="75", escala_mm_por_px="1")
    datos.update(form)
    return cliente.post("/estructural/inspeccion-estribos", files={"imagen": ("f.png", imagen, "image/png")},
                        data={k: v for k, v in datos.items() if v is not None})


def test_medicion_manual_declarada(cliente):
    r = _post(cliente, _png())
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["procedencia_posiciones"] == "manual" and d["veredicto"] == "CUMPLE"


def test_imagen_ilegible_es_422(cliente):
    assert _post(cliente, b"no es una imagen").status_code == 422


@pytest.mark.parametrize("campo", ["s_max_diseno_mm", "escala_mm_por_px"])
def test_escala_y_limite_obligatorios(cliente, campo):
    assert _post(cliente, _png(), **{campo: None}).status_code == 422
    assert _post(cliente, _png(), **{campo: "0"}).status_code == 422


def test_posicion_fuera_de_la_imagen_es_422(cliente):
    assert _post(cliente, _png(), posiciones_y_csv="10,80,900").status_code == 422


def test_marcas_repetidas_son_422_y_no_cumplen(cliente):
    r = _post(cliente, _png(), posiciones_y_csv="40,40,40")
    assert r.status_code == 422 and "mismo sitio" in r.json()["detail"]


def test_openapi_y_health_no_anuncian_pinn(cliente):
    esquema = cliente.get("/openapi.json").json()
    resumen = esquema["paths"]["/estructural/analizar-nudo"]["post"]["summary"]
    assert "determinista" in resumen.lower()
    assert "nsr-10" in resumen.lower()
    assert "pinn" not in resumen.lower()

    salud = cliente.get("/estructural/salud")
    assert salud.status_code == 200
    capas = " ".join(salud.json()["capas_activas"])
    assert "pinn" not in capas.lower()
    assert "nsr-10" in capas.lower()
