"""Un percentil que no se calculó no es un percentil igual a cero (#973)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import get_apu  # noqa: E402
from src.contrato_api import resultados_con_contrato  # noqa: E402
from src.engine import MotorAPU  # noqa: E402
from src.models import MaterialItem, UnidadMedida  # noqa: E402


def _apu(precio=1000.0, **kw):
    mat = MaterialItem(codigo="m", descripcion="material", unidad=UnidadMedida.M3, cantidad=1.0, precio_unit=precio)
    return MotorAPU().calcular_apu("x", "actividad x", UnidadMedida.M3, [mat], [], [], **kw)


def test_sin_simular_la_banda_es_null_y_se_dice():
    r = _apu(run_montecarlo=False)
    assert (r.pu_mean, r.pu_std, r.pu_p05, r.pu_p95) == (None,) * 4 and r.precio_unitario > 0
    s = resultados_con_contrato(r, 1.0)["precio_unitario"]
    assert s.valor["p05_cop"] is None and s.valor["p95_cop"] is None
    assert "Monte Carlo" not in s.ecuacion and any("no se calculó" in x for x in s.supuestos)


def test_simulado_da_banda():
    r = _apu()
    s = resultados_con_contrato(r, 1.0)["precio_unitario"]
    assert 0 < s.valor["p05_cop"] < s.valor["p95_cop"] and "Monte Carlo" in s.ecuacion


def test_costo_nulo_es_un_cero_calculado():
    r = _apu(precio=0.0)
    assert (r.precio_unitario, r.pu_p05, r.pu_p95) == (0.0, 0.0, 0.0)


def test_el_capitulo_dice_que_actividades_no_se_simularon():
    a, b = _apu(), _apu(run_montecarlo=False)
    c = MotorAPU().calcular_capitulo("c", "cap", [{"apu": a, "cantidad": 1.0, "actividad": "a"}, {"apu": b, "cantidad": 2.0, "actividad": "b"}])
    assert c["actividades_sin_simular"] == ["b"]
    assert c["items"][1]["incertidumbre_pct"] is None and c["items"][0]["incertidumbre_pct"] > 0
    assert c["subtotal_mc_mean"] == pytest.approx(a.pu_mean + 2 * b.precio_unitario, abs=0.05)


def test_el_catalogo_sigue_trayendo_banda():
    assert get_apu("C.COL.40X30").pu_p95 > 0
