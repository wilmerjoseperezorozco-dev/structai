"""Router /topovia: contrato uniforme, 422 en datos fuera de dominio y autenticación."""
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
from routers.topovia import router  # noqa: E402

CAMPOS = ("unidad_si", "ecuacion", "referencia_normativa", "supuestos", "en_borde_dominio", "aviso_responsabilidad_profesional")
CUADRADO = dict(vertices=[dict(id=f"V{i}", angulo_interior_deg=90.0, distancia_al_siguiente_m=100.0) for i in range(4)],
                azimut_inicial_deg=0.0, norte_inicial_m=1000.0, este_inicial_m=1000.0, orden="topografico",
                metodo="bowditch")


@pytest.fixture()
def cliente():
    limiter.reset()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def _con_contrato(cuerpo):
    for nombre, res in cuerpo.items():
        for campo in CAMPOS:
            assert campo in res, f"{nombre} sin {campo}"


def test_salud_declara_lo_no_expuesto(cliente):
    r = cliente.get("/topovia/salud")
    assert r.status_code == 200
    assert any("/vias/geometrico" in x for x in r.json()["no_expuesto"])


def test_poligonal(cliente):
    r = cliente.post("/topovia/poligonal-cerrada", json=CUADRADO)
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert set(cuerpo) == {"cierre_angular", "cierre_lineal", "coordenadas_compensadas"}
    _con_contrato(cuerpo)
    assert cuerpo["coordenadas_compensadas"]["valor"][1]["norte_m"] == pytest.approx(1100.0)


def test_volumenes(cliente):
    sec = [[-5.0, 2.0], [5.0, 2.0]]
    r = cliente.post("/topovia/volumenes", json=dict(secciones=[dict(abscisa_m=0.0, puntos=sec),
                                                                dict(abscisa_m=20.0, puntos=sec)],
                                                     factor_conversion_corte=1.0))
    assert r.status_code == 200, r.text
    _con_contrato(r.json())
    assert r.json()["volumenes"]["valor"]["corte_m3"] == pytest.approx(400.0)


def test_curva(cliente):
    r = cliente.post("/topovia/curva-circular", json=dict(radio_m=100.0, deflexion_deg=90.0, pi_abscisa_m=500.0,
                                                          intervalo_m=10.0))
    assert r.status_code == 200, r.text
    _con_contrato(r.json())


def test_metodo_desconocido_responde_422(cliente):
    r = cliente.post("/topovia/poligonal-cerrada", json={**CUADRADO, "metodo": "minimos_cuadrados"})
    assert r.status_code == 422


def test_sin_autenticacion_rechaza():
    limiter.reset()
    app = FastAPI()
    app.include_router(router)
    r = TestClient(app).post("/topovia/curva-circular", json=dict(radio_m=100.0, deflexion_deg=30.0, pi_abscisa_m=500.0,
                                                                  intervalo_m=10.0))
    assert r.status_code in (401, 403)
