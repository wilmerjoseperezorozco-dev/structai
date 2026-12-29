"""#1525: el conteo mundial de M ≥ 7 de 2026 y la medida de acierto de un mapa."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from contrato_motor.ritmo_sismico import fraccion_capturada, rango_normal_anual  # noqa: E402


def test_historia_constante_equivale_a_poisson():
    # Poisson de media 10: percentiles 2,5 y 97,5 = 4 y 17 (tablas)
    assert rango_normal_anual([10] * 20, 1.0) == (4, 17)


def test_mas_variacion_entre_anios_ensancha_el_rango():
    a, b = rango_normal_anual([10] * 20, 1.0), rango_normal_anual([2, 18] * 10, 1.0)
    assert b[0] < a[0] and b[1] > a[1]


def test_medio_anio_no_se_compara_con_un_anio_completo():
    assert rango_normal_anual([20] * 20, 0.5) == rango_normal_anual([10] * 20, 1.0)


@pytest.mark.parametrize("h,e", [([10] * 9, 1.0), ([10] * 20, 0), ([10] * 20, 1.1), ([0] * 20, 1.0), ([-1] + [10] * 20, 1.0)])
def test_rechaza_historia_corta_o_imposible(h, e):
    with pytest.raises(ValueError):
        rango_normal_anual(h, e)


def test_fraccion_capturada():
    act = [5, 0, 0, 9, 0, 0, 0, 0, 0, 1]
    assert fraccion_capturada(act, [3, 3, 0, 9], 0.2) == 0.75
    assert fraccion_capturada(act, [1], 1.0) == 1.0
    for c, f in (([], 0.2), ([3], 0.0), ([3], 0.05)):
        with pytest.raises(ValueError):
            fraccion_capturada(act, c, f)


def test_el_anio_incompleto_suma_el_azar_de_su_parte_1525():
    """Contra simulación: tasa anual aleatoria, llegadas de Poisson y solo una fracción del año a la vista."""
    np = pytest.importorskip("numpy")
    rng = np.random.default_rng(1525)
    for e in (0.1, 0.5, 0.98):
        tasa = rng.gamma(16, 14 / 16, 200_000)                                     # media 14, sobredispersa
        parcial = rng.poisson(tasa * e)
        esperada = e**2 * rng.poisson(tasa).var() + e * (1 - e) * 14
        assert parcial.var() == pytest.approx(esperada, rel=0.02)
    # con historia constante no cambia el piso; con variación entre años, el intervalo parcial es más ancho que el de solo escalar
    assert rango_normal_anual([8, 20] * 10, 0.5) == (1, 15)


def test_los_empates_no_dependen_del_orden_1525():
    for celda in range(4):
        assert fraccion_capturada([1, 1, 1, 1], [celda] * 4, 0.25) == 0.25
    act = [5, 3, 3, 3, 0]
    assert fraccion_capturada(act, [0], 0.4) == 1 and fraccion_capturada(act, [4], 0.4) == 0
    assert all(fraccion_capturada(act, [i], 0.4) == pytest.approx(1 / 3) for i in (1, 2, 3))
