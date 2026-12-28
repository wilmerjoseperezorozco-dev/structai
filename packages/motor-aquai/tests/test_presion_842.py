"""#842: la presión es carga piezométrica − cota del nodo; mínimos de Res. 0330/2017 Arts. 56 y 61, estática Art. 62."""
import pytest

from src.hidraulica import calcular_hazen_williams
from src.ras2000_tablas import COEF_HAZEN_WILLIAMS
from src.schemas import HazenWilliamsRequest

BASE = dict(caudal_ls=20.0, longitud_m=500.0, cota_inicio_m=60.0, material="PVC", diametro_mm=150, diametro_interior_mm=141.0)


def _hf():
    q, d, c = 0.020, 0.141, COEF_HAZEN_WILLIAMS["PVC"]
    return 10.67 * 500 * q ** 1.852 / (c ** 1.852 * d ** 4.871)


def _r(**kw):
    return calcular_hazen_williams(HazenWilliamsRequest(**{**BASE, **kw}))


def test_sin_cota_del_nodo_no_hay_presion():
    r = _r()
    assert r.carga_piezometrica_salida_m == pytest.approx(60 - _hf(), abs=1e-3)
    assert r.presion_salida_mca is None and r.cumple_presion is None and r.estado_presion == "sin_cota_nodo"
    assert any("NO es una presión" in a for a in r.advertencias)


def test_presion_resta_la_cota_del_nodo_y_usa_art_61():
    r = _r(cota_nodo_salida_m=40.0, poblacion_diseno_hab=20_000)
    assert r.presion_salida_mca == pytest.approx(20 - _hf(), abs=1e-3)
    assert r.presion_minima_aplicada_mca == 15.0 and "Art. 61" in r.fuente_presion_minima
    assert r.cumple_presion is (20 - _hf() >= 15.0)
    assert _r(cota_nodo_salida_m=40.0, poblacion_diseno_hab=12_500).presion_minima_aplicada_mca == 10.0


def test_distribucion_sin_poblacion_no_verifica():
    r = _r(cota_nodo_salida_m=40.0)
    assert r.estado_presion == "sin_minimo_normativo" and r.cumple_presion is None


def test_criterio_del_proyecto_no_baja_el_normativo():
    assert _r(cota_nodo_salida_m=40.0, poblacion_diseno_hab=20_000, presion_minima_mca=8.0).presion_minima_aplicada_mca == 15.0
    assert _r(cota_nodo_salida_m=40.0, poblacion_diseno_hab=20_000, presion_minima_mca=18.0).presion_minima_aplicada_mca == 18.0


def test_aduccion_usa_5_m_del_art_56():
    r = _r(componente="aduccion_conduccion", cota_nodo_salida_m=50.0)
    assert r.presion_minima_aplicada_mca == 5.0 and "Art. 56" in r.fuente_presion_minima


def test_estatica_mayor_que_50_no_cumple_art_62():
    ok = _r(cota_nodo_salida_m=40.0, poblacion_diseno_hab=5_000, cota_estatica_m=85.0)
    malo = _r(cota_nodo_salida_m=30.0, poblacion_diseno_hab=5_000, cota_estatica_m=85.0)
    assert ok.presion_estatica_mca == pytest.approx(45.0) and ok.cumple_presion is True
    assert malo.presion_estatica_mca == pytest.approx(55.0) and malo.cumple_presion is False
    assert any("Art. 62" in a for a in malo.advertencias)
