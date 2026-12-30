"""Lote 11 de la auditoría (#690, #1090): el estado de diseño y la proyección dicen sus límites."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.hidrologia import calcular_hidrologia  # noqa: E402
from src.poblacion import proyectar_poblacion  # noqa: E402
from src.schemas import PoblacionRequest  # noqa: E402
from tests.test_tarifas_sui_hidrologia_1616 import _hidro  # noqa: E402


def test_kirpich_extrapolado_sale_en_las_razones():
    fuera, dentro = calcular_hidrologia(_hidro(pendiente_media=0.005)), calcular_hidrologia(_hidro(pendiente_media=0.05))
    assert fuera.estado_diseno == dentro.estado_diseno == "APTO_CONDICIONADO"
    assert any("Kirpich" in x for x in fuera.razones_estado_diseno) and not any("Kirpich" in x for x in dentro.razones_estado_diseno)


@pytest.mark.parametrize("hasta,avisa", [(2025, False), (2100, True)])
def test_la_proyeccion_no_se_confunde_con_el_periodo_de_diseno(hasta, avisa):
    r = proyectar_poblacion(PoblacionRequest(poblacion_censal=100_000, anio_censo=2000, anio_diseno=hasta, tasa_crecimiento=0.025,
                                             nivel_complejidad="alto"))
    assert r.periodo_diseno == 25 and ("se debe justificar" in r.notas) is avisa
