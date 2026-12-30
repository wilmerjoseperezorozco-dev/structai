"""Pruebas de las piezas de Brasil y Estados Unidos: colocación triple, zonas, cambio de signo y criterios congelados."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "hidro"))

import brasil_confiabilidad as bc  # noqa: E402
import eeuu_bajar_picos as ep  # noqa: E402
import lluvia_clave as lc  # noqa: E402


def test_colocacion_recupera_la_confiabilidad():
    rng = np.random.default_rng(1)
    v = rng.normal(size=60_000)
    lam = (0.9, 0.7, 0.5, 0.8)
    assert bc.colocacion([v + rng.normal(0, np.sqrt(1 / x - 1), len(v)) for x in lam]) == pytest.approx(lam, abs=0.02)


def test_zonas_son_tres_tercios_a_lo_largo_del_eje():
    lat = np.linspace(-30, 0, 30)
    z = bc.zonas(lat, np.full(30, -50.0))
    assert sorted(np.bincount(z)) == [10, 10, 10]
    assert len(set(z[:10])) == len(set(z[10:20])) == len(set(z[20:])) == 1


def test_cambio_de_signo():
    rng, z = np.random.default_rng(2), np.repeat([0, 1, 2], 50)
    a, x, e = rng.normal(size=(3, 150))
    assert bc.cambia_de_signo(a, x, a + np.array([1.0, 0.0, -1.0])[z] * x + 0.5 * e, z)
    assert not bc.cambia_de_signo(a, x, a + x + 0.5 * e, z)
    falsos = [bc.cambia_de_signo(*(lambda q: (q[0], q[1], q[0] + q[2]))(rng.normal(size=(3, 150))), z) for _ in range(400)]
    assert np.mean(falsos) < 0.08


def test_r2_previsto():
    a = np.random.default_rng(3).normal(size=500)
    assert bc.r2_previsto(a * 2, a) == pytest.approx(0, abs=1e-12)       # lluvia que depende solo del área
    ref = np.random.default_rng(4).normal(size=500)
    s2 = (bc.cc.residuo(ref, a) ** 2).mean()
    assert bc.r2_previsto(ref, a) == pytest.approx(1 / (1 + (bc.SIGMA_COL / bc.BETA_COL) ** 2 / s2))


def _p(previa=-0.01, lejos=-0.01, estable=-0.01, desvio=0.02):
    v = lambda s: {"ic95": [-1.0, s]}  # noqa: E731
    return {n: {"versiones": {}, "desvio_medio_formula": desvio, "desvio_medio_constante": 0.05, "previa_menos": {r: v(previa) for r in bc.RIVALES}, "lejanas_menos_barajadas": v(lejos),
                "estable_menos": {"siempre": v(estable)}} for n in bc.TAMANOS}


def test_criterios_congelados():
    assert set(bc.veredictos(_p(), 0.2, 0.25).values()) == {"CONFIRMADA"}
    assert bc.veredictos(_p(previa=0.005), 0.2, 0.25)["H2"] == "NO_CONFIRMADA"      # no pierde, pero tampoco gana a «siempre»
    assert bc.veredictos(_p(), 0.08, 0.25)["H3"] == "NO_CONFIRMADA"
    assert bc.veredictos(_p(lejos=0.01, estable=0.01, desvio=0.055), 0.2, 0.2) == {"H1": "NO_CONFIRMADA", "H2": "CONFIRMADA", "H3": "CONFIRMADA", "H4": "NO_CONFIRMADA", "H5": "NO_CONFIRMADA"}


def test_codigos_de_los_picos():
    assert ep.codigo(["REGULATED"]) == "6" and ep.codigo(["DAMFAILURE", "ESTIMATED"]) == "3"
    assert ep.codigo(["UNKNOWNREGULATION"]) == "" and ep.codigo(None) == ""


def test_lluvias_candidatas():
    dias = [f"2001{m:02d}{d:02d}" for m in range(1, 13) for d in range(1, 29)]
    p = np.ones((2, len(dias)))
    p[0, 10] = 50                                                                    # un aguacero en enero
    v = {k: np.exp(x) - 0.05 for k, x in lc.candidatas(p, dias).items()}
    assert v["maximo_diario_anual"] == pytest.approx([50, 1]) and v["mes_mas_lluvioso"][0] == pytest.approx(v["mes_01"][0]) and v["mes_02"] == pytest.approx([1, 1])
