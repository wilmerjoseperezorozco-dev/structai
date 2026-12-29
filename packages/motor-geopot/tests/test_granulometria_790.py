"""#790: D10/D30/D60 se leen de la curva semilogarítmica (log10 de la abertura contra % pasa), Cu y Cc se calculan
sin redondear los diámetros, y la curva debe ser físicamente válida."""
import math

import pytest

from src.lab_suelos import ClasificadorUSCS, GranulometriaAgregado

CONTRAEJEMPLO = [(0.075, 4), (0.080, 10), (0.120, 20), (0.640, 40), (1.000, 60), (4.750, 100)]


def _d_log(d0, p0, d1, p1, x):
    t = (x - p0) / (p1 - p0)
    return 10 ** (math.log10(d0) + t * (math.log10(d1) - math.log10(d0)))


def test_contraejemplo_del_issue_da_sp_y_no_sw():
    g = GranulometriaAgregado("C-790", CONTRAEJEMPLO)
    d30 = math.sqrt(0.120 * 0.640)          # punto medio en escala log entre 20 % y 40 %
    assert g.d10 == pytest.approx(0.080)
    assert g.d60 == pytest.approx(1.000)
    assert g.d30 == pytest.approx(d30, abs=1e-4)
    assert g.cu == pytest.approx(12.50)
    assert g.cc == pytest.approx(round(d30 ** 2 / (1.0 * 0.080), 2))
    assert g.cc < 1.0                        # con la interpolación lineal daba 1,805 (SW)
    r = ClasificadorUSCS.clasificar(pasa_200_pct=g.pasa_200, pasa_4_pct=100, d10=g.d10, d30=g.d30, d60=g.d60, ll=None, ip=None)
    assert r["simbolo_uscs"] == "SP"


def test_d_coincide_con_calculo_independiente_en_escala_log():
    tamices = [(0.15, 5), (0.3, 15), (0.6, 35), (1.18, 70), (2.36, 100)]
    g = GranulometriaAgregado("G", tamices)
    assert g.d10 == pytest.approx(_d_log(0.15, 5, 0.3, 15, 10), abs=1e-4)
    assert g.d30 == pytest.approx(_d_log(0.3, 15, 0.6, 35, 30), abs=1e-4)
    assert g.d60 == pytest.approx(_d_log(0.6, 35, 1.18, 70, 60), abs=1e-4)


def test_cu_cc_usan_diametros_sin_redondear():
    g = GranulometriaAgregado("G", [(0.0751, 9.0), (0.0762, 11.0), (0.3, 30), (2.0, 60), (4.75, 100)])
    d10, d30, d60 = (g._interpolar_d_exacto(x) for x in (10, 30, 60))
    assert g.cu == round(d60 / d10, 2)
    assert g.cc == round(d30 ** 2 / (d60 * d10), 2)


def test_orden_de_entrada_no_importa():
    a = GranulometriaAgregado("A", CONTRAEJEMPLO)
    b = GranulometriaAgregado("B", list(reversed(CONTRAEJEMPLO)))
    assert (a.d10, a.d30, a.d60, a.cu, a.cc, a.pasa_200) == (b.d10, b.d30, b.d60, b.cu, b.cc, b.pasa_200)


def test_objetivo_fuera_de_la_curva_da_none():
    g = GranulometriaAgregado("G", [(0.3, 20), (0.6, 40), (1.18, 70)])
    assert g.d10 is None and g.cu is None and g.cc is None
    assert g.d30 is not None and g.d60 is not None


def test_tramo_horizontal_en_el_objetivo_toma_la_abertura_menor():
    g = GranulometriaAgregado("G", [(0.075, 2), (0.15, 10), (0.3, 10), (0.6, 30), (1.18, 60), (2.36, 100)])
    assert g.d10 == pytest.approx(0.15)


@pytest.mark.parametrize("tamices, msg", [
    ([(0.075, 5)], "al menos 2"),
    ([(0.0, 5), (0.15, 10)], "> 0"),
    ([(-0.1, 5), (0.15, 10)], "> 0"),
    ([(0.075, -1), (0.15, 10)], r"\[0, 100\]"),
    ([(0.075, 5), (0.15, 101)], r"\[0, 100\]"),
    ([(0.075, 5), (0.075, 10)], "repetida"),
    ([(0.075, 20), (0.15, 10)], "no puede bajar"),
    ([(float("nan"), 5), (0.15, 10)], "finito"),
    ([(0.075, float("inf")), (0.15, 10)], "finito"),
    ([(0.075, True), (0.15, 10)], "finito"),
])
def test_curva_invalida_se_rechaza(tamices, msg):
    with pytest.raises(ValueError, match=msg):
        GranulometriaAgregado("X", tamices)


def test_pasa_200_y_modulo_finura_no_confunden_tamices_vecinos():
    # Antes, la tolerancia absoluta de 0,1 mm tomaba el 0,075 mm como si fuera el tamiz de 0,15 mm del módulo de finura.
    tamices = [(0.075, 2), (0.15, 8), (0.3, 20), (0.6, 45), (1.18, 70), (2.36, 85), (4.75, 97), (9.5, 100)]
    g = GranulometriaAgregado("MF", tamices)
    esperado = sum(100 - p for d, p in tamices if d in (9.5, 4.75, 2.36, 1.18, 0.6, 0.3, 0.15)) / 100
    assert g.modulo_finura == pytest.approx(round(esperado, 2))
    assert g.pasa_200 == 2
    assert GranulometriaAgregado("S", [(0.08, 10), (0.15, 20)]).pasa_200 is None   # 0,08 mm no es el tamiz #200
