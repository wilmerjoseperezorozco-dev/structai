"""#334: la búsqueda de columna no se corta a PASOS_EXTRA tamaños cuando el diseño sigue mejorando.

Sin motor real: la deriva y el diseño se reemplazan por funciones de c para controlar dónde está el óptimo.
"""
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import optimizar_edificio_3d as opt

BASE = SimpleNamespace(alturas_piso_m=(3.0, 3.0), columnas_mm=None, vigas_mm=None)


def _informe(c: float, fallas: list[str], biaxial: float | None):
    cols = [{"piso": 1, "c": c, "diseno": None, "biaxial_min": biaxial}] if fallas else []
    return SimpleNamespace(cumple=not fallas, fallas=fallas, columnas=cols,
                           cantidades={"costo_cop": 1e6 + 1e3 * c})


@pytest.fixture
def motor(monkeypatch):
    """Instala un motor falso: deriva siempre cumple y `diseno(c)` decide cada evaluación."""
    monkeypatch.setattr(opt.dataclasses, "replace", lambda base, **kw: SimpleNamespace(**kw))
    monkeypatch.setattr(opt, "_uso_deriva", lambda p: 0.5)

    def instalar(diseno):
        llamadas = []

        def disenar(p):
            c = p.columnas_mm[0]
            llamadas.append(c)
            return diseno(c)
        monkeypatch.setattr(opt.de, "disenar_edificio", disenar)
        return llamadas
    return instalar


def test_encuentra_el_optimo_lejos_de_la_deriva(motor):
    # cumple desde 700 mm; la razón biaxial baja al crecer c: antes el corte en +4 pasos lo perdía
    motor(lambda c: _informe(c, [] if c >= 700 else ["col"], 1.0 + (700 - c) / 1000))
    r = opt.optimizar(BASE, alturas_viga=(400,))
    assert r.mejor is not None
    assert {x["c"] for x in r.candidatos if x.get("c")} == {700}
    assert not r.busqueda_incompleta


def test_sin_mejora_para_y_marca_busqueda_incompleta(motor):
    llamadas = motor(lambda c: _informe(c, ["col"], 1.3))  # nunca mejora
    r = opt.optimizar(BASE, alturas_viga=(400,))
    assert r.mejor is None
    assert r.busqueda_incompleta
    por_delta = len(llamadas) / len(opt.REDUCCIONES)
    assert por_delta == opt.PASOS_EXTRA + 1  # mínimo garantizado, y la paciencia ya se agotó dentro de él


def test_llegar_a_la_columna_maxima_no_es_incompleta(motor):
    motor(lambda c: _informe(c, ["col"], 2.0 - c / 1500))  # mejora siempre, nunca cumple
    r = opt.optimizar(BASE, alturas_viga=(400,))
    assert r.mejor is None and not r.busqueda_incompleta
    assert all(x["c_max_probada"] == opt.COLUMNAS[-1] for x in r.candidatos)


def test_primer_tamano_que_cumple_no_cambia(motor):
    # el comportamiento anterior se conserva cuando el óptimo está dentro de PASOS_EXTRA
    motor(lambda c: _informe(c, [] if c >= 400 else ["col"], 1.1))
    r = opt.optimizar(BASE, alturas_viga=(400,))
    # Δ = 0 parte en 300 y cumple en 400; Δ = 150 parte en 450 (c − Δ ≥ b = 300) y cumple de una vez
    assert {(x["delta"], x["c"]) for x in r.candidatos} == {(0, 400), (150, 450)}
    assert all(x["pasos_sobre_deriva"] <= opt.PASOS_EXTRA for x in r.candidatos)
