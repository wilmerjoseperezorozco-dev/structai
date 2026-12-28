"""#688 (rendimiento 0 = trabajo gratis) y #776 (porcentaje de accesorios aplicado dos veces)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import math

import pytest

from src.catalogue import apu_tuberia_pvc_2in, apu_tuberia_sanitaria_4in
from src.models import CategoriaObrero, EquipoItem, ManoObraItem, MaterialItem, UnidadMedida


@pytest.mark.parametrize("rend", [0.0, -1.0, math.nan, math.inf])
def test_rendimiento_invalido_se_rechaza(rend):
    with pytest.raises(ValueError, match="rendimiento"):
        ManoObraItem(CategoriaObrero.OFICIAL, 1.0, rend, 100_000.0)
    with pytest.raises(ValueError, match="rendimiento"):
        EquipoItem("E", "e", UnidadMedida.HR, 1.0, rend, 1000.0)


@pytest.mark.parametrize("campo", ["cantidad", "precio_unit", "desperdicio"])
def test_material_negativo_se_rechaza(campo):
    with pytest.raises(ValueError, match=campo):
        MaterialItem(**{**dict(codigo="M", descripcion="m", unidad=UnidadMedida.M3, cantidad=1.0, precio_unit=1.0), campo: -0.1})


def test_accesorios_son_el_porcentaje_declarado_del_tubo():
    tubo, acc = 9_520 * 1.03, 9_520 * 0.15 * 1.05
    assert apu_tuberia_pvc_2in().costo_materiales == pytest.approx(tubo + acc + 0.005 * 31_360 * 1.05, abs=0.01)
    tubo, acc = 17_024 * 1.03, 17_024 * 0.12 * 1.05
    assert apu_tuberia_sanitaria_4in().costo_materiales == pytest.approx(tubo + acc + 0.05 * 24_640 * 1.05, abs=0.01)
