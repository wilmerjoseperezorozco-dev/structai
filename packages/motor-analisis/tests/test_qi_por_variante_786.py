"""#786: Qi = P·Δcm/(V·h) se forma con el Δcm y el V del MISMO caso torsional; gobierna el máximo cociente."""
import pytest

from src.modal3d import combinar_variantes_piso


def test_contraejemplo_del_issue_gobierna_el_maximo_cociente():
    # A: Δcm=0,020 m, V=100 kN → Q=0,0667; B: Δcm=0,010 m, V=25 kN → Q=0,1333.
    # El cociente de máximos daba 1000·0,020/(100·3) = 0,0667 y escondía que B exige P-Delta.
    f = combinar_variantes_piso(1000.0, 3.0, [("A", 0.020, 100.0, 0.020), ("B", 0.010, 25.0, 0.010)])
    assert f["Qi"] == pytest.approx(1000 * 0.010 / (25 * 3))
    assert f["caso_Qi"] == "B"
    assert f["deriva_cm_caso_Qi_m"] == pytest.approx(0.010) and f["cortante_caso_Qi_kn"] == pytest.approx(25.0)
    assert f["p_delta"] == "incluido"
    q = f["Qi"]
    assert f["deriva_p_delta_m"] == pytest.approx(0.010 * q / (1 - q))
    assert f["factor_fuerzas_p_delta"] == pytest.approx(1 / (1 - q))
    # La envolvente de deriva suma δpd en el caso que lo tiene: A sigue gobernando la deriva (0,020 > 0,010 + 0,00154)
    assert f["deriva_cm_m"] == pytest.approx(0.020)
    assert f["cortante_kn"] == pytest.approx(100.0)          # envolvente de cortante para diseño


def test_patron_inverso_no_sobrestima():
    # El cociente de máximos daría 1000·0,030/(10·3) = 1,0 (inestable) aunque ningún caso lo es.
    f = combinar_variantes_piso(1000.0, 3.0, [("A", 0.030, 200.0, 0.03), ("B", 0.001, 10.0, 0.001)])
    assert f["Qi"] == pytest.approx(max(1000 * 0.030 / (200 * 3), 1000 * 0.001 / (10 * 3)))
    assert f["p_delta"] == "no"


def test_pdelta_cambia_la_deriva_gobernante():
    # A pasa en primer orden con más deriva; B tiene Qi = 0,25 y su δpd lo vuelve el caso de mayor deriva.
    f = combinar_variantes_piso(1000.0, 3.0, [("A", 0.015, 1000.0, 0.015), ("B", 0.0135, 18.0, 0.0135)])
    qb = 1000 * 0.0135 / (18 * 3)
    assert f["caso_Qi"] == "B" and f["Qi"] == pytest.approx(qb)
    assert f["deriva_cm_m"] == pytest.approx(0.0135 + 0.0135 * qb / (1 - qb))
    assert f["deriva_cm_m"] > 0.015


@pytest.mark.parametrize("v, estado", [(250.0, "no"), (249.0, "incluido"), (80.0, "inestable")])
def test_umbrales(v, estado):
    # P·Δcm/(V·h) = 1000·0,25/(V·10): V=250 → 0,10 exacto (no requerido); 249 → apenas mayor; 80 → 0,3125 > 0,30
    f = combinar_variantes_piso(1000.0, 10.0, [("c", 0.25, v, 0.25)])
    assert f["p_delta"] == estado
    if estado == "no":
        assert f["Qi"] == 0.10 and f["factor_fuerzas_p_delta"] == 1.0 and f["deriva_p_delta_m"] == 0.0
    elif estado == "incluido":
        assert f["deriva_p_delta_m"] > 0 and f["factor_fuerzas_p_delta"] > 1.0
    else:
        assert f["factor_fuerzas_p_delta"] is None and f["deriva_p_delta_m"] == 0.0


def test_cortante_nulo_sin_deriva_da_qi_cero():
    """Con deriva y cortante cero, Qi no está definido: antes salía 0 y «no hace falta P-Delta» (test_sismo3d_1636)."""
    f = combinar_variantes_piso(1000.0, 3.0, [("c", 0.0, 0.0, 0.0)])
    assert f["Qi"] == 0.0 and f["p_delta"] == "no"
