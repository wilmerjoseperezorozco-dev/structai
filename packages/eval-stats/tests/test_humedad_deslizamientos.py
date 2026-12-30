"""Pruebas de scripts/satelite/humedad_deslizamientos.py con datos inventados."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "satelite"))

import humedad_deslizamientos as h  # noqa: E402
import numpy as np  # noqa: E402
import pytest  # noqa: E402


def test_las_ventanas_no_se_traslapan():
    P = np.zeros((1, 60))
    P[0, 40] = 10.0
    V = h.variables(P, np.array([0.0]))
    assert np.nonzero(np.nan_to_num(V["L5"][0]))[0].tolist() == [40, 41, 42, 43, 44]
    assert np.nonzero(np.nan_to_num(V["A15"][0]))[0].tolist() == list(range(45, 60))
    s = V["S"][0]
    assert s[44] == pytest.approx(0.5) and s[45] == pytest.approx(0.6)


def test_el_suelo_guarda_pierde_y_rebosa():
    H = h.humedad(np.array([[0.0, 500.0, 0.0]]), np.array([4.0]))
    assert H[0] == pytest.approx([0.48, 1.0, 0.96])


def test_dias_lejos_de_eventos():
    ev = np.zeros((1, 30), bool)
    ev[0, 10] = True
    assert np.nonzero(~h.lejos_de_eventos(ev)[0])[0].tolist() == list(range(3, 18))


def test_falsas_alarmas_coincide_con_el_calculo_directo():
    rng = np.random.default_rng(0)
    p, n = rng.normal(1, 1, 4000), rng.normal(0, 1, 40000)
    a, b = h.histogramas(np.r_[p, n], np.r_[np.ones(4000, bool), np.zeros(40000, bool)], np.zeros(44000, int), 1)
    assert h.falsas_alarmas(a, b)[0] == pytest.approx((n >= np.quantile(p, 0.2)).mean(), abs=0.002)


def test_la_logistica_recupera_los_coeficientes():
    rng = np.random.default_rng(1)
    x = rng.normal(size=(60000, 2))
    y = (rng.random(60000) < 1 / (1 + np.exp(-(-2 + x @ [1.0, 0.5])))).astype(float)
    b = h.ajustar(np.column_stack([np.ones(60000), x]), y)
    assert b[1:] == pytest.approx([1.0, 0.5], abs=0.06)


def test_el_remuestreo_da_cero_entre_modelos_iguales_y_signo_correcto():
    rng = np.random.default_rng(2)
    ev, g = np.r_[np.ones(3000, bool), np.zeros(30000, bool)], rng.integers(0, 10, 33000)
    s = np.where(ev, 1.0, 0.0)
    malo, bueno = s + rng.normal(0, 1, 33000), 2 * s + rng.normal(0, 1, 33000)
    H = {"a": h.histogramas(malo, ev, g, 10), "b": h.histogramas(bueno, ev, g, 10)}
    assert np.all(h.remuestreo(H, "a", "a", 50) == 0)
    assert np.all(h.remuestreo(H, "a", "b", 200) > 0)


def test_emparejado_usa_la_misma_fecha_de_otros_anos():
    anio, md = [2000] * 3 + [2001] * 3 + [2002] * 3, [(1, 1), (1, 2), (1, 3)] * 3
    ev = np.zeros((1, 9), bool)
    ev[0, 1] = True
    libre = np.ones((1, 9), bool)
    libre[0, 4] = False
    assert h.emparejados(ev, libre, anio, md).tolist() == [[0, 0, 1, 1], [0, 0, 7, 0]]


def test_logistica_condicional_ignora_las_diferencias_entre_estratos():
    rng = np.random.default_rng(3)
    n, k = 6000, 6
    x = rng.normal(size=(n, k)) + rng.normal(0, 5, (n, 1))
    p = np.exp(0.7 * (x - x.mean(1, keepdims=True)))
    q = (p / p.sum(1, keepdims=True)).cumsum(1)
    q[:, -1] = 1.0
    y = np.zeros((n, k))
    y[np.arange(n), (rng.random((n, 1)) < q).argmax(1)] = 1
    b = h.logistica_condicional(x.reshape(-1, 1), np.repeat(np.arange(n), k), y.ravel())
    assert b[0] == pytest.approx(0.7, abs=0.05)


def test_desinventar_filtra_region_tipo_y_fecha():
    f = lambda d, m, e, a, me, di: (f"<TR><serial>1</serial><level0>{d}</level0><level1>{m}</level1><evento>{e}</evento><fechano>{a}</fechano>"
                                    f"<fechames>{me}</fechames><fechadia>{di}</fechadia></TR>").encode("latin-1")
    xml = b"".join([f("5", "5001", "Deslizamiento", 2005, 4, 7), f("8", "8001", "Deslizamiento", 2005, 4, 7), f("5", "5001", "Incendio", 2005, 4, 8),
                    f("5", "5001", "Deslizamiento", 2005, 4, 0), f("5", "5001", "Deslizamiento", 2019, 4, 7)])
    assert h.leer_desinventar([xml[:150], xml[150:]]) == {("05001", h.date(2005, 4, 7))}


def test_holm_se_detiene_en_el_primer_fallo():
    assert h.holm({"a": 0.001, "b": 0.02, "c": 0.0005, "d": 0.012}) == {"c": True, "a": True, "d": True, "b": True}
    assert h.holm({"a": 0.001, "b": 0.013, "c": 0.014}) == {"a": True, "b": False, "c": False}
