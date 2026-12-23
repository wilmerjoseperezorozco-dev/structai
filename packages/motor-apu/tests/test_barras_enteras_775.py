import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.cantidades import RefuerzoLongitudinal


@pytest.mark.parametrize("n", [2.5, 0, -1, True])
def test_numero_de_barras_entero(n):
    RefuerzoLongitudinal(4, "5/8")
    with pytest.raises(ValueError, match="numero_barras"):
        RefuerzoLongitudinal(n, "5/8")
