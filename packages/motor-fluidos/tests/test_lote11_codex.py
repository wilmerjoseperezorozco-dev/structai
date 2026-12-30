"""Lote 11 de la auditoría (#1242): el balance avisa cuando la presión es tan baja que el agua puede hervir."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from motor_fluidos import SolicitudEnergia, energia_contrato  # noqa: E402

RHO, G = 998.2, 9.80665


@pytest.mark.parametrize("p2,avisa", [(500, True), (2000, True), (50_000, False)])
def test_presion_cercana_a_la_de_vapor(p2, avisa):
    r = energia_contrato(SolicitudEnergia(
        propiedades=dict(densidad_kg_m3=RHO, viscosidad_dinamica_pa_s=0.001, fuente_propiedades="agua a 20 °C"),
        continuidad=dict(caudal_m3_s=0.01, area_1_m2=0.01, area_2_m2=0.01), presion_1_pa_abs=101325, elevacion_1_m=0,
        elevacion_2_m=(101325 - p2) / (RHO * G), perdida_carga_m=0))
    assert r.valor.presion_2_pa_abs == pytest.approx(p2)
    assert any("cavitación" in a for a in r.advertencias) is avisa
