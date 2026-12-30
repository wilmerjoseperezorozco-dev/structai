"""Hallazgos de la auditoría del 2026-12-29: #742, #755, #722, #724, #842 y #1198."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.ariete import _clase_presion  # noqa: E402
from src.bombeo import calcular_bombeo  # noqa: E402
from src.hidraulica import calcular_hazen_williams  # noqa: E402
from src.hidrologia import calcular_hidrologia  # noqa: E402
from src.schemas import HazenWilliamsRequest, HidrologiaRequest  # noqa: E402
from src.schemas_hidraulica_avanzada import BombeoRequest, MaterialTuberia  # noqa: E402

CURVA = dict(c1=1000.0, x0=10.0, c2=0.8, periodo_retorno_anos=10, duracion_min_min=1, duracion_max_min=120, estacion="Prueba",
             periodo_datos="1990-2020", metodo_ajuste="Gumbel", fuente="caso de prueba")
CUENCA = dict(area_cuenca_ha=1.0, longitud_cauce_m=100.0, pendiente_media=0.05, coeficiente_escorrentia=0.6, periodo_retorno=10)


def _hidro(curva=None, **kw):
    return calcular_hidrologia(HidrologiaRequest(**{**CUENCA, "curva_idf": {**CURVA, **(curva or {})}, **kw}))


@pytest.mark.parametrize("tipo, area, corresponde", [
    ("residencial_inicial_menor_2ha", 1.99, True), ("residencial_inicial_menor_2ha", 2.0, False),
    ("alcantarillado_2_a_10ha", 2.0, True), ("alcantarillado_2_a_10ha", 10.0, True), ("alcantarillado_2_a_10ha", 10.1, False),
    ("alcantarillado_mayor_10ha", 10.0, False), ("alcantarillado_mayor_10ha", 50.0, True), ("canal_plano_mayor_1000ha", 50.0, False)])
def test_el_tipo_de_tramo_tiene_que_corresponder_al_area(tipo, area, corresponde):
    r = _hidro(tipo_tramo=tipo, area_cuenca_ha=area)
    assert (r.conformidad_periodo_retorno != "no_evaluada") is corresponde
    if not corresponde:
        assert r.estado_diseno == "INCOMPLETO" and "no corresponde" in r.razones_estado_diseno[0]


def test_una_lluvia_debil_no_se_redondea_a_cero():
    r = _hidro(dict(c1=1.0, x0=500.0, c2=2.0), tipo_tramo="residencial_inicial_menor_2ha")
    assert r.intensidad_mm_h == pytest.approx(1 / (500 + r.tiempo_concentracion_min) ** 2, rel=1e-3)
    assert set(r.sensibilidad_tc) == {"tc_3_min", "tc_10_min"}


def test_la_sensibilidad_que_no_se_pudo_hacer_se_dice():
    r = _hidro(dict(duracion_min_min=5, duracion_max_min=8), tipo_tramo="residencial_inicial_menor_2ha")
    assert r.estado_diseno == "APTO_CONDICIONADO" and "3 min y 10 min" in r.razones_estado_diseno[1]
    assert len(_hidro(tipo_tramo="residencial_inicial_menor_2ha").razones_estado_diseno) == 1


def test_sin_carga_inicial_no_hay_presion_y_cero_es_una_cota():
    base = dict(caudal_ls=5, longitud_m=100, diametro_mm=100, diametro_interior_mm=95, cota_nodo_salida_m=-20, poblacion_diseno_hab=10_000)
    sin, cero = (calcular_hazen_williams(HazenWilliamsRequest(**base, **k)) for k in ({}, {"cota_inicio_m": 0}))
    assert sin.estado_presion == "sin_carga_inicial" and sin.cumple_presion is None
    assert sin.presion_salida_mca is None and sin.carga_piezometrica_salida_m is None
    assert cero.estado_presion == "verificada" and cero.presion_salida_mca == pytest.approx(20 - cero.perdida_total_mca, abs=2e-3)


def test_sin_carga_inicial_el_diametro_sale_solo_de_la_velocidad():
    r = calcular_hazen_williams(HazenWilliamsRequest(caudal_ls=5, longitud_m=100, cota_nodo_salida_m=10, poblacion_diseno_hab=10_000))
    assert r.cumple_velocidad and any("solo por velocidad" in a for a in r.advertencias)


def test_solo_los_plasticos_tienen_clase_y_ninguno_pasa_del_catalogo():
    m = 1e5 / (1000 * 9.81)                                     # 1 bar en m de agua, aproximado
    assert _clase_presion(MaterialTuberia.PVC, 11.5 * m) == "PN-12"
    assert "Fuera de catálogo" in _clase_presion(MaterialTuberia.PVC, 25.5 * m)
    for material in set(MaterialTuberia) - {MaterialTuberia.PVC, MaterialTuberia.HDPE}:
        t = _clase_presion(material, 5 * m)
        assert "Fuera de catálogo" in t and "K7" not in t and "PN-" not in t


def test_la_energia_no_incluye_el_margen_del_motor_y_la_reserva_es_n_mas_1():
    base = dict(caudal_diseno_ls=50, altura_geometrica_m=30, longitud_descarga_m=100, diametro_succion_mm=200, diametro_descarga_mm=200,
                eficiencia_bomba_pct=75, eficiencia_motor_pct=90)
    r = calcular_bombeo(BombeoRequest(**base))
    assert r.consumo_kwh_mes == pytest.approx(r.potencia_al_freno_kw / 0.9 * 600, rel=1e-3)
    assert r.potencia_instalada_kw == pytest.approx(1.15 * r.potencia_al_freno_kw, abs=0.01)   # #724: placa = salida en el eje
    assert "100 %" in r.configuracion
    seis = calcular_bombeo(BombeoRequest(**base, n_bombas_paralelo=6, tramo_succion="colector_comun", tramo_descarga="colector_comun"))
    assert "17 %" in seis.configuracion and "100" not in seis.configuracion
    assert math.isfinite(seis.consumo_kwh_mes)
