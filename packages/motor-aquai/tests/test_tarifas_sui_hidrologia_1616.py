"""#1616 (tarifas), #1615 (coherencia del reporte SUI) y #1613 (caudal no apto)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src.hidrologia import calcular_hidrologia
from src.memoria import ModulosMemoria, calcular_modulos
from src.schemas import HidrologiaRequest
from src.schemas_tarifario import ReporteSUIRequest, TarifaRequest
from src.sui_reporte import generar_reporte_sui
from src.tarifario import calcular_tarifa, clima_por_altitud

BASE = dict(tipo_prestador="grande", clima="calido", costo_medio_inversion_cmi=1200, costo_medio_operacion_cmo=800,
            costo_medio_administracion_cma=15000, consumo_medio_facturado_m3=15, factor_perdidas=0)
ACUERDO = dict(acuerdo="Acuerdo 012 de 2026", vigencia="2026-2030", subsidio_estrato_1=0.5, subsidio_estrato_2=0.3, subsidio_estrato_3=0.1,
               aporte_estrato_5=0.5, aporte_estrato_6=0.6, aporte_comercial=0.5, aporte_industrial=0.35)


def _tarifa(**k):
    return calcular_tarifa(TarifaRequest(**{**BASE, **k}))


def _estratos(r):
    return {t.estrato: t for t in r.tarifas_por_estrato}


def test_la_administracion_se_cobra_una_sola_vez():
    """Ejemplo del issue: 15.000 + 15 × 2.000 = 45.000; antes salía 60.000."""
    r = _tarifa()
    assert r.ejemplo_factura["total_factura_cop"] == 45_000 and r.cmlp_m3 == 2000 and r.costo_medio_total_m3 == 3000
    assert _tarifa(costo_medio_administracion_cma=0).tarifa_base.cargo_consumo_basico_m3 == 2000


@pytest.mark.parametrize("altitud, clima, basico, tope", [(0, "calido", 16, 32), (999.9, "calido", 16, 32), (1000, "templado", 13, 26),
                                                          (2000, "templado", 13, 26), (2000.1, "frio", 11, 22)])
def test_rangos_por_altitud(altitud, clima, basico, tope):
    assert clima_por_altitud(altitud) == clima
    b = _tarifa(clima=clima, altitud_msnm=altitud).tarifa_base
    assert (b.consumo_basico_limite_m3, b.consumo_complementario_limite_m3) == (basico, tope)


def test_altitud_que_contradice_el_rango():
    with pytest.raises(ValueError, match="templado"):
        _tarifa(clima="calido", altitud_msnm=1500)


@pytest.mark.parametrize("consumo", [10, 16, 25, 40])
def test_factura_sin_recargo_por_tramo(consumo):
    assert _tarifa(consumo_medio_facturado_m3=consumo).ejemplo_factura["total_factura_cop"] == 15_000 + consumo * 2000


def test_perdidas_solo_si_el_costo_es_por_m3_producido():
    r = _tarifa(factor_perdidas=0.2, costo_medio_tasas_cmt=100)
    assert r.cmlp_m3 == 2000 / 0.8 + 100 and any("dos veces" in a for a in r.advertencias)
    f = _tarifa(factor_perdidas=0.2, costo_medio_tasas_cmt=100, base_costos="m3_facturado")
    assert f.cmlp_m3 == 2100 and not any("dos veces" in a for a in f.advertencias)


def test_factores_sin_acuerdo_son_ilustrativos_y_en_el_limite_legal():
    r = _tarifa()
    e = _estratos(r)
    assert r.estado_factores == "ILUSTRATIVO" and any("ILUSTRATIVAS" in a for a in r.advertencias)
    assert {k: v.factor_subsidio_contribucion for k, v in e.items()} == {
        "1": .70, "2": .40, "3": .15, "4": 0, "5": -.50, "6": -.60, "comercial": -.50, "industrial": -.30, "oficial": 0}
    assert e["4"].cargo_fijo_aplicado == 15000 and e["4"].cargo_consumo_basico_aplicado == 2000


def test_el_subsidio_no_cubre_el_consumo_no_basico_y_el_aporte_si():
    e = _estratos(_tarifa(factores_municipales=ACUERDO))
    assert (e["1"].cargo_consumo_basico_aplicado, e["1"].cargo_consumo_no_basico_aplicado, e["1"].cargo_fijo_aplicado) == (1000, 2000, 7500)
    assert (e["6"].cargo_consumo_basico_aplicado, e["6"].cargo_consumo_no_basico_aplicado) == (3200, 3200)


@pytest.mark.parametrize("campo, valor", [("subsidio_estrato_1", .71), ("subsidio_estrato_3", .16), ("aporte_estrato_5", .2), ("aporte_industrial", .29)])
def test_acuerdo_fuera_de_la_ley(campo, valor):
    with pytest.raises(ValidationError, match=campo):
        TarifaRequest(**BASE, factores_municipales={**ACUERDO, campo: valor})


SUI = dict(municipio="Prueba", departamento="Prueba", nit_prestador="900000000", periodo="2026-06", servicio="acueducto", suscriptores_totales=100,
           suscriptores_por_estrato={"1": 60, "comercial": 40}, volumen_producido_m3=2000, volumen_facturado_m3=1800, recaudo_total_cop=5e6,
           tarifa_cargo_fijo_estrato3=8000, tarifa_cargo_consumo_basico_estrato3=2000)


@pytest.mark.parametrize("cambio", [
    dict(muestras_tomadas=5, muestras_no_conformes=8), dict(muestras_tomadas=0, muestras_no_conformes=1), dict(muestras_no_conformes=1),
    dict(muestras_tomadas=-1), dict(periodo="2026-13"), dict(periodo="2026-00"), dict(periodo="2026"), dict(periodo="junio-2026"),
    dict(periodo="2026-06-01"), dict(suscriptores_por_estrato={"1": 60}), dict(suscriptores_por_estrato={"1": 120, "2": -20}),
    dict(suscriptores_por_estrato={"7": 100}), dict(suscriptores_por_estrato={})])
def test_sui_rechaza_incoherencias(cambio):
    with pytest.raises(ValidationError):
        ReporteSUIRequest(**{**SUI, **cambio})


@pytest.mark.parametrize("tomadas, malas, conforme", [(1, 0, 100), (1, 1, 0), (20, 1, 95), (0, 0, None), (0, None, None), (5, None, None), (None, None, None)])
def test_sui_muestras(tomadas, malas, conforme):
    r = generar_reporte_sui(ReporteSUIRequest(**SUI, muestras_tomadas=tomadas, muestras_no_conformes=malas))
    hay = [i.valor for i in r.indicadores if "Muestras conformes" in i.nombre]
    assert hay == ([] if conforme is None else [conforme])
    assert any("conformidad del agua" in a for a in r.alertas_regulatorias) == (tomadas is not None and conforme is None)


def test_sui_facturado_mayor_que_producido():
    r = generar_reporte_sui(ReporteSUIRequest(**{**SUI, "volumen_facturado_m3": 2500}))
    assert next(i for i in r.indicadores if i.nombre.startswith("IANC")).cumple is None and any("mayor que el producido" in a for a in r.alertas_regulatorias)


CURVA = dict(estacion="Estación de prueba", fuente="Dato de prueba", periodo_datos="1990-2020", metodo_ajuste="Gumbel", periodo_retorno_anos=10,
             c1=1000, x0=10, c2=0.8, duracion_min_min=5, duracion_max_min=360)


def _hidro(**k):
    base = dict(area_cuenca_ha=20, longitud_cauce_m=850, pendiente_media=0.04, periodo_retorno=10, coeficiente_escorrentia=0.5, curva_idf=CURVA,
                tipo_tramo=TRAMO)
    return HidrologiaRequest(**{**base, **k})


from src.verificador_res0330 import TABLA_16  # noqa: E402

TRAMO = next(k for k, (_, m) in TABLA_16.items() if m == 10)
TRAMO_50 = next(k for k, (_, m) in TABLA_16.items() if m == 50)


@pytest.mark.parametrize("cambio, estado", [
    ({}, "APTO_CONDICIONADO"), (dict(area_cuenca_ha=79.99), "APTO_CONDICIONADO"), (dict(area_cuenca_ha=80), "NO_APTO"),
    (dict(area_cuenca_ha=80.01), "NO_APTO"), (dict(tipo_tramo=TRAMO_50), "NO_APTO"), (dict(tipo_tramo=None), "INCOMPLETO"),
    (dict(tipo_tramo=None, area_cuenca_ha=80), "NO_APTO"), (dict(curva_idf=None, region_idf="caribe", acepta_idf_referencial=True), "NO_APTO")])
def test_estado_del_caudal(cambio, estado):
    r = calcular_hidrologia(_hidro(**cambio))
    assert r.estado_diseno == estado and r.razones_estado_diseno and r.caudal_diseno_ls > 0
    incumple = any(v.estado == "no_cumple" for v in r.verificaciones_normativas)
    assert incumple == r.advertencias[0].startswith("NO USAR PARA DISEÑAR")


def test_periodo_de_retorno_se_juzga_con_la_curva_aplicada():
    """TR 7 no está tabulado: se usa la curva de 10 años, que cumple el mínimo de 10."""
    r = calcular_hidrologia(_hidro(curva_idf=None, region_idf="caribe", acepta_idf_referencial=True, periodo_retorno=7))
    assert r.periodo_retorno_aplicado_anos == 10 and r.conformidad_periodo_retorno == "cumple"


def test_la_memoria_lleva_el_estado():
    (_, _, r), = calcular_modulos(ModulosMemoria(hidrologia=_hidro(area_cuenca_ha=80)))
    assert r.estado_diseno == "NO_APTO"
