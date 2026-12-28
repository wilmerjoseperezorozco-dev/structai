"""#528 F2: costo por ítems de obra (acero kg, formaleta m², concreto m³) en lugar de la cuadrilla por ml.

Referencia independiente: cálculo a mano escrito en cada prueba. Parámetros: desglose de costo directo de Wilmer
(2026-12-06) para una columna de 0,30 × 0,30 × 3 m, preregistrado en el issue #528 antes de programar.
"""
import pytest

from src.cantidades import (
    Estribos, GeometriaElementoConcreto, ItemsObra, ManoObraAcero, RefuerzoLongitudinal, TipoElementoConcreto,
    calcular_apu_dinamico,
)
from src.catalogue import P


def _columna_wilmer():
    # 0,30 × 0,30 × 3,00 m, 4 #5, estribo #3 c/0,15 → 0,27 m³, 3,6 m², 30,18 kg (18,66 long. + 11,52 estribos)
    return GeometriaElementoConcreto(
        tipo=TipoElementoConcreto.COLUMNA, base_m=0.30, altura_m=0.30, longitud_m=3.0, recubrimiento_m=0.04,
        refuerzo_longitudinal=RefuerzoLongitudinal(4, "5"), estribos=Estribos("3", 0.15))


def _apu(geo, **kw):
    return calcular_apu_dinamico(geo, run_montecarlo=False, **kw)


def test_sin_items_el_apu_no_cambia():
    geo = _columna_wilmer()
    assert _apu(geo, items_obra=None).costo_directo == _apu(geo).costo_directo


def test_c1_concreto_y_formaleta_en_el_rango_de_obra():
    """C1 preregistrado. Concreto: 0,27 × 1,05 × 504.700 + 0,27 × 105.000 + 0,24 días × 51.500 = 143.082 + 28.350
    + 12.360 = 183.792 ∈ [165.000; 190.000]. Formaleta: 3,6 × 45.000 = 162.000 ∈ [145.000; 180.000]."""
    conc = 0.27 * 1.05 * P["CTO_3000"] + 0.27 * 105000 + 0.08 * 3.0 * P["VIB_DIA"]
    assert conc == pytest.approx(183792, abs=1)
    assert 165000 <= conc <= 190000
    assert 145000 <= 3.6 * 45000 <= 180000


def test_total_por_items_calculo_a_mano():
    """Acero: 30,18 × 1,07 × 4.765 + alambre 30,18 × 0,02 × 1,05 × 8.500 + MO 30,18 × 900 = 153.873 + 5.387
    + 27.162 = 186.423. Total con concreto (183.792) y formaleta (162.000) = 532.216."""
    geo = _columna_wilmer()
    r = _apu(geo, items_obra=ItemsObra(), mano_obra_acero=ManoObraAcero(tarifa_longitudinal_cop_kg=900,
                                                                        tarifa_estribos_cop_kg=900))
    assert r.costo_directo == pytest.approx(532216, abs=2)


def test_items_reemplazan_la_cuadrilla_por_ml():
    """Sin MO de acero: la MO es solo formaleta (162.000) + vaciado (28.350); no queda cuadrilla por ml."""
    r = _apu(_columna_wilmer(), items_obra=ItemsObra())
    assert r.costo_mano_obra == pytest.approx(162000 + 28350, abs=1)


def test_precio_de_acero_propio_y_desperdicio():
    """Acero de Wilmer: material 4.200 con 7 %: 30,18 × 1,07 × 4.200 = 135.629 (vs 153.873 con el catálogo)."""
    geo = _columna_wilmer()
    a = _apu(geo, items_obra=ItemsObra()).costo_materiales
    b = _apu(geo, items_obra=ItemsObra(precio_acero_cop_kg=4200)).costo_materiales
    assert a - b == pytest.approx(30.18 * 1.07 * (P["ACE_FIG_KG"] - 4200), abs=1)


def test_viga_mide_fondo_y_dos_costados():
    """Viga 0,30 × 0,45 × 5 m: formaleta (0,30 + 2 × 0,45) × 5 = 6,0 m² → 270.000; vaciado 0,675 m³ × 105.000 = 70.875."""
    geo = GeometriaElementoConcreto(
        tipo=TipoElementoConcreto.VIGA, base_m=0.30, altura_m=0.45, longitud_m=5.0, recubrimiento_m=0.04,
        refuerzo_longitudinal=RefuerzoLongitudinal(6, "5"), estribos=Estribos("3", 0.15))
    assert _apu(geo, items_obra=ItemsObra()).costo_mano_obra == pytest.approx(270000 + 70875, abs=1)


@pytest.mark.parametrize("kw", [dict(formaleta_cop_m2=0), dict(mo_concreto_cop_m3=float("nan")),
                                dict(desperdicio_concreto=-0.01), dict(desperdicio_acero=0.5),
                                dict(precio_acero_cop_kg=0)])
def test_parametros_invalidos_se_rechazan(kw):
    with pytest.raises(ValueError):
        ItemsObra(**kw)


def _columna_grande(lado, n, dia, s):
    ganchos = 2 * (n // 4 - 1)                               # uno por barra intermedia y dirección
    juegos = int(3.0 / s) + 1
    return GeometriaElementoConcreto(
        tipo=TipoElementoConcreto.COLUMNA, base_m=lado, altura_m=lado, longitud_m=3.0, refuerzo_longitudinal=RefuerzoLongitudinal(n, dia),
        estribos=Estribos("3", s, longitud_ganchos_m=juegos * ganchos * (lado - 0.08 + 0.20) / 2))


@pytest.mark.parametrize("lado, n, dia, s, minimo, maximo", [
    (0.50, 12, "6", 0.10, 520_000, 650_000), (0.50, 12, "7", 0.08, 520_000, 650_000),
    (0.60, 16, "7", 0.10, 740_000, 920_000), (0.60, 16, "7", 0.08, 740_000, 920_000)])
def test_fuera_de_muestra_columnas_de_50_y_60(lado, n, dia, s, minimo, maximo):
    """Precio de obra de Wilmer (2026-12-27) a costo directo por metro. Los ítems se calibraron el 2026-12-06 con la de 30×30."""
    f2 = _apu(_columna_grande(lado, n, dia, s), items_obra=ItemsObra(),
              mano_obra_acero=ManoObraAcero(tarifa_longitudinal_cop_kg=900, tarifa_estribos_cop_kg=900))
    assert minimo <= f2.costo_directo / 3 <= maximo


def test_desperdicio_segun_el_origen_del_material():
    geo = _columna_wilmer()
    base = _apu(geo)
    obra = _apu(geo, concreto_origen="mezclado_en_obra", acero_origen="cortado_en_obra")
    esperado = 0.27 * P["CTO_3000"] * 0.045 + 30.18 * P["ACE_FIG_KG"] * 0.07
    assert obra.costo_materiales - base.costo_materiales == pytest.approx(esperado, abs=2)
    assert obra.costo_mano_obra == base.costo_mano_obra
    for kw in (dict(concreto_origen="otro"), dict(acero_origen="otro"), dict(items_obra=ItemsObra(), acero_origen="cortado_en_obra")):
        with pytest.raises(ValueError):
            _apu(geo, **kw)
