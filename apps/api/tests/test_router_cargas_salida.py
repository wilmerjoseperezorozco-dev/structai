"""Router /cargas: salida totalmente tipada (#444, #356) sin perder ni cambiar ningún campo.

Los casos recorren lo que cambia la forma del `valor`: losa maciza, aligerada y declarada; mínimos alternativos y
detallado; con y sin reducción, cubierta y coeficientes por pisos. También: 422 con la norma citada, una clave no
declarada no se pierde en silencio y el OpenAPI describe el valor.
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
from routers import cargas as rc  # noqa: E402

MACIZA = dict(losa=dict(tipo="maciza", espesor_mm=120),
              no_estructurales=dict(modo="minimos_alternativos", ocupacion="residencial.fachada_particiones_mamposteria",
                                    altura_entre_pisos_m=2.6),
              uso="residencial.cuartos_privados_y_corredores")
ALIGERADA = dict(
    losa=dict(tipo="aligerada", direcciones=1, loseta_superior_mm=50, alto_nervio_mm=300, ancho_nervio_mm=100,
              separacion_nervios_mm=600, aligerante_kn_m2=0.3, fuente_aligerante="catálogo (caso de prueba)"),
    elementos=[dict(componente="relleno.concreto_piedra", espesor_mm=40),
               dict(descripcion="Fachada flotante", carga_kn_m2=0.4, fuente="caso de prueba")],
    no_estructurales=dict(modo="detallado", area_planta_m2=100, verticales=[
        dict(componente="muro.bloque_arcilla_panetado_ambas_caras", espesor_mm=150, longitud_m=30, altura_m=2.4)]),
    equipos_fijos=[dict(descripcion="Tanque", carga_kn_m2=0.5, fuente="caso de prueba")],
    uso="oficinas.oficinas", reduccion=dict(area_influencia_m2=144, pisos_soportados=1),
    cubierta=dict(tipo="azotea_o_terraza", usos_resto_edificacion=["oficinas.oficinas"]), pisos_edificio=8)
DECLARADA = dict(losa=dict(tipo="declarada", peso_kn_m2=15, fuente="caso de prueba"), uso="residencial.cuartos_privados_y_corredores",
                 reduccion=dict(area_influencia_m2=20, pisos_soportados=1), pisos_edificio=3)
CASOS = [MACIZA, ALIGERADA, DECLARADA]


def _crudo(cuerpo):
    r = rc.motor_cargas.avaluo(rc.SolicitudAvaluo(**cuerpo))
    return json.loads(json.dumps(jsonable_encoder(r, exclude_unset=True)))


@pytest.fixture()
def cliente():
    limiter.reset()
    app = FastAPI()
    app.include_router(rc.router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


@pytest.mark.parametrize("cuerpo", CASOS)
def test_salida_tipada_igual_a_la_del_motor(cliente, cuerpo):
    r = cliente.post("/cargas/avaluo", json=cuerpo)
    assert r.status_code == 200, r.text
    assert r.json() == _crudo(cuerpo)


def test_casos_recorren_cada_forma():
    v = [_crudo(c)["valor"] for c in CASOS]
    assert "reduccion" not in v[0] and "carga_viva_cubierta_kn_m2" not in v[0]
    assert v[1]["reduccion"]["aplica"] and v[1]["carga_viva_cubierta_kn_m2"] == 2.0
    assert len(v[1]["coeficientes_reduccion_pisos"]) == 8 and "coeficientes_reduccion_pisos" not in v[2]
    assert not v[2]["reduccion"]["aplica"]
    assert {p["origen"] for x in v for p in x["partidas_muerta"]} == {"tabla", "calculado", "declarado"}
    assert {x["combinaciones"]["gobierna"] for x in v} == {"1.4D", "1.2D+1.6L"}


def test_422_cita_la_norma(cliente):
    r = cliente.post("/cargas/avaluo", json={**MACIZA, "no_estructurales": {**MACIZA["no_estructurales"],
                                                                            "altura_entre_pisos_m": 3.2}})
    assert r.status_code == 422 and "B.3.4.3" in r.text
    assert cliente.post("/cargas/avaluo", json={**MACIZA, "uso": "vivienda"}).status_code == 422


def test_una_clave_no_declarada_no_se_pierde_en_silencio():
    datos = rc.motor_cargas.avaluo(rc.SolicitudAvaluo(**ALIGERADA)).model_dump()
    for ruta in (("valor",), ("valor", "combinaciones"), ("valor", "reduccion"), ("valor", "partidas_muerta", 0)):
        copia = json.loads(json.dumps(datos))
        destino = copia
        for paso in ruta:
            destino = destino[paso]
        destino["campo_nuevo"] = 1.0
        with pytest.raises(Exception):
            rc.sal.ResultadoAvaluo.model_validate(copia)


def test_tablas_y_salud(cliente):
    t = cliente.get("/cargas/tablas").json()
    assert t["usos_carga_viva"]["residencial.cuartos_privados_y_corredores"] == 1.8
    assert t["elementos_verticales"]["muro.bloque_arcilla_sin_panetar"]["valores_por_espesor_mm"]["150"] == 2.0
    assert cliente.get("/cargas/salud").json()["motor"].startswith("Avalúo de cargas")


def test_openapi_describe_el_valor():
    app = FastAPI()
    app.include_router(rc.router)
    esquemas = app.openapi()["components"]["schemas"]
    for nombre in ("ValorAvaluo", "Partida", "Combinaciones", "ReduccionCargaViva", "CatalogoCargas"):
        assert esquemas[nombre]["properties"] and esquemas[nombre].get("additionalProperties") is False
    assert esquemas["ResultadoAvaluo"]["properties"]["valor"]["$ref"].endswith("/ValorAvaluo")
