"""Router /topovia: salida totalmente tipada (#356) sin perder ni cambiar ningún campo.

Cada endpoint devuelve varios resultados con nombre; se tipa el sobre y el `valor` de cada uno. Los casos cubren
cierres que cumplen y que no cumplen, el cierre perfecto (precisión infinita → null), los dos métodos de compensación,
corte y relleno en la misma sección y una curva con deflexión grande.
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
from routers import topovia as tv  # noqa: E402

CUADRADO = dict(vertices=[dict(id=f"V{i}", angulo_interior_deg=90.0, distancia_al_siguiente_m=100.0) for i in range(4)],
                azimut_inicial_deg=0.0, norte_inicial_m=1000.0, este_inicial_m=1000.0, orden="topografico",
                metodo="bowditch")
CON_ERROR = {**CUADRADO, "metodo": "transito",
             "vertices": [dict(id="A", angulo_interior_deg=90.002, distancia_al_siguiente_m=100.03),
                          dict(id="B", angulo_interior_deg=89.999, distancia_al_siguiente_m=99.98),
                          dict(id="C", angulo_interior_deg=90.001, distancia_al_siguiente_m=100.02),
                          dict(id="D", angulo_interior_deg=89.999, distancia_al_siguiente_m=99.99)]}
MALA = {**CON_ERROR, "vertices": [{**v, "angulo_interior_deg": v["angulo_interior_deg"] + (0.5 if i == 0 else 0),
                                    "distancia_al_siguiente_m": v["distancia_al_siguiente_m"] + (2.0 if i == 1 else 0)}
                                   for i, v in enumerate(CON_ERROR["vertices"])]}
SECC = [[-5.0, 2.0], [5.0, 2.0]]
MIXTA = [[-6.0, 1.5], [0.0, 0.0], [6.0, -1.0]]

CASOS = [
    ("poligonal-cerrada", tv.poligonal_cerrada, tv.SolicitudPoligonal, CUADRADO),
    ("poligonal-cerrada", tv.poligonal_cerrada, tv.SolicitudPoligonal, CON_ERROR),
    ("poligonal-cerrada", tv.poligonal_cerrada, tv.SolicitudPoligonal, MALA),
    ("volumenes", tv.volumenes_masas, tv.SolicitudVolumenes,
     dict(secciones=[dict(abscisa_m=0.0, puntos=SECC), dict(abscisa_m=20.0, puntos=SECC)], factor_conversion_corte=1.0)),
    ("volumenes", tv.volumenes_masas, tv.SolicitudVolumenes,
     dict(secciones=[dict(abscisa_m=0.0, puntos=MIXTA), dict(abscisa_m=20.0, puntos=SECC),
                     dict(abscisa_m=40.0, puntos=MIXTA)], factor_conversion_corte=0.9)),
    ("curva-circular", tv.curva_circular, tv.SolicitudCurva,
     dict(radio_m=100.0, deflexion_deg=90.0, pi_abscisa_m=500.0, intervalo_m=10.0)),
    ("curva-circular", tv.curva_circular, tv.SolicitudCurva,
     dict(radio_m=60.0, deflexion_deg=130.0, pi_abscisa_m=1200.0, intervalo_m=5.0)),
]


def _crudo(funcion, solicitud, cuerpo):
    return json.loads(json.dumps(jsonable_encoder(funcion(solicitud(**cuerpo)))))


@pytest.fixture()
def cliente():
    limiter.reset()
    app = FastAPI()
    app.include_router(tv.router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


@pytest.mark.parametrize("ruta,funcion,solicitud,cuerpo", CASOS)
def test_salida_tipada_igual_a_la_del_motor(cliente, ruta, funcion, solicitud, cuerpo):
    r = cliente.post(f"/topovia/{ruta}", json=cuerpo)
    assert r.status_code == 200, r.text
    assert r.json() == _crudo(funcion, solicitud, cuerpo)


def test_casos_cubren_cumple_no_cumple_y_cierre_perfecto():
    v = [_crudo(f, s, c) for _, f, s, c in CASOS[:3]]
    # El cuadrado perfecto deja un residuo binario (~1e-14 m): por debajo de 0,1 mm la precisión es null (#441).
    assert v[0]["cierre_lineal"]["valor"]["precision_1_en"] is None
    assert v[0]["cierre_lineal"]["valor"]["cumple"] is True
    assert {x["cierre_angular"]["valor"]["cumple"] for x in v} == {True, False}
    assert {x["cierre_lineal"]["valor"]["cumple"] for x in v} == {True, False}
    vol = _crudo(*CASOS[4][1:])["volumenes"]["valor"]
    assert vol["corte_m3"] > 0 and vol["relleno_m3"] > 0


@pytest.mark.parametrize("clase,funcion,solicitud,cuerpo,resultado", [
    ("SalidaPoligonal", tv.poligonal_cerrada, tv.SolicitudPoligonal, CUADRADO, "cierre_lineal"),
    ("SalidaVolumenes", tv.volumenes_masas, tv.SolicitudVolumenes, CASOS[3][3], "volumenes"),
    ("SalidaCurva", tv.curva_circular, tv.SolicitudCurva, CASOS[5][3], "elementos"),
])
def test_una_clave_no_declarada_no_se_pierde_en_silencio(clase, funcion, solicitud, cuerpo, resultado):
    datos = {k: r.model_dump() for k, r in funcion(solicitud(**cuerpo)).items()}
    datos[resultado]["valor"]["campo_nuevo"] = 1.0
    with pytest.raises(Exception):
        getattr(tv.sal, clase).model_validate(datos)
    datos[resultado]["valor"].pop("campo_nuevo")
    datos["resultado_nuevo"] = datos[resultado]
    with pytest.raises(Exception):
        getattr(tv.sal, clase).model_validate(datos)


def test_openapi_describe_el_valor():
    app = FastAPI()
    app.include_router(tv.router)
    esquemas = app.openapi()["components"]["schemas"]
    for nombre in ("SalidaPoligonal", "ValorCierreLineal", "ValorVolumenes", "PuntoMasas", "ValorElementosCurva",
                   "PuntoReplanteo"):
        assert esquemas[nombre]["properties"] and esquemas[nombre].get("additionalProperties") is False
    assert esquemas["ResultadoReplanteo"]["properties"]["valor"]["items"]["$ref"].endswith("/PuntoReplanteo")


def test_salud(cliente):
    assert cliente.get("/topovia/salud").json()["motor"].startswith("TopoVía")
