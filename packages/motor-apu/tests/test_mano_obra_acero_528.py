"""#528 F1: mano de obra del acero por kg (destajo o jornal), aparte de la cuadrilla por ml.

Referencia independiente: cálculo a mano con la geometría, escrito en cada prueba. Tarifas y rendimientos: datos de campo
de Wilmer (2026-12-04) registrados en el issue #528, con la regla por tipo de barra declarada antes del barrido.
"""
import pytest

from src.cantidades import (
    Estribos, GeometriaElementoConcreto, ManoObraAcero, RefuerzoLongitudinal, TipoElementoConcreto,
    calcular_apu_dinamico, costo_mano_obra_acero,
)


def _columna(dia_long="5"):
    # 0,30 × 0,30 m, 2,50 m, recubrimiento 0,04 m, 4 barras, estribo #3 cada 0,10 m.
    return GeometriaElementoConcreto(
        tipo=TipoElementoConcreto.COLUMNA, base_m=0.30, altura_m=0.30, longitud_m=2.50, recubrimiento_m=0.04,
        refuerzo_longitudinal=RefuerzoLongitudinal(4, dia_long), estribos=Estribos("3", 0.10))


# A mano:
#  #5: d = 15,88 mm → A = π/4·0,01588² = 1,9806e-4 m² → 1,5548 kg/m; 4 × 2,50 m × 1,5548 = 15,55 kg (redondeado a 0,01)
#  #3: d = 9,53 mm → A = 7,1331e-5 m² → 0,5599 kg/m; estribos: ⌊2,50/0,10⌋ + 1 = 26, perímetro 2·(0,22 + 0,22) = 0,88 m
#      + 0,10 m de ganchos = 0,98 m → 26 × 0,98 × 0,5599 = 14,27 kg
#  total: 15,5476 + 14,2674 = 29,815 → 29,81 kg (el total se redondea desde la suma sin redondear)
KG_LONG, KG_EST = 15.55, 14.27


def _directo(geo, mo=None):
    return calcular_apu_dinamico(geo, run_montecarlo=False, mano_obra_acero=mo).costo_directo


def test_sin_parametro_el_apu_no_cambia():
    geo = _columna()
    assert _directo(geo) == calcular_apu_dinamico(geo, run_montecarlo=False).costo_directo


def test_destajo_cobra_1150_longitudinal_y_1500_estribos():
    # 15,55 × 1.150 + 14,27 × 1.500 = 17.882,5 + 21.405 = 39.287,5 COP
    geo = _columna()
    assert _directo(geo, ManoObraAcero()) - _directo(geo) == pytest.approx(39287.5, rel=1e-6)
    # y queda en el renglón de mano de obra, no en materiales
    sin = calcular_apu_dinamico(geo, run_montecarlo=False)
    con = calcular_apu_dinamico(geo, run_montecarlo=False, mano_obra_acero=ManoObraAcero())
    assert con.costo_mano_obra - sin.costo_mano_obra == pytest.approx(39287.5, rel=1e-6)
    assert con.costo_materiales == sin.costo_materiales


def test_barra_longitudinal_numero_3_va_a_la_tarifa_de_estribos():
    # #3 longitudinal: 4 × 2,50 × 0,5599 = 5,60 kg → todo a 1.500: (5,60 + 14,27) × 1.500 = 29.805 COP
    geo = _columna("3")
    assert _directo(geo, ManoObraAcero()) - _directo(geo) == pytest.approx(29805.0, rel=1e-6)


def test_escenario_todo_a_800():
    # (15,55 + 14,27) × 800 = 23.856 COP
    geo = _columna()
    mo = ManoObraAcero(tarifa_longitudinal_cop_kg=800, tarifa_estribos_cop_kg=800)
    assert _directo(geo, mo) - _directo(geo) == pytest.approx(23856.0, rel=1e-6)


def test_jornal_columna_figurada_en_obra():
    # 29,81 kg / 150 kg/día = 0,19873 días × (109.239 + 67.471) × 1,6084 = 56.484,1 COP
    geo = _columna()
    assert _directo(geo, ManoObraAcero(modo="jornal")) - _directo(geo) == pytest.approx(56484.1, rel=1e-4)


def test_jornal_figurado_en_planta_rinde_mas_y_cuesta_menos():
    # 29,81 / 260 × 284.220,4 = 32.587,0 COP
    geo = _columna()
    assert _directo(geo, ManoObraAcero(modo="jornal", origen="planta")) - _directo(geo) == pytest.approx(32587.0, rel=1e-4)


def test_viga_jornal_usa_su_propio_rendimiento():
    # Mismos kg en viga figurada en obra: 140 kg/día → 29,82 / 140 × 284.220,4 = 60.538,9 COP
    assert costo_mano_obra_acero(TipoElementoConcreto.VIGA, KG_LONG, KG_EST, "5", ManoObraAcero(modo="jornal")) \
        == pytest.approx(60538.9, rel=1e-4)


@pytest.mark.parametrize("kw", [dict(modo="por_hora"), dict(origen="bodega"), dict(tarifa_longitudinal_cop_kg=0),
                                dict(tarifa_estribos_cop_kg=float("inf"))])
def test_parametros_invalidos_se_rechazan(kw):
    with pytest.raises(ValueError):
        ManoObraAcero(**kw)


def test_kg_negativos_se_rechazan():
    with pytest.raises(ValueError):
        costo_mano_obra_acero(TipoElementoConcreto.COLUMNA, -1.0, 0.0, "5", ManoObraAcero())
