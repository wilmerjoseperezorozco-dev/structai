"""Router /geometria (#1282): salida tipada, dos soluciones declaradas, abstención con 200 y 422 ante datos imposibles."""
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
from routers.geometria import router  # noqa: E402


@pytest.fixture()
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def _tri(cliente, **datos):
    return cliente.post("/geometria/triangulo", json={"datos": datos})


def test_caso_ambiguo_entrega_los_dos_triangulos(cliente):
    r = _tri(cliente, caso="LLA", a_m=6, b_m=10, A_grados=30)
    assert r.status_code == 200, r.text
    v = r.json()["valor"]
    assert v["n_soluciones"] == 2 and len(v["soluciones"]) == 2 and all(t["verificacion"]["coincide"] for t in v["soluciones"])
    assert any("DOS" in a for a in r.json()["advertencias"]) and r.json()["aviso_responsabilidad_profesional"]


def test_degenerado_responde_200_con_abstencion_y_sin_numeros(cliente):
    v = _tri(cliente, caso="LAL", a_m=1, b_m=1, C_grados=1e-8).json()["valor"]
    assert v["abstencion"]["regla"] == "mal_condicionado" and v["soluciones"] == [] and v["n_soluciones"] is None


@pytest.mark.parametrize("datos", [
    dict(caso="LLL", a_m=1, b_m=2, c_m=9), dict(caso="LLL", a_m=True, b_m=2, c_m=2), dict(caso="LAL", a_m=1, b_m=2, C_grados=180),
    dict(caso="ALA", A_grados=100, B_grados=90, c_m=1), dict(caso="LLL", a_m=3, b_m=4, c_m=5, extra=1), dict(caso="AAA", a_m=1)])
def test_datos_imposibles_dan_422(cliente, datos):
    assert _tri(cliente, **datos).status_code == 422


def test_angulo_semejanza_y_componentes(cliente):
    a = cliente.post("/geometria/angulo", json={"angulo": {"forma": "decimal", "grados": 225}, "referencia": "azimut"}).json()["valor"]
    assert a["direccion"]["rumbo"] == "S 45°00'00.00\" W"
    s = cliente.post("/geometria/semejanza", json={"a_m": 3, "b_m": 4, "c_m": 5, "lado_conocido": "a", "valor_conocido_m": 6}).json()["valor"]
    assert (s["a_m"], s["b_m"], s["c_m"], s["razon_areas"]) == (6, 8, 10, 4)
    c = cliente.post("/geometria/componentes", json={"magnitud": 13, "direccion": "normal_al_plano",
                                                     "plano": {"modo": "pendiente", "horizontal": 12, "vertical": 5}}).json()["valor"]
    assert (c["horizontal"], c["vertical"]) == pytest.approx((5, 12))
