"""Contraste con arcillas del mundo (#136): funciones puras y cifras publicadas. Sin los datos, que no se versionan."""
import json
import os
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, str(RAIZ / "validacion"))
import arcillas_2026 as a  # noqa: E402


def test_razon_nc_a_mano():
    assert a.razon_nc(100, 100, 100, 0.1) == pytest.approx(1.0)                 # normalmente consolidada: no cambia
    assert a.razon_nc(50, 200, 50, 0.1) == pytest.approx(10.0)                  # no llega a σ'p: Cc/Cr
    # σ'0 = 100, σ'p = 200, Δσ = 300: log10(4) / (0,1·log10(2) + log10(2)) = 2/1,1
    assert a.razon_nc(100, 200, 300, 0.1) == pytest.approx(2 / 1.1)


def test_coherencia_fisica():
    f = {"e0": 1.35, "w_pct": 50.0, "ll_pct": 60.0, "lp_pct": 25.0, "ip_pct": 35.0, "il": 25 / 35}
    assert a.gs_implicito(f) == pytest.approx(2.7) and a.limites_coherentes(f)
    assert not a.limites_coherentes({**f, "il": 0.5}) and not a.limites_coherentes({**f, "ip_pct": 0.0})
    assert a.clase_plasticidad(f) == "H sobre la línea A" and a.clase_plasticidad({**f, "ip_pct": 10.0}).startswith("H bajo")


def test_cifras_publicadas():
    r = json.loads((RAIZ / "validacion" / "arcillas_2026_resultados.json").read_text(encoding="utf-8"))
    assert (r["registros"], r["rechazados_sigma_p_menor"], r["gs_fuera_de_rango"]) == (2138, 101, 125)
    assert r["costo_de_suponer_nc"]["Δσ=50 kPa, Cr/Cc=0.1"]["mediana"] == pytest.approx(8.078)
