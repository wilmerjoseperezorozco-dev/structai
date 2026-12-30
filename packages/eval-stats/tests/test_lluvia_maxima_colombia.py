"""Pruebas del resumen de lluvia, la validación ciega y los criterios congelados de la lluvia máxima en Colombia."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "hidro"))

import lluvia_maxima_colombia as lm  # noqa: E402

ANIOS = range(1991, 2003)


def serie():
    f = [f"{d:02d}/{m:02d}/{a}" for a in ANIOS for m in range(1, 13) for d in range(1, 29)]
    p = np.ones(len(f))
    p[::336] = 50.0                                    # un aguacero cada año (336 días por año)
    return f, p


def test_resumir_lluvia():
    f, p = serie()
    media, maxima = lm.resumir_lluvia(f, p)
    assert maxima == pytest.approx(50) and media == pytest.approx(365.25 * (335 + 50) / 336)
    p[:20] = np.nan                                    # 1991 queda con 316 días y se descarta
    assert lm.resumir_lluvia(f, p)[1] == pytest.approx(50)
    assert lm.resumir_lluvia(f[: 336 * 9], p[: 336 * 9]) is None


def test_leer_lluvia_no_mira_el_caudal(tmp_path):
    r = tmp_path / "Hydromet_data_1.txt"
    r.write_text("Date\tPrecipitation\tET\tTmin\tTmax\tFlow\n01/01/2000\t3.5\t1\t1\t1\tno-numero\n02/01/2000\tNA\t1\t1\t1\t\n", encoding="utf-8")
    f, p = lm.leer_lluvia(r)
    assert f == ["01/01/2000", "02/01/2000"] and p[0] == 3.5 and np.isnan(p[1])


def datos(n=240, semilla=5):
    rng = np.random.default_rng(semilla)
    d = {"lat": rng.uniform(0, 10, n), "lon": rng.uniform(-78, -70, n), "rio": np.array([""] * n), "area": np.exp(rng.normal(6, 1, n)), "region": np.array(["Andina"] * n)}
    u, v = rng.normal(size=(2, n))
    return d | {"media": np.exp(7.5 + 0.4 * u), "maxima": np.exp(4 + 0.3 * u + 0.3 * v)}, rng


def test_reconoce_la_lluvia_que_manda():
    d, rng = datos()
    a = np.log(d["area"])
    por_maxima = lm.analizar(d, 0.65 * a + 2 * np.log(d["maxima"]) + 0.4 * rng.normal(size=len(a)))
    por_media = lm.analizar(d, 0.65 * a + 2 * np.log(d["media"]) + 0.4 * rng.normal(size=len(a)))
    assert lm.veredictos(por_maxima) == {"H1": "CONFIRMADA", "H2": "CONFIRMADA", "H3": "CONFIRMADA"}
    assert lm.veredictos(por_media)["H1"] == "EN_CONTRA" and lm.veredictos(por_media)["H3"] == "NO_CONFIRMADA"


def test_el_error_es_ciego():
    d, _ = datos(60)
    _, entrena = lm.ic.particion(d)
    y = np.log(d["area"])
    e = lm.errores(d, y, entrena)["media"]
    y2 = y.copy()
    y2[7] += 5                                         # cambiar una estación mueve su propio error justo en 5: nunca se vio a sí misma
    assert lm.errores(d, y2, entrena)["media"][7] - e[7] == pytest.approx(5)


def test_criterios():
    c = lambda lo, hi, g: {"ic95": [lo, hi], "error_cuadratico_quitado": g}  # noqa: E731
    p = {"n": 260, "maxima_menos_media": c(-0.2, -0.01, 0.03), "ambas_menos_media": c(-0.2, 0.01, 0.2)}
    assert lm.veredictos(p) == {"H1": "CONFIRMADA", "H2": "NO_CONCLUYENTE", "H3": "NO_CONFIRMADA"}     # gana, pero muy poco
    assert set(lm.veredictos(p | {"n": 150}).values()) == {"NO_EVALUABLE"}
