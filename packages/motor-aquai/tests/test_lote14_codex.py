"""Lote 14 de la auditoría: autolimpieza vigente (#139), PTAP y PTAR (#236) y placa del motor de bombeo (#724)."""
import math
import os
import sys

import pytest
from pydantic import ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.bombeo import calcular_bombeo  # noqa: E402
from src.contrato_saneamiento import ptap_contrato, ptar_contrato  # noqa: E402
from src.lagunas import SolicitudLagunas  # noqa: E402
from src.manning import calcular_manning  # noqa: E402
from src.schemas_hidraulica_avanzada import BombeoRequest, ManningRequest  # noqa: E402
from src.schemas_saneamiento import PTAPRequest, PTARRequest  # noqa: E402


def _manning(**kw):
    base = dict(caudal_diseno_ls=10.0, pendiente_m_m=0.001, material="PVC", diametro_nominal_mm=200.0, diametro_interior_mm=200.0)
    return calcular_manning(ManningRequest(**{**base, **kw}))


def test_autolimpieza_por_cortante_aunque_la_velocidad_historica_pase():
    r = _manning(tipo_sistema="sanitario")
    # comprobación aparte: θ con el tirante que devuelve el motor, R = D(θ − sen θ)/4θ
    th = 2 * math.acos(1 - 2 * r.relacion_tirante_d_D)
    assert r.esfuerzo_cortante_pa == pytest.approx(9810 * 0.2 * (th - math.sin(th)) / (4 * th) * 0.001, rel=1e-3)
    assert r.esfuerzo_cortante_pa == pytest.approx(0.562, abs=0.002)
    assert r.cumple_velocidad_min and r.cumple_autolimpieza is False
    assert any("Art. 141" in a for a in r.advertencias)


def test_el_minimo_depende_del_sistema_y_sin_el_no_hay_veredicto():
    s = 0.0027                                   # entre 1 y 2 Pa
    san, plu, comb, nada = (_manning(pendiente_m_m=s, tipo_sistema=t) for t in ("sanitario", "pluvial", "combinado", None))
    assert 1.0 < san.esfuerzo_cortante_pa < 2.0
    assert (san.cumple_autolimpieza, plu.cumple_autolimpieza, comb.cumple_autolimpieza) == (True, False, False)
    assert nada.cumple_autolimpieza is None and nada.verificaciones_normativas[1].estado == "no_evaluado"


def _ptap(**kw):
    base = dict(caudal_diseno_ls=100, turbidez_cruda_ntu=30, color_crudo_uc=15, ph_crudo=7.0, temperatura_c=20)
    return ptap_contrato(PTAPRequest(**{**base, **kw}))


def _unidad(r, texto):
    return next(u for u in r.valor["unidades"] if texto in u["nombre"])


def test_filtro_de_lecho_mixto_dentro_de_la_tabla_10():
    p = _unidad(_ptap(), "Filtros")["parametros_diseno"]
    assert 180 <= p["tasa_filtracion_m3_m2_dia"] <= 250
    assert 0.4 <= p["profundidad_antracita_m"] <= 0.6 and 0.15 <= p["profundidad_lecho_arena_m"] <= 0.3


@pytest.mark.parametrize("q,nombre", [(249.9, "hidráulico"), (250, "mecánico"), (300, "mecánico")])
def test_floculador_segun_caudal(q, nombre):
    assert nombre in _unidad(_ptap(caudal_diseno_ls=q), "Floculador")["nombre"]


@pytest.mark.parametrize("t,ph,avisa", [(20, 7.0, False), (15, 7.0, False), (14.9, 7.0, True), (20, 8.0, True)])
def test_ct_avisa_fuera_de_su_condicion(t, ph, avisa):
    r = _ptap(temperatura_c=t, ph_crudo=ph)
    assert any("menor del necesario" in a for a in r.valor["advertencias"]) is avisa
    assert not avisa or r.en_borde_dominio


def _ptar(**kw):
    base = dict(poblacion_diseno=20_000, caudal_acueducto_ls=40.0, factor_retorno=0.85, dbo5_cruda_mg_l=250.0, sst_crudo_mg_l=220.0,
                tecnologia="lodos_activados", tipo_cuerpo_receptor="rio", temperatura_agua_c=22.0)
    return ptar_contrato(PTARRequest(**{**base, **kw}))


@pytest.mark.parametrize("q_ar,exige", [(100.0, False), (101.0, True)])
def test_lodos_activados_piden_piloto_sobre_100_ls(q_ar, exige):
    r = _ptar(caudal_acueducto_ls=q_ar / 0.8, factor_retorno=0.8)
    assert any("estudios piloto" in a for a in r.valor["advertencias"]) is exige


def test_uasb_avisa_si_queda_bajo_el_rango_a_caudal_maximo():
    bajo = _ptar(tecnologia="uasb", factor_pico=1.2)
    assert any("bajo el rango" in a for a in bajo.valor["advertencias"]) and bajo.en_borde_dominio
    assert not any("bajo el rango" in a for a in _ptar(tecnologia="uasb", factor_pico=1.5).valor["advertencias"])


def test_vertimiento_declara_lo_que_no_evalua():
    a = " ".join(_ptar(tecnologia="uasb").valor["advertencias"])
    assert "DQO" in a and "pH" in a and "coliformes termotolerantes" in a


def test_lagunas_rechaza_un_objetivo_sin_sentido():
    with pytest.raises(ValidationError) as e:
        SolicitudLagunas(coliformes_objetivo_nmp_100ml=1e-320)
    assert any(x["loc"] == ("coliformes_objetivo_nmp_100ml",) and x["type"] == "greater_than_equal" for x in e.value.errors())


def test_la_placa_del_motor_no_depende_de_su_eficiencia():
    def b(eta):
        return calcular_bombeo(BombeoRequest(caudal_diseno_ls=50.0, altura_geometrica_m=30.0, longitud_succion_m=10.0, longitud_descarga_m=1000.0,
                                             diametro_succion_mm=200.0, diametro_descarga_mm=200.0, eficiencia_bomba_pct=75.0,
                                             eficiencia_motor_pct=eta))
    x, y = b(80.0), b(95.0)
    assert x.potencia_instalada_kw == y.potencia_instalada_kw == pytest.approx(1.15 * x.potencia_al_freno_kw, abs=0.01)
    assert x.consumo_kwh_mes / y.consumo_kwh_mes == pytest.approx(95 / 80, rel=1e-3)


@pytest.mark.parametrize("x", [1.2345678e-5, 3.9e-9, 0.0123456, 12.3456789])
def test_redondeo_no_borra_caudales_pequenos(x):
    from src.hidrologia import _redondear
    for d in (2, 5):
        assert _redondear(x, d) == pytest.approx(x, rel=6e-4)
    assert _redondear(12.3456789, 5) == 12.34568
