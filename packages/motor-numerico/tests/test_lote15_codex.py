"""Lote 15 (#559): verdadero/falso no es un número."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pydantic import ValidationError  # noqa: E402

from src.schemas import SolicitudModeloNumerico  # noqa: E402

BASES = [
    dict(familia="elementos_finitos", luz_x_m=5, luz_y_m=5, espesor_mm=150, modulo_elasticidad_mpa=20000, poisson=0.2, carga_kn_m2=5, balasto_kn_m3=0),
    dict(familia="volumenes_finitos", nivel_aguas_arriba_m=5, nivel_aguas_abajo_m=0, longitud_canal_m=2000, tiempo_s=20),
    dict(familia="sin_malla", nivel_aguas_arriba_m=5, nivel_aguas_abajo_m=0, longitud_canal_m=2000, tiempo_s=20),
    dict(familia="diferencias_finitas", espesor_m=1, cv_m2_ano=1, drenaje="una_cara", tiempo_anos=0.1, exceso_inicial_kpa=100, numero_difusion=0.25),
    dict(familia="elementos_discretos", pendiente_grados=30, friccion=0.5, radio_m=0.5, recorrido_m=10),
    dict(familia="elementos_contorno", largo_paralelo_al_flujo_m=1, ancho_transversal_m=1, velocidad_m_s=1),
    dict(familia="lattice_boltzmann", fraccion_solida=0.1, diametro_m=0.001),
]


@pytest.mark.parametrize("base", BASES, ids=lambda b: b["familia"])
def test_cada_campo_numerico_rechaza_booleanos(base):
    SolicitudModeloNumerico(problema=base)
    for k, v in base.items():
        if not isinstance(v, str):
            for falso in (True, False):
                with pytest.raises(ValidationError, match="verdadero/falso"):
                    SolicitudModeloNumerico(problema={**base, k: falso})
