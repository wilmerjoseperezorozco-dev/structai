"""Dirección del efecto, límites de residuos, familia de Holm y pocos clústeres (#880, #855, #988, #994)."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest

import estadistica as e


@pytest.mark.parametrize("x, y, r", [
    ([4, 5, 6], [1, 2, 3], 1.0), ([1, 2, 3], [4, 5, 6], -1.0), ([1, 2, 3], [1, 2, 3], 0.0),
    ([2, 4], [1, 3], 0.5),                  # de los 4 pares, x gana 3 y pierde 1
    ([1, 1], [1, 2], -0.5),                 # empates valen medio
])
def test_rango_biserial_positivo_si_x_es_mayor(x, y, r):
    assert e.rango_biserial(x, y) == pytest.approx(r)
    assert e.rango_biserial(y, x) == pytest.approx(-r)


def test_rango_biserial_sin_datos_es_nan():
    assert math.isnan(e.rango_biserial([], [1.0]))


@pytest.mark.parametrize("observado, dentro", [(13.0, True), (8.5, True), (7.0, False), (14.5, False)])
def test_intervalo_con_residuos_asimetricos(observado, dentro):
    # residuos entre −2 y +4: el intervalo de una predicción 10 es [8, 14]; con los signos cruzados sería [6, 12]
    assert e.dentro_intervalo(10.0, observado, -2.0, 4.0) is dentro


def test_cuantiles_al_reves_se_rechazan():
    with pytest.raises(ValueError):
        e.dentro_intervalo(10.0, 10.0, 4.0, -2.0)


def test_una_hipotesis_sin_p_no_vuelve_significativa_a_la_otra():
    assert e.holm([0.03, None])[0] == pytest.approx(0.06)
    assert e.holm([0.03, float("nan")]) == [pytest.approx(0.06), None]
    assert e.holm([0.03])[0] == pytest.approx(0.03)                 # excluir una hipótesis = no pasarla
    assert e.holm([0.01], m=5)[0] == pytest.approx(0.05)
    with pytest.raises(ValueError):
        e.holm([0.01, 0.02], m=1)


def test_pocos_clusters_se_advierte():
    v = [0.1, 0.2, 0.5, 0.7, 0.8, 0.9]
    r = e.bootstrap_por_cluster(v, [1, 1, 1, 2, 3, 3])
    assert r["fiable"] is False and "3 clústeres" in r["advertencia"]
    assert r["tamano_cluster_min_max"] == [1, 3] and r["medias_distintas"] <= 10    # 10 composiciones posibles con 3 clústeres
    n = e.MIN_CLUSTERS
    ok = e.bootstrap_por_cluster([i % 7 for i in range(n * 2)], [i // 2 for i in range(n * 2)])
    assert ok["fiable"] is True and ok["advertencia"] is None
    uno = e.bootstrap_por_cluster(v, [1] * 6)
    assert uno["fiable"] is False and math.isnan(uno["ic_inf"])


def test_un_residuo_de_redondeo_es_un_empate():
    r = e.comparar_pareado([0.3, 0.5, 0.2, 0.4], [0.1 + 0.2, 0.6, 0.3, 0.1])
    assert (r["n_iguales"], r["n_mejoran"], r["n_empeoran"]) == (1, 2, 1)
