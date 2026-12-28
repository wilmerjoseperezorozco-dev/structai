"""Router /geotecnia: salida totalmente tipada (#356) sin perder ni cambiar ningún campo.

Cada endpoint declara una subclase de `ResultadoMotor` con `valor` tipado campo por campo y sin campos extra. Aquí se
compara la respuesta con la salida cruda del motor pasada por JSON, en casos que cumplen, que no cumplen, en corrida,
con nivel freático, con varios estratos y con excentricidad fuera del núcleo. Y se comprueba que el OpenAPI describe
el `valor` (no un objeto libre).
"""
import json
import os
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")  # valores de prueba locales: no se contacta ningún servicio
os.environ.setdefault("SUPABASE_JWT_SECRET", "secreto-de-prueba-local")

from auth import AuthenticatedUser, get_current_user  # noqa: E402
from rate_limit import limiter  # noqa: E402
from routers import geotecnia as g  # noqa: E402
from test_router_geotecnia import ASENT, DIF, ESTRATO, EXC, MC, MULTI, PORT, TOTAL  # noqa: E402

ESTRATO2 = {**ESTRATO, "z_medio_m": 8.0, "sigma0_kpa": 150.0, "sigma_p_kpa": 200.0}
CASOS = [
    ("asentamiento", g.SolicitudAsentamiento, g.asentamiento_contrato, ASENT),
    ("asentamiento", g.SolicitudAsentamiento, g.asentamiento_contrato,
     {**ASENT, "metodo": "2a1", "estratos": [{**ESTRATO, "cc": 1.5}, {**ESTRATO2, "cc": 1.5}],
      "q_kpa": 900.0}),
    ("portante", g.SolicitudPortante, g.portante_contrato, PORT),
    ("portante", g.SolicitudPortante, g.portante_contrato, {**PORT, "q_aplicada_kpa": 2000.0, "L_m": None}),
    ("portante", g.SolicitudPortante, g.portante_contrato, {**PORT, "nivel_freatico_m": 0.5, "gamma_sat_kn_m3": 20.0}),
    ("asentamiento-total", g.SolicitudAsentamientoTotal, g.asentamiento_total_contrato, TOTAL),
    ("asentamiento-total", g.SolicitudAsentamientoTotal, g.asentamiento_total_contrato,
     {**TOTAL, "estratos": [{**ESTRATO, "c_alfa": None}, {**ESTRATO2, "c_alfa": 0.02}]}),
    ("diferencial", g.SolicitudDiferencial, g.diferencial_contrato, DIF),
    ("diferencial", g.SolicitudDiferencial, g.diferencial_contrato,
     {**DIF, "apoyos": [dict(x_m=0.0, asentamiento_mm=10.0), dict(x_m=3.0, asentamiento_mm=60.0),
                        dict(x_m=7.0, asentamiento_mm=25.0)]}),
    ("multicapa", g.SolicitudMulticapa, g.multicapa_contrato, MULTI),
    ("multicapa", g.SolicitudMulticapa, g.multicapa_contrato,
     {**MULTI, "capas": MULTI["capas"] * 3, "tiempos_dias": [1.0, 30.0, 365.0, 7300.0], "drenaje_inferior": True}),
    ("asentamiento-montecarlo", g.SolicitudMonteCarlo, g.montecarlo_contrato, MC),
    ("asentamiento-montecarlo", g.SolicitudMonteCarlo, g.montecarlo_contrato, {**MC, "delta_kpa": 400.0, "espesor_m": 12.0}),
    ("portante-excentrica", g.SolicitudPortanteExcentrica, g.portante_excentrica_contrato, EXC),
    ("portante-excentrica", g.SolicitudPortanteExcentrica, g.portante_excentrica_contrato,
     {**EXC, "eB_m": 0.5, "H_kn": 0.0, "L_m": None, "V_kn": 300.0}),
]


@pytest.fixture()
def cliente():
    limiter.reset()
    app = FastAPI()
    app.include_router(g.router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


@pytest.mark.parametrize("ruta,solicitud,funcion,cuerpo", CASOS)
def test_salida_tipada_igual_a_la_del_motor(cliente, ruta, solicitud, funcion, cuerpo):
    crudo = funcion(solicitud(**cuerpo))
    r = cliente.post(f"/geotecnia/{ruta}", json=cuerpo)
    assert r.status_code == 200, r.text
    assert r.json() == json.loads(json.dumps(jsonable_encoder(crudo)))


def test_casos_cubren_cumple_y_no_cumple(cliente):
    """Que la comparación no pase solo con casos que cumplen."""
    vistos = set()
    for ruta, _, _, cuerpo in CASOS:
        v = cliente.post(f"/geotecnia/{ruta}", json=cuerpo).json()["valor"]
        for k in ("cumple", "cumple_asentamiento_total", "cumple_p95", "sin_traccion"):
            if k in v:
                vistos.add((k, v[k]))
    assert ("cumple", False) in vistos and ("cumple", True) in vistos
    assert ("cumple_asentamiento_total", False) in vistos and ("sin_traccion", False) in vistos


def test_un_campo_no_declarado_no_se_pierde_en_silencio():
    r = g.asentamiento_contrato(g.SolicitudAsentamiento(**ASENT))
    datos = r.model_dump()
    datos["valor"]["campo_nuevo"] = 1.0
    with pytest.raises(Exception):
        g.sal.ResultadoAsentamiento.model_validate(datos)


def test_openapi_describe_el_valor():
    app = FastAPI()
    app.include_router(g.router)
    esquemas = app.openapi()["components"]["schemas"]
    for nombre in ("ValorAsentamiento", "ValorPortante", "ValorAsentamientoTotal", "ValorDiferencial", "ValorMulticapa",
                   "ValorMonteCarlo", "ValorPortanteExcentrica"):
        props = esquemas[nombre]["properties"]
        assert props and esquemas[nombre].get("additionalProperties") is False
    assert esquemas["ResultadoPortante"]["properties"]["valor"]["$ref"].endswith("/ValorPortante")


def test_salud(cliente):
    assert cliente.get("/geotecnia/salud").json()["motor"] == "Geotecnia"
