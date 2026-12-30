"""Lote 10 de la auditoría (#826, #559, #1381): una memoria no oculta una falla por redondeo ni admite datos imposibles."""
import json
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from contrato_motor import memoria_calculo as mc  # noqa: E402

CO2 = dict(edicion="2026-11-08", huella="a" * 64, unidad="kg CO2e/kg", frontera="A1-A3", advertencias=["aviso <b>"],
           factores=[dict(rol="acero", valor=1.5, material=None, nivel=None, fuente="x")])


def _memoria(demanda=1.0, capacidad=2.0, cumple=True, **kw):
    v = mc.Verificacion(nombre="Flexión", demanda=demanda, capacidad=capacidad, unidad="kN", cumple=cumple, referencia="C.9")
    el = mc.ElementoDisenado(grupo="Vigas", tipo="viga", cantidad=1, seccion="300×500", refuerzo={}, verificaciones=[v])
    return mc.MemoriaCalculo(motor="m", proyecto={}, datos_entrada=[], cargas=[], modelacion=[], diseno=[el],
                             resultados_analisis={"cumple_deriva": True}, no_verifica=["x"], **kw)


def _cantidades(**kw):
    return mc.Cantidades(concreto_m3=1, acero_kg=1, encofrado_m2=1, costo_cop=1, co2_kg=1, area_construida_m2=1, fuente_precios="x", **kw)


def test_una_asignacion_rechazada_no_deja_la_memoria_a_medias():
    m = _memoria()
    with pytest.raises(ValidationError):
        m.diseno[0].verificaciones[0].demanda = 10
    assert m.diseno[0].verificaciones[0].demanda == 1 and json.loads(m.a_json())["cumple"] is True


@pytest.mark.parametrize("d,c,textos", [(1.0001, 1, ("<td>1.0001</td>", "<td>1</td>")), (2.5, 1, ("<td>2.5</td>", "<td>1</td>")),
                                        (1 + 1e-9, 1, ("<td>1.000000001</td>",))])
def test_demanda_y_capacidad_distintas_no_se_leen_iguales(d, c, textos):
    h = _memoria(d, c, False).a_html()
    assert all(t in h for t in textos)


@pytest.mark.parametrize("malo", [float("nan"), float("inf"), [1, float("nan")], {"a": {"b": float("inf")}}])
def test_linea_no_finita(malo):
    with pytest.raises(ValidationError, match="finito"):
        mc.Linea(concepto="x", valor=malo, estado="CALCULADO")
    assert mc.Linea(concepto="x", valor=None, estado="CALCULADO").valor is None


def test_factores_de_co2_tipados():
    h = _memoria(cantidades=_cantidades(factores_co2=CO2)).a_html()
    assert "A1-A3" in h and "aviso &lt;b&gt;" in h and "declarado por quien llama" in h
    for malo in ({}, {"edicion": "x"}, {**CO2, "huella": 42}, {**CO2, "factores": []}):
        with pytest.raises(ValidationError):
            _cantidades(factores_co2=malo)
