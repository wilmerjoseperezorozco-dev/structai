"""#528: el volumen del casetón descuenta concreto y su cobro va aparte. Referencia: cuentas a mano con los precios del catálogo."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.aligerante import Icopor, Madera, PlasticoAlquilado, cobro, volumen_concreto_m3_m2  # noqa: E402
from src.catalogue import P, apu_placa_aligerada, get_apu  # noqa: E402

SIN_CASETON = 292_582.25 - 0.40 * 1.05 * 111_300                    # materiales de la placa del catálogo sin el casetón: 245.836,25


def test_el_icopor_se_cobra_entero_y_el_precio_del_catalogo_no_cambia():
    """0,40 × 1,05 × 111.300 = 46.746 COP/m². El precio unitario es el que tenía el catálogo antes de separar el cobro."""
    mat, eq = cobro(Icopor(), 0.40)
    assert eq == [] and mat[0].subtotal == pytest.approx(46_746)
    assert get_apu("C.PLA.ALIG").precio_unitario == pytest.approx(389_807.09, abs=0.01)


@pytest.mark.parametrize("madera, esperado", [
    (Madera("guadua"), 14_125), (Madera("triplex"), 20_625), (Madera("triplex", usos=5), 24_750),
    (Madera("triplex", precio_compra_cop_m3=95_000 / 0.40), 17_416.67), (Madera("triplex", precio_compra_cop_m3=130_000 / 0.40), 23_833.33)])
def test_la_madera_reparte_la_compra_en_sus_usos(madera, esperado):
    """Cuentas de Wilmer: tríplex 95.000–130.000 COP/m² ÷ 6 usos + 10 % = 17.500–24.000; guadua, unos 14.000."""
    r = apu_placa_aligerada(aligerante=madera)
    assert r.costo_materiales == pytest.approx(SIN_CASETON + esperado, abs=0.02)


def test_el_plastico_entra_en_equipo_y_no_en_materiales():
    base, r = apu_placa_aligerada(), apu_placa_aligerada(aligerante=PlasticoAlquilado(9_000))
    assert r.costo_equipo - base.costo_equipo == pytest.approx(9_000)
    assert r.costo_materiales == pytest.approx(SIN_CASETON, abs=0.02)


def test_el_concreto_sale_del_espesor_menos_el_caseton_sin_importar_el_cobro():
    assert volumen_concreto_m3_m2(0.60, 0.40) == pytest.approx(0.20)
    for a in (Icopor(), Madera("guadua"), PlasticoAlquilado(9_000)):
        dif = apu_placa_aligerada(0.65, 0.40, aligerante=a).costo_materiales - apu_placa_aligerada(0.60, 0.40, aligerante=a).costo_materiales
        assert dif == pytest.approx(0.05 * 1.03 * P["CTO_3000"], abs=0.02)


@pytest.mark.parametrize("mal", [lambda: volumen_concreto_m3_m2(0.40, 0.40), lambda: volumen_concreto_m3_m2(0.40, 0.0), lambda: Madera("balso"),
                                 lambda: Madera("guadua", usos=0.5), lambda: PlasticoAlquilado(0), lambda: Icopor(float("nan")),
                                 lambda: apu_placa_aligerada(calidad_concreto="9999")])
def test_datos_imposibles_se_rechazan(mal):
    with pytest.raises(ValueError):
        mal()
