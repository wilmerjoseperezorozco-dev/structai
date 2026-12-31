"""Lote 17 (#842, #691): autolimpieza del Art. 56 en aducción y aptitud única de los caudales."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import CaudalesRequest, HazenWilliamsRequest, calcular_caudales, calcular_hazen_williams  # noqa: E402


def _h(q, d, comp="aduccion_conduccion"):
    return calcular_hazen_williams(HazenWilliamsRequest(caudal_ls=q, longitud_m=1000, diametro_mm=d, componente=comp))


def test_el_cortante_se_calcula_y_basta_uno_de_los_dos_criterios():
    vistos = set()
    for d in (50, 75, 100, 300):
        for v in (0.40, 0.46, 0.49, 0.55):
            r = _h(v * 3.14159265 / 4 * (d / 1000) ** 2 * 1000, d)
            assert r.esfuerzo_cortante_pa == pytest.approx(9810 * r.diametro_hidraulico_mm / 4000 * r.perdida_total_mca / 1000, rel=2e-2)
            ok = r.velocidad_ms >= 0.5 or r.esfuerzo_cortante_pa >= 1.5
            assert r.cumple_velocidad is ok and any("no se autolimpia" in a for a in r.advertencias) is (not ok)
            vistos.add((r.velocidad_ms >= 0.5, ok))
    assert (False, False) in vistos and (True, True) in vistos


def test_en_distribucion_se_conserva_la_referencia():
    q = 0.47 * 3.14159265 / 4 * 0.315 ** 2 * 1000
    assert _h(q, 315, "distribucion").cumple_velocidad is True and _h(q, 315).cumple_velocidad is False


@pytest.mark.parametrize("k,apto", [(dict(), True), (dict(dotacion_manual=200), False), (dict(factor_k1=1.9, factor_k2=1.5, origen_factores="macromedicion", respaldo_factores="informe de macromedición 2025"), False)])
def test_una_sola_bandera_de_aptitud(k, apto):
    r = calcular_caudales(CaudalesRequest(**{**dict(poblacion_diseno=12500, altura_msnm=10), **k}))
    assert r.apto_para_diseno is apto and r.apto_para_diseno is (r.cumple_dotacion_maxima and r.cumple_factores_maximos)
