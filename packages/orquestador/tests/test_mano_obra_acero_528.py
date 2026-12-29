"""#528 F1: mano de obra del acero en el costo del pórtico (columnas, vigas y kg de traslapo). Preregistro en el issue."""
import math
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import diseno_integral as di
from src import diseno_portico as dp
from src.diseno_portico import ProyectoPortico

MO = di._cant.ManoObraAcero
P_FIG = di._cant.P["ACE_FIG_KG"] * 1.03


def proyecto(**kw):
    base = dict(luces_m=(5.0,), alturas_piso_m=(3.0, 3.0), carga_muerta_kn_m=20.0, carga_viva_kn_m=8.0, capacidad="DMO",
                fuerzas_laterales_kn=(30.0, 60.0))
    base.update(kw)
    return ProyectoPortico(**base)


def kg_m(diam_m, n):
    return math.pi / 4 * diam_m ** 2 * 7850.0 * n


def test_por_defecto_no_hay_mano_obra_de_acero_aparte():
    """El valor por defecto no cambia en F1: activarlo es decisión de Wilmer después del barrido."""
    assert proyecto().mano_obra_acero is None


def test_traslapo_suma_su_mano_obra_a_destajo_calculo_a_mano():
    """#8, f'c 21, fy 420: traslapo clase B = 1,3 · 420/(1,1·√21) · 25,4 mm = 2,7512 m por barra (C.12.15.1).
    8 barras #8 = 8 × 3,9777 kg/m = 31,82 kg/m → 87,54 kg de traslapo. Material: 87,54 × P_FIG; mano de obra a destajo,
    barra longitudinal ≥ 1/2": 87,54 × 1.150 = 100.674 COP."""
    lap_m = 1.3 * 420.0 / (1.1 * math.sqrt(21.0)) * 25.4 / 1000.0
    kg = kg_m(0.0254, 8) * lap_m
    assert kg == pytest.approx(87.54, abs=0.01)
    d = SimpleNamespace(dia="8", n_barras=8)
    con = di.costo_acero_extra_columna(proyecto(mano_obra_acero=MO()), d, 3.0)
    assert con == pytest.approx(kg * P_FIG + kg * 1150.0)
    assert con - di.costo_acero_extra_columna(proyecto(), d, 3.0) == pytest.approx(kg * 1150.0)


def test_sin_traslapos_ni_recargo_la_mano_obra_no_agrega_extra():
    """Sin traslapo no hay kg extra que instalar: la mano de obra del acero de la columna va en su APU, no aquí."""
    p = proyecto(traslapo_columnas=False, mano_obra_acero=MO())
    assert di.costo_acero_extra_columna(p, SimpleNamespace(dia="6", n_barras=8), 3.0) == 0.0


def test_el_recargo_de_barra_grande_no_se_aplica_a_la_mano_obra():
    """El recargo de #9+ es del material (distribuidor mayorista, #460); el destajo se cobra por kg igual."""
    lap_m = 1.3 * 420.0 / (1.1 * math.sqrt(21.0)) * 28.7 / 1000.0
    kg = kg_m(0.0287, 8) * lap_m
    d = SimpleNamespace(dia="9", n_barras=8)
    a = di.costo_acero_extra_columna(proyecto(factor_precio_barra_grande=1.26, mano_obra_acero=MO()), d, 3.0)
    b = di.costo_acero_extra_columna(proyecto(factor_precio_barra_grande=1.26), d, 3.0)
    assert a - b == pytest.approx(kg * 1150.0)


def test_costo_columnas_y_vigas_suben_con_la_mano_obra_y_el_destajo_alto_cuesta_mas():
    o = di.diseno_integral(proyecto(), top=1).optimo
    assert o is not None
    p0, p1, p3 = proyecto(), proyecto(mano_obra_acero=MO()), proyecto(mano_obra_acero=MO(tarifa_longitudinal_cop_kg=1500))
    nx = 2
    c0, c1, c3 = (di.costo_columnas(p, o.columna, nx) for p in (p0, p1, p3))
    assert c0 < c1 < c3
    v0, v1 = dp._costo_nivel(p0, o.viga), dp._costo_nivel(p1, o.viga)
    assert v1 > v0


def test_diseno_integral_reporta_costo_mayor_con_mano_obra():
    a = di.diseno_integral(proyecto(), top=1).optimo
    b = di.diseno_integral(proyecto(mano_obra_acero=MO()), top=1).optimo
    assert a is not None and b is not None
    assert b.costo_directo > a.costo_directo


def test_supuesto_declarado():
    assert any("mano_obra_acero" in s and "#528" in s for s in di.SUPUESTOS)
