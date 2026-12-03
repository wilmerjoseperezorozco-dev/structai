"""Coteja los valores de src/tablas.py contra el PDF oficial de la NSR-10 (criterio 1 del preregistro de #444).

El PDF no viaja con el repositorio (es fuente local): sin él, o sin PyMuPDF, la prueba se salta. Para cada tabla se
busca la página donde aparece su título y se exige que cada número del código figure en el texto de esa página.
Es una prueba de presencia (no de fila): detecta un valor mal tecleado, no un valor cambiado de fila por otro que
también existe en la misma tabla. El orden por fila se revisó a ojo contra las páginas renderizadas.
"""
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import tablas as T

PDF = Path.home() / "dev" / "descargas" / "nsr10" / "3871-10684.pdf"
fitz = pytest.importorskip("fitz", reason="PyMuPDF no instalado")
pytestmark = pytest.mark.skipif(not PDF.exists(), reason="PDF oficial de la NSR-10 no disponible (fuente local)")


@pytest.fixture(scope="module")
def paginas():
    doc = fitz.open(str(PDF))
    return [doc[i].get_text() for i in range(215, 245)]


def _pagina(paginas, tabla):
    patron = re.compile(rf"Tabla {re.escape(tabla)}\s*\n")
    for t in paginas:
        if patron.search(t):
            return re.sub(r"(?<=\d) (?=\d{3}\b)", "", t)  # "2 400" → "2400"
    pytest.fail(f"No se encontró la Tabla {tabla} en el PDF")


def _formas(v):
    return {f"{v:.0f}", f"{v:.1f}", f"{v:.2f}", f"{v:.3f}", f"{v:.4f}"} if v != int(v) or v < 100 else {f"{v:.0f}"}


def _presente(texto, v):
    return any(re.search(rf"(?<![\d.]){re.escape(f)}(?![\d])", texto) for f in _formas(v))


def _revisar(paginas, tabla, valores):
    texto = _pagina(paginas, tabla)
    faltan = sorted({v for v in valores if not _presente(texto, v)})
    assert not faltan, f"Tabla {tabla}: valores del código que no aparecen en el PDF: {faltan}"


def test_densidades(paginas):
    _revisar(paginas, "B.3.2-1", T.DENSIDAD_KG_M3.values())


@pytest.mark.parametrize("tabla", ["B.3.4.1-1", "B.3.4.1-2", "B.3.4.1-3", "B.3.4.1-4"])
def test_horizontales(paginas, tabla):
    _revisar(paginas, tabla, [v for v, _, ref in T.ELEMENTOS_HORIZONTALES.values() if ref.endswith(tabla)])


@pytest.mark.parametrize("tabla", ["B.3.4.2-1", "B.3.4.2-2", "B.3.4.2-3", "B.3.4.2-5"])
def test_verticales(paginas, tabla):
    _revisar(paginas, tabla, [v for v, _, ref in T.ELEMENTOS_VERTICALES.values() if ref.endswith(tabla)])


def test_muros(paginas):
    vals = [w for tabla in T.MUROS_POR_ESPESOR.values() for w in tabla.values()]
    vals += [v for v, _, ref in T.ELEMENTOS_VERTICALES.values() if ref.endswith("B.3.4.2-4")]
    _revisar(paginas, "B.3.4.2-4", vals)


def test_minimos_alternativos(paginas):
    _revisar(paginas, "B.3.4.3-1", [x for par in T.MINIMOS_ALTERNATIVOS.values() for x in par])


def test_carga_viva(paginas):
    _revisar(paginas, "B.4.2.1-1", T.CARGA_VIVA.values())
    _revisar(paginas, "B.4.2.1-2", [v for v in T.CUBIERTA_VIVA.values() if v is not None])
