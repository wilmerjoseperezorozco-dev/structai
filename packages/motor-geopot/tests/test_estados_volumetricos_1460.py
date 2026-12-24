"""Estados volumétricos (#1460). Casos literales del issue: suelos 3, 8 y 13 de Cetin et al. (2023), WHRP G22-05, tablas 4.6 y 4.9."""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src.estados_volumetricos import SolicitudEstadosVolumetricos, densidad_seca_saturacion, estados_volumetricos
from src.lab_suelos import EnsayoProctor

PCF = 0.45359237 / 0.3048 ** 3 / 1000      # lb/ft³ → g/cm³


def _correr(**kw):
    return estados_volumetricos(SolicitudEstadosVolumetricos(**kw))


def _suelo(banco, suelto, proctor, gc=100.0, volumen=1000.0, estado="compactado", **kw):
    return _correr(volumen_m3=volumen, estado=estado, banco=dict(seca_gcm3=banco * PCF), suelto=dict(seca_gcm3=suelto * PCF),
                   compactado_proctor=dict(densidad_seca_maxima_gcm3=proctor * PCF, ensayo="NORMAL", grado_compactacion_pct=gc), **kw)


def _v(r, estado):
    return next(e for e in r.valor.estados if e.estado == estado)


def test_suelo_3_al_100_por_ciento():
    v = _suelo(106, 77, 112).valor
    assert v.expansion_banco_a_suelto_pct == pytest.approx(37.66, abs=0.005)
    assert 100 * (v.banco_por_m3_compactado - 1) == pytest.approx(5.66, abs=0.005)


def test_suelo_3_mil_m3_al_95_por_ciento():
    r = _suelo(106, 77, 112, gc=95)
    assert _v(r, "banco").volumen_m3 == pytest.approx(1003.8, abs=0.05)
    assert _v(r, "suelto").volumen_m3 == pytest.approx(1381.8, abs=0.05)
    assert _v(r, "compactado").volumen_m3 == 1000.0


def test_suelo_13_el_corte_rinde_mas_de_lo_que_ocupaba():
    r = _suelo(117, 74, 111)
    assert 100 * (r.valor.banco_por_m3_compactado - 1) == pytest.approx(-5.13, abs=0.005)
    assert any("rinde más de 1 m³" in a for a in r.advertencias)


def test_suelo_8_suelto_mas_denso_que_el_banco_se_informa():
    r = _suelo(95, 96, 110)
    assert r.valor.expansion_banco_a_suelto_pct < 0 and r.en_borde_dominio
    assert any("no es menos denso" in a for a in r.advertencias)


def test_ida_y_vuelta_y_masa_constante():
    rg = random.Random(1460)
    for _ in range(200):
        d = {e: dict(seca_gcm3=rg.uniform(0.9, 2.3)) for e in ("banco", "suelto", "compactado")}
        a, b = rg.sample(sorted(d), 2)
        v0 = 10 ** rg.uniform(0, 6)
        ida = _correr(volumen_m3=v0, estado=a, **d)
        vuelta = _correr(volumen_m3=_v(ida, b).volumen_m3, estado=b, **d)
        assert _v(vuelta, a).volumen_m3 == pytest.approx(v0, rel=1e-9)
        for e in ida.valor.estados:
            assert e.volumen_m3 * e.densidad_seca_gcm3 == pytest.approx(ida.valor.masa_seca_t, rel=1e-12)


def test_mas_compactacion_nunca_pide_menos_banco():
    v = [_suelo(106, 77, 112, gc=g).valor.banco_por_m3_compactado for g in range(85, 106)]
    assert all(b > a for a, b in zip(v, v[1:]))


def test_densidad_humeda_y_masa_que_carga_la_volqueta():
    """1381,8 m³ sueltos a 1,2334 t/m³ secas y 17,2 % de humedad: 1,4456 t/m³ húmedas (caso de #1463)."""
    seca = 77 * PCF
    r = _correr(volumen_m3=1381.8, estado="suelto", suelto=dict(humeda_gcm3=seca * 1.172, humedad_pct=17.2),
                banco=dict(seca_gcm3=106 * PCF))
    s = _v(r, "suelto")
    assert s.densidad_seca_gcm3 == pytest.approx(seca, rel=1e-12)
    assert s.masa_humeda_t == pytest.approx(1381.8 * 1.4456, rel=1e-4)
    assert _v(r, "banco").masa_humeda_t is None


def test_rango_80_contra_montecarlo():
    cv = dict(b=0.05, m=0.03, g=0.02)
    r = _correr(volumen_m3=1000, estado="compactado", banco=dict(seca_gcm3=1.7, desviacion_seca_gcm3=1.7 * cv["b"]),
                compactado_proctor=dict(densidad_seca_maxima_gcm3=1.8, ensayo="MODIFICADO", grado_compactacion_pct=95,
                                        desviacion_maxima_gcm3=1.8 * cv["m"], desviacion_grado_pct=95 * cv["g"]))
    rango = _v(r, "banco").rango_80
    rg = random.Random(7)
    x = sorted(1000 * 1.8 * .95 / 1.7 * math.exp(rg.gauss(0, cv["m"]) + rg.gauss(0, cv["g"]) - rg.gauss(0, cv["b"]))
               for _ in range(40_000))
    assert rango.minimo_m3 == pytest.approx(x[4_000], rel=0.005)
    assert rango.maximo_m3 == pytest.approx(x[36_000], rel=0.005)


def test_sin_desviaciones_no_inventa_un_rango():
    r = _suelo(106, 77, 112)
    assert all(e.rango_80 is None for e in r.valor.estados)
    assert any("no se da un rango" in a for a in r.advertencias)


def test_falta_una_densidad_se_dice_cual_y_no_se_estima():
    r = _correr(volumen_m3=10, estado="banco", banco=dict(seca_gcm3=1.6), suelto=dict(seca_gcm3=1.2))
    assert r.valor.estados_sin_densidad == ["compactado"]
    assert r.valor.banco_por_m3_compactado is None
    assert any("«compactado»" in a and "factor típico" in a for a in r.advertencias)


def test_rechaza_densidad_sobre_la_saturacion():
    assert densidad_seca_saturacion(2.70, 20) == pytest.approx(2.70 / 1.54)      # 1,7532 g/cm³
    base = dict(volumen_m3=10, estado="banco", suelto=dict(seca_gcm3=1.2), gs=2.70)
    _correr(**base, banco=dict(seca_gcm3=1.75, humedad_pct=20))
    with pytest.raises(ValueError, match="saturación"):
        _correr(**base, banco=dict(seca_gcm3=1.76, humedad_pct=20))
    with pytest.raises(ValueError, match="aun sin agua"):
        _correr(**base, banco=dict(seca_gcm3=2.71))


def test_grado_de_saturacion():
    """γd = 1,60, w = 20 %, Gs = 2,70: e = 0,6875 y S = 0,20·2,70/0,6875 = 78,5 %. En la densidad de saturación, S = 100 %."""
    base = dict(volumen_m3=10, estado="banco", suelto=dict(seca_gcm3=1.2))
    r = _correr(**base, banco=dict(seca_gcm3=1.60, humedad_pct=20), gs=2.70)
    assert _v(r, "banco").saturacion_pct == pytest.approx(78.545, abs=0.001)
    assert _v(r, "suelto").saturacion_pct is None                                       # sin humedad
    assert _v(_correr(**base, banco=dict(seca_gcm3=1.60, humedad_pct=20)), "banco").saturacion_pct is None   # sin Gs
    tope = _correr(**base, banco=dict(seca_gcm3=densidad_seca_saturacion(2.70, 20), humedad_pct=20), gs=2.70)
    assert _v(tope, "banco").saturacion_pct == pytest.approx(100)


@pytest.mark.parametrize("malo", [
    dict(estado="banco", suelto=dict(seca_gcm3=1.2), compactado=dict(seca_gcm3=1.8)),            # sin el estado medido
    dict(estado="banco", banco=dict(seca_gcm3=1.6)),                                              # sin otro estado
    dict(estado="banco", banco=dict(seca_gcm3=1.6, humeda_gcm3=1.8), suelto=dict(seca_gcm3=1.2)),  # dos densidades
    dict(estado="banco", banco=dict(humeda_gcm3=1.8), suelto=dict(seca_gcm3=1.2)),                # húmeda sin humedad
    dict(estado="banco", banco=dict(seca_gcm3=1.6), suelto=dict(seca_gcm3=1.2), esponjamiento=1.3),  # campo desconocido
    dict(estado="banco", banco=dict(seca_gcm3=1.6), compactado=dict(seca_gcm3=1.8),
         compactado_proctor=dict(densidad_seca_maxima_gcm3=1.9, ensayo="NORMAL", grado_compactacion_pct=95)),
])
def test_entradas_incompletas_o_contradictorias(malo):
    with pytest.raises(ValidationError):
        SolicitudEstadosVolumetricos(volumen_m3=10, **malo)


def test_el_grado_de_compactacion_no_tiene_valor_por_defecto():
    with pytest.raises(ValidationError):
        SolicitudEstadosVolumetricos(volumen_m3=10, estado="banco", banco=dict(seca_gcm3=1.6),
                                     compactado_proctor=dict(densidad_seca_maxima_gcm3=1.9, ensayo="NORMAL"))


def test_proctor_sin_porcentaje_exigido_informa_pero_no_dice_cumple():
    p = EnsayoProctor(id_muestra="M", tipo="MODIFICADO", puntos=[(8, 1.82), (10, 1.93), (12, 1.97), (14, 1.94), (16, 1.88)])
    v = p.verificar_compactacion(1.95)
    assert v["compactacion_pct"] > 95 and v["cumple"] is None and v["veredicto"].startswith("SIN EVALUAR")
    assert p.verificar_compactacion(1.95, 95.0)["cumple"] is True
