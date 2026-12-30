"""Lote 16 (#851): identificadores parecidos y fuente vacía. Las secciones son formas reales de nsr10_chunks."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import comparar_cobertura, reporte_markdown  # noqa: E402
from src.numerales import Numeral  # noqa: E402


@pytest.mark.parametrize("numeral,seccion,cubre", [
    ("A.1.1", "A.1.1a", False), ("A.1.1", "A.1.1-1", False), ("A.1.1", "A.1.1x", False), ("J.3.4", "J.3.4-1", False),
    ("J.2.4", "J.2.4 (Q&A)", True), ("A.1.1", "A.1.1 — Normas sismo resistentes", True), ("F.4.3.3.1.4", "F.4.3.3.1.4(a) (Disposición)", True),
    ("F.4.7.2", "F.4.7.2 / F.4.7.2.1 (Materiales)", True), ("A.3.3.4", "A.3.3.4, A.3.3.5 y A.3.3.5.1", True), ("F.4.8.4.3.3", "F.4.8.4.3.3-.4.3.4 (Tensión)", True)])
def test_continuacion_del_identificador(numeral, seccion, cubre):
    assert (comparar_cobertura([Numeral(numeral, "")], [seccion]).total_cubiertos == 1) is cubre


def test_fuente_vacia_no_es_cobertura_completa():
    r = comparar_cobertura([], [])
    assert r.pct_cobertura is None and "No evaluable" in reporte_markdown(r) and "100" not in reporte_markdown(r)
