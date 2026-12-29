"""Ingeniería económica (#1244 F1): casos a mano, propiedades y abstenciones."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import economia as e


def _tasa(valor, tipo="efectiva", periodo="anio", cap=None, modalidad="vencida", objetivo="anio", n=10, base=None):
    return e.resolver_tasas(e.SolicitudTasas(
        tasa=e.Tasa(valor=valor, tipo=tipo, periodo=periodo, capitalizacion=cap, modalidad=modalidad),
        periodo_objetivo=objetivo, numero_periodos=n, base_dias_anio=base))


def test_conversion_de_tasas():
    """12 % nominal anual, mes vencido: 1 % mensual, EA = 1,01^12 − 1 = 12,6825 %. 8 % trimestral anticipado:
    0,08/0,92 = 8,69565 % vencido. 2 % mensual nominal capitalizable trimestral: 6 % trimestral."""
    r = _tasa(0.12, "nominal", cap="mes", objetivo="mes")
    assert r.tasa_efectiva_objetivo == pytest.approx(0.01) and r.tasa_efectiva_anual == pytest.approx(0.12682503)
    assert r.tasa_nominal_anual_equivalente == pytest.approx(0.12)
    assert _tasa(0.08, periodo="trimestre", modalidad="anticipada", objetivo="trimestre").tasa_efectiva_objetivo \
        == pytest.approx(0.08 / 0.92)
    assert _tasa(0.02, "nominal", periodo="mes", cap="trimestre", objetivo="trimestre").tasa_efectiva_objetivo \
        == pytest.approx(0.06)
    d = _tasa(0.10, objetivo="dia", base=365)
    assert (1 + d.tasa_efectiva_objetivo) ** 365 == pytest.approx(1.10)
    with pytest.raises(ValidationError, match="base_dias_anio"):
        _tasa(0.1, objetivo="dia")
    with pytest.raises(ValidationError, match="capitalizacion"):
        _tasa(0.1, "nominal")


def test_factores_de_tabla():
    """Valores de tablas estándar al 10 % y n = 10."""
    f = _tasa(0.10).factores
    for nombre, v in (("f_p", 2.5937), ("p_f", 0.3855), ("p_a", 6.1446), ("a_p", 0.1627), ("f_a", 15.9374),
                      ("a_f", 0.0627), ("p_g", 22.8913), ("a_g", 3.7255)):
        assert getattr(f, nombre) == pytest.approx(v, abs=6e-5), nombre
    cero = _tasa(0.0).factores
    assert cero.p_a == 10 and cero.p_g == 45
    for i in (1e-7, 1e-5, 1e-3, 1.0):
        _tasa(i, n=360)


def _alt(nombre="A", inv=1000.0, ing=(500.0, 500.0, 500.0), cos=None, res=0.0, **kw):
    return e.Alternativa(nombre=nombre, inversion_inicial=inv, ingresos=ing, costos=cos or (0.0,) * len(ing),
                         valor_residual=res, **kw)


def _comparar(*alts, i=0.10, **kw):
    base = dict(tasa_descuento=i, periodo="anio", base_precios="corrientes", permite_no_hacer=True)
    return e.resolver_alternativas(e.SolicitudAlternativas(alternativas=alts, **{**base, **kw}))


def test_una_alternativa_a_mano():
    """1000 hoy y tres de 500 al 10 %: VPN = 500·2,486852 − 1000 = 243,426; TIR = 23,375 %; B/C = 1,243426;
    recuperación simple 2 y descontada 2 + 132,231/375,657 = 2,352."""
    v = _comparar(_alt(), tasa_reinversion=0.10, tasa_financiacion=0.10).evaluaciones[0]
    assert v.vpn == pytest.approx(243.4260, abs=1e-4) and v.tir == pytest.approx(0.233752, abs=1e-6)
    assert v.relacion_beneficio_costo == pytest.approx(1.243426, abs=1e-6)
    assert v.recuperacion_simple_periodos == pytest.approx(2)
    assert v.recuperacion_descontada_periodos == pytest.approx(2.352, abs=1e-3)
    assert v.tir_modificada == pytest.approx((500 * 3.31 / 1000) ** (1 / 3) - 1)
    assert v.valor_periodico_equivalente == pytest.approx(243.4260 / 2.486852, abs=1e-3)


def test_vidas_distintas():
    """Solo costos: X (1000, vida 2) e Y (1300, vida 3) al 10 %. CAUE = 576,19 y 522,75: gana Y, aunque el VPN de una
    vida de X es menos negativo."""
    x, y = _alt("X", ing=(0.0, 0.0)), _alt("Y", inv=1300.0, ing=(0.0,) * 3)
    with pytest.raises(ValueError, match="vidas distintas"):
        _comparar(x, y)
    r = _comparar(x, y, metodo_vidas="repeticion_mcm", permite_no_hacer=False)
    assert r.horizonte_periodos == 6 and r.seleccion == "Y"
    assert r.evaluaciones[0].valor_periodico_equivalente == pytest.approx(-576.190, abs=1e-3)
    assert r.evaluaciones[1].valor_periodico_equivalente == pytest.approx(-522.749, abs=1e-3)
    assert r.evaluaciones[0].vpn > r.evaluaciones[1].vpn and r.evaluaciones[0].tir is None
    with pytest.raises(ValueError, match="valor_residual_horizonte"):
        _comparar(x, y, metodo_vidas="horizonte_comun", horizonte_periodos=2)
    y2 = _alt("Y", inv=1300.0, ing=(0.0,) * 3, valor_residual_horizonte=600.0)
    h = _comparar(x, y2, metodo_vidas="horizonte_comun", horizonte_periodos=2, permite_no_hacer=False)
    assert h.evaluaciones[1].vpn_horizonte == pytest.approx(-1300 + 600 / 1.21) and h.seleccion == "Y"
    with pytest.raises(ValueError, match="vida más corta"):
        _comparar(x, y2, metodo_vidas="horizonte_comun", horizonte_periodos=3)
    assert _comparar(x).seleccion is None


def test_tir_multiple_y_orden_contrario():
    """−100, +230, −132 tiene TIR de 10 % y 20 %: el motor no elige una."""
    v = _comparar(_alt(inv=100.0, ing=(230.0, 0.0), cos=(0.0, 132.0))).evaluaciones[0]
    assert v.tir is None and v.cambios_de_signo == 2 and "varias TIR" in v.motivo_sin_tir
    chica, grande = _alt("chica", inv=100.0, ing=(150.0,)), _alt("grande", inv=1000.0, ing=(1300.0,))
    s = e.SolicitudAlternativas(alternativas=(chica, grande), tasa_descuento=0.1, periodo="anio",
                                base_precios="constantes", permite_no_hacer=True)
    r = e.alternativas_contrato(s)
    assert r.valor.seleccion == "grande" and r.valor.tir_ordena_distinto
    assert any("mayor TIR" in a for a in r.advertencias)


def test_vpn_decrece_con_la_tasa():
    v = [_comparar(_alt(), i=i).evaluaciones[0].vpn for i in (0.0, 0.05, 0.1, 0.3, 1.0)]
    assert v == sorted(v, reverse=True) and v[0] == pytest.approx(500)


def test_sensibilidad():
    """VP(ingresos) = 1243,426: el equilibrio es −243,426/1243,426 = −19,577 % en ingresos y +24,343 % en inversión."""
    r = e.resolver_sensibilidad(e.SolicitudSensibilidad(alternativa=_alt(), tasa_descuento=0.1, periodo="anio",
                                                        variaciones=(-0.2, 0.0, 0.2)))
    v = {x.variable: x for x in r.variables}
    assert set(v) == {"inversion", "ingresos"} and r.variable_mas_critica == "ingresos"
    assert v["ingresos"].variacion_de_equilibrio == pytest.approx(-0.195770, abs=1e-6)
    assert v["inversion"].variacion_de_equilibrio == pytest.approx(0.243426, abs=1e-6)
    assert v["inversion"].vpn_por_variacion == pytest.approx((443.426, 243.426, 43.426), abs=1e-3)


def _dep(**kw):
    base = dict(metodo="linea_recta", costo=1000.0, valor_residual=100.0, vida_periodos=5)
    return e.resolver_depreciacion(e.SolicitudDepreciacion(**{**base, **kw}))


def test_depreciacion():
    assert [f.depreciacion for f in _dep().tabla] == pytest.approx([180] * 5)
    dd = dict(metodo="saldo_decreciente", factor_saldo_decreciente=2.0)
    r = _dep(**dd, cambiar_a_linea_recta=False)       # 400, 240, 144, 86,4 y 29,6 (tope en el residual)
    assert [f.depreciacion for f in r.tabla] == pytest.approx([400, 240, 144, 86.4, 29.6])
    c = _dep(**dd, cambiar_a_linea_recta=True, valor_residual=0.0)     # 400, 240, 144, 108, 108
    assert [f.depreciacion for f in c.tabla] == pytest.approx([400, 240, 144, 108, 108])
    assert c.saldo_sin_depreciar == pytest.approx(0, abs=1e-9)
    lento = _dep(**{**dd, "factor_saldo_decreciente": 1.0}, cambiar_a_linea_recta=False)
    assert lento.saldo_sin_depreciar == pytest.approx(1000 * 0.8 ** 5 - 100)
    u = _dep(metodo="unidades_produccion", unidades_por_periodo=(10, 0, 20, 30, 20), capacidad_total_unidades=90)
    assert u.depreciacion_total == pytest.approx(800)
    f = _dep(tasa_impuesto=0.35, tasa_descuento=0.10)
    assert f.ahorro_fiscal_valor_presente == pytest.approx(0.35 * 180 * 3.790787, abs=1e-3)


@pytest.mark.parametrize("mal", [dict(valor_residual=1000.0), dict(tasa_impuesto=0.35),
                                 dict(metodo="saldo_decreciente"), dict(factor_saldo_decreciente=2.0),
                                 dict(metodo="unidades_produccion", unidades_por_periodo=(50,) * 5,
                                      capacidad_total_unidades=90)])
def test_depreciacion_rechaza(mal):
    with pytest.raises(ValidationError):
        _dep(**mal)
