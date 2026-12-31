"""Lote 17 (#773): un proyecto repetido no suma dos veces en la cartera."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import src as g  # noqa: E402


def test_proyecto_repetido():
    p = dict(id="A", name="Obra", bac=100, snapshots=[dict(period="Ene", pv=10, ev=10, ac=10, quality_pct=95, resources_planned=1, resources_actual=1)])
    assert g.PortfolioRequest(projects=[p, {**p, "id": "B"}])
    with pytest.raises(ValueError, match="repetidos"):
        g.PortfolioRequest(projects=[p, p])
