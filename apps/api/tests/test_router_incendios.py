"""#336: POST /incendios/hidraulica (solo hidráulica, alcance tipado) contra Hazen-Williams escrito a mano.
Datos ILUSTRATIVOS, no normativos: K = 80, P_min = 50 kPa, C = 120, d = 26,6 mm, codo 0,6 m, te lateral 1,5 m."""
import math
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
from routers.incendios import router  # noqa: E402

T25 = {"dn": "1in", "d_int_m": 0.0266, "c_hw": 120.0}
LE = [{"tipo": "codo90", "dn": "1in", "largo_m": 0.6}, {"tipo": "te_lateral", "dn": "1in", "largo_m": 1.5}]


def _hw_kpa(q_lpm, largo, d=0.0266, c=120.0):
    q = q_lpm / 60000.0
    return 10.67 * largo * q ** 1.852 / (c ** 1.852 * d ** 4.8704) * 9.81


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def _sol(tramos, operan, **kw):
    d = {"tramos": [{"a": a, "b": b, "tuberia": T25} for a, b in tramos], "alimentacion": [0, 0, 0], "operan": operan,
         "k_lpm_bar05": 80.0, "p_min_kpa": 50.0, "q_min_lpm": 0.0, "q_mangueras_lpm": 0.0,
         "fuente_demanda": "ilustrativo (prueba)", "longitudes_equivalentes": LE}
    d.update(kw)
    return d


def test_un_rociador_a_mano(cliente):
    """Q = 80·√0,5 = 56,57 L/min; P_alim = 50 + h_f(10 m) = 67,27 kPa; v = Q/(π·0,0266²/4) = 1,697 m/s."""
    r = cliente.post("/incendios/hidraulica", json=_sol([([0, 0, 0], [10, 0, 0])], [[10, 0, 0]]))
    assert r.status_code == 200, r.text
    v = r.json()["valor"]
    q = 80 * math.sqrt(0.5)
    assert v["q_total_lpm"] == pytest.approx(q, rel=1e-6)
    assert v["p_alimentacion_kpa"] == pytest.approx(50 + _hw_kpa(q, 10.0), rel=1e-6)
    assert v["v_max_m_s"] == pytest.approx(q / 60000 / (math.pi * 0.0266 ** 2 / 4), rel=1e-6)
    assert v["tramos"][0]["perdida_friccion_kpa"] == pytest.approx(_hw_kpa(q, 10.0), rel=1e-6)
    assert not v["velocidad_verificada"]


def test_alcance_tipado_sin_resistencia_al_fuego(cliente):
    r = cliente.post("/incendios/hidraulica", json=_sol([([0, 0, 0], [10, 0, 0])], [[10, 0, 0]])).json()
    a = r["valor"]["alcance"]
    assert a["solo_hidraulica"] is True
    assert a["incluye_verificacion_resistencia_fuego"] is False and a["verifica_cumplimiento_titulos_j_k"] is False
    assert a["sustituye_firma_responsable"] is False and a["sustituye_revision_bomberos"] is False
    assert a["celdas_pendientes_titulo_j"] == len(a["pendientes"]) == 6
    assert "resistencia al fuego" in r["advertencias"][0]


def test_subida_estatica_codo_y_mangueras(cliente):
    """Sube 3 m y gira: P_alim = 50 + h_f(10 + 0,6 m de codo) + h_f(3 m) + 9,81·3; Q_total = Q + 100."""
    tr = [([0, 0, 0], [0, 0, 3]), ([0, 0, 3], [10, 0, 3])]
    v = cliente.post("/incendios/hidraulica", json=_sol(tr, [[10, 0, 3]], q_mangueras_lpm=100.0)).json()["valor"]
    q = 80 * math.sqrt(0.5)
    assert v["p_alimentacion_kpa"] == pytest.approx(50 + _hw_kpa(q, 10.6) + _hw_kpa(q, 3.0) + 9.81 * 3, rel=1e-6)
    assert v["q_total_lpm"] == pytest.approx(q + 100.0, rel=1e-6)


def test_velocidad_excedida(cliente):
    r = cliente.post("/incendios/hidraulica", json=_sol([([0, 0, 0], [10, 0, 0])], [[10, 0, 0]], v_max_m_s=1.5)).json()
    assert r["en_borde_dominio"] and r["valor"]["velocidad_verificada"]
    assert any("velocidad" in x for x in r["advertencias"][1:])


@pytest.mark.parametrize("kw", [{"k_lpm_bar05": 0}, {"fuente_demanda": ""}, {"extra": 1},
                                {"longitudes_equivalentes": LE + LE[:1]}])
def test_422_entradas(cliente, kw):
    assert cliente.post("/incendios/hidraulica", json=_sol([([0, 0, 0], [10, 0, 0])], [[10, 0, 0]], **kw)).status_code == 422


def test_422_sin_longitud_equivalente(cliente):
    tr = [([0, 0, 0], [0, 0, 3]), ([0, 0, 3], [10, 0, 3])]
    r = cliente.post("/incendios/hidraulica", json=_sol(tr, [[10, 0, 3]], longitudes_equivalentes=[]))
    assert r.status_code == 422 and "longitud equivalente" in r.json()["detail"]
