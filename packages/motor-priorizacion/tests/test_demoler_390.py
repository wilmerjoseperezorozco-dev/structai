"""Pruebas de la opción «demoler y reconstruir» con el costo del escombro (#390).

El caso a mano usa un grupo de 10 viviendas de mampostería de 1 piso, con 4 ocupantes y riesgo base 0,6:
- reforzar: 30 M COP por vivienda, riesgo después 0,15 (reduce 0,45);
- demoler y reconstruir: 36 M COP, riesgo después 0,02 (reduce 0,58);
- escombro: 8 M COP por vivienda. Es una vivienda de ~55 m² con el rango de demolición convencional más transporte del E0
  (#389): 67.000–161.000 COP/m² → 3,7–8,9 M.
Con 180 M de presupuesto (reducción en ocupantes-riesgo = 4 × Σ viviendas × reducción):
- sin escombro: 5 demoliciones (180 M) → 4·5·0,58 = 11,6, contra 6 refuerzos (180 M) → 4·6·0,45 = 10,8;
  las mezclas también pierden: 4 demoliciones + 1 refuerzo = 174 M → 4·(2,32 + 0,45) = 11,08.
- con escombro (44 M): 6 refuerzos → 10,8, contra 4 demoliciones (176 M) → 9,28 y 2 demoliciones + 3 refuerzos (178 M) → 10,04.
Gana reforzar.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import PriorizacionRequest, priorizar
from src.schemas import OpcionIntervencion

M = 1_000_000


def _req(escombro, presupuesto=180 * M, otro_grupo=False):
    demoler = {"nombre": "demoler y reconstruir", "costo_por_vivienda": 36 * M, "riesgo_residual": 0.02, "tipo": "demoler_reconstruir"}
    if escombro is not None:
        demoler["costo_escombro_por_vivienda"] = escombro
    grupos = [{"id": "mamp-1p", "zona": "A", "viviendas": 10, "ocupantes_por_vivienda": 4, "riesgo_base": 0.6,
               "opciones": [{"nombre": "reforzar", "costo_por_vivienda": 30 * M, "riesgo_residual": 0.15}, demoler]}]
    if otro_grupo:
        grupos.append({"id": "solo-refuerzo", "zona": "B", "viviendas": 2, "ocupantes_por_vivienda": 4, "riesgo_base": 0.6,
                       "opciones": [{"nombre": "reforzar", "costo_por_vivienda": 10 * M, "riesgo_residual": 0.1}]})
    return PriorizacionRequest(grupos=grupos, presupuesto=presupuesto, puntos_curva=2)


def _elegidas(r):
    return {(a["grupo"], a["opcion"]): a["viviendas"] for a in r["asignaciones"]}


def _adv(r):
    return " ".join(r["resultados"]["asignacion"]["advertencias"])


def test_sin_escombro_gana_demoler_y_advierte():
    r = priorizar(_req(escombro=None))
    assert _elegidas(r) == {("mamp-1p", "demoler y reconstruir"): 5}
    assert r["riesgo_reducido_total"] == pytest.approx(11.6)
    assert "no declaran costo_escombro_por_vivienda" in _adv(r)
    assert "gana en todos los grupos donde compite" in _adv(r)


def test_con_escombro_gana_reforzar_sin_advertencias_de_demolicion():
    r = priorizar(_req(escombro=8 * M))
    assert _elegidas(r) == {("mamp-1p", "reforzar"): 6}
    assert r["riesgo_reducido_total"] == pytest.approx(10.8)
    assert r["costo_total"] == pytest.approx(180 * M)
    assert "costo_escombro" not in _adv(r) and "gana en todos" not in _adv(r)


def test_escombro_en_cero_es_declaracion_explicita():
    # 0 = «ya está incluido en costo_por_vivienda»: no advierte la falta, pero sí que la demolición domina.
    r = priorizar(_req(escombro=0))
    assert _elegidas(r) == {("mamp-1p", "demoler y reconstruir"): 5}
    assert "no declaran" not in _adv(r)
    assert "gana en todos los grupos donde compite" in _adv(r)


def test_grupo_sin_demolicion_no_cuenta_para_la_dominancia():
    # El segundo grupo solo puede reforzar; la demolición sigue ganando en el único grupo donde compite.
    r = priorizar(_req(escombro=0, presupuesto=200 * M, otro_grupo=True))
    assert ("solo-refuerzo", "reforzar") in _elegidas(r)
    assert ("mamp-1p", "demoler y reconstruir") in _elegidas(r)
    assert "gana en todos los grupos donde compite" in _adv(r)


def test_costo_de_la_asignacion_incluye_el_escombro():
    # Con presupuesto para todo: 10 demoliciones a 36 + 2 = 38 M → 380 M.
    r = priorizar(_req(escombro=2 * M, presupuesto=380 * M))
    assert _elegidas(r) == {("mamp-1p", "demoler y reconstruir"): 10}
    assert r["costo_total"] == pytest.approx(380 * M)


def test_escombro_en_una_intervencion_que_no_es_demolicion_se_rechaza():
    with pytest.raises(ValidationError, match="no es de tipo demoler_reconstruir"):
        OpcionIntervencion(nombre="reforzar", costo_por_vivienda=10 * M, riesgo_residual=0.1, costo_escombro_por_vivienda=1 * M)


def test_supuesto_del_escombro_en_el_contrato():
    r = priorizar(_req(escombro=8 * M))
    assert any("escombro" in s for s in r["resultados"]["asignacion"]["supuestos"])
