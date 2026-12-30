"""Lote 11 de la auditoría (#559, #826, #1245, #1525): funciones comunes que aceptaban lo que no podían juzgar."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from contrato_motor.entradas import es_magnitud, exigir_magnitud  # noqa: E402
from contrato_motor.equilibrio import equilibrio_2d  # noqa: E402
from contrato_motor.memoria_calculo import Verificacion  # noqa: E402
from contrato_motor.propiedades import verificar_homogeneidad, verificar_monotonia  # noqa: E402
from contrato_motor.ritmo_sismico import fraccion_capturada  # noqa: E402


def test_un_entero_que_no_cabe_en_float_se_rechaza_sin_desbordar():
    assert es_magnitud(10 ** 300) and not es_magnitud(10 ** 400) and not es_magnitud(True)
    with pytest.raises(ValueError):
        exigir_magnitud(10 ** 400, "x")


def test_el_cierre_no_depende_del_origen():
    for dx in (0.0, 1e7):
        roto = equilibrio_2d([(dx, 0, 0, 100, 0)], [(1 + dx, 0, 0, -100, 0)])
        assert not roto.cierra and roto.suma_m_knm == pytest.approx(-100)
        viga = equilibrio_2d([(1 + dx, 0, 0, -100, 0)], [(dx, 0, 0, 50, 0), (2 + dx, 0, 0, 50, 0)])
        assert viga.cierra


def test_un_par_puro_no_cierra_y_la_tolerancia_tiene_tope():
    assert not equilibrio_2d([(0, 0, 0, 0, 5.0)], []).cierra
    with pytest.raises(ValueError, match="tolerancia"):
        equilibrio_2d([(0, 0, 0, 100, 0)], [], tolerancia=2)


def test_las_pruebas_de_propiedad_no_pasan_con_nan_ni_infinito():
    for malo in ([1.0], []):
        with pytest.raises(AssertionError):
            verificar_monotonia(lambda x: x, malo)
    with pytest.raises(AssertionError, match="no finito"):
        verificar_monotonia(lambda x: math.nan if x == 2 else x, [1, 2, 3])
    with pytest.raises(AssertionError, match="no finito"):
        verificar_homogeneidad(lambda x: math.inf, {"x": 1.0}, "x", 1)


@pytest.mark.parametrize("celda", [-1, 9, 1.9])
def test_celdas_fuera_de_la_malla(celda):
    with pytest.raises(ValueError, match="entero entre"):
        fraccion_capturada([5, 4, 3, 2, 1], [celda], 0.2)


def test_razon_sin_demanda_ni_capacidad():
    v = Verificacion(nombre="x", demanda=0, capacidad=0, unidad="kN", cumple=True, referencia="r")
    assert v.razon == 0
