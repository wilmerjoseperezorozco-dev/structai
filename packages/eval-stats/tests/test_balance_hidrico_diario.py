"""Pruebas del balance diario, la llave de las cuencas de comprobación y las hipótesis de humedad previa y terreno."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "hidro"))

import balance_diario as bd  # noqa: E402
import balance_hipotesis as bh  # noqa: E402


def test_el_agua_no_se_pierde():
    rng = np.random.default_rng(1)
    P, E = rng.gamma(0.4, 15, (3, 900)), np.full((3, 900), 4.0)
    D, Q = bd.balance(P, E)
    S = 100 - D
    evapora = np.empty_like(P)
    antes = np.full(3, 50.0)
    for t in range(900):
        x = antes + P[:, t]
        evapora[:, t] = np.minimum(4 * np.minimum(x / 100, 1), x)
        antes = S[:, t]
    guardada = np.zeros(3)                               # agua subterránea reconstruida con lo que rebosa menos lo que sale
    antes = np.full(3, 50.0)
    for t in range(900):
        guardada += antes + P[:, t] - evapora[:, t] - S[:, t] - Q[:, t]
        antes = S[:, t]
    assert (D >= 0).all() and (D <= 100).all() and (Q >= 0).all()
    assert P.sum(1) + 50 == pytest.approx(evapora.sum(1) + Q.sum(1) + S[:, -1] + guardada)
    assert guardada == pytest.approx(Q[:, -1] * 59)      # sale 1/60 por día


def test_sin_lluvia_el_suelo_se_seca():
    D, Q = bd.balance(np.zeros((1, 400)), np.full((1, 400), 5.0))
    assert (np.diff(D[0]) >= 0).all() and D[0, -1] > 99 and Q.sum() == 0


def test_la_llave_oculta_el_caudal(tmp_path):
    r = tmp_path / "Hydromet_data_1.txt"
    r.write_text("Date\tP\tE\tTn\tTx\tQ\n01/01/1981\t3\t4\t10\t20\t7.5\n03/01/1981\t1\t4\t10\t20\t8\n", encoding="utf-8")
    a, b = bd.leer_serie(r, False), bd.leer_serie(r, True)
    assert np.isnan(a[4]).all() and a[0, 0] == 3 and np.isnan(a[0, 1])
    assert b[4, 0] == 7.5 and b[4, 2] == 8


def test_mitades_no_parten_un_bloque():
    rng = np.random.default_rng(2)
    b, m = bd.mitades(rng.uniform(0, 10, 300), rng.uniform(-78, -70, 300))
    assert all(len(set(m[b == k])) == 1 for k in set(b)) and 0.35 < m.mean() < 0.65


def test_indice_previo_no_ve_el_dia():
    P = np.zeros((1, 5))
    P[0, 2] = 10
    assert bd.indice_previo(P)[0] == pytest.approx([0, 0, 0, 9, 8.1])


def test_aguaceros_separados():
    x = np.zeros(60)
    x[[10, 13, 30, 45]] = 50, 40, 30, 20
    assert bd.aguaceros(x, np.ones(60, bool), 3) == [10, 30, 45]


def test_minimos():
    Q = np.full((1, bd.N_DIAS), 10.0)
    Q[0, bd.MES == 1] = 2.0
    q95, q7 = bd.minimos(Q, np.ones(Q.shape, bool))[0]
    assert q95 == 2 and q7 == pytest.approx(2)


def test_error_por_cuenca_recupera_la_pendiente():
    rng = np.random.default_rng(3)
    g = np.repeat(np.arange(20), 50)
    x = rng.normal(size=1000)
    y = 0.7 * x + rng.normal(size=20)[g] * 5 + 0.1 * rng.normal(size=1000)
    entrena = ~np.eye(20, dtype=bool)
    assert np.nanmean(bd.error_por_cuenca([x], y, g, entrena)) == pytest.approx(0.01, rel=0.2)
    assert bd.coeficientes([x], y, g)[0] == pytest.approx(0.7, abs=0.02)


def test_holm_y_veredictos():
    assert bh.holm({"a": 0.01, "b": 0.02, "c": 0.5}) == {"a": True, "b": True, "c": False}
    assert bh.holm({"a": 0.02, "b": 0.02, "c": 0.5}) == {"a": False, "b": False, "c": False}
    R = {"H1": {"ic95": [0.1, 0.2]}, "H2": {"ic95": [-0.1, 0.2]}, "H3": {"ic95": [-0.3, -0.1]}, "H4": {"ic95": [0.1, 0.2]}} | {h: {"p": 0.001} for h in bh.RELACIONES}
    v = bh.veredictos(R)
    assert (v["H1"], v["H2"], v["H3"], v["H5a"]) == ("CONFIRMADA", "NO_CONCLUYENTE", "EN_CONTRA", "CONFIRMADA")


def test_relacion_sembrada():
    rng = np.random.default_rng(4)
    n = 200
    z = {"ln_area": rng.normal(size=n), "ln_lluvia": rng.normal(size=n), "ln_seco": rng.normal(size=n), "lat": rng.uniform(0, 10, n), "lon": rng.uniform(-78, -70, n)}
    z["bloque"] = np.array([f"{int(a)}_{int(np.floor(o))}" for a, o in zip(z["lat"], z["lon"])])
    z["nombres"] = [v for _, v, _ in bh.RELACIONES.values()]
    z["terreno"] = rng.uniform(size=(n, len(z["nombres"])))
    z["minimo"] = z["ln_area"] - 3 * z["terreno"][:, 0] + 0.3 * rng.normal(size=n)      # solo H5a es cierta
    z["sensibilidad"] = rng.normal(size=n)
    R = bh.relaciones(z, np.ones(n, bool), 400)
    assert R["H5a"]["r"] < -0.7 and R["H5a"]["p"] < 0.01 and R["H5d"]["p"] > 0.01
