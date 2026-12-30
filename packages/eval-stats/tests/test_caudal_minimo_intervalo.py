"""Pruebas del preregistro del caudal mínimo: Q95, límites, criterios y constantes reproducibles."""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts" / "hidro"))

import caudal_minimo as cm  # noqa: E402


def serie(anios, valor=lambda i: 10.0, dias=360):
    f = [f"{1990 + a}-{d // 30 + 1:02d}-{d % 30 + 1:02d}" for a in range(anios) for d in range(dias)]
    return f, [valor(i % dias) for i in range(len(f))]


def test_q95_exige_diez_anios_completos():
    assert cm.q95_diario(*serie(9)) is None
    assert cm.q95_diario(*serie(12, dias=320)) is None
    assert cm.q95_diario(*serie(10)) == (10.0, 10.0)
    q, _ = cm.q95_diario(*serie(10, lambda i: 1.0 if i < 30 else 10.0))     # 30 de 360 días secos: 8,3 %
    assert q == 1.0


def test_q95_descarta_negativos_y_promedia_repetidos():
    f, v = serie(10)
    assert cm.q95_diario([*f, f[0], "1990-01-02"], [*v, 10.0, -5.0]) == (10.0, 10.0)


def test_un_rio_seco_cuenta_como_falla():
    k = {"coeficientes": [0.0, 1.0, 0.0, 0.0], "limites": {"seco": [-1.0, 1.0], "humedo": [-1.0, 1.0]}}
    k0 = {**k, "coeficientes": [0.5, 1.0, 0.0]}
    n = 60
    d = {"lat": np.linspace(1, 9, n), "lon": np.full(n, -75.0), "region": np.array(["Andina"] * n), "A": np.full(n, 100.0), "P": np.linspace(1000, 2000, n), "D": np.linspace(30, 90, n), "q": np.full(n, 100.0)}
    R = cm.evaluar(k, k0, d)
    assert R["total"]["cobertura"] == 1 and R["veredictos"]["H1"] == "NO_CONFIRMADA"      # cubrir de más tampoco pasa
    assert R["veredictos"]["H3"] == "CONFIRMADA"
    d["q"][:6] = 0
    R = cm.evaluar(k, k0, d)
    assert R["secos_del_todo"] == 6 and R["total"]["cobertura"] == pytest.approx(0.9) and R["veredictos"]["H1"] == "CONFIRMADA"
    assert R["veredictos"]["H2"] == "CONFIRMADA"                                           # tercios de 20: menos de 30, no deciden


def test_constantes_se_reproducen_con_la_tabla_versionada():
    k, cal = json.loads(cm.FIJAS.read_text(encoding="utf-8")), cm.arreglos(cm.leer(cm.TABLA))
    r = cm.calibrar(cal)
    assert r["coeficientes"] == pytest.approx(k["seca"]["coeficientes"], rel=1e-9)
    for c in ("seco", "humedo"):
        assert r["limites"][c] == pytest.approx(k["seca"]["limites"][c], rel=1e-9)
    assert math.exp(r["limites"]["seco"][1]) > math.exp(r["limites"]["humedo"][1])
