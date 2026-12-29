"""#702: la función pública suelta valida igual que las demás."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest

from src.riesgo import Fragilidad, probabilidades_estados


@pytest.mark.parametrize("m,b", [(0.0, 0.5), (1.0, 0.0), (-1.0, 0.5), (float("inf"), 0.5)])
def test_fragilidad_invalida(m, b):
    with pytest.raises(ValueError, match="mediana > 0"):
        probabilidades_estados(1.0, [Fragilidad(m, b)])
