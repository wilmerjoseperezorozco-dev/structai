"""Router /geopot: el esquema de salida declarado (#356) no pierde, no agrega ni cambia ningún campo.

Un `response_model` de FastAPI descarta en silencio los campos que no declara, y con campos opcionales puede agregar
`null` donde antes no había clave. Por eso cada endpoint se llama con entradas que recorren sus variantes de salida
(municipio o departamento, suelo grueso o fino, Proctor con y sin verificación de campo o con muy pocos puntos, CBR con y
sin pavimento, concreto con cilindros de 28 días o con proyección) y su respuesta se compara con la salida cruda de la
función del motor. Deben ser idénticas, salvo `fecha_informe`, que es la hora de cada llamada.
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
from routers.geopot import motor_geopot as mg, router  # noqa: E402

CIL = dict(id_cilindro="C1", edad_dias=28, diametro_mm=152, carga_kN=455.0, fecha_colada="2026-06-01", fecha_ensayo="2026-06-29")
PUNTOS = [(8.0, 1.82), (10.0, 1.93), (12.0, 1.97), (14.0, 1.94), (16.0, 1.88)]

# (ruta, función del motor, clase de la solicitud, [entradas])
CASOS = [
    ("sismica", mg.consultar_zona_sismica, mg.ZonaSismicaRequest, [
        dict(municipio="Villavicencio", departamento="Meta"),
        dict(codigo_dane="08001"),
        dict(departamento="Atlántico"),
        dict(departamento="Bogotá"),
    ]),
    ("laboratorio/concreto", mg.analizar_concreto, mg.ConcretoRequest, [
        dict(fc_diseno_MPa=21.0, zona_sismica="ALTA", proyecto="P1", elemento="E1", cilindros=[CIL],
             slumps=[dict(id_muestra="S1", slump_mm=95, temperatura_C=28, hora_toma="08:30")]),
        dict(fc_diseno_MPa=28.0, zona_sismica="ALTA", cilindros=[CIL, dict(CIL, id_cilindro="C2", carga_kN=300.0)],
             slumps=[dict(id_muestra="S2", slump_mm=220, temperatura_C=35, hora_toma="14:00")]),
        dict(fc_diseno_MPa=21.0, zona_sismica="INTERMEDIA",
             cilindros=[dict(CIL, edad_dias=7, carga_kN=300.0, fecha_ensayo="2026-06-08")]),
        dict(fc_diseno_MPa=21.0, zona_sismica="BAJA"),
    ]),
    ("laboratorio/suelos/uscs", mg.clasificar_suelo_uscs, mg.USCSRequest, [
        dict(pasa_200_pct=65, pasa_4_pct=95, ll=42, ip=18),
        dict(pasa_200_pct=65, pasa_4_pct=95, ll=42, ip=18, ll_secado_horno=25),
        dict(pasa_200_pct=3, pasa_4_pct=60, d10=0.2, d30=1.0, d60=4.0),
        dict(pasa_200_pct=8, pasa_4_pct=90, d10=0.05, d30=0.3, d60=0.9, ll=30, ip=10),
    ]),
    ("laboratorio/suelos/aashto", mg.clasificar_suelo_aashto, mg.AASHTORequest, [
        dict(ll=42, ip=18, pasa_200_pct=65),
        dict(ll=0, ip=0, pasa_200_pct=8, pasa_40_pct=30, pasa_10_pct=45),
    ]),
    ("laboratorio/suelos/proctor", mg.analizar_proctor, mg.ProctorRequest, [
        dict(id_muestra="M-01", tipo="MODIFICADO", puntos=PUNTOS, densidad_campo_gcm3=1.95),
        dict(id_muestra="M-02", tipo="ESTANDAR", puntos=PUNTOS[:3], densidad_campo_gcm3=1.70, porcentaje_minimo=98.0),
        dict(id_muestra="M-03", puntos=PUNTOS),
        dict(id_muestra="M-04", puntos=PUNTOS[:2], densidad_campo_gcm3=1.9),
    ]),
    ("laboratorio/suelos/cbr", mg.analizar_cbr, mg.CBRRequest, [
        dict(id_muestra="CBR-01", carga_254_kN=5.2, carga_508_kN=7.8, densidad_seca=1.90, humedad_pct=11.5, esal_millones=5.0),
        dict(id_muestra="CBR-02", carga_254_kN=0.5, carga_508_kN=0.6, densidad_seca=1.6, humedad_pct=20),
    ]),
    ("laboratorio/suelos/granulometria", mg.analizar_granulometria, mg.GranulometriaRequest, [
        dict(id_muestra="G-01", tamices=[(0.075, 5), (2.36, 80), (9.5, 100)]),
        dict(id_muestra="G-02", tamices=[(0.15, 2), (0.3, 10), (0.6, 30), (1.18, 55), (2.36, 80), (4.75, 97), (9.5, 100)]),
    ]),
    ("laboratorio/agregados/grueso", mg.verificar_agregado_grueso, mg.AgregadoGruesoRequest, [
        dict(id_muestra="AG-01", masa_sss_g=2000.0, masa_seca_g=1958.0, masa_sumergida_g=1222.0),
        dict(id_muestra="AG-02", masa_sss_g=2000.0, masa_seca_g=1850.0, masa_sumergida_g=1100.0, perdida_LA_pct=60,
             particulas_planas_pct=30, particulas_alargadas_pct=30, uso="ASFALTO"),
    ]),
    ("laboratorio/agregados/fino", mg.verificar_agregado_fino, mg.AgregadoFinoRequest, [
        dict(id_muestra="AF-01", masa_sss_g=500.0, masa_seca_g=487.0, masa_frasco_agua=670.0, masa_frasco_agua_muestra=984.0,
             modulo_finura=2.75),
        dict(id_muestra="AF-02", masa_sss_g=500.0, masa_seca_g=470.0, masa_frasco_agua=670.0, masa_frasco_agua_muestra=970.0,
             modulo_finura=3.6, impurezas_organicas="OSCURO"),
    ]),
    ("laboratorio/mezcla", mg.disenar_mezcla_aci, mg.MezclaACIRequest, [
        dict(fc_MPa=21.0, zona_sismica="ALTA"),
        dict(fc_MPa=35.0, zona_sismica="BAJA", tamaño_max_agregado_mm=37.5, asentamiento_mm=150),
    ]),
]


@pytest.fixture(scope="module")
def cliente():
    limiter.reset()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def _json(x):
    """Lo que viaja por la red: el JSON convierte las claves numéricas (edad del cilindro) en texto."""
    return json.loads(json.dumps(jsonable_encoder(x)))


def _sin_hora(d):
    assert isinstance(d, dict)
    return {k: v for k, v in d.items() if k != "fecha_informe"}


@pytest.mark.parametrize("ruta,funcion,solicitud,entrada",
                         [(r, f, s, e) for r, f, s, es in CASOS for e in es],
                         ids=[f"{r}-{i}" for r, _, _, es in CASOS for i in range(len(es))])
def test_respuesta_tipada_igual_a_la_salida_cruda(cliente, ruta, funcion, solicitud, entrada):
    limiter.reset()
    r = cliente.post(f"/geopot/{ruta}", json=entrada)
    assert r.status_code == 200, r.text
    cruda = _json(funcion(solicitud(**entrada)))
    assert _sin_hora(r.json()) == _sin_hora(cruda)


def test_resumen_sismico_igual_a_la_salida_cruda(cliente):
    r = cliente.get("/geopot/sismica/resumen")
    assert r.status_code == 200
    assert r.json() == _json(mg.resumen_zonas_sismicas())


def test_los_casos_recorren_las_variantes_de_salida():
    def salidas(ruta):
        _, f, s, es = next(c for c in CASOS if c[0] == ruta)
        return [f(s(**e)) for e in es]

    assert {x["tipo"] for x in salidas("sismica")} == {"municipio", "departamento"}
    assert {x["tipo"] for x in salidas("laboratorio/suelos/uscs")} == {"SUELO GRUESO", "SUELO FINO"}
    assert any(x["organico"] is not None for x in salidas("laboratorio/suelos/uscs") if x["tipo"] == "SUELO FINO")
    proctor = salidas("laboratorio/suelos/proctor")
    assert any("verificacion_campo" not in x for x in proctor)
    assert any(x.get("verificacion_campo", {}).get("cumple") is False for x in proctor)
    assert any("error" in x["optimo"] for x in proctor)
    assert {"pavimento" in x for x in salidas("laboratorio/suelos/cbr")} == {True, False}
    concreto = salidas("laboratorio/concreto")
    assert any(x["conformidad"]["proyeccion_28d"] for x in concreto)
    assert any(x["conformidad"]["fallas"] for x in concreto)
    assert any(not x["estadisticas"] for x in concreto)


def test_errores_siguen_siendo_404_y_422(cliente):
    limiter.reset()
    assert cliente.post("/geopot/sismica", json=dict(municipio="Macondo")).status_code == 404
    assert cliente.post("/geopot/laboratorio/mezcla", json=dict(fc_MPa=21.0, zona_sismica="LUNAR")).status_code == 422


def test_todos_los_endpoints_de_geopot_tienen_esquema_de_salida():
    rutas = [r for r in router.routes if hasattr(r, "response_model")]
    sin = [r.path for r in rutas if r.response_model is None]
    assert not sin, sin
    probadas = {f"/geopot/{r}" for r, *_ in CASOS} | {"/geopot/salud", "/geopot/sismica/resumen"}
    probadas |= {"/geopot/laboratorio/suelos/corte-directo", "/geopot/laboratorio/suelos/triaxial",
                 "/geopot/laboratorio/suelos/consolidacion",  # #447, su prueba propia
                 "/geopot/tierras/estados-volumetricos",  # #1460, test_estados_volumetricos_igual_al_motor
                 "/geopot/espectro"}  # #135, test_espectro_igual_a_la_salida_del_motor
    assert {r.path for r in rutas} == probadas


def test_estados_volumetricos_igual_al_motor(cliente):
    """#1460: la respuesta es la del motor; una densidad imposible o un dato que falta dan 422."""
    limiter.reset()
    ruta = "/geopot/tierras/estados-volumetricos"
    entrada = dict(volumen_m3=1000.0, estado="compactado", banco=dict(seca_gcm3=1.698), suelto=dict(seca_gcm3=1.233, humedad_pct=17.2),
                   compactado_proctor=dict(densidad_seca_maxima_gcm3=1.794, ensayo="NORMAL", grado_compactacion_pct=95.0))
    r = cliente.post(ruta, json=entrada)
    assert r.status_code == 200, r.text
    assert r.json() == mg.estados_volumetricos(mg.SolicitudEstadosVolumetricos(**entrada)).model_dump(mode="json")
    imposible = cliente.post(ruta, json={**entrada, "gs": 2.7, "banco": dict(seca_gcm3=2.5, humedad_pct=20.0)})
    assert imposible.status_code == 422 and "saturación" in imposible.json()["detail"]
    assert cliente.post(ruta, json={**entrada, "suelto": None, "compactado_proctor": None}).status_code == 422


def test_salud(cliente):
    r = cliente.get("/geopot/salud")
    assert r.status_code == 200
    assert set(r.json()) == {"estado", "motor", "norma_base"}


def test_espectro_igual_a_la_salida_del_motor(cliente):
    """#135: la respuesta del endpoint es la del motor, y los errores salen 404 (municipio) y 422 (entrada)."""
    limiter.reset()
    for entrada in (dict(municipio="Bogotá", perfil_suelo="D", grupo_uso="I", periodos_s=[6.0]),
                    dict(aa=0.25, av=0.25, perfil_suelo="C", grupo_uso="III")):
        r = cliente.post("/geopot/espectro", json=entrada)
        assert r.status_code == 200, r.text
        assert r.json() == _json(mg.espectro_diseno(mg.EspectroRequest(**entrada)).model_dump())
    assert cliente.post("/geopot/espectro", json=dict(codigo_dane="99999", perfil_suelo="D", grupo_uso="I")).status_code == 404
    assert cliente.post("/geopot/espectro", json=dict(municipio="Cali", perfil_suelo="F", grupo_uso="I")).status_code == 422
    assert cliente.post("/geopot/espectro", json=dict(municipio="Cali", perfil_suelo="D")).status_code == 422  # #869
    assert cliente.post("/geopot/espectro", json=dict(perfil_suelo="D")).status_code == 422


def _lote_1162(cap):
    import math as _m
    area = _m.pi * 76.0 ** 2
    cils = [dict(CIL, id_cilindro=f"M{k}-{j}", carga_kN=round(f * area / 1000.0, 3), muestra=f"M{k}",
                 fecha_colada=f"2026-06-0{k + 1}", fecha_ensayo=f"2026-06-{29 + k}" if k < 2 else "2026-07-01")
            for k, f in enumerate((19.0, 19.5, 20.0)) for j in range(2)]
    cuerpo = dict(fc_diseno_MPa=17.5, zona_sismica="BAJA", cilindros=cils)
    if cap:
        cuerpo["capacidad_disipacion"] = cap
    return cuerpo


@pytest.mark.parametrize("cap, aceptacion, minimo, prefijo", [
    (None, "cumple", "no_evaluable", "ENSAYOS CONFORMES"),
    ("DMO", "cumple", "no_cumple", "NO CONFORME"),
    ("DES", "cumple", "no_cumple", "NO CONFORME"),
    ("DMI", "cumple", "cumple", "CONFORME"),
])
def test_contrato_conformidad_separa_ensayos_de_minimo_1162(cliente, cap, aceptacion, minimo, prefijo):
    """#1162 criterio 5: el contrato verifica la cadena `veredicto`, no solo fc_min y la nota."""
    limiter.reset()
    r = cliente.post("/geopot/laboratorio/concreto", json=_lote_1162(cap))
    assert r.status_code == 200, r.text
    conf = r.json()["conformidad"]
    assert conf["aceptacion_ensayos_c5633"] == aceptacion and conf["estado_minimo_nsr10"] == minimo
    assert conf["veredicto"].startswith(prefijo)


def test_contrato_fc_no_positivo_es_422_710(cliente):
    limiter.reset()
    for fc in (-5.0, 0.0):
        assert cliente.post("/geopot/laboratorio/mezcla", json=dict(fc_MPa=fc, zona_sismica="BAJA")).status_code == 422
        assert cliente.post("/geopot/laboratorio/concreto",
                            json=dict(fc_diseno_MPa=fc, zona_sismica="BAJA", cilindros=[CIL])).status_code == 422
