import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts", "memorias_sinteticas"))
import comparar_corpus_307 as c  # noqa: E402


def _f(estado="ok", costo=100.0, b=300, **k):
    return {**{e: "1" for e in c.ENTRADAS}, "estado": estado, "b_viga_mm": str(b), **{m: str(costo) for m in c.MEDIDAS}, **k}


def test_pares_y_estados():
    r = c.comparar({"0": _f(), "1": _f(), "2": _f("sin_solucion")}, {"0": _f(costo=110.0, b=350), "1": _f("sin_solucion"), "2": _f()})
    assert r["estados"] == {"ok -> ok": 1, "ok -> sin_solucion": 1, "sin_solucion -> ok": 1}
    assert r["todos"]["n"] == 1 and r["todos"]["misma_seccion"] == 0
    assert r["todos"]["y_costo_cop_m2"]["mediana_pct"] == pytest.approx(10.0)


def test_rechaza_casos_distintos():
    with pytest.raises(ValueError):
        c.comparar({"0": _f()}, {"1": _f()})
    with pytest.raises(ValueError):
        c.comparar({"0": _f()}, {"0": _f(aa="0.3")})
