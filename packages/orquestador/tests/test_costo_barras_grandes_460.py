"""#460 F4: recargo de las barras #9+ y traslapos de columna en el costo del pórtico. Preregistro en el issue."""
import math
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import diseno_integral as di
from src.diseno_portico import ProyectoPortico

P_FIG = di._cant.P["ACE_FIG_KG"] * 1.03


def proyecto(**kw):
    base = dict(luces_m=(5.0,), alturas_piso_m=(3.0, 3.0), carga_muerta_kn_m=20.0, carga_viva_kn_m=8.0, capacidad="DMO",
                fuerzas_laterales_kn=(30.0, 60.0))
    base.update(kw)
    return ProyectoPortico(**base)


def kg_m(dia, n):
    d = {"8": 0.02540, "9": 0.0287}[dia]
    return math.pi / 4 * d ** 2 * 7850.0 * n


def test_traslapos_activos_por_defecto_decision_de_wilmer():
    """Cambio declarado (2026-12-04): el costo de la obra incluye los traslapos de columna por defecto."""
    assert ProyectoPortico(luces_m=(5.0,), alturas_piso_m=(3.0,), carga_muerta_kn_m=20.0, carga_viva_kn_m=8.0,
                           capacidad="DMO").traslapo_columnas is True


def test_sin_traslapos_ni_recargo_no_cambia_nada():
    for dia in ("6", "9", "11"):
        assert di.costo_acero_extra_columna(proyecto(traslapo_columnas=False), SimpleNamespace(dia=dia, n_barras=8), 3.0) == 0.0


def test_recargo_solo_desde_la_barra_9():
    p = proyecto(factor_precio_barra_grande=1.26, traslapo_columnas=False)
    assert di.costo_acero_extra_columna(p, SimpleNamespace(dia="8", n_barras=8), 3.0) == 0.0
    esperado = 0.26 * kg_m("9", 8) * 3.0 * P_FIG
    assert di.costo_acero_extra_columna(p, SimpleNamespace(dia="9", n_barras=8), 3.0) == pytest.approx(esperado)


def test_traslapo_clase_b_c_12_15_1_calculo_a_mano():
    """#8, f'c 21 (calidad 3000), fy 420: ld = 420/(1,1·√21)·25,4 = 2116,3 mm (C.12.2.2, #7 y mayores, otros casos);
    clase B = 1,3·ld = 2751,2 mm (C.12.15.1). Un traslapo por barra y por piso."""
    lap_m = 1.3 * 420.0 / (1.1 * math.sqrt(21.0)) * 25.4 / 1000.0
    assert lap_m == pytest.approx(2.7512, abs=1e-3)
    p = proyecto(traslapo_columnas=True)
    assert di.costo_acero_extra_columna(p, SimpleNamespace(dia="8", n_barras=8), 3.0) == pytest.approx(kg_m("8", 8) * lap_m * P_FIG)


def test_traslapo_de_barra_grande_lleva_el_recargo():
    p = proyecto(traslapo_columnas=True, factor_precio_barra_grande=1.26)
    lap_m = 1.3 * 420.0 / (1.1 * math.sqrt(21.0)) * 28.7 / 1000.0
    esperado = (0.26 * 3.0 + 1.26 * lap_m) * kg_m("9", 8) * P_FIG
    assert di.costo_acero_extra_columna(p, SimpleNamespace(dia="9", n_barras=8), 3.0) == pytest.approx(esperado)


def test_factor_no_positivo_se_rechaza():
    with pytest.raises(ValueError):
        di.costo_acero_extra_columna(proyecto(factor_precio_barra_grande=0.0), SimpleNamespace(dia="9", n_barras=8), 3.0)


def test_costo_columnas_suma_el_extra_en_cada_entrepiso():
    d = SimpleNamespace(h=400.0, n_barras=8, dia="8", estribo="3", n_estribos=20)
    base = di.costo_columnas(proyecto(traslapo_columnas=False), d, 2)
    con = di.costo_columnas(proyecto(traslapo_columnas=True), d, 2)
    lap_m = 1.3 * 420.0 / (1.1 * math.sqrt(21.0)) * 25.4 / 1000.0
    assert con - base == pytest.approx(2 * 2 * kg_m("8", 8) * lap_m * P_FIG)
