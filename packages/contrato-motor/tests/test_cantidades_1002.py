import pytest
from pydantic import ValidationError

from contrato_motor.memoria_calculo import Cantidades

BASE = dict(concreto_m3=10.0, acero_kg=900.0, encofrado_m2=80.0, costo_cop=1e7, co2_kg=3000.0, area_construida_m2=100.0, fuente_precios="prueba")


@pytest.mark.parametrize("campo, valor", [("area_construida_m2", 0.0), ("area_construida_m2", -1.0), ("acero_kg", -1.0),
                                          ("costo_cop", float("nan")), ("co2_kg", float("inf"))])
def test_cantidades_no_fisicas_se_rechazan(campo, valor):
    assert Cantidades(**BASE).por_m2["acero_kg_m2"] == 9.0
    with pytest.raises(ValidationError):
        Cantidades(**{**BASE, campo: valor})
