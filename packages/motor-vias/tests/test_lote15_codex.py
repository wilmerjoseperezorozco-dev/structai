"""Lote 15 (#106): lo que no entra en el cálculo se dice, y la rodadura declarada manda también en la losa."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import PavimentosRequest, disenar_pavimento  # noqa: E402

FLEX = dict(tipo_pavimento="asfaltico", tipo_via="primaria", tpd=1000, esals_millones=10, cbr_subrasante=5)
RIG = dict(tipo_pavimento="concreto", tipo_via="primaria", tpd=1000, esals_millones=2, cbr_subrasante=8, modulo_reaccion_k=50, modulo_rotura_concreto=4.5)


def _p(base, **k):
    return disenar_pavimento(PavimentosRequest(**{**base, **k}))


def test_flexible_declara_los_datos_que_no_usa():
    r = _p(FLEX, modulo_subrasante=20, modulo_base=100, temperatura_media=35, confiabilidad=99)
    aviso = next(a for a in r["resultados"]["estructura"]["advertencias"] if a.startswith("No entran"))
    assert all(c in aviso for c in ("modulo_subrasante", "modulo_base", "temperatura_media", "confiabilidad"))
    assert r["espesor_total"] == _p(FLEX)["espesor_total"]
    assert not any(a.startswith("No entran") for a in _p(FLEX)["resultados"]["estructura"]["advertencias"])


@pytest.mark.parametrize("cbr,avisa", [(12, False), (13, True), (100, True)])
def test_cbr_sobre_la_tabla(cbr, avisa):
    assert any("por encima de la tabla" in s for s in _p(FLEX, cbr_subrasante=cbr)["sugerencias"]) is avisa


def test_el_rigido_lleva_su_ecuacion_y_no_un_sn_cero():
    e = _p(RIG)["resultados"]["estructura"]
    assert "W18" in e["ecuacion"] and "a1·D1" not in e["ecuacion"] and e["valor"]["numero_estructural"] is None
    assert not any("SN/0,39" in a for a in e["advertencias"])
    f = _p(FLEX)["resultados"]["estructura"]
    assert "a1·D1" in f["ecuacion"] and f["valor"]["numero_estructural"] > 0


@pytest.mark.parametrize("h,losa,cumple", [(None, 20, True), (10, 20, True), (30, 30, True), (30.2, 31, True), (40, 40, True), (45, 45, False)])
def test_espesor_de_losa_declarado_es_un_minimo(h, losa, cumple):
    r = _p(RIG, espesor_rodadura=h)
    assert r["espesor_rodadura"] == losa and r["cumple"] is cumple
