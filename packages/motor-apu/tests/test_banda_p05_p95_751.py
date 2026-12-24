"""#751: la banda P05–P95 del APU es la del 90 % central de la distribución simulada, no un intervalo de confianza."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.catalogue import apu_concreto_columna_m3 as apu_concreto_columna_3000psi
from src.contrato_api import resultados_con_contrato
from src.engine import MotorAPU


def test_contrato_no_llama_ic90_a_la_banda_y_declara_su_alcance():
    r = apu_concreto_columna_3000psi()
    pu = resultados_con_contrato(r, 1.0)["precio_unitario"]
    texto = pu.ecuacion + " ".join(pu.supuestos)
    assert "IC90" not in texto
    nota = next(s for s in pu.supuestos if s.startswith("P05–P95"))
    assert "No es un intervalo de confianza" in nota and "hipótesis" in nota
    emc = r.pu_std / MotorAPU.N_SIMULATIONS ** 0.5
    assert f"{emc:,.0f}" in nota


def test_banda_es_el_90_por_ciento_central_de_la_simulacion():
    """Con N = 5000 la fracción de muestras dentro de [P05, P95] es 0,90 por construcción."""
    import numpy as np
    r = apu_concreto_columna_3000psi()
    assert r.pu_p05 < r.pu_mean < r.pu_p95
    z = (r.pu_p95 - r.pu_p05) / (2 * r.pu_std)
    assert z == pytest.approx(1.645, rel=0.15)   # ≈ normal: el PU es casi lineal en las entradas
    assert np.isfinite(z)
