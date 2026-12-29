"""#528: ningún precio del catálogo se queda sin fuente ni fecha, y los que faltan solo pueden bajar."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.catalogue import CATALOGO_APU, MINIMOS_POR_OFICIO, P, S, SMMLV_2027, engine  # noqa: E402

FUENTES = json.loads((Path(__file__).resolve().parents[1] / "data" / "precios_fuentes.json").read_text(encoding="utf8"))
CON_FUENTE = {**FUENTES["actualizados"], **FUENTES["confirmados"]}
MAX_PENDIENTES = 17                      # precios sin fuente de 2026. Solo baja


def test_todo_precio_tiene_fuente_o_esta_en_la_lista_de_pendientes():
    grupos = [set(FUENTES[g]) for g in ("actualizados", "confirmados", "contrato_2025_2026", "pendientes")]
    assert set().union(*grupos) == set(P) and sum(map(len, grupos)) == len(P)
    assert len(FUENTES["pendientes"]) <= MAX_PENDIENTES


@pytest.mark.parametrize("clave", sorted(CON_FUENTE))
def test_el_precio_cae_en_el_rango_de_sus_fuentes_de_2026(clave):
    valores = [f["precio_cop"] for f in CON_FUENTE[clave]]
    assert 0.9 * min(valores) <= P[clave] <= 1.1 * max(valores)
    assert all("2026" in f["fecha"] for f in CON_FUENTE[clave])


def test_ningun_jornal_queda_por_debajo_del_minimo_legal():
    """Ayudante y oficial estaban en 48.000 y 72.000; el mínimo diario de 2027 es 1.927.746 / 30 = 64.258."""
    assert min(S.values()) >= SMMLV_2027 / 30 and SMMLV_2027 == 1_927_746
    assert S["OFICIAL"] == pytest.approx(1.70 * 64_258.2, abs=1) and set(S) == set(MINIMOS_POR_OFICIO)


@pytest.mark.parametrize("actividad, lleva", [("C.COL.40X30", False), ("C.ZAP.120", False), ("C.PLA.ALIG", True), ("C.MUR.10", True)])
def test_la_malla_solo_va_en_placas_y_muros(monkeypatch, actividad, lleva):
    vistos = []
    monkeypatch.setattr(engine, "calcular_apu", lambda **kw: vistos.extend(kw["materiales"]))
    CATALOGO_APU[actividad]()
    assert any(m.codigo == "MELL" for m in vistos) == lleva


def test_la_malla_instalada_cubre_un_metro_cuadrado(monkeypatch):
    """Un panel de 6 × 2,35 m cubre 14,1 m². ACER-002 usaba 0,44 paneles por m²."""
    vistos = []
    monkeypatch.setattr(engine, "calcular_apu", lambda **kw: vistos.extend(kw["materiales"]))
    CATALOGO_APU["ACER-002"]()
    assert next(m for m in vistos if m.codigo == "MALL").cantidad * 14.1 == pytest.approx(1, abs=0.001)
