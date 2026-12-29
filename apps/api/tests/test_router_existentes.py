"""Router /existentes (#549 F1): contrato uniforme, salida tipada y 422 ante datos fuera de dominio."""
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
from routers.existentes import router  # noqa: E402


@pytest.fixture()
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


CASO = dict(
    calidad_diseno_construccion="regular", estado_estructura="bueno", fecha_diseno_construccion="1990-06-01",
    grupo_uso="II", nivel_seguridad="equivalente_nueva", sistema_estructural="Pórtico de concreto DMO",
    r_sistema_a3=5.0, informacion_diseno_original="buena", r_prima_ingeniero=4.0,
    elementos=[dict(id="C1", efecto="cortante", unidad="kN", demanda_no_sismica=60.0, fuerza_sismica_fs=200.0,
                    resistencia_existente=150.0, critico_estabilidad=True)],
    pisos=[dict(piso="1", deriva_calculada=1.2, deriva_permitida=1.0)],
    deflexiones=[dict(id="L1", deflexion_calculada=8.0, deflexion_permitida=12.5)],
)


def test_evaluacion_contrato_y_cuenta(cliente):
    r = cliente.post("/existentes/evaluacion", json=CASO)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["valor"]["indice_sobreesfuerzo_estructura"] == pytest.approx(110 / 120)
    assert j["valor"]["indices_dentro_del_limite"] is True          # IS 0,917 ≤ 1; IF 1,2 ≤ 1,5 (A.10.9.2.3 a)
    assert j["aviso_responsabilidad_profesional"] and j["supuestos"]


@pytest.mark.parametrize("cambios", [dict(fecha_diseno_construccion="2015-01-01"), dict(r_prima_ingeniero=9.0),
                                      dict(calidad_diseno_construccion="excelente"), dict(campo_extra=1)])
def test_422(cliente, cambios):
    assert cliente.post("/existentes/evaluacion", json={**CASO, **cambios}).status_code == 422
