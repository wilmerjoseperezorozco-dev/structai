"""Router /aquai/saneamiento: `valor` totalmente tipado en PTAP, PTAR y lagunas (#356).

Los casos recorren lo que cambia la forma del `valor`: sedimentador convencional y laminar en la PTAP, las cuatro
tecnologías de PTAR (cada una con su dimensionamiento) y el sistema lagunar con y sin laguna anaerobia. La respuesta se
compara con la salida cruda del motor pasada por JSON, y se comprueba que una clave no declarada no se pierde en
silencio y que el OpenAPI describe el valor.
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
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "packages" / "construdata"))
os.environ.setdefault("SUPABASE_URL", "http://localhost:54321")  # valores de prueba locales: no se contacta ningún servicio
os.environ.setdefault("SUPABASE_JWT_SECRET", "secreto-de-prueba-local")

from auth import AuthenticatedUser, get_current_user  # noqa: E402
from rate_limit import limiter  # noqa: E402
from routers import aquai as ra  # noqa: E402
from test_router_aquai_saneamiento import LAGUNAS, PTAR  # noqa: E402

m = ra.motor_aquai
PTAP = dict(caudal_diseno_ls=32.5, turbidez_cruda_ntu=80, color_crudo_uc=15, ph_crudo=7.0, temperatura_c=27,
            coagulante="alumbre", nivel_complejidad="medio_alto")

CASOS = [
    ("ptap", m.ptap_contrato, m.PTAPRequest, PTAP),
    ("ptap", m.ptap_contrato, m.PTAPRequest, {**PTAP, "turbidez_cruda_ntu": 400, "ph_crudo": 5.5}),
    ("ptar", m.ptar_contrato, m.PTARRequest, PTAR),
    ("ptar", m.ptar_contrato, m.PTARRequest, {**PTAR, "tecnologia": "lodos_activados", "nivel_complejidad": "alto"}),
    ("ptar", m.ptar_contrato, m.PTARRequest, {**PTAR, "tecnologia": "filtro_percolador"}),
    ("ptar", m.ptar_contrato, m.PTARRequest,
     {**PTAR, "tecnologia": "laguna_facultativa", "temperatura_agua_c": 25.0, "profundidad_laguna_m": 2.0}),
    ("lagunas", m.lagunas_contrato, m.SolicitudLagunas, LAGUNAS),
    ("lagunas", m.lagunas_contrato, m.SolicitudLagunas,
     {**LAGUNAS, "incluir_anaerobia": False, "profundidad_anaerobia_m": None}),
]


def _crudo(funcion, solicitud, cuerpo):
    return json.loads(json.dumps(jsonable_encoder(funcion(solicitud(**cuerpo)))))


@pytest.fixture()
def cliente():
    limiter.reset()
    app = FastAPI()
    app.include_router(ra.router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


@pytest.mark.parametrize("ruta,funcion,solicitud,cuerpo", CASOS)
def test_salida_tipada_igual_a_la_del_motor(cliente, ruta, funcion, solicitud, cuerpo):
    r = cliente.post(f"/aquai/saneamiento/{ruta}", json=cuerpo)
    assert r.status_code == 200, r.text
    assert r.json() == _crudo(funcion, solicitud, cuerpo)


def test_casos_recorren_cada_forma():
    v = [_crudo(f, s, c)["valor"] for _, f, s, c in CASOS]
    tipos_sed = {u["parametros_diseno"]["tipo"] for x in v[:2] for u in x["unidades"] if "tipo" in u["parametros_diseno"]}
    assert tipos_sed == {"laminar", "convencional"}
    assert len({x["dimensionamiento"]["tecnologia"] for x in v[2:6]}) == 4
    assert {x["cumple_res0631"] for x in v[2:6]} == {True, False}
    assert v[6]["lagunas"][0]["tipo"] == "anaerobia" and v[7]["lagunas"][0]["tipo"] == "facultativa"
    assert any(lg["tipo"].startswith("maduracion_") for lg in v[6]["lagunas"])


@pytest.mark.parametrize("clase,funcion,solicitud,cuerpo,ruta", [
    ("ResultadoPTAP", m.ptap_contrato, m.PTAPRequest, PTAP, ("unidades", 0, "dimensiones")),
    ("ResultadoPTAR", m.ptar_contrato, m.PTARRequest, PTAR, ("dimensionamiento",)),
    ("ResultadoLagunas", m.lagunas_contrato, m.SolicitudLagunas, LAGUNAS, ("lagunas", 0)),
])
def test_una_clave_no_declarada_no_se_pierde_en_silencio(clase, funcion, solicitud, cuerpo, ruta):
    datos = funcion(solicitud(**cuerpo)).model_dump()
    destino = datos["valor"]
    for paso in ruta:
        destino = destino[paso]
    destino["campo_nuevo"] = 1.0
    with pytest.raises(Exception):
        getattr(ra.sal, clase).model_validate(datos)


def test_openapi_describe_el_valor():
    app = FastAPI()
    app.include_router(ra.router)
    esquemas = app.openapi()["components"]["schemas"]
    for nombre in ("ValorPTAP", "ValorPTAR", "ValorLagunas", "DimUASB", "LagunaMaduracion", "UnidadFiltros"):
        assert esquemas[nombre]["properties"] and esquemas[nombre].get("additionalProperties") is False
    assert esquemas["ResultadoLagunas"]["properties"]["valor"]["$ref"].endswith("/ValorLagunas")
