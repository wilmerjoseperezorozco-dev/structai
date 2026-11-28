"""Contrato uniforme de motor-deformacion (#357): campo `resultados` de /deform."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.contrato_api import analizar_con_contrato  # noqa: E402
from src.models import CargaAplicada, TipoCarga  # noqa: E402

CAMPOS = ("valor", "unidad_si", "ecuacion", "referencia_normativa", "supuestos", "en_borde_dominio",
          "aviso_responsabilidad_profesional")
UDL = [CargaAplicada(tipo=TipoCarga.DISTRIBUIDA_UNIFORME, magnitud=10_000.0, cov_carga=0.1)]


def _con_contrato(out):
    for nombre, res in out.items():
        d = res.model_dump()
        assert all(c in d for c in CAMPOS), nombre


def test_viga_de_concreto_no_da_cumple_de_esfuerzo_ni_de_deflexion():
    r, out = analizar_con_contrato("viga", UDL, longitud=5.0, run_montecarlo=False)
    _con_contrato(out)
    assert set(out) == {"deflexion_maxima", "momento_maximo", "cortante_maximo", "esfuerzo_flexion"}
    assert out["esfuerzo_flexion"].valor["cumple"] is None
    assert out["deflexion_maxima"].valor["cumple"] is False
    assert any("fisuración" in a for a in out["deflexion_maxima"].advertencias)


def test_momento_y_flecha_coinciden_con_la_formula_cerrada():
    # Viga simplemente apoyada con w = 10 kN/m, L = 5 m: M = wL²/8 = 31,25 kN·m; v = 5wL⁴/(384EI)
    r, out = analizar_con_contrato("viga", UDL, longitud=5.0, run_montecarlo=False)
    assert out["momento_maximo"].valor == pytest.approx(31.25, rel=1e-3)
    assert out["deflexion_maxima"].valor["deflexion_mm"] == pytest.approx(r.deflexion_max * 1000, abs=1e-3)


def test_columna_reporta_pandeo():
    P = [CargaAplicada(tipo=TipoCarga.PUNTUAL, magnitud=500_000.0, cov_carga=0.1)]
    _, out = analizar_con_contrato("columna", P, run_montecarlo=False)
    _con_contrato(out)
    assert set(out) == {"carga_critica_pandeo", "factor_seguridad_pandeo"}
    assert out["carga_critica_pandeo"].valor > 0
    assert any("C.10.10" in a for a in out["carga_critica_pandeo"].advertencias)


def test_clase_no_analizable_devuelve_none():
    assert analizar_con_contrato("excavacion", UDL) == (None, None)


def test_con_montecarlo_trae_percentiles():
    _, out = analizar_con_contrato("viga", UDL, longitud=5.0, run_montecarlo=True)
    v = out["deflexion_maxima"].valor
    assert v["p05_mm"] <= v["deflexion_mm"] * 1.5 and v["p95_mm"] >= v["p05_mm"]
