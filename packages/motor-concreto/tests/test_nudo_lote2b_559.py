"""#559 lote 2b (auditoría de Codex con GPT-6.2-Astra, verificada por Claude): nudo N-01, N-02 y N-04.

N-03 (etiqueta de confinamiento contradictoria) queda abierto: con un solo bw no se puede comprobar, porque las caras
confinadas pueden ser las de las vigas de la otra dirección; el orquestador la deriva con la regla de 3/4.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import nudo as n
from src.viga import AREA_MM2


def test_n01_fyt_del_nudo_dmo_limitado_a_420():
    """Caso de Codex: 900×900, 2 ramas #3, f'c = 56, fyt = 550. A mano con fyt = 420: s ≤ Av·fyt/(coef·bw)."""
    args = dict(h=900, b=900, n_cara=2, dia="7", estribo="3", fc=56, h_viga_max=500)
    r550 = n.refuerzo_transversal_nudo_dmo(**args, fyt=550)
    r420 = n.refuerzo_transversal_nudo_dmo(**args, fyt=420)
    assert (r550.s_mm, r550.ash_req_mm2) == (r420.s_mm, r420.ash_req_mm2)          # 550 no acredita más que 420
    av = 2 * AREA_MM2["3"]
    coef = max(0.062 * math.sqrt(56), 0.35)
    s_mano = math.floor(min(n.so_dmo(900, 900, "7", "3"), av * 420 / (coef * 900)) / 25) * 25
    assert r550.s_mm == s_mano and av >= coef * 900 * r550.s_mm / 420 - 1e-9 and r550.cumple


def test_n02_vcol_mayor_que_la_fuerza_de_las_barras_se_rechaza():
    """Caso de Codex: fuerzas 1050 y 105 kN con Vcol = 800 kN daban Vu = 250 > 0 por un lado y −695 por el otro; con
    Vcol mayor que la fuerza que gobierna se publicaba utilización negativa."""
    fy = 420.0
    t = 1.25 * fy
    as_a, as_b = 1_050_000 / t, 105_000 / t
    assert n.demanda_nudo(fy, as_a, 0, 0, as_b, vcol_n=800_000) == pytest.approx(1_050_000 + 105_000 - 800_000, rel=1e-12)
    with pytest.raises(ValueError, match="Vcol"):
        n.demanda_nudo(fy, as_a, 0, vcol_n=1_100_000)
    with pytest.raises(ValueError, match="Vcol"):
        n.chequear_nudo(nivel="DES", fc=28, fy=420, hc=300, bc=300, bw=300, confinamiento="otro",
                        as_neg_izq=100, as_pos_izq=100, vcol_n=700_000)          # antes: utilización −1,6
    assert n.demanda_nudo(fy, 0, 0) == 0.0                                       # sin refuerzo de viga: sin demanda


@pytest.mark.parametrize("campo", ["as_neg_izq", "as_pos_izq", "vcol_n", "fc", "fy", "hc", "bc", "bw"])
def test_n04_nan_en_el_cortante_del_nudo_se_rechaza(campo):
    """Antes: As⁺izq = NaN cambiaba Vu de 525 a 52,5 kN y el nudo pasaba de no cumplir a cumplir."""
    a = dict(nivel="DES", fc=28, fy=420, hc=400, bc=400, bw=300, confinamiento="otro", as_neg_izq=1000, as_pos_izq=1000)
    a[campo] = math.nan
    with pytest.raises(ValueError):
        n.chequear_nudo(**a)


def test_n04_nan_en_el_gancho_se_rechaza():
    """Antes: f'c = NaN daba ℓdh = 203,2 mm (el piso) en vez de 373,3 mm y el anclaje pasaba."""
    assert n.ldh_gancho(nivel="DES", dia="8", fy=420, fc=28) == pytest.approx(420 * 25.4 / (5.4 * math.sqrt(28)), rel=1e-12)
    for kw in (dict(fc=math.nan), dict(fy=math.inf), dict(fc=-28.0)):
        with pytest.raises(ValueError):
            n.ldh_gancho(nivel="DES", dia="8", **{**dict(fy=420, fc=28), **kw})
    with pytest.raises(ValueError):
        n.anclaje_gancho_nudo(nivel="DES", dia="8", fy=420, fc=28, hc=math.nan)


@pytest.mark.parametrize("campo", ["h", "b", "fc", "fyt", "h_viga_max"])
def test_n04_nan_en_refuerzo_dmo_se_rechaza(campo):
    a = dict(h=450, b=450, n_cara=2, dia="7", estribo="3", fc=28, fyt=420, h_viga_max=500)
    a[campo] = math.nan
    with pytest.raises(ValueError):
        n.refuerzo_transversal_nudo_dmo(**a)
