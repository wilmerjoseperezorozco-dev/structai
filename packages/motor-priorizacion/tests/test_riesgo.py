"""Pruebas de la calculadora de riesgo (V2, #379). Valores esperados derivados a mano en cada comentario."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.riesgo import Fragilidad, perdida_anual_esperada, probabilidades_estados, razon_perdida_esperada


def test_en_la_mediana_la_probabilidad_es_un_medio():
    # ln(1) = 0 → Φ(0) = 0,5; con un solo estado y razón 0,6 → 0,3.
    assert razon_perdida_esperada(0.3, [Fragilidad(0.3, 0.6)], [0.6]) == pytest.approx(0.3)


def test_una_beta_por_encima_de_la_mediana_es_phi_de_uno():
    # IM = mediana · e^β → ln(IM/mediana)/β = 1 → Φ(1) = 0,841345.
    im = 0.2 * math.exp(0.5)
    assert probabilidades_estados(im, [Fragilidad(0.2, 0.5)]) == [pytest.approx(0.8413447, abs=1e-6)]


def test_dos_estados_reparte_la_probabilidad():
    # En IM = 0,4: P(≥1) con mediana 0,4 = 0,5; P(≥2) con mediana 0,4·e^0,5 → z = −1 → Φ(−1) = 0,158655.
    # P(DS=1) = 0,341345; P(DS=2) = 0,158655. Pérdida = 0,341345·0,1 + 0,158655·1,0 = 0,192790.
    f = [Fragilidad(0.4, 0.5), Fragilidad(0.4 * math.exp(0.5), 0.5)]
    p = probabilidades_estados(0.4, f)
    assert p == [pytest.approx(0.3413447, abs=1e-6), pytest.approx(0.1586553, abs=1e-6)]
    assert razon_perdida_esperada(0.4, f, [0.1, 1.0]) == pytest.approx(0.1927900, abs=1e-6)


def test_cuatro_estados_con_razones_tipo_hazus_suman_uno():
    f = [Fragilidad(m, 0.6) for m in (0.1, 0.2, 0.4, 0.8)]
    p = probabilidades_estados(0.3, f)
    # P(ninguno) = 1 − Φ(ln 3 / 0,6); la suma de estados más «sin daño» es 1.
    assert sum(p) + (1 - (0.5 * (1 + math.erf(math.log(3) / 0.6 / math.sqrt(2))))) == pytest.approx(1.0)


def test_pae_con_curva_de_dos_puntos_a_mano():
    # Un estado con mediana 0,2 y β 0,5, razón 1. L(0,2) = 0,5; L(0,2·e^0,5) = Φ(1) = 0,841345.
    # Tasas 0,01 y 0,002: PAE = ½(0,5 + 0,841345)(0,008) + 0,841345·0,002 = 0,00536538 + 0,00168269 = 0,00704807.
    curva = [(0.2, 0.01), (0.2 * math.exp(0.5), 0.002)]
    assert perdida_anual_esperada(curva, [Fragilidad(0.2, 0.5)], [1.0]) == pytest.approx(0.00704807, abs=1e-8)


@pytest.mark.parametrize("fragilidades,razones,mensaje", [
    ([Fragilidad(0.4, 0.5), Fragilidad(0.3, 0.5)], [0.1, 1.0], "medianas deben crecer"),
    ([Fragilidad(0.2, 0.5)], [0.1, 1.0], "una razón de pérdida por cada"),
    ([Fragilidad(0.2, 0.5), Fragilidad(0.4, 0.5)], [0.5, 0.1], "no decrecer"),
    ([Fragilidad(0.2, 0.0)], [1.0], "beta > 0"),
])
def test_entradas_invalidas_no_se_adivinan(fragilidades, razones, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        razon_perdida_esperada(0.3, fragilidades, razones)


def test_curvas_que_se_cruzan_son_error():
    # β muy distintas: a intensidad baja P(≥2) supera a P(≥1) aunque la mediana 2 sea mayor.
    f = [Fragilidad(0.3, 0.2), Fragilidad(0.31, 1.5)]
    with pytest.raises(ValueError, match="se cruzan"):
        razon_perdida_esperada(0.05, f, [0.1, 1.0])


def test_curva_de_amenaza_mal_ordenada_es_error():
    with pytest.raises(ValueError, match="IM creciente"):
        perdida_anual_esperada([(0.3, 0.01), (0.2, 0.002)], [Fragilidad(0.2, 0.5)], [1.0])
