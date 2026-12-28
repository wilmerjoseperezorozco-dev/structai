"""Una fila del lote APU con cantidad negativa, cero o no finita se marca como ERROR y no entra al total."""
import math
import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("SUPABASE_JWT_SECRET", "test-secret-solo-para-pytest-no-es-real")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402

pytestmark = pytest.mark.skipif(not main.APU_AVAILABLE, reason="motor-apu no disponible")


def _actividad_existente() -> str:
    return main.listar_actividades()[0]["id"]


@pytest.mark.parametrize("cantidad", [-5.0, 0.0, math.inf, math.nan])
def test_cantidad_fuera_de_rango_es_error_de_fila(cantidad):
    resultado, desglose = main._calcular_fila_apu(
        {"modo": "catalogo", "actividad_id": _actividad_existente(), "cantidad": cantidad, "nota": ""}
    )
    assert resultado["estado"] == "ERROR" and desglose is None


def test_cantidad_valida_se_calcula():
    resultado, desglose = main._calcular_fila_apu(
        {"modo": "catalogo", "actividad_id": _actividad_existente(), "cantidad": 2.0, "nota": ""}
    )
    assert resultado["estado"] != "ERROR" and desglose is not None
