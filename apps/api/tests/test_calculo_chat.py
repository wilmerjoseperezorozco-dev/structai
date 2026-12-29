"""El chat no improvisa el diseño de un elemento: manda a la pantalla del motor (caso real del 2026-12-28). Sin red."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "packages" / "structai"))

import calculo_chat as cc  # noqa: E402
import precio_vigencia as pv  # noqa: E402


@pytest.mark.parametrize("pregunta, pantalla", [
    ("Calcula un pórtico por pisos de 5 pisos", cc.EDIFICIO),
    ("Diseñar el edificio de 4 pisos en Soledad", cc.EDIFICIO),
    ("¿Me puedes diseñar un pórtico?", cc.EDIFICIO),
    ("dimensióname una zapata para 80 toneladas", cc.ZAPATA),
    ("Calcúlame un muro de contención de 3 m", cc.MURO),
    ("quiero calcular los pilotes", cc.PILOTES),
])
def test_pedir_un_diseno_lleva_a_su_pantalla(pregunta, pantalla):
    r = cc.respuesta_directa(pregunta)
    assert cc.pantalla_para(pregunta) is pantalla
    assert f"{cc.SITIO}{pantalla.ruta})" in r["respuesta"] and r["fuentes"] == [] and r["chunks_usados"] == 0


@pytest.mark.parametrize("pregunta", [
    "Calcula la deriva de un pórtico", "¿Cómo se diseña una zapata?", "¿Qué exige la NSR-10 para diseñar un edificio?",
    "¿Cuál es la cuantía mínima de una columna?", "¿Cuánto cuesta calcular un edificio?", "Diseña un pórtico de acero estructural",
    "Calcula el período de un edificio de 5 pisos", "presupuesto para diseñar un edificio", "Calcula un muro de mampostería", "",
])
def test_lo_que_no_pide_disenar_un_elemento_sigue_su_camino(pregunta):
    assert cc.respuesta_directa(pregunta) is None


def test_no_afirma_cifras_ni_articulos_y_avisa_el_tope_de_pisos():
    r = cc.respuesta_directa("Calcula un pórtico de 5 pisos")["respuesta"]
    assert "A.6" not in r and "NSR" not in r and "plantillas" in r
    assert "hasta 10 pisos" in cc.respuesta_directa("Diseña un edificio de 15 pisos")["respuesta"]


def test_las_pantallas_y_el_tope_existen_en_la_web():
    nav = (RAIZ / "apps/web/src/lib/navegacion.ts").read_text(encoding="utf-8")
    for p in (cc.EDIFICIO, cc.ZAPATA, cc.MURO, cc.PILOTES):
        assert f'href: "{p.ruta}", label: "{p.nombre}"' in nav
    assert f"MAX_PISOS = {cc.MAX_PISOS};" in (RAIZ / "apps/web/src/lib/edificio-api.ts").read_text(encoding="utf-8")


@pytest.mark.parametrize("funcion", ["ask", "ask_delegado"])
def test_el_chat_responde_sin_llamar_al_modelo(monkeypatch, funcion):
    rm = pytest.importorskip("rag_multi_norma")

    def prohibido(*_a, **_k):
        raise AssertionError("no debía llamar al modelo ni buscar")
    for nombre in ("_llamar_llm_con_respaldo", "_route_con_metodo", "_descomponer_pregunta"):
        monkeypatch.setattr(rm, nombre, prohibido)
    assert "/edificio)" in getattr(rm, funcion)("Calcula un pórtico por pisos de 5 pisos")["respuesta"]


@pytest.mark.parametrize("nombre", ["A.C.P.M. BARRANQUILLA", "ACPM", "Diésel corriente"])
def test_el_acpm_viejo_trae_la_referencia_con_su_fecha(nombre):
    aviso = pv.advertencia_plausibilidad(nombre, "gl", 3731.82)
    assert "$11.291/gl" in aviso and "diciembre de 2026" in aviso


def test_la_gasolina_no_recibe_el_precio_del_acpm():
    assert "11.291" not in pv.advertencia_plausibilidad("Gasolina corriente", "gl", 3731.82)
