"""Propiedad de cada ruta de la API en docs/motores.json (#1330)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import catalogo_motores as cm  # noqa: E402

CAT = [{"paquete": "motor-a", "rutas": ["/a"]}, {"paquete": "motor-b", "rutas": ["/b"]}]
SIN = {"/health": "salud"}
BASE = ["/a/x", "/b", "/health"]


def _problemas(rutas, cat=CAT, sin=SIN):
    return cm.problemas_de_propiedad({"paths": {r: {} for r in rutas}}, cat, sin)


def test_rutas_con_dueno_alias_v1_y_excluidas_pasan():
    assert _problemas(BASE + ["/a/nueva", "/v1/a/x", "/v1/health"]) == []


@pytest.mark.parametrize("rutas, cat, sin, texto", [
    (BASE + ["/nuevo/calculo"], CAT, SIN, "/nuevo/calculo: no tiene motor dueño"),
    (BASE + ["/ab"], CAT, SIN, "/ab: no tiene motor dueño"),                       # prefijo por segmento, no por texto
    (BASE + ["/v1/huerfana"], CAT, SIN, "/v1/huerfana: alias /v1 sin su ruta base"),
    (BASE, CAT + [{"paquete": "motor-c", "rutas": ["/a/x"]}], SIN, "varios dueños"),
    (BASE, CAT, {**SIN, "/b": "x"}, "también es de motor-b"),
    (BASE, CAT, {**SIN, "/vieja": "x"}, "/vieja: está en rutas_sin_motor pero la API no la tiene"),
    (BASE, CAT + [{"paquete": "motor-c", "rutas": [], "rutas_apagadas": ["/b"]}], SIN, "pásela a «rutas»"),
    (BASE, CAT, {"/health": " "}, "/health: falta el motivo"),
])
def test_cada_ruta_mal_declarada_se_reporta(rutas, cat, sin, texto):
    problemas = _problemas(rutas, cat, sin)
    assert len(problemas) == 1 and texto in problemas[0]


def test_el_catalogo_versionado_cubre_toda_la_api():
    catalogo = json.loads(cm.CATALOGO.read_text(encoding="utf-8"))
    spec = json.loads(cm.OPENAPI.read_text(encoding="utf-8"))
    assert cm.problemas_de_propiedad(spec, catalogo["motores"], catalogo["rutas_sin_motor"]) == []


def test_el_estado_apagado_sale_de_las_rutas_y_no_de_un_texto_359():
    ep = [{"ruta": "/x"}]
    encendido = {"paquete": "x", "rutas": ["/x"], "limites": ["Habilitar con ENABLE_X=true"]}
    assert cm._estado(encendido, ep, "sí") == "con endpoint, despliegue verificado"
    assert cm._estado({"paquete": "x", "rutas": [], "rutas_apagadas": ["/x"], "limites": []}, [], "no") == "apagado en producción"
    assert cm._estado({"paquete": "x", "rutas": [], "limites": []}, [], "no") == "sin endpoint"
