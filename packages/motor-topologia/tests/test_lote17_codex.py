"""Lote 17 (#1203): una barra de tipo desconocido no se salta su verificación."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import dataclasses  # noqa: E402

from src import puntal_tensor_3d as p3  # noqa: E402


def test_tipo_de_barra_desconocido():
    m = p3.encepado_cuatro_pilotes(3, 3, 1500, 400, 1000, 400, 400, 200, 100, 28).modelo
    with pytest.raises(ValueError, match="use puntal o tensor"):
        dataclasses.replace(m, barras=(dataclasses.replace(m.barras[0], tipo="Puntal"), *m.barras[1:]))
