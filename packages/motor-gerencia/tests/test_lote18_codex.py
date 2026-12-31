"""Lote 18 (#446, #773: regresión con x grande y cortes acumulados)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import src as g  # noqa: E402
from src.schemas import ProjectInput  # noqa: E402


@pytest.mark.parametrize("x0", [0, 1e6, 1e9, 1e12])
def test_la_pendiente_no_depende_del_origen_de_x(x0):
    m, b, r2 = g.linear_regression([x0 + i for i in range(5)], [3 * i + 1 for i in range(5)])
    assert m == pytest.approx(3) and r2 == pytest.approx(1) and m * x0 + b == pytest.approx(1, abs=1e-2)


def test_x_constante_no_tiene_pendiente():
    with pytest.raises(ValueError, match="no se puede identificar"):
        g.linear_regression([2, 2, 2], [1, 2, 3])


def _p(*cortes):
    return ProjectInput(id="A", name="Obra", bac=100, snapshots=[dict(period=p, pv=pv, ev=ev, ac=ac, quality_pct=95, resources_planned=1,
                                                                      resources_actual=1) for p, pv, ev, ac in cortes])


@pytest.mark.parametrize("corte,campo", [((9, 20, 20), "PV"), ((20, 9, 20), "EV"), ((20, 20, 9), "AC")])
def test_un_acumulado_no_baja(corte, campo):
    with pytest.raises(ValueError, match=campo + " baja"):
        _p(("Ene", 10, 10, 10), ("Feb", *corte))
    assert _p(("Ene", 10, 10, 10), ("Feb", 10, 10, 10))


@pytest.mark.parametrize("a,b,texto", [("2026-02-28", "2026-02-31", "calendario"), ("2026-12-31", "2026-12", "mezclan"), ("2026-12", "2026-12-31", "mezclan")])
def test_periodos_imposibles_o_mezclados(a, b, texto):
    with pytest.raises(ValueError, match=texto):
        _p((a, 10, 10, 10), (b, 20, 20, 20))


def test_periodos_validos():
    assert _p(("2028-02-29", 1, 1, 1), ("2028-03-01", 2, 2, 2)) and _p(("Ene", 1, 1, 1), ("Feb", 2, 2, 2))
