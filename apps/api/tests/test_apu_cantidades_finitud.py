"""La API rechaza NaN e infinitos antes de ejecutar el APU dinámico."""
import json
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("SUPABASE_JWT_SECRET", "test-secret-solo-para-pytest-no-es-real")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main  # noqa: E402


@pytest.mark.parametrize("valor", ["NaN", "Infinity", "-Infinity"])
@pytest.mark.parametrize(
    ("ruta", "campo", "envolver"),
    [
        ("/apu/calculate-dinamico", "base_m", False),
        ("/apu/calculate-dinamico", "espaciamiento_m", True),
        ("/apu/calculate-dinamico", "gancho_desarrollo_m", True),
    ],
)
def test_endpoint_dinamico_rechaza_valores_no_finitos(valor, ruta, campo, envolver):
    valor_numerico = {"NaN": float("nan"), "Infinity": float("inf"), "-Infinity": -float("inf")}[valor]
    payload = {
        "tipo": "columna",
        "base_m": 0.30,
        "altura_m": 0.30,
        "longitud_m": 3.0,
        "recubrimiento_m": 0.04,
    }
    if envolver:
        payload["estribos"] = {
            "diametro_pulg": "3",
            "espaciamiento_m": 0.15,
            "gancho_desarrollo_m": 0.10,
        }
        payload["estribos"][campo] = valor_numerico
    else:
        payload[campo] = valor_numerico

    respuesta = TestClient(main.app).post(
        ruta,
        content=json.dumps(payload, allow_nan=True),
        headers={"content-type": "application/json"},
    )
    assert respuesta.status_code == 422
