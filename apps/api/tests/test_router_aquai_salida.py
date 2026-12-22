"""Router /aquai: los esquemas de salida declarados (#356) no pierden ni cambian ningún campo.

Un `response_model` de FastAPI descarta en silencio los campos que no declara. Las consultas al IDEAM se prueban con
el cliente sustituido (no se contacta ningún servicio): la respuesta debe traer los registros tal cual, sin perder
columnas. PTAP, PTAR y lagunas se comparan con la salida cruda del motor pasada por JSON.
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

PTAP = dict(caudal_diseno_ls=32.5, turbidez_cruda_ntu=80, color_crudo_uc=15, ph_crudo=7.0, temperatura_c=27,
            coagulante="alumbre", nivel_complejidad="medio_alto")
# Filas con la forma de los datos abiertos (columnas de la fuente, tipos mezclados y una anidada).
FILAS = [{"codigo": "29015020", "nombre": "AEROPUERTO E CORTISSOZ", "categoria": "Sinóptica Principal",
          "latitud": "10.8896", "altitud": 14, "activa": True, "extra": {"fuente": "datos.gov.co"}},
         {"codigo": "29045190", "nombre": "PUERTO COLOMBIA", "valor": 12.5, "fecha": "2026-11-30T06:00:00"}]


@pytest.fixture()
def cliente():
    limiter.reset()
    app = FastAPI()
    app.include_router(ra.router)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-prueba", email=None)
    return TestClient(app)


def _crudo(x):
    return json.loads(json.dumps(jsonable_encoder(x)))


def test_salud(cliente):
    r = cliente.get("/aquai/salud").json()
    assert set(r) == {"estado", "motor", "norma_base", "referencia_historica"}
    assert r["norma_base"].startswith("Res. 0330 de 2017")
    # #901: el RAS 2000 está derogado; nunca como norma base vigente, solo como referencia histórica rotulada
    assert "RAS 2000" not in r["norma_base"] and "1096" not in r["norma_base"]
    assert "derogada" in r["referencia_historica"]


@pytest.mark.parametrize("filas", [FILAS, []], ids=["con_filas", "vacio"])
@pytest.mark.parametrize("ruta,funcion,clave,total,con_depto", [
    ("estaciones-ideam", "buscar_estaciones", "estaciones", "total_estaciones", True),
    ("precipitacion-ideam", "precipitacion_por_municipio", "observaciones", "total_observaciones", False),
    ("caudal-ideam", "caudal_por_municipio", "registros", "total_registros", True),
])
def test_ideam_conserva_los_registros(cliente, monkeypatch, filas, ruta, funcion, clave, total, con_depto):
    monkeypatch.setattr(ra.ideam_client, funcion, lambda *a, **k: filas)
    params = {"municipio": "Barranquilla", **({"departamento": "Atlántico"} if con_depto else {})}
    r = cliente.get(f"/aquai/hidrologia/{ruta}", params=params)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j[clave] == filas and j[total] == len(filas) and j["municipio"] == "Barranquilla"
    assert "nota" in j
    if con_depto:
        assert j["departamento"] == "Atlántico"
        sin = cliente.get(f"/aquai/hidrologia/{ruta}", params={"municipio": "Barranquilla"}).json()
        assert sin["departamento"] is None


def test_ideam_caido_sigue_en_502(cliente, monkeypatch):
    def falla(*a, **k):
        raise RuntimeError("sin red")
    monkeypatch.setattr(ra.ideam_client, "buscar_estaciones", falla)
    assert cliente.get("/aquai/hidrologia/estaciones-ideam", params={"municipio": "X"}).status_code == 502


@pytest.mark.parametrize("ruta,funcion,solicitud,cuerpo", [
    ("ptap", "ptap_contrato", "PTAPRequest", PTAP),
    ("ptar", "ptar_contrato", "PTARRequest", PTAR),
    ("lagunas", "lagunas_contrato", "SolicitudLagunas", LAGUNAS),
    ("lagunas", "lagunas_contrato", "SolicitudLagunas", {**LAGUNAS, "incluir_anaerobia": False, "profundidad_anaerobia_m": None}),
])
def test_saneamiento_igual_a_la_salida_del_motor(cliente, ruta, funcion, solicitud, cuerpo):
    m = ra.motor_aquai
    crudo = getattr(m, funcion)(getattr(m, solicitud)(**cuerpo))
    r = cliente.post(f"/aquai/saneamiento/{ruta}", json=cuerpo)
    assert r.status_code == 200, r.text
    assert r.json() == _crudo(crudo)


CAUDALES = {"poblacion_diseno": 13784, "altura_msnm": 50}


def test_memoria_pdf_declarada_como_archivo(cliente):
    r = cliente.post("/aquai/reporte/memoria", json={"meta": {"municipio": "Soledad"}, "modulos": {"caudales": CAUDALES}})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf" and r.content[:4] == b"%PDF"
    esquema = FastAPI()
    esquema.include_router(ra.router)
    contenido = esquema.openapi()["paths"]["/aquai/reporte/memoria"]["post"]["responses"]["200"]["content"]
    assert list(contenido) == ["application/pdf"]


def test_memoria_pdf_sanea_el_nombre_y_rechaza_lo_que_no_calcula(cliente):
    marcado = '<img src="http://127.0.0.1:9/x.png"/> Soledad & cía'
    r = cliente.post("/aquai/reporte/memoria", json={
        "meta": {"municipio": marcado}, "modulos": {"caudales": CAUDALES}, "ingeniero": {"nombre": marcado}})
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    nombre = r.headers["content-disposition"].split("filename=")[1]
    assert "<" not in nombre and '"' not in nombre.strip('"') and "/" not in nombre
    # #1199: ni memoria vacía, ni resultados sueltos, ni un módulo que se abstiene
    hidro = {"area_cuenca_ha": 45, "longitud_cauce_m": 850, "pendiente_media": 0.05, "coeficiente_escorrentia": 0.5,
             "region_idf": "caribe"}
    for modulos in ({}, {"caudales": {"Qmd_ls": 99}}, {"hidrologia": hidro}):
        assert cliente.post("/aquai/reporte/memoria", json={"modulos": modulos}).status_code == 422, modulos

