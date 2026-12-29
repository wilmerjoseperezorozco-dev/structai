"""#688: AIU y coeficientes de variación fuera de dominio se rechazan antes de calcular o simular."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.models import AIU, CategoriaObrero, ManoObraItem  # noqa: E402
from src.unidades import expansion_suelo, regla_de_tres  # noqa: E402


@pytest.mark.parametrize("malo", [-2, float("nan"), float("inf"), True])
def test_aiu(malo):
    with pytest.raises(ValueError, match="AIU"):
        AIU(malo, 0, 0)


def test_variacion_negativa_y_ceros_validos():
    c = next(iter(CategoriaObrero))
    with pytest.raises(ValueError, match="variacion_rend"):
        ManoObraItem(c, 1, 1, 10_000, variacion_rend=-0.1)
    assert AIU(0, 0, 0).factor == 1 and ManoObraItem(c, 1, 1, 10_000, variacion_rend=0).subtotal > 0


def test_la_formula_mostrada_da_el_valor_207():
    r = regla_de_tres(10, 1000, 20, costo_fijo=200)
    assert r.valor == 1800 and r.formula.endswith("= 1.800") and "200" in r.formula and "2.000" in r.advertencias[0]


@pytest.mark.parametrize("malo", [-1.25, 0.8, float("nan"), float("inf")])
def test_expansion_fuera_de_dominio_207(malo):
    with pytest.raises(ValueError, match="expansión"):
        expansion_suelo(100, malo)
