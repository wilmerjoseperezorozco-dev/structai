"""#889 (umbral inalcanzable con pocos períodos), #887 y #915 (dominio de los montos EVM)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import math

import pytest
from pydantic import ValidationError

from src import ProjectSeriesRequest, SnapshotInput, calcular_correlacion, detectar_anomalias
from src.ml_engine import z_maximo_posible

BASE = dict(period="Ene", pv=100.0, ev=90.0, ac=95.0, quality_pct=90.0, resources_planned=10.0, resources_actual=10.0)


def _req(evs):
    return ProjectSeriesRequest(project=dict(id="p", name="p", bac=1000.0,
                                             snapshots=[dict(BASE, period=f"P{i}", ev=e, ac=100.0) for i, e in enumerate(evs)]))


def test_tres_periodos_no_afirman_ausencia_de_anomalias():
    r = detectar_anomalias(_req([100.0, 100.0, 1000.0]))
    assert r["indices_anomalos"] == [] and r["evaluable"] is False and "NO significa" in r["nota"]


def test_con_seis_periodos_el_umbral_se_alcanza():
    assert z_maximo_posible(5) < 2.0 < z_maximo_posible(6) == pytest.approx(5 / math.sqrt(6))
    r = detectar_anomalias(_req([100.0] * 5 + [1000.0]))
    assert r["evaluable"] and r["indices_anomalos"] == [5] and r["nota"] is None


def test_serie_constante_no_es_correlacion_cero():
    m = calcular_correlacion(_req([90.0, 95.0, 99.0]))
    assert m["cpi"]["qpi"] is None and m["qpi"]["qpi"] is None and m["cpi"]["cpi"] == 1.0


@pytest.mark.parametrize("campo", ["pv", "ev", "ac", "resources_planned", "resources_actual", "incidents"])
def test_montos_negativos_se_rechazan(campo):
    with pytest.raises(ValidationError):
        SnapshotInput(**{**BASE, campo: -1})
