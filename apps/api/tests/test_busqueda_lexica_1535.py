"""#1535: la búsqueda pesa la rareza de las palabras, hereda los títulos y amplía símbolos sin elegir su significado."""
import json
import os
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "packages", "structai"))

import indice_local as il  # noqa: E402

LARGO = "concreto mínimo para vigas y muros de concreto con refuerzo mínimo de concreto en obra"


def _indice(tmp_path, textos):
    filas = [{"corpus": "nsr10", "id": str(i), "norma": "NSR-10", "seccion": "", "contenido": t, "motor": None, "norma_id": None,
              "embedding": [1.0, 0.0]} for i, t in enumerate(textos)]
    il.construir_archivo(filas, {}, tmp_path / "i.npz", {})
    return il.IndiceLocal.cargar(tmp_path / "i.npz")


def _primero(ix, pregunta):
    m = ix._filtro(il.COLOMBIA, None, None)
    return ix._bm25(il.terminos_bm25(pregunta), m, 5), ix._lexica(il.consulta_or_colombia(pregunta), m, 5)


def test_una_palabra_rara_pesa_mas_que_una_comun(tmp_path):
    ix = _indice(tmp_path, [LARGO + f" tramo {i}" for i in range(8)] + ["La cuantía no puede ser inferior a 0.0020"])
    nuevo, anterior = _primero(ix, "cuantía mínima de concreto")
    assert nuevo[0] == 8 and anterior[0] != 8          # el orden de antes la dejaba atrás


def test_un_fragmento_hereda_los_titulos_de_sus_numerales(tmp_path):
    textos = ["NSR-10 Título C C.10.9 — Límites del refuerzo de elementos a compresión (columnas)",
              "NSR-10 Título C C.10.9.1 — El área no debe ser menor que 0.01", "ni mayor que 0.04 del área total",
              "NSR-10 Título C C.11.1 — Resistencia al cortante"]
    c = il.contextos_nsr10(textos)
    assert "columnas" in c[1] and "columnas" in c[2]    # el fragmento sin numeral es continuación del anterior
    assert "no debe ser menor" in c[2] and c[0] == "" and "columnas" not in c[3]
    ix = _indice(tmp_path, textos)
    assert {1, 2} <= set(_primero(ix, "columnas")[0])


def test_un_simbolo_agrega_todos_sus_significados_con_menos_peso():
    ds = json.loads((RAIZ / "packages/structai/simbolos_busqueda_nsr10.json").read_text(encoding="utf-8"))["significados"]
    varios = next(s for s, d in ds.items() if len(d) >= 3 and s not in il._NO_SIMBOLO)
    t = il.terminos_bm25(f"valor de {varios}")
    for d in ds[varios]:
        for x in {x for g in il.consulta_or_colombia(d) for x in g}:
            assert t[x] == 1.0 or 0 < t[x] <= max(il.PESO_SIMBOLO, il.PESO_SINONIMO)
    assert il.terminos_bm25("Se exige valor") == {x: 1.0 for g in il.consulta_or_colombia("Se exige valor") for x in g}


def test_las_palabras_del_usuario_nunca_pierden_peso():
    q = "cuantía de la columna y ρ de la viga"
    t = il.terminos_bm25(q)
    assert all(t[x] == 1.0 for g in il.consulta_or_colombia(q) for x in g)
    assert t[il.consulta_or_colombia("compresión")[0][0]] == il.PESO_SINONIMO


@pytest.mark.parametrize("q", ["", "el la de", "zzzz"])
def test_sin_palabras_utiles_no_inventa_resultados(tmp_path, q):
    assert _primero(_indice(tmp_path, [LARGO]), q)[0] == []


def test_la_lista_automatica_avisa_que_no_esta_revisada():
    d = json.loads((RAIZ / "packages/structai/simbolos_busqueda_nsr10.json").read_text(encoding="utf-8"))
    assert "SIN REVISIÓN HUMANA" in d["_nota"] and all(d["significados"].values())
