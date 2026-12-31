"""Lote 18 (#851: el sufijo es parte del numeral y las tablas no cuentan como artículos)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import comparar_cobertura, extraer_numerales  # noqa: E402


@pytest.mark.parametrize("texto,esperado", [("Según A.1.1a se", ["A.1.1a"]), ("tabla J.3.4-1.", ["J.3.4-1"]), ("A.1.1 y A.1.1.", ["A.1.1", "A.1.1"]),
                                            ("C.9.5(a)", ["C.9.5"]), ("F.4.3.3.1.4-2,", ["F.4.3.3.1.4-2"]), ("A.1.1.1234", []), ("A.1.1.2", ["A.1.1.2"])])
def test_sufijos(texto, esperado):
    assert [n.valor for n in extraer_numerales(texto)] == esperado


def test_las_tablas_se_listan_aparte():
    r = comparar_cobertura(extraer_numerales("J.3.4 y la tabla J.3.4-1, A.1.1a"), ["J.3.4"])
    assert (r.total_fuente, r.total_cubiertos) == (2, 1)
    assert [n.valor for n in r.faltantes] == ["A.1.1a"] and [n.valor for n in r.tablas_y_ecuaciones_sin_etiqueta] == ["J.3.4-1"]
