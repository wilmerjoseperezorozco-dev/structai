"""Contrato de finitud para las geometrías públicas de motor-apu."""
import math
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.cantidades import (  # noqa: E402
    Estribos,
    GeometriaElementoConcreto,
    TipoElementoConcreto,
    calcular_cantidades,
)


@pytest.mark.parametrize("valor", [math.nan, math.inf, -math.inf])
@pytest.mark.parametrize("campo", ["base_m", "altura_m", "longitud_m", "recubrimiento_m"])
def test_geometria_rechaza_valores_no_finitos(campo, valor):
    dimensiones = {
        "tipo": TipoElementoConcreto.COLUMNA,
        "base_m": 0.30,
        "altura_m": 0.30,
        "longitud_m": 3.0,
        "recubrimiento_m": 0.04,
    }
    dimensiones[campo] = valor
    with pytest.raises(ValueError, match="finito"):
        GeometriaElementoConcreto(**dimensiones)


@pytest.mark.parametrize("valor", [math.nan, math.inf, -math.inf])
@pytest.mark.parametrize(
    "campo",
    ["espaciamiento_m", "gancho_desarrollo_m", "longitud_ganchos_m"],
)
def test_estribos_rechaza_valores_no_finitos(campo, valor):
    dimensiones = {
        "diametro_pulg": "3",
        "espaciamiento_m": 0.15,
        "gancho_desarrollo_m": 0.10,
        "longitud_ganchos_m": 0.0,
    }
    dimensiones[campo] = valor
    with pytest.raises(ValueError, match="finito"):
        Estribos(**dimensiones)


def test_cantidades_rechaza_resultado_desbordado():
    geometria = GeometriaElementoConcreto(
        tipo=TipoElementoConcreto.COLUMNA,
        base_m=1e308,
        altura_m=1e308,
        longitud_m=1.0,
        recubrimiento_m=0.04,
    )
    with pytest.raises(ValueError, match="volumen_concreto_m3 calculado debe ser finito"):
        calcular_cantidades(geometria)
