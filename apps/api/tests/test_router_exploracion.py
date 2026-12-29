"""Router /exploracion: contrato uniforme y 422 con la norma citada (regla 1)."""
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
from rate_limit import limiter  # noqa: E402
from routers.exploracion import router  # noqa: E402

CAMPOS = ("unidad_si", "ecuacion", "referencia_normativa", "supuestos", "en_borde_dominio", "aviso_responsabilidad_profesional")
TERRENO = dict(ubicacion="lote", relieve_local_1km_m=3.0, fraccion_pendiente_suave_5km=0.95, relieve_5km_m=30.0)
SOLICITUD = dict(niveles=5, carga_max_servicio_kn=2500.0, planta_ancho_m=15.0, planta_largo_m=25.0,
                 profundidad_excavacion_m=0.0, cimentacion="zapatas", suelo="desconocido", amenaza_sismica="baja",
                 terreno=TERRENO)


@pytest.fixture()
def cliente():
    limiter.reset()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def test_salud(cliente):
    assert cliente.get("/exploracion/salud").status_code == 200


def test_responde_con_el_contrato_uniforme(cliente):
    r = cliente.post("/exploracion/pre-diseno", json=SOLICITUD)
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert cuerpo, "debe devolver al menos un resultado"
    for nombre, res in cuerpo.items():
        for campo in CAMPOS:
            assert campo in res, f"{nombre} sin {campo}"
        assert "Ley 400" in res["aviso_responsabilidad_profesional"]


def test_categoria_media_para_cinco_niveles(cliente):
    cuerpo = cliente.post("/exploracion/pre-diseno", json=SOLICITUD).json()
    assert any(r["valor"] == "media" or (isinstance(r["valor"], dict) and r["valor"].get("categoria") == "media")
               for r in cuerpo.values()), cuerpo


def test_planta_incompleta_responde_422_con_la_norma(cliente):
    r = cliente.post("/exploracion/pre-diseno", json={**SOLICITUD, "planta_largo_m": None})
    assert r.status_code == 422
    assert "H.3.2.5" in r.text


def test_municipio_con_metricas_del_lote_se_rechaza(cliente):
    terreno = {**TERRENO, "ubicacion": "municipio"}
    r = cliente.post("/exploracion/pre-diseno", json={**SOLICITUD, "terreno": terreno})
    assert r.status_code == 422


def test_requiere_autenticacion():
    limiter.reset()
    app = FastAPI()
    app.include_router(router)
    r = TestClient(app).post("/exploracion/pre-diseno", json=SOLICITUD)
    assert r.status_code in (401, 403)
