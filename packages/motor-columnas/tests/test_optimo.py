"""F1 de #490: óptimo determinista sobre la altura H. Se verifica contra fuerza bruta, combinaciones B.2 y propiedades."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import concreto as co
from src import optimo as op

M = op.Materiales(fc_madera=10.0, e_min_madera=5000.0, densidad_madera=600.0,
                  fc_guadua=14.0, e05_guadua=7500.0, densidad_guadua=700.0)


def test_demanda_combinaciones_b_2_4_y_b_2_3():
    assert op.demanda("acero_laminado", 100, 10) == (140.0, "LRFD")              # 1,4D gobierna
    assert op.demanda("cfst", 100, 100) == (pytest.approx(280.0), "LRFD")         # 1,2D + 1,6L
    assert op.demanda("guadua", 100, 100) == (200.0, "ASD")                       # D + L
    with pytest.raises(ValueError):
        op.demanda("madera", 0, 0)


def test_optimo_es_el_de_menor_masa_que_resiste_fuerza_bruta():
    o = op.optimo("acero_laminado", "tubo_circular", 4.0, 1.0, 300, 150, M)
    dem = 1.2 * 300 + 1.6 * 150
    resisten = []
    for c in op.candidatos("acero_laminado", "tubo_circular", M):
        try:
            r = c.evaluar(1.0, 4000)
        except ValueError:
            continue
        if r.capacidad_kN >= dem:
            resisten.append(c.masa_kg_m)
    assert o.masa_kg_m == pytest.approx(min(resisten))
    assert o.utilizacion <= 1.0 and o.factibles == len(resisten)


@pytest.mark.parametrize("familia,forma", [("acero_laminado", "tubo_rectangular"), ("acero_laminado", "perfil_i"),
                                           ("cfst", "tubo_circular"), ("madera", "rectangular"), ("guadua", "culmos")])
def test_masa_optima_no_baja_al_subir_h(familia, forma):
    previo = 0.0
    for h in (2.0, 3.0, 4.0, 5.0):
        o = op.optimo(familia, forma, h, 1.0, 40, 20, M)
        if o is None:
            break
        assert o.masa_kg_m >= previo - 1e-9
        previo = o.masa_kg_m


def test_madera_y_guadua_exigen_sus_propiedades():
    with pytest.raises(ValueError, match="no se asumen"):
        op.optimo("guadua", "culmos", 3.0, 1.0, 10, 5, op.Materiales())


def test_guadua_se_compara_con_d_mas_l_en_asd():
    a = op.optimo("guadua", "culmos", 4.0, 1.0, 30, 15, M)
    assert a is not None and a.base == "ASD" and a.demanda_kN == 45.0


def test_none_si_ninguna_seccion_resiste():
    assert op.optimo("guadua", "culmos", 3.0, 1.0, 5000, 5000, M) is None


# ------------------------------------------------------------------ concreto (adaptador de motor-concreto)

def test_concreto_corta_llega_cerca_de_phi_pn_max_c_10_3_6_2():
    col = co._mc()
    r = co.concreto(400, 3, "6", 28.0, 420.0, 1.0, 2400, 0.6)
    cv = col.curva(400, 400, 3, "6", "3", 40.0, 28.0, 420.0)
    assert r.regimen == "sin_magnificar"
    assert r.capacidad_kN <= cv.p_max_phi + 1e-9
    assert r.capacidad_kN >= 0.95 * cv.p_max_phi


def test_concreto_esbelta_baja_y_respeta_delta_ns_1_4_c_10_10_2_1():
    corta = co.concreto(300, 2, "6", 28.0, 420.0, 1.0, 2000, 0.6)
    larga = co.concreto(300, 2, "6", 28.0, 420.0, 1.0, 8000, 0.6)
    assert larga.regimen == "magnificada" and larga.capacidad_kN < corta.capacidad_kN
    assert larga.capacidad_kN <= 0.75 * larga.pcr_euler_kN * (1 - 1 / co.DELTA_NS_MAX) + 1e-6


def test_concreto_rechaza_esbeltez_mayor_que_100_y_cuantia_fuera_de_rango():
    with pytest.raises(ValueError):
        co.concreto(250, 2, "5", 28.0, 420.0, 1.0, 8000, 0.6)
    with pytest.raises(ValueError, match="C.10.9.1"):
        co.concreto(800, 2, "5", 28.0, 420.0, 1.0, 3000, 0.6)


def test_optimo_concreto():
    o = op.optimo("concreto", "rectangular", 3.0, 1.0, 800, 300, M)
    assert o is not None and o.utilizacion <= 1 and o.resultado.familia == "concreto"


def test_acero_y_cfst_no_proponen_kl_r_mayor_que_200_f_2_5_2():
    for fam, forma in (("acero_laminado", "perfil_i"), ("cfst", "tubo_circular")):
        o = op.optimo(fam, forma, 10.0, 1.0, 20, 10, M)
        assert o is None or o.resultado.esbeltez <= 200


def test_borde_de_rejilla_se_marca():
    o = op.optimo("cfst", "tubo_circular", 2.0, 1.0, 5, 2, M)
    assert o.en_borde_rejilla
    assert not op.optimo("acero_laminado", "tubo_circular", 3.0, 1.0, 600, 300, M).en_borde_rejilla


@pytest.mark.parametrize("familia,forma", [("acero_laminado", "perfil_i"), ("cfst", "tubo_rectangular"),
                                           ("madera", "rectangular"), ("guadua", "culmos"), ("concreto", "rectangular")])
def test_cada_candidato_trae_sus_rasgos_geometricos(familia, forma):
    """Los rasgos (parámetros de la sección) alimentan el arnés de F2 y la futura F3; deben ser positivos y finitos."""
    for c in op.candidatos(familia, forma, M)[:50]:
        assert c.rasgos and all(math.isfinite(x) and x >= 0 for x in c.rasgos)


@pytest.mark.parametrize("d,l", [(math.nan, 100.0), (100.0, math.inf), (-math.inf, 10.0)])
def test_cargas_no_finitas_se_rechazan_559(d, l):
    """#559 lote 2a C-01: antes devolvía None ("ninguna sección resiste") con D o L no finitos."""
    with pytest.raises(ValueError, match="finitos"):
        op.demanda("concreto", d, l)
    with pytest.raises(ValueError, match="finitos"):
        op.optimo("concreto", "rectangular", 3.0, 1.0, d, l, op.Materiales())


def test_tope_de_la_rejilla_se_nombra_787():
    chico = op.optimo("acero_laminado", "tubo_circular", 3.0, 1.0, 600, 300, M)
    assert "diámetro" not in chico.parametros_en_tope
    grande = next(o for p in range(20000, 1000, -500) if (o := op.optimo("acero_laminado", "tubo_circular", 6.0, 1.0, p, p, M)))
    assert "diámetro" in grande.parametros_en_tope or "espesor" in grande.parametros_en_tope
