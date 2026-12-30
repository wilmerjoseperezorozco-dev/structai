"""Lote 9 de la auditoría (#864, #872, #95, #805): dominio de las funciones públicas de estadística."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import estadistica as e  # noqa: E402

NAN = math.nan


def test_holm_no_admite_una_familia_menor_que_la_recibida():
    assert e.holm([0.01, None, None]) == pytest.approx([0.03, None, None])
    for m in (1, 2, 2.5, True):
        with pytest.raises(ValueError, match="familia"):
            e.holm([0.01, None, None], m=m)
    assert e.holm([0.01, None], m=5)[0] == pytest.approx(0.05)


def test_mcnemar_sin_pares_no_dice_que_son_iguales():
    r = e.mcnemar_exacto([NAN, NAN], [1, 0])
    assert r["n_pares"] == 0 and math.isnan(r["p"]) and math.isnan(r["razon_momios_haldane"])
    assert e.mcnemar_exacto([1, 0], [1, 0])["p"] == 1.0


@pytest.mark.parametrize("nivel", [0, 1, 1.5, NAN, -0.1])
def test_nivel_de_confianza_fuera_de_rango(nivel):
    for f in (lambda: e.ic_wilson(4, 10, nivel=nivel), lambda: e.ic_bootstrap_media([1, 2, 3], nivel=nivel),
              lambda: e.resumen([1, 2, 3], nivel=nivel), lambda: e.mcnemar_exacto([1, 0], [0, 1], nivel=nivel),
              lambda: e.bootstrap_por_cluster([0, 1, 0, 1], [1, 1, 2, 2], nivel=nivel, n_remuestreos=10)):
        with pytest.raises(ValueError, match="nivel"):
            f()


@pytest.mark.parametrize("n", [0, -5, 2.5, True])
def test_remuestreos_enteros_y_positivos(n):
    with pytest.raises(ValueError, match="n_remuestreos"):
        e.bootstrap_por_cluster([0, 1, 0, 1], [1, 1, 2, 2], n_remuestreos=n)


def test_una_matriz_no_es_una_lista_de_preguntas():
    for f in (e.resumen, e.banda_sensibilidad_faltantes, e.ic_bootstrap_media):
        with pytest.raises(ValueError, match="vector"):
            f([[0.2, 0.4], [0.6, NAN]])
    assert e.resumen([0.2, NAN, 0.6])["n_faltantes"] == 1
