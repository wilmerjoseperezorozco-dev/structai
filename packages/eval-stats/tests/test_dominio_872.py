import math

import pytest

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from estadistica import (banda_sensibilidad_faltantes, bootstrap_por_cluster, holm, ic_wilson, mcnemar_exacto,
                         resumen)


def test_infinito_no_es_observacion():
    assert resumen([1.0, math.nan])["n_faltantes"] == 1
    with pytest.raises(ValueError, match="infinitos"):
        resumen([1.0, math.inf])


def test_p_fuera_de_rango_y_clasificador_no_binario():
    with pytest.raises(ValueError, match="entre 0 y 1"):
        holm([-0.1, 0.01])
    with pytest.raises(ValueError, match="0 o 1"):
        mcnemar_exacto([0, 2], [1, 0])


@pytest.mark.parametrize("etiquetas", [["A", math.nan, "B"], ["A", None, "B"], ["A", "B"]])
def test_etiqueta_de_cluster_faltante(etiquetas):
    with pytest.raises(ValueError, match="cl[uú]ster"):
        bootstrap_por_cluster([1, 0, 0], etiquetas)


def test_el_tipo_de_la_etiqueta_no_cambia_el_resultado():
    v = [1.0, 0.0, 0.5, 0.2]
    assert bootstrap_por_cluster(v, ["1", "1", "2", "2"]) == bootstrap_por_cluster(v, [1, 1, 2, 2])


@pytest.mark.parametrize("k, n", [(5, 3), (-1, 3), (0, -1), (1.5, 3)])
def test_conteo_imposible(k, n):
    with pytest.raises(ValueError, match="conteo"):
        ic_wilson(k, n)


def test_banda_con_limites_invertidos_o_valores_fuera():
    with pytest.raises(ValueError, match="minimo"):
        banda_sensibilidad_faltantes([0.5], minimo=1.0, maximo=0.0)
    with pytest.raises(ValueError, match="fuera"):
        banda_sensibilidad_faltantes([1.5, math.nan])


def test_mcnemar_exige_vectores():
    with pytest.raises(ValueError):
        mcnemar_exacto([[0, 1]], [[1, 0]])
