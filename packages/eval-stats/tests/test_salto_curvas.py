"""EN25e con ríos sintéticos: el tamaño del cambio, el corrimiento del cero y la duración se conocen de antemano."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts", "hidro"))
from salto_curvas import mediana_ic, renovaciones, spearman_permutado, veredicto  # noqa: E402


def rio(anos, coef=lambda a: 50.0, cero=lambda a: 0, exponente=lambda a: 1.6):
    t = np.arange(np.datetime64(f"{anos[0]}-01-01T00", "h"), np.datetime64(f"{anos[1] + 1}-01-01T00", "h"))
    i = np.arange(len(t))
    h = np.rint(300 + 80 * np.sin(2 * np.pi * i / 8766) + 60 * np.sin(2 * np.pi * i / 700))
    a = t.astype("datetime64[Y]").astype(int) + 1970
    ys = range(anos[0], anos[1] + 1)
    por = lambda f: np.array([f(y) for y in ys], dtype=float)[a - anos[0]]  # noqa: E731
    q = por(coef) * (h / 100 - 1) ** por(exponente)
    ts = t.astype("datetime64[s]")
    return (ts, h + por(cero)), (ts, q)


def test_mide_el_tamano_y_el_signo():
    r, n = renovaciones(*rio((2010, 2019), coef=lambda a: 50 if a < 2015 else 60))
    assert n == 9 and len(r) == 1 and not r[0]["corrimiento"]
    assert abs(r[0]["alta"][0] - 0.20) < 0.005 and abs(r[0]["alta"][1] - 0.20) < 0.005
    r, _ = renovaciones(*rio((2010, 2019), coef=lambda a: 60 if a < 2015 else 50))
    assert abs(r[0]["alta"][1] + 1 / 6) < 0.005 and abs(r[0]["alta"][0] - 0.20) < 0.005


def test_separa_el_corrimiento_del_cero():
    r, _ = renovaciones(*rio((2010, 2019), cero=lambda a: 0 if a < 2015 else 25))
    assert len(r) == 1 and r[0]["corrimiento"]


def test_la_duracion_solo_se_conoce_entre_dos_renovaciones():
    r, _ = renovaciones(*rio((2008, 2019), coef=lambda a: 50 if a < 2011 else 60 if a < 2016 else 72, exponente=lambda a: 1.6 if a < 2016 else 1.7))
    assert [x["duracion"] for x in r] == [None, 5]


def test_sin_cambio_no_hay_renovacion():
    assert renovaciones(*rio((2010, 2019))) == ([], 9)


def test_veredicto_y_permutacion():
    assert veredicto(mediana_ic(np.full(40, 0.2))) == "CONFIRMADA" and veredicto(mediana_ic(np.full(40, 0.05))) == "NO_CONFIRMADA"
    assert veredicto(mediana_ic(np.full(10, 0.2))) == "NO_EVALUABLE"
    x = np.arange(60.0)
    assert spearman_permutado(x, x, x)[1] < 0.001
    ruido = np.random.default_rng(3).random(60)
    assert spearman_permutado(np.repeat(np.arange(20.0), 3), x, ruido)[1] > 0.025
