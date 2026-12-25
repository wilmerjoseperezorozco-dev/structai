"""Sensibilidad (#701): la coincidencia cuenta cada vivienda una vez y no premia ni diluye las reasignaciones."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.optimizacion import Asignacion, Solucion, coincidencia  # noqa: E402
from src.schemas import GrupoVivienda  # noqa: E402


def _g(id="g", n=100):
    return GrupoVivienda(id=id, zona="Z", viviendas=n, riesgo_base=0.5,
                         opciones=[{"nombre": o, "costo_por_vivienda": 1e6, "riesgo_residual": 0.1} for o in "AB"],
                         obras_grupo=[{"nombre": "muro", "costo_total": 1e6, "factor_riesgo": 0.5}])


def _s(*filas):
    return Solucion([Asignacion(g, "Z", o, n, 0.0, 0.0, 0.0, tipo=t) for g, o, n, t in filas], 0.0, 1.0, 0.0)


V, O = "vivienda", "grupo"


@pytest.mark.parametrize("a, b, esperado", [
    (_s(("g", "A", 1, V)), _s(("g", "A", 1, V), ("g", "B", 99, V)), 0.01),              # el caso del issue: antes daba 1,0
    (_s(("g", "A", 10, V)), _s(("g", "B", 10, V)), 0.0),                                # 90 sin tocar no tapan el cambio total
    (_s(("g", "A", 10, V)), _s(("g", "A", 8, V)), 0.8),
    (_s(), _s(), 1.0),
    (_s(), _s(("g", "A", 5, V)), 0.0),
    (_s(("g", "muro", 100, O)), _s(), 0.0),
    (_s(("g", "muro", 100, O), ("g", "A", 30, V)), _s(("g", "muro", 100, O)), 0.7),     # 70 siguen solo con el muro
    (_s(("g", "muro", 100, O), ("g", "A", 30, V)), _s(("g", "A", 30, V)), 0.0),         # sin el muro cambian las 100
])
def test_valores_a_mano_y_simetria(a, b, esperado):
    assert coincidencia([_g()], a, b) == pytest.approx(esperado)
    assert coincidencia([_g()], b, a) == pytest.approx(esperado)


def test_pondera_por_viviendas_entre_grupos():
    grupos = [_g("g", 100), _g("h", 10_000)]
    a = _s(("g", "A", 100, V))
    assert coincidencia(grupos, a, _s(("g", "B", 100, V))) == 0.0
    assert coincidencia(grupos, a, _s(("g", "A", 100, V), ("h", "A", 100, V))) == pytest.approx(0.5)
