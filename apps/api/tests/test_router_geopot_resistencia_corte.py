"""Router /geopot: corte directo y triaxial (#447). La respuesta es exactamente la salida tipada del motor."""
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
from routers.geopot import motor_geopot as mg, router  # noqa: E402

CD = dict(probetas=[dict(sigma_normal_kpa=s, tau_pico_kpa=t, tau_residual_kpa=r)
                    for s, t, r in [(100, 70, 50), (200, 125, 95), (300, 185, 140)]])
CD_NEGATIVA = dict(probetas=[dict(sigma_normal_kpa=s, tau_pico_kpa=t) for s, t in [(100, 30), (200, 110), (300, 200)]])
TX = [
    dict(tipo="UU", ensayos=[dict(sigma3_kpa=50, desviador_falla_kpa=96), dict(sigma3_kpa=100, desviador_falla_kpa=104)]),
    dict(tipo="CU", ensayos=[dict(sigma3_kpa=100, desviador_falla_kpa=150, u_falla_kpa=40),
                             dict(sigma3_kpa=200, desviador_falla_kpa=260, u_falla_kpa=90),
                             dict(sigma3_kpa=300, desviador_falla_kpa=370, u_falla_kpa=140)]),
    dict(tipo="CU", ensayos=[dict(sigma3_kpa=100, desviador_falla_kpa=150), dict(sigma3_kpa=200, desviador_falla_kpa=260)]),
    dict(tipo="CD", ensayos=[dict(sigma3_kpa=100, desviador_falla_kpa=200)], cohesion_nula=True),
]


@pytest.fixture(scope="module")
def cliente():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


@pytest.mark.parametrize("entrada", [CD, CD_NEGATIVA])
def test_corte_directo_igual_al_motor(cliente, entrada):
    limiter.reset()
    r = cliente.post("/geopot/laboratorio/suelos/corte-directo", json=entrada)
    assert r.status_code == 200, r.text
    assert r.json() == mg.corte_directo(mg.SolicitudCorteDirecto(**entrada)).model_dump(mode="json")


@pytest.mark.parametrize("entrada", TX)
def test_triaxial_igual_al_motor(cliente, entrada):
    limiter.reset()
    r = cliente.post("/geopot/laboratorio/suelos/triaxial", json=entrada)
    assert r.status_code == 200, r.text
    assert r.json() == mg.triaxial(mg.SolicitudTriaxial(**entrada)).model_dump(mode="json")


def test_entradas_imposibles_dan_422(cliente):
    limiter.reset()
    malo_cd = dict(probetas=[dict(sigma_normal_kpa=100, tau_pico_kpa=60)])
    assert cliente.post("/geopot/laboratorio/suelos/corte-directo", json=malo_cd).status_code == 422
    malo_tx = dict(tipo="CD", ensayos=[dict(sigma3_kpa=100, desviador_falla_kpa=200, u_falla_kpa=0)] * 2)
    r = cliente.post("/geopot/laboratorio/suelos/triaxial", json=malo_tx)
    assert r.status_code == 422 and "mismo centro" in r.text


# ── F3 consolidación y F4 enlace con geotecnia y pilotes ────────────────────

import math  # noqa: E402

import routers.geotecnia  # noqa: E402,F401  (registra el paquete motor_geotecnia)
import routers.pilotes  # noqa: E402,F401  (registra el paquete motor_pilotes)
import motor_geotecnia.contrato_api as cg  # noqa: E402
import motor_pilotes.contrato_api as cp  # noqa: E402


def _terzaghi(cv, h_mm=10.0, d_final=1.2, sigma=600):
    def u(tv):
        return 0.0 if tv <= 0 else 1 - sum(2 / m ** 2 * math.exp(-m * m * tv)
                                           for m in (math.pi * (2 * k + 1) / 2 for k in range(50)))
    tiempos = [0, 0.1, 0.25, 0.5, 1, 2, 4, 8, 15, 30, 60, 120, 240, 480, 1440]
    return dict(sigma_v_kpa=sigma, altura_drenaje_mm=h_mm,
                lecturas=[dict(t_min=t, deformacion_mm=d_final * u(cv * t / 1440 / (h_mm / 1000) ** 2)) for t in tiempos])


_EP = 1.0 - 0.04 * math.log10(6)
CONS = dict(id_muestra="OED-1", e0=1.0, sigma_v0_kpa=75,
            puntos=[dict(sigma_v_kpa=s, e=1.0 - 0.04 * math.log10(s / 25) if s <= 150 else _EP - 0.4 * math.log10(s / 150))
                    for s in [25, 50, 100, 150, 300, 600, 1200, 2400]]
            + [dict(sigma_v_kpa=600, e=_EP - 0.4 * math.log10(16) + 0.03, rama="descarga")],
            escalones_tiempo=[_terzaghi(0.01)])


def test_consolidacion_igual_al_motor(cliente):
    limiter.reset()
    r = cliente.post("/geopot/laboratorio/suelos/consolidacion", json=CONS)
    assert r.status_code == 200, r.text
    assert r.json() == mg.consolidacion(mg.SolicitudConsolidacion(**CONS)).model_dump(mode="json")


def test_f4_consolidacion_entra_en_geotecnia_y_pilotes():
    pm = mg.consolidacion(mg.SolicitudConsolidacion(**CONS)).valor.para_motores
    assert set(pm.motores_que_lo_aceptan) == {"/geotecnia/asentamiento", "/geotecnia/asentamiento-total",
                                              "/pilotes/asentamiento"}
    campos = dict(sigma_p_kpa=pm.sigma_p_kpa, cc=pm.cc, cr=pm.cr, e0=pm.e0)
    cg.EstratoArcilla(espesor_m=4, z_medio_m=3, sigma0_kpa=75, cv_m2_dia=pm.cv_m2_dia, hdr_m=2, **campos)
    cp.EstratoCompresible(z_tope_m=1, espesor_m=4, sigma0_kpa=75, **campos)


@pytest.mark.parametrize("entrada,ruta", [(CD, "corte"), (TX[0], "tx"), (TX[1], "tx"), (TX[3], "tx")])
def test_f4_resistencia_entra_en_geotecnia_y_pilotes(entrada, ruta):
    v = (mg.corte_directo(mg.SolicitudCorteDirecto(**entrada)) if ruta == "corte"
         else mg.triaxial(mg.SolicitudTriaxial(**entrada))).valor
    pm = v.para_motores
    assert "/geotecnia/portante" in pm.motores_que_lo_aceptan and "/pilotes/capacidad" in pm.motores_que_lo_aceptan
    if pm.condicion == "no_drenada":
        cp.EstratoEntrada(espesor_m=5, gamma_kn_m3=18, comportamiento="no_drenado", su_kpa=pm.su_kpa)
        assert pm.c_kpa == pm.su_kpa and pm.phi_deg == 0
    else:
        cp.EstratoEntrada(espesor_m=5, gamma_kn_m3=18, comportamiento="drenado", c_kpa=pm.c_kpa, phi_deg=pm.phi_deg)
        assert cg.SolicitudPortante.model_fields["c_kpa"].metadata and 0 <= pm.phi_deg <= 45 and pm.c_kpa >= 0


def test_f4_cohesion_negativa_pasa_c_cero_y_cu_sin_u_pasa_como_total():
    pm = mg.corte_directo(mg.SolicitudCorteDirecto(**CD_NEGATIVA)).valor.para_motores
    assert pm.c_kpa == 0 and "origen" in pm.origen
    pm = mg.triaxial(mg.SolicitudTriaxial(**TX[2])).valor.para_motores
    assert pm.condicion == "total" and pm.motores_que_lo_aceptan == []
