"""#528: cantidad del plano frente a cantidad que se paga. Referencia: cuentas a mano con los rangos de obra de Wilmer (2026-12-27)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import catalogue as cat  # noqa: E402
from src import parejas_criticas as pc  # noqa: E402


def _una(**kw):
    return pc.parejas_criticas(pc.SolicitudParejasCriticas(**kw)).valor.parejas[0]


def test_formaleta_separa_tablero_y_soporte():
    """100 m² × 10.000 + 100 m² × 21/30 de mes × 20.000 = 1.000.000 + 1.400.000."""
    base = dict(area_contacto_m2=100, tablero_cop_m2_uso=10_000, area_apuntalada_m2=100, soporte_cop_m2_mes=20_000)
    r = _una(formaleta=dict(base, dias_soporte=21))
    assert [x.costo_cop for x in r.lineas] == pytest.approx([1_000_000, 1_400_000]) and not r.avisos
    assert _una(formaleta=dict(base, dias_soporte=7)).avisos


def test_excavacion_paga_metros_sueltos():
    """100 m³ en banco con 25 % son 125 m³ sueltos: falta el 20 % del costo."""
    r = _una(excavacion=dict(volumen_banco_m3=100, expansion_pct=25, transporte_cop_m3_suelto=30_000))
    assert r.costo_cop == pytest.approx(3_750_000) and r.faltante_pct == pytest.approx(20)
    assert _una(excavacion=dict(volumen_banco_m3=100, expansion_pct=5, transporte_cop_m3_suelto=30_000)).avisos


def test_acero_de_cuantia_y_acero_de_cartilla():
    """850 kg de cuantía son 1.000 reales; + 10 % de corte y 2 % de alambre: 1.000·5.000 + 100·5.000 + 20·8.500 = 5.670.000."""
    comun = dict(origen="cortado_en_obra", acero_cop_kg=5_000, alambre_cop_kg=8_500)
    r = _una(acero=dict(comun, kg_plano=850, incluye_ganchos_y_traslapos=False))
    assert r.costo_cop == pytest.approx(5_670_000)
    assert _una(acero=dict(comun, kg_plano=1_000, incluye_ganchos_y_traslapos=True)).costo_cop == pytest.approx(5_670_000)


def test_bombeo_cobra_el_minimo_por_despacho():
    """20 m³ + 3 % = 20,6. En 4 despachos de 5,15 m³ × 25.000 = 128.750 manda el mínimo de 900.000; en uno de 50 m³ × 1,03 manda la tarifa."""
    c = dict(origen="premezclado", concreto_cop_m3=500_000)
    r = _una(concreto=dict(c, volumen_plano_m3=20, bombeo=dict(tarifa_cop_m3=25_000, minimo_cop_despacho=900_000, despachos=4)))
    assert r.costo_cop == pytest.approx(20.6 * 500_000 + 3_600_000) and r.avisos
    r = _una(concreto=dict(c, volumen_plano_m3=50, bombeo=dict(tarifa_cop_m3=25_000, minimo_cop_despacho=900_000, despachos=1)))
    assert r.lineas[1].costo_cop == pytest.approx(51.5 * 25_000) and not r.avisos


@pytest.mark.parametrize("piso, vertical, perdida", [(1, False, 0), (3, False, 10), (5, False, 20), (9, False, 20), (5, True, 0)])
def test_mano_de_obra_con_prestaciones_y_altura(piso, vertical, perdida):
    """80 m² a 8 m²/día son 10 días × 120.000 × 1,6; en el piso 5 sin pluma, 10 / 0,8 = 12,5 días."""
    r = _una(mano_obra=dict(cantidad=80, rendimiento_piso_1=8, jornal_basico_cuadrilla_cop_dia=120_000, factor_prestacional=1.6, piso=piso,
                            transporte_vertical=vertical))
    assert r.costo_cop == pytest.approx(10 / (1 - perdida / 100) * 120_000 * 1.6)
    assert bool(r.avisos) == (piso > 5 and not vertical)


def test_un_compuesto_no_puede_costar_menos_que_sus_ingredientes():
    """Mortero con 360 kg de cemento a 780 y 1,1 m³ de arena a 95.000: 385.300 COP/m³. El catálogo dice 35.000."""
    c = dict(cantidad=2, merma_pct=10, ingredientes=[dict(nombre="cemento", consumo_por_unidad=360, precio_cop=780),
                                                      dict(nombre="arena", consumo_por_unidad=1.1, precio_cop=95_000)])
    assert _una(compuesto=c).costo_cop == pytest.approx(2 * 385_300 * 1.1)
    assert "revise la unidad" in _una(compuesto=dict(c, precio_catalogo_cop=cat.P["MOR_1_4"])).avisos[0]


def test_las_lineas_suman_el_costo_y_el_total_suma_las_parejas():
    s = pc.SolicitudParejasCriticas(
        excavacion=dict(volumen_banco_m3=10, expansion_pct=30, transporte_cop_m3_suelto=1_000),
        acero=dict(kg_plano=100, incluye_ganchos_y_traslapos=False, origen="figurado_en_planta", acero_cop_kg=5_000, alambre_cop_kg=8_000))
    v = pc.parejas_criticas(s).valor
    for x in v.parejas:
        assert x.costo_cop == pytest.approx(sum(l.costo_cop for l in x.lineas)) and x.faltante_cop > 0
    assert v.costo_cop == pytest.approx(sum(x.costo_cop for x in v.parejas))
    with pytest.raises(ValueError):
        pc.SolicitudParejasCriticas()


# ── El catálogo frente a la geometría de su propio nombre ──
CONCRETO_M3 = {"C.COL.40X30": 0.40 * 0.30, "C.VIG.30X40": 0.30 * 0.40, "C.ZAP.120": 1.20 * 1.20 * 0.45, "C.PLA.ALIG": 0.60 - 0.40,
               "C.MUR.10": 0.10, "MAMP-003": 0.20 * 0.12}


def _materiales(monkeypatch, actividad):
    vistos = []
    monkeypatch.setattr(cat.engine, "calcular_apu", lambda **kw: vistos.extend(kw["materiales"]))
    cat.CATALOGO_APU[actividad]()
    return vistos


@pytest.mark.parametrize("actividad", sorted(CONCRETO_M3))
def test_el_concreto_del_catalogo_cuadra_con_las_medidas_del_nombre(monkeypatch, actividad):
    """MAMP-003 (columneta de 20 × 12 cm) tenía 0,0024 m³ por metro: diez veces menos."""
    q = sum(m.cantidad for m in _materiales(monkeypatch, actividad) if m.codigo == "CTO")
    assert q == pytest.approx(CONCRETO_M3[actividad], rel=0.11)           # el muro de 10 cm lleva 0,11: 10 % de rebose


def test_un_kilo_de_barra_instalada_paga_un_kilo_de_barra(monkeypatch):
    """ACER-001 cobraba 0,015 barras por kg; una barra de 3/8" × 6 m pesa 3,36 kg, así que son 0,298."""
    barra = next(m for m in _materiales(monkeypatch, "ACER-001") if m.codigo == "BARR")
    assert barra.cantidad * 3.36 == pytest.approx(1, abs=0.001)
