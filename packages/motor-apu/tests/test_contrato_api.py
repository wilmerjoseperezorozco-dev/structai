"""Contrato uniforme de motor-apu (#357): campo `resultados` de /apu/calculate."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import get_apu  # noqa: E402
from src.contrato_api import resultados_con_contrato  # noqa: E402


def test_costo_directo_y_pu_con_contrato():
    r = get_apu("C.COL.40X30")
    out = resultados_con_contrato(r, 2.0)
    assert set(out) == {"costo_directo", "precio_unitario"}
    cd = out["costo_directo"].valor
    assert cd["total_cop"] == pytest.approx(round(r.costo_directo * 2, 2))
    assert cd["materiales_cop"] + cd["mano_obra_cop"] + cd["equipo_cop"] == pytest.approx(cd["total_cop"], abs=0.05)
    pu = out["precio_unitario"].valor
    assert pu["p05_cop"] <= pu["pu_cop"] * 1.2 and pu["p05_cop"] <= pu["p95_cop"]
    assert "COP/" in out["precio_unitario"].unidad_si
    assert any("Barranquilla" in a for a in out["costo_directo"].advertencias)
    assert out["precio_unitario"].aviso_responsabilidad_profesional
