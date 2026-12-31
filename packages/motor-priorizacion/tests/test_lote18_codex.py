"""Lote 18 (#733, #559: equidad y objetivo sin depender de la unidad del riesgo; cada punto dice si es óptimo)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import curva, resolver, sensibilidad  # noqa: E402
from src.schemas import GrupoVivienda  # noqa: E402


def _g(casos, base=1.0):
    return [GrupoVivienda(id=f"g{k}", zona=f"z{k}", viviendas=n, riesgo_base=base, ocupantes_por_vivienda=1,
                          opciones=[dict(nombre="reforzar", costo_por_vivienda=c, riesgo_residual=r * base)]) for k, (n, c, r) in enumerate(casos)]


@pytest.mark.parametrize("escala", [1.0, 1e-3, 1e-6])
def test_la_escala_del_indice_no_cambia_la_asignacion(escala):
    casos = [(2, 4, 0.0), (4, 5, 0.0)]
    s = resolver(_g(casos, escala), 28, 1.0)
    assert s.costo_total == pytest.approx(28) and s.riesgo_reducido_total == pytest.approx(6 * escala)
    assert resolver(_g(casos, escala), 14, 0.0).riesgo_reducido_total == pytest.approx(3 * escala)


def test_la_curva_dice_que_es_aproximada_y_cuanto():
    g = [GrupoVivienda(id=f"g{k}", zona="z", viviendas=n, riesgo_base=0.8, ocupantes_por_vivienda=1,
                       opciones=[dict(nombre="r", costo_por_vivienda=c, riesgo_residual=r)]) for k, (n, c, r) in enumerate([(4, 2, .4), (4, 5, .3), (1, 9, .5)])]
    a, e = curva(g, 12, 0.0, 2, exacto=False)[-1], curva(g, 12, 0.0, 2)[-1]
    assert e["exacta"] is True and e["brecha"] == pytest.approx(0, abs=1e-6)
    assert a["exacta"] is False and a["riesgo_reducido"] < e["riesgo_reducido"] <= a["riesgo_reducido"] * (1 + a["brecha"]) / (1 - a["brecha"])
    base = resolver(g, 12, 0.0)
    assert all(v["exacta"] is not None for v in sensibilidad(g, 12, 0.0, base).values() if v["factible"])
