"""#733: «no se encontró a tiempo» no es lo mismo que «no existe»."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import curva, resolver, sensibilidad
from src.schemas import GrupoVivienda


def _grupos():
    return [GrupoVivienda(id=f"g{k}", zona=f"z{k}", viviendas=n, riesgo_base=1.0, ocupantes_por_vivienda=1,
                          opciones=[dict(nombre="reforzar", costo_por_vivienda=c, riesgo_residual=r)])
            for k, (n, c, r) in enumerate([(2, 4, 0.1), (4, 4, 0.5), (4, 5, 0.1)])]


def test_la_heuristica_no_declara_inviable_lo_que_el_exacto_resuelve():
    g = _grupos()
    assert resolver(g, 32, 0.3).costo_total == pytest.approx(30)
    ultimo = curva(g, 32, 0.3, 3, exacto=False)[-1]
    assert ultimo["presupuesto"] == 32 and ultimo["estado"] == "no_determinado"
    assert curva(g, 32, 0.3, 3)[-1]["estado"] == "factible"


def test_lo_imposible_si_se_declara_inviable():
    g = _grupos()
    assert curva(g, 1, 0.3, 3)[-1]["estado"] == "inviable"
    base = resolver(g, 32, 0.3)
    assert {e["estado"] for e in sensibilidad(g, 32, 0.3, base).values()} <= {"factible", "inviable"}
