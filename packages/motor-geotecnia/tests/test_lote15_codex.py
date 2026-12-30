"""Lote 15 (#136): Cr > Cc no se recorta en silencio y la malla gruesa lo dice."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.contrato_api import SolicitudMonteCarlo, SolicitudMulticapa, montecarlo_contrato, multicapa_contrato  # noqa: E402


def _mc(cr, cv=0.0):
    return montecarlo_contrato(SolicitudMonteCarlo(espesor_m=4, sigma0_kpa=100, delta_kpa=100, sigma_p_kpa=200, cr=cr, cc_mediana=0.2, cc_cv=cv,
                                                   e0_mediana=1, e0_cv=0, rho_cc_e0=0, n=5000, semilla=1, tipo_cimentacion="aislada"))


def test_cr_mayor_que_cc_se_rechaza():
    with pytest.raises(ValueError, match="Cr"):
        _mc(1.0)


def test_cr_igual_a_cc_vale_y_no_recorta():
    v = _mc(0.2).valor
    assert v["fraccion_cr_recortado"] == 0.0 and v["p50_mm"] == pytest.approx(4000 / 2 * 0.2 * 0.30103, rel=1e-4)


def test_se_informa_cuanto_se_recorto():
    r = _mc(0.2, cv=0.3)
    assert r.valor["fraccion_cr_recortado"] == pytest.approx(0.5, abs=0.03) and any("ocurrió en el" in s for s in r.supuestos)


def _multi(n):
    return multicapa_contrato(SolicitudMulticapa(capas=[dict(espesor_m=2, cv_m2_dia=1, mv_kpa_inv=1e-3, delta_sigma_kpa=100)],
                                                 tiempos_dias=[1e-4], drenaje_superior=True, drenaje_inferior=True, nodos_por_capa=n))


def test_menos_de_ocho_celdas_es_precision_no_verificada():
    r = _multi(4)
    assert r.en_borde_dominio is True and any("NO VERIFICADA" in a for a in r.advertencias)
    assert not any("NO VERIFICADA" in a for a in _multi(40).advertencias)
