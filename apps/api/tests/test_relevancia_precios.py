"""#528: la búsqueda de precios ordena por el producto que se pregunta, no por las palabras de relleno."""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "packages" / "structai"))

import rag_multi_norma as rag  # noqa: E402
import relevancia_precios as rp  # noqa: E402

PREGUNTA = "¿Cuánto cuesta el concreto corriente de 3000 psi por m³ en Barranquilla?"


def fila(nombre, precio, tipo="insumo", unidad="m³", score=0.1):
    return {"tipo": tipo, "nombre": nombre, "unidad": unidad, "precio": precio, "precio_solo_mano_obra": None, "region": "Barranquilla",
            "tipo_fuente": "catalogo_structai", "score": score}


def test_nucleo_quita_el_relleno_y_nunca_queda_vacio():
    assert rp.nucleo(PREGUNTA) == "concreto corriente 3000 psi m³"
    assert rp.nucleo("¿Cuánto cuesta?") == "¿Cuánto cuesta?"
    assert rp.palabra_principal("¿Cuánto vale el metro de repisa ordinaria?") == "repisa"
    assert rp.palabra_principal("3/4") is None


@pytest.mark.parametrize("pregunta, buena, mala", [
    (PREGUNTA, "CONCRETO CORRIENTE 3000 PSI", "Construcción de bordillo de concreto 0,15 m x 0,25 m; f'c = 21,0 Mpa (3000 Psi)"),
    (PREGUNTA, "CONCRETO CORRIENTE 3000 PSI", "CONCRETO CORRIENTE 2000 PSI"),
    ("repisa de madera ordinaria para formaleta", "REPISA 8 X 4CM X 2.9M - ORDINARIO", "Formaleta de madera para concreto"),
    ("capataz de obra", "Maestro", "Cinta de enmascarar para obra"),
    ("precio del cemento gris", "CEMENTO GRIS", "CEMENTO GRIS kg 210.00 115,500 90,300 76,860 95,"),
    ("revoque de muros", "PAÑETE RÚSTICO MUROS 1:5", "Muros de contención"),
])
def test_ordena_primero_lo_que_se_pregunta(pregunta, buena, mala):
    s = rp.mapa_sinonimos(rag.SINONIMOS_CONSTRUCCION)
    assert rp.relevancia(pregunta, buena, s) > rp.relevancia(pregunta, mala, s)
    assert 0 <= rp.relevancia(pregunta, mala, s) <= 1


def test_casi_duplicados_se_quitan_pero_otro_precio_u_otra_unidad_no():
    filas = [fila("CEMENTO GRIS", 1000), fila("Cemento gris ", 1005), fila("CEMENTO GRIS", 1100), fila("CEMENTO GRIS", 1000, unidad="kg"), fila("CEMENTO GRIS", None)]
    assert [(f["precio"], f["unidad"]) for f in rp.sin_casi_duplicados(filas)] == [(1000, "m³"), (1100, "m³"), (1000, "kg"), (None, "m³")]


def test_buscar_precios_consulta_el_nucleo_y_reordena(monkeypatch):
    pedidas = []

    def rpc(nombre, p):
        pedidas.append(p["p_query"])
        datos = [fila("Construcción de bordillo de concreto (3000 Psi)", 57_743, "actividad", "m", 0.5), fila("CONCRETO CORRIENTE 3000 PSI", 274_571),
                 fila("CONCRETO CORRIENTE 3000 PSI", 274_550), fila("CONCRETO CORRIENTE 3000 PSI PLACEHOLDER", 0)]
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=datos))

    monkeypatch.setattr(rag, "sb", SimpleNamespace(rpc=rpc))
    r = rag.buscar_precios_apu(PREGUNTA)
    assert [x.precio for x in r] == [274_571, 57_743]
    assert all("cuesta" not in q.lower() and "Barranquilla" not in q for q in pedidas)


@pytest.mark.parametrize("pregunta", ["precio del ACPM por galón en Barranquilla", "cuánto cuesta el galón de diésel", "precio del A.C.P.M."])
def test_la_sigla_con_puntos_es_la_misma_palabra(pregunta):
    s = rp.mapa_sinonimos(rag.SINONIMOS_CONSTRUCCION)
    assert rp.relevancia(pregunta, "A.C.P.M. BARRANQUILLA", s) > 0.5 > rp.relevancia(pregunta, "Pintura Trafico Amarillo - Galón.", s)
