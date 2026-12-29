"""#528 F2: ítems de obra en el costo del pórtico (columnas, vigas y kg de traslapo). Preregistro en el issue."""
import math
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import diseno_integral as di
from src import diseno_portico as dp
from src.diseno_portico import ProyectoPortico

IO = di._cant.ItemsObra


def proyecto(**kw):
    base = dict(luces_m=(5.0,), alturas_piso_m=(3.0, 3.0), carga_muerta_kn_m=20.0, carga_viva_kn_m=8.0, capacidad="DMO",
                fuerzas_laterales_kn=(30.0, 60.0))
    base.update(kw)
    return ProyectoPortico(**base)


def test_por_defecto_no_hay_items():
    assert proyecto().items_obra is None


def test_traslapo_usa_precio_y_desperdicio_del_item():
    """8 #8: 31,82 kg/m × 2,7512 m = 87,54 kg de traslapo. Con ítems: 87,54 × 1,07 × 4.765 (vs × 1,03 sin ítems)."""
    lap_m = 1.3 * 420.0 / (1.1 * math.sqrt(21.0)) * 25.4 / 1000.0
    kg = math.pi / 4 * 0.0254 ** 2 * 7850.0 * 8 * lap_m
    d = SimpleNamespace(dia="8", n_barras=8)
    con = di.costo_acero_extra_columna(proyecto(items_obra=IO()), d, 3.0)
    assert con == pytest.approx(kg * di._cant.P["ACE_FIG_KG"] * 1.07)
    con_precio = di.costo_acero_extra_columna(proyecto(items_obra=IO(precio_acero_cop_kg=4200)), d, 3.0)
    assert con_precio == pytest.approx(kg * 4200 * 1.07)


def test_costos_cambian_con_items():
    o = di.diseno_integral(proyecto(), top=1).optimo
    assert o is not None
    p0, p1 = proyecto(), proyecto(items_obra=IO())
    assert di.costo_columnas(p0, o.columna, 2) != di.costo_columnas(p1, o.columna, 2)
    assert dp._costo_nivel(p0, o.viga) != dp._costo_nivel(p1, o.viga)


def test_diseno_integral_corre_con_items_y_mano_obra_acero():
    o = di.diseno_integral(proyecto(items_obra=IO(), mano_obra_acero=di._cant.ManoObraAcero()), top=1).optimo
    assert o is not None and o.costo_directo > 0


def test_supuesto_declarado():
    assert any("items_obra" in s and "#528" in s for s in di.SUPUESTOS)
