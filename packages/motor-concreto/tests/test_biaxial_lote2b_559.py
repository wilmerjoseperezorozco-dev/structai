"""#559 lote 2b (auditoría de Codex con GPT-6.2-Astra, verificada por Claude): columna biaxial B-01, B-02 y B-03."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from scipy.optimize import brentq

from src.columna_biaxial import CombinacionBiaxial, Seccion, SolicitudColumnaBiaxial, columna_biaxial


def _sol(**kw):
    base = dict(b_mm=400, h_mm=550, barras_cara_b=3, barras_cara_h=4, barra="7", estribo="3", fc_mpa=28, fy_mpa=420,
                combinaciones=[dict(pu_kn=100, mux_kn_m=0, muy_kn_m=0)])
    base.update(kw)
    return SolicitudColumnaBiaxial(**base)


def test_b01_traccion_pura_exacta_no_rompe_y_cumple():
    """Antes: Pu = −φ·fy·Ast exacto terminaba en «f(a) and f(b) must have different signs»."""
    s = _sol()
    ptr = -0.9 * 420 * Seccion(s).ast / 1e3
    for pu in (ptr, ptr + 1e-9, ptr + 0.1):
        v = columna_biaxial(s.model_copy(update={"combinaciones": [CombinacionBiaxial(pu_kn=pu, mux_kn_m=0, muy_kn_m=0)]})).valor
        assert v.combinaciones[0].cumple, pu
    v = columna_biaxial(s.model_copy(update={"combinaciones": [CombinacionBiaxial(pu_kn=ptr - 1e-3, mux_kn_m=0, muy_kn_m=0)]})).valor
    assert not v.combinaciones[0].cumple and v.combinaciones[0].motivo


def test_b01_traccion_pura_con_momento_no_cumple():
    s = _sol()
    ptr = -0.9 * 420 * Seccion(s).ast / 1e3
    v = columna_biaxial(s.model_copy(update={"combinaciones": [CombinacionBiaxial(pu_kn=ptr, mux_kn_m=5, muy_kn_m=5)]})).valor
    assert not v.combinaciones[0].cumple


@pytest.mark.parametrize("kw", [
    dict(b_mm=200, h_mm=500, recubrimiento_mm=100, barras_cara_b=2, barras_cara_h=3),   # caso de Codex: filas invertidas
    dict(b_mm=250, h_mm=250, barra="8", barras_cara_b=6, barras_cara_h=2),               # barras superpuestas
])
def test_b02_geometria_imposible_se_rechaza(kw):
    with pytest.raises(ValueError, match="no caben"):
        columna_biaxial(_sol(**kw))


def test_b03_raices_multiples_difieren_menos_de_1_pct():
    """Al cruzar una fila de #14 el descuento puntual de 0,85f'c·Ab hace caer φPn y hay dos c para el mismo Pu.
    Se documenta que la diferencia de φMn entre las raíces es < 1 % (Codex midió 1.099,473 frente a 1.095,201 kN·m)."""
    s = _sol(b_mm=600, h_mm=700, barras_cara_b=3, barras_cara_h=3, barra="14", estribo="4", fc_mpa=42)
    sec = Seccion(s)
    th = 0.0

    def pm(c):
        pn, _, my, _, phi = sec.resultante(th, c)
        return phi * pn, phi * my

    vistos = 0
    for dist in sorted(set(600 / 2 - sec.xs)):
        c0 = dist / sec.b1
        p1, p2 = pm(c0 - 1e-6)[0], pm(c0 + 1e-6)[0]
        if p1 <= p2:
            continue
        p = (p1 + p2) / 2
        ca = brentq(lambda c: pm(c)[0] - p, 1e-4, c0 - 1e-6)
        cb = brentq(lambda c: pm(c)[0] - p, c0 + 1e-6, 3 * 1300)
        m1, m2 = pm(ca)[1], pm(cb)[1]
        assert abs(m1 - m2) / max(abs(m1), abs(m2)) < 0.01
        vistos += 1
    assert vistos >= 1
