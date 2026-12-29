"""Router /vias: el esquema de salida declarado (#356) no pierde ni cambia ningún campo.

Un `response_model` de FastAPI descarta en silencio los campos que no declara. Por eso cada endpoint se llama con
entradas que cumplen y con entradas que no cumplen, y su respuesta se compara con la salida cruda de la función del
motor (la que el endpoint devolvía antes de tener esquema). Deben ser idénticas, salvo `timestamp`, que es la hora
de cada llamada.
"""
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
from routers.vias import motor_vias as mv, router  # noqa: E402

AGREGADO = dict(nombre="AGL-01", tipo="arcilla_expandida", densidad_aparente_kg_m3=800.0, absorcion_porcentaje=12.0)

# (ruta, función del motor, clase de la solicitud, [entradas que cumplen, entradas que no cumplen])
CASOS = [
    ("geometrico", mv.validar_diseno_geometrico, mv.DisenoGeometricoRequest, [
        dict(tipo_via="primaria", velocidad_diseno=80, topografia="montanoso", volumen_transito=5000, radio_curva=260, peralte=6.0),
        dict(tipo_via="primaria", velocidad_diseno=85, topografia="plano", volumen_transito=5000, radio_curva=20, pendiente_longitudinal=15.0),
    ]),
    ("pavimentos", mv.disenar_pavimento, mv.PavimentosRequest, [
        dict(tipo_pavimento="asfaltico", tipo_via="primaria", tpd=5000, esals_millones=5.0, cbr_subrasante=5, espesor_base=20),
        dict(tipo_pavimento="concreto", tipo_via="primaria", tpd=8000, esals_millones=10.0, cbr_subrasante=8.0, espesor_base=15.0),
        dict(tipo_pavimento="concreto", tipo_via="primaria", tpd=8000, esals_millones=10.0, cbr_subrasante=8.0, espesor_base=15.0,
             espesor_subbase=15.0, modulo_reaccion_k=40.0, modulo_rotura_concreto=4.5),
    ]),
    ("mantenimiento", mv.diagnosticar_mantenimiento, mv.MantenimientoRequest, [
        dict(tipo_via="primaria", tipo_mantenimiento="rutinario", deterioro_tipo="bache", deterioro_gravedad="media", area_afectada=1.5, profundidad=4.0),
        dict(tipo_via="terciaria", tipo_mantenimiento="emergencia", deterioro_tipo="grieta", deterioro_gravedad="alta", longitud=30.0, ancho=8.0, indice_condicion=120.0),
    ]),
    ("topografia/cierre", mv.verificar_cierre_nivelacion, mv.CierreNivelacionRequest, [
        dict(error_medido_mm=6.0, distancia_km=4.0, estandar="idu"),
        dict(error_medido_mm=-40.0, distancia_km=1.0),
    ]),
    ("ntc/2017", mv.verificar_ntc2017, mv.NTC2017Request, [
        dict(nombre="AD-01", aplicacion="vehicular_liviano", tipo="con_bisel", largo_mm=200.0, ancho_mm=100.0, espesor_mm=80.0,
             resistencia_flexion_mpa=5.5, absorcion_porcentaje=6.0),
        dict(nombre="AD-02", aplicacion="vehicular_pesado", tipo="no_biselado", largo_mm=200.0, ancho_mm=100.0, espesor_mm=60.0,
             resistencia_flexion_mpa=3.0, absorcion_porcentaje=9.0),
    ]),
    ("ntc/4342", mv.verificar_ntc4342, mv.NTC4342Request, [
        dict(nombre="GT-01", tipo="no_tejido", retencion_asfaltica_l_m2=1.2, composicion="polipropileno", porcentaje_poliolefinas=95.0),
        dict(nombre="GT-02", tipo="tejido", retencion_asfaltica_l_m2=0.2, composicion="poliéster", porcentaje_poliolefinas=10.0),
    ]),
    ("ntc/121", mv.verificar_ntc121, mv.NTC121Request, [
        dict(nombre="CE-01", tipo="UG", resistencia_compresion_mpa={3: 13.0, 7: 20.0, 28: 29.0}, tiempo_fraguado_inicial_min=120.0,
             tiempo_fraguado_final_min=300.0, expansion_autoclave_porcentaje=0.3, finura_blaine_m2_kg=350.0, densidad_g_cm3=3.15),
        dict(nombre="CE-02", tipo="UG", resistencia_compresion_mpa={7: 10.0}, tiempo_fraguado_inicial_min=20.0,
             tiempo_fraguado_final_min=600.0, expansion_autoclave_porcentaje=1.5, finura_blaine_m2_kg=250.0, densidad_g_cm3=3.1),
    ]),
    ("ntc/1299", mv.verificar_ntc1299, mv.NTC1299Request, [
        dict(nombre="AQ-01", tipo="F", descripcion="superplastificante", aplicaciones=["concreto autocompactante"]),
        dict(nombre="AQ-02", tipo="A", descripcion=""),
    ]),
    ("ntc/1362", mv.verificar_ntc1362, mv.NTC1362Request, [
        dict(nombre="CB-01", tipo="I", resistencia_mpa={3: 13.0, 7: 20.0, 28: 29.0}, tiempo_fraguado_inicial_min=120.0,
             tiempo_fraguado_final_min=300.0, expansion_autoclave_porcentaje=0.3, finura_blaine_m2_kg=380.0, blancura_porcentaje=88.0),
        dict(nombre="CB-02", tipo="III", resistencia_mpa={1: 5.0}, tiempo_fraguado_inicial_min=30.0,
             tiempo_fraguado_final_min=500.0, expansion_autoclave_porcentaje=1.2, finura_blaine_m2_kg=300.0, blancura_porcentaje=60.0),
    ]),
    ("ntc/3459", mv.verificar_ntc3459, mv.NTC3459Request, [
        dict(nombre="AG-01", fuente="potable", analisis=dict(sulfatos_mg_l=200.0, cloruros_mg_l=100.0, solidos_totales_mg_l=500.0,
                                                             solidos_disueltos_mg_l=400.0, ph=7.0)),
        dict(nombre="AG-02", fuente="natural", concreto_preesforzado=True,
             analisis=dict(sulfatos_mg_l=5000.0, cloruros_mg_l=2000.0, solidos_totales_mg_l=60000.0, solidos_disueltos_mg_l=50000.0, ph=3.0)),
    ]),
    ("ntc/3493", mv.verificar_ntc3493, mv.NTC3493Request, [
        dict(nombre="CV-01", clase="F", analisis=dict(sio2_porcentaje=55.0, al2o3_porcentaje=25.0, fe2o3_porcentaje=6.0,
                                                      perdida_ignicion_porcentaje=3.0, retencion_malla_325_porcentaje=20.0)),
        dict(nombre="CV-02", clase="N", tolerancia_loi=True,
             analisis=dict(sio2_porcentaje=30.0, al2o3_porcentaje=10.0, fe2o3_porcentaje=5.0,
                           perdida_ignicion_porcentaje=14.0, retencion_malla_325_porcentaje=50.0)),
    ]),
    ("ntc/3502", mv.verificar_ntc3502, mv.NTC3502Request, [
        dict(nombre="AI-01", tipo="liquido", contenido_aire_porcentaje=6.0, dosificacion_recomendada="150 ml/100kg", libre_cloruros=True),
        dict(nombre="AI-02", tipo="polvo", contenido_aire_porcentaje=15.0, dosificacion_recomendada="—", libre_cloruros=False, ph=2.0),
    ]),
    ("ntc/3760", mv.verificar_ntc3760, mv.NTC3760Request, [
        dict(nombre="PG-01", tipo="oxido_hierro", presentacion="polvo", dosificacion_maxima_porcentaje=5.0, color="rojo",
             resistencia_alcalina=True, resistencia_intemperie=True),   # #911: con ensayo declarado
        dict(nombre="PG-02", tipo="oxido_cromo", presentacion="liquido", dosificacion_maxima_porcentaje=20.0, color="verde",
             resistencia_alcalina=False, resistencia_intemperie=False),
    ]),
    ("ntc/4018", mv.verificar_ntc4018, mv.NTC4018Request, [
        dict(nombre="ES-01", grado=80, analisis=dict(indice_actividad_7dias=80.0, indice_actividad_28dias=90.0,
                                                     finura_blaine_m2_kg=450.0, densidad_g_cm3=2.9,
                                                     contenido_azufre_porcentaje=1.0)),   # #905: azufre medido
        dict(nombre="ES-02", grado=120, analisis=dict(indice_actividad_7dias=70.0, indice_actividad_28dias=80.0,
                                                      finura_blaine_m2_kg=300.0, densidad_g_cm3=2.9, contenido_azufre_porcentaje=4.0)),
    ]),
    ("ntc/4024", mv.verificar_ntc4024, mv.NTC4024Request, [
        dict(nombre="PF-01", tipo="bloque", dimensiones=dict(longitud_mm=390.0, altura_mm=190.0, espesor_mm=140.0),
             resultados=dict(resistencia_compresion_mpa=8.0, absorcion_porcentaje=8.0, densidad_g_cm3=2.1,
                            contenido_humedad_porcentaje=4.0), tamano_lote=5000, numero_especimenes=6),
        dict(nombre="PF-02", tipo="ladrillo", dimensiones=dict(longitud_mm=240.0, altura_mm=60.0, espesor_mm=110.0),
             resultados=dict(), tamano_lote=50000, numero_especimenes=1),
    ]),
    ("ntc/4924/agregado", mv.verificar_ntc4924_agregado, mv.NTC4924AgregadoRequest, [
        AGREGADO,
        dict(AGREGADO, nombre="AGL-02", densidad_aparente_kg_m3=2000.0, absorcion_porcentaje=40.0),
    ]),
    ("ntc/4924/mamposteria", mv.verificar_ntc4924_mamposteria, mv.NTC4924MamposteriaRequest, [
        dict(nombre="BLQ-01", tipo="bloque", agregado=AGREGADO, dimensiones_mm={"largo": 400, "ancho": 200, "alto": 200},
             resistencia_compresion_mpa=8.0, densidad_aparente_kg_m3=800.0, absorcion_porcentaje=12.0),
        dict(nombre="BLQ-02", tipo="bloque", agregado=dict(AGREGADO, densidad_aparente_kg_m3=2000.0),
             dimensiones_mm={"largo": 400, "ancho": 200, "alto": 200}, resistencia_compresion_mpa=1.0,
             densidad_aparente_kg_m3=2200.0, absorcion_porcentaje=40.0),
    ]),
    ("ntc/5147", mv.verificar_ntc5147, mv.NTC5147Request, [
        dict(nombre="AB-01", tipo="adoquin", resultados={f"longitud_huella_{i}_mm": 20.0 for i in range(1, 6)}),
        dict(nombre="AB-02", tipo="adoquin", resultados={f"longitud_huella_{i}_mm": 40.0 for i in range(1, 6)}),
    ]),
    ("ntc/6008", mv.buscar_termino_ntc6008, mv.NTC6008Request, [
        dict(termino_busqueda="drenante"),
        dict(termino_busqueda="término que no existe en la norma"),
    ]),
]


@pytest.fixture(scope="module")
def cliente():
    limiter.reset()
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def _sin_hora(d):
    assert isinstance(d, dict)
    return {k: v for k, v in d.items() if k != "timestamp"}


@pytest.mark.parametrize("ruta,funcion,solicitud,entrada",
                         [(r, f, s, e) for r, f, s, es in CASOS for e in es],
                         ids=[f"{r}-{i}" for r, _, _, es in CASOS for i in range(len(es))])
def test_respuesta_tipada_igual_a_la_salida_cruda(cliente, ruta, funcion, solicitud, entrada):
    limiter.reset()
    r = cliente.post(f"/vias/{ruta}", json=entrada)
    assert r.status_code == 200, r.text
    cruda = jsonable_encoder(funcion(solicitud(**entrada)))
    tipada = r.json()
    assert _sin_hora(tipada) == _sin_hora(cruda)
    assert ("timestamp" in tipada) == ("timestamp" in cruda)


def test_los_casos_cubren_cumple_y_no_cumple():
    """Cada endpoint se prueba con al menos una entrada que cumple y otra que no.

    Excepciones: NTC 1299 solo falla con un tipo de aditivo fuera de su tabla, y la API lo rechaza antes con 422 (enum).
    NTC 6008 es un glosario: dice si halló el término, no si algo cumple (#906).
    NTC 4924 mampostería no puede declararse conforme: el mínimo de resistencia de NTC 4026 no está incorporado (#909)."""
    for ruta, funcion, solicitud, entradas in CASOS:
        if ruta == "ntc/1299":
            continue
        if ruta == "ntc/4924/mamposteria":
            assert all(funcion(solicitud(**e))["cumple"] is False for e in entradas), ruta
            continue
        if ruta == "ntc/6008":
            assert [funcion(solicitud(**e))["encontrado"] for e in entradas] == [True, False]
            continue
        veredictos = set()
        for e in entradas:
            out = funcion(solicitud(**e))
            veredictos.add(out["cumple"] if "cumple" in out else not out["fallas"])
        assert veredictos == {True, False}, ruta


def test_todos_los_endpoints_de_vias_tienen_esquema_de_salida():
    rutas = [r for r in router.routes if hasattr(r, "response_model")]
    sin = [r.path for r in rutas if r.response_model is None]
    assert not sin, sin
    probadas = {f"/vias/{r}" for r, *_ in CASOS} | {"/vias/salud"}
    assert {r.path for r in rutas} == probadas


def test_salud(cliente):
    r = cliente.get("/vias/salud")
    assert r.status_code == 200
    assert set(r.json()) == {"estado", "motor", "norma_base"}
