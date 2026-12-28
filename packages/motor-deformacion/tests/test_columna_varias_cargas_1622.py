"""#1622: una columna usaba solo la primera carga puntual, y el resultado dependía del orden de la lista."""
import math
import sys
from itertools import permutations
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.contrato_api import analizar_con_contrato  # noqa: E402
from src.engine import MotorDeformacion  # noqa: E402
from src.geometry import seccion_rectangular  # noqa: E402
from src.models import CargaAplicada, CondicionApoyo, ElementoEstructural, Material, TipoCarga, TipoElemento  # noqa: E402

E, FY, LADO, L = 200e9, 250e6, 0.2, 3.0
COLUMNA = ElementoEstructural(id="C", tipo_elemento=TipoElemento.COLUMNA, material=Material("Acero", E=E, fy=FY),
                              seccion=seccion_rectangular(LADO, LADO), longitud=L, condicion_apoyo=CondicionApoyo.SIMPLE)


def _p(kn, **k):
    return CargaAplicada(tipo=TipoCarga.PUNTUAL, magnitud=kn * 1e3, **k)


def _fs(cargas):
    return MotorDeformacion().analizar_elemento(COLUMNA, cargas, run_montecarlo=False).factor_seguridad


def test_las_cargas_simultaneas_se_suman_en_cualquier_orden():
    lam = L / (LADO / math.sqrt(12))
    pcr = FY * (1 - FY * lam ** 2 / (4 * math.pi ** 2 * E)) * LADO ** 2      # Johnson, a mano
    assert _fs([_p(300)]) == pytest.approx(pcr / 300e3)
    for orden in permutations([_p(50), _p(100), _p(150)]):
        assert _fs(list(orden)) == pytest.approx(pcr / 300e3)


def test_el_momento_no_depende_del_orden_ni_se_toma_como_axial():
    m = CargaAplicada(tipo=TipoCarga.PUNTUAL, magnitud=8e3, descripcion="Momento ")
    motor = MotorDeformacion()
    a = motor.analizar_elemento(COLUMNA, [m, _p(100), _p(200)], run_montecarlo=False)
    b = motor.analizar_elemento(COLUMNA, [_p(200), _p(100), m], run_montecarlo=False)
    assert a.factor_seguridad == pytest.approx(_fs([_p(300)])) and a.esfuerzo_flexion_max == pytest.approx(b.esfuerzo_flexion_max)
    s = LADO ** 3 / 6
    assert a.esfuerzo_flexion_max == pytest.approx(300e3 / LADO ** 2 + 8e3 / (1 - 300e3 / a.carga_critica_pandeo) / s)


def test_un_momento_negativo_no_alivia_la_columna():
    def con(m):
        return MotorDeformacion().analizar_columna(COLUMNA, _p(300), m, run_montecarlo=False).esfuerzo_flexion_max
    assert con(-8e3) == pytest.approx(con(8e3)) and con(8e3) > con(0)


@pytest.mark.parametrize("cargas, dice", [
    ([CargaAplicada(tipo=TipoCarga.DISTRIBUIDA_UNIFORME, magnitud=1e4)], "distribuida"),
    ([_p(100), CargaAplicada(tipo=TipoCarga.DISTRIBUIDA_UNIFORME, magnitud=1e4)], "distribuida"),
    ([CargaAplicada(tipo=TipoCarga.PUNTUAL, magnitud=8e3, descripcion="momento")], "axial"),
    ([], "axial"),
    ([_p(-100)], "tracción"),
    ([_p(100), _p(-100)], "tracción"),
])
def test_rechaza_lo_que_no_sabe_verificar(cargas, dice):
    with pytest.raises(ValueError, match=dice):
        _fs(cargas)


def _beta(cargas):
    return MotorDeformacion().analizar_elemento(COLUMNA, cargas).indice_confiabilidad


def test_la_simulacion_usa_todas_las_cargas():
    """Con el mismo grupo, dos mitades son la misma carga; independientes, varían menos; y nunca como si faltara una."""
    entera = _beta([_p(5000, cov_carga=0.3, grupo_correlacion="g")])
    mitades = _beta([_p(2500, cov_carga=0.3, grupo_correlacion="g")] * 2)
    sueltas = _beta([_p(2500, cov_carga=0.3)] * 2)
    assert mitades == pytest.approx(entera)
    assert mitades < sueltas < _beta([_p(2500, cov_carga=0.3)])


def test_la_api_dice_que_las_cargas_se_suman():
    _, out = analizar_con_contrato("columna", [_p(200), _p(300)], run_montecarlo=True)
    _, una = analizar_con_contrato("columna", [_p(500)], run_montecarlo=False)
    assert out["factor_seguridad_pandeo"].valor == una["factor_seguridad_pandeo"].valor
    supuestos = " ".join(out["factor_seguridad_pandeo"].supuestos)
    assert "a la vez" in supuestos and "independientes" in supuestos


def test_probabilidad_de_falla_no_se_anula_en_la_cola_882():
    from src.uncertainty import probabilidad_falla
    for beta, pf in ((8, 6.22096e-16), (9, 1.12859e-19), (10, 7.61985e-24)):
        assert abs(probabilidad_falla(beta) / pf - 1) < 1e-5
    assert abs(probabilidad_falla(-3) + probabilidad_falla(3) - 1) < 1e-15 and probabilidad_falla(0) == 0.5
