"""Pruebas de motor-priorizacion (#378).

Criterio de cierre del issue: el óptimo coincide con la ENUMERACIÓN EXHAUSTIVA en el 100 % de las carteras de prueba.
Los casos a mano tienen el valor esperado derivado en el comentario, nunca copiado de la salida del motor.
"""
import itertools
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import PriorizacionRequest, SinSolucion, coincidencia, curva, priorizar, resolver
from src.schemas import GrupoVivienda

M = 1_000_000


def grupo(id, zona, n, rb, opciones, ocup=1.0):
    return GrupoVivienda(id=id, zona=zona, viviendas=n, ocupantes_por_vivienda=ocup, riesgo_base=rb,
                         opciones=[{"nombre": o[0], "costo_por_vivienda": o[1], "riesgo_residual": o[2]} for o in opciones])


# ─── Enumeración exhaustiva (referencia independiente) ────────────────────

def _repartos(n, k):
    """Todas las formas de dar a lo sumo n viviendas entre k opciones."""
    return [c for c in itertools.product(range(n + 1), repeat=k) if sum(c) <= n]


def optimo_por_enumeracion(grupos, presupuesto, alfa=0.0):
    zonas = {g.zona for g in grupos}
    base = {z: sum(g.viviendas * g.ocupantes_por_vivienda * g.riesgo_base for g in grupos if g.zona == z) for z in zonas}
    mejor = None
    for combo in itertools.product(*[_repartos(g.viviendas, len(g.opciones)) for g in grupos]):
        costo, red, red_z = 0.0, 0.0, dict.fromkeys(zonas, 0.0)
        for g, reparto in zip(grupos, combo):
            for o, x in zip(g.opciones, reparto):
                costo += x * o.costo_por_vivienda
                r = x * g.ocupantes_por_vivienda * (g.riesgo_base - o.riesgo_residual)
                red += r
                red_z[g.zona] += r
        if costo > presupuesto * (1 + 1e-12):
            continue
        if alfa > 0 and any(red_z[z] < alfa * base[z] - 1e-9 for z in zonas):
            continue
        mejor = red if mejor is None else max(mejor, red)
    return mejor


def _cartera_aleatoria(rng):
    grupos = []
    for i in range(rng.randint(1, 3)):
        rb = round(rng.uniform(0.2, 0.9), 3)
        opciones = [(f"op{j}", rng.randint(1, 9) * M, round(rng.uniform(0, rb * 0.95), 3)) for j in range(rng.randint(1, 2))]
        grupos.append(grupo(f"g{i}", rng.choice(["A", "B"]), rng.randint(1, 3), rb, opciones, ocup=rng.choice([1.0, 2.0, 3.5])))
    return grupos


@pytest.mark.parametrize("semilla", range(80))
def test_coincide_con_enumeracion_exhaustiva(semilla):
    rng = random.Random(semilla)
    grupos = _cartera_aleatoria(rng)
    presupuesto = rng.randint(1, 30) * M
    alfa = rng.choice([0.0, 0.0, 0.1, 0.3])
    esperado = optimo_por_enumeracion(grupos, presupuesto, alfa)
    if esperado is None:
        with pytest.raises(SinSolucion):
            resolver(grupos, presupuesto, alfa)
        return
    s = resolver(grupos, presupuesto, alfa)
    assert s.riesgo_reducido_total == pytest.approx(esperado, rel=1e-9, abs=1e-9)
    assert s.costo_total <= presupuesto * (1 + 1e-12)


# ─── Casos derivados a mano ───────────────────────────────────────────────

def test_un_grupo_se_corta_por_presupuesto():
    # 9 M alcanzan para floor(9/2) = 4 viviendas de 2 M; reducción = 4 · 2 ocupantes · (0,5 − 0,1) = 3,2.
    s = resolver([grupo("g", "A", 10, 0.5, [("refuerzo", 2 * M, 0.1)], ocup=2)], 9 * M)
    assert [(a.grupo, a.viviendas) for a in s.asignaciones] == [("g", 4)]
    assert s.riesgo_reducido_total == pytest.approx(3.2)
    assert s.costo_total == pytest.approx(8 * M)


def test_prefiere_la_opcion_mas_eficiente_y_completa_con_la_otra():
    # g1 rinde 0,4 por millón y g2 0,2. Con 3 M: las 2 viviendas de g1 y 1 de g2 → 0,8 + 0,2 = 1,0.
    s = resolver([grupo("g1", "A", 2, 0.5, [("r", M, 0.1)]), grupo("g2", "A", 2, 0.5, [("r", M, 0.3)])], 3 * M)
    assert {(a.grupo, a.viviendas) for a in s.asignaciones} == {("g1", 2), ("g2", 1)}
    assert s.riesgo_reducido_total == pytest.approx(1.0)
    assert s.asignaciones[0].grupo == "g1"  # ordenadas por eficiencia


def test_vence_a_la_regla_codiciosa():
    # g1: 1 vivienda de 6 M que reduce 11·0,6 = 6,6 (1,1 por millón).
    # g2: 2 viviendas de 5 M que reducen 10·0,5 = 5 cada una (1,0 por millón).
    # Con 10 M, la codiciosa toma g1 (6,6) y no le alcanza para nada más; el óptimo son las dos de g2 = 10.
    s = resolver([grupo("g1", "A", 1, 0.7, [("r", 6 * M, 0.1)], ocup=11),
                  grupo("g2", "A", 2, 0.6, [("r", 5 * M, 0.1)], ocup=10)], 10 * M)
    assert s.riesgo_reducido_total == pytest.approx(10.0)
    assert [(a.grupo, a.viviendas) for a in s.asignaciones] == [("g2", 2)]


def test_opciones_excluyentes_elige_una_por_vivienda():
    # 1 vivienda, dos opciones: barata (1 M, reduce 0,3) o completa (3 M, reduce 0,6). Con 3 M: la completa (0,6),
    # no las dos a la vez (0,9 exigiría 4 M y dos opciones sobre la misma vivienda).
    s = resolver([grupo("g", "A", 1, 0.7, [("parcial", M, 0.4), ("completa", 3 * M, 0.1)])], 3 * M)
    assert [(a.opcion, a.viviendas) for a in s.asignaciones] == [("completa", 1)]
    assert s.riesgo_reducido_total == pytest.approx(0.6)


def _dos_zonas():
    # Zona A: 10 viviendas, 1 M c/u, reduce 0,5 (0,5 por millón). Zona B: 10 viviendas, 4 M c/u, reduce 0,5 (0,125 por millón).
    # El riesgo base de cada zona es 10 · 0,5 = 5.
    return [grupo("a", "A", 10, 0.5, [("r", M, 0.0)]), grupo("b", "B", 10, 0.5, [("r", 4 * M, 0.0)])]


def test_sin_equidad_todo_va_a_la_zona_eficiente():
    s = resolver(_dos_zonas(), 10 * M)
    assert s.por_zona["B"]["riesgo_reducido"] == 0
    assert s.riesgo_reducido_total == pytest.approx(5.0)


def test_equidad_obliga_a_atender_la_zona_cara():
    # α = 0,2: cada zona debe reducir ≥ 1. B necesita 2 viviendas (8 M) y quedan 2 M para 2 de A → total 1 + 1 = 2.
    s = resolver(_dos_zonas(), 10 * M, reduccion_minima_por_zona=0.2)
    assert s.por_zona["B"]["riesgo_reducido"] == pytest.approx(1.0)
    assert s.por_zona["A"]["riesgo_reducido"] == pytest.approx(1.0)
    assert s.riesgo_reducido_total == pytest.approx(2.0)


def test_equidad_imposible_es_error_y_no_adivina():
    # α = 0,5 exige 5 viviendas de B = 20 M > 10 M.
    with pytest.raises(SinSolucion, match="aumente el presupuesto"):
        resolver(_dos_zonas(), 10 * M, reduccion_minima_por_zona=0.5)


# ─── Curva, sensibilidad y salida pública ────────────────────────────────

def test_curva_no_decrece_y_termina_en_el_optimo():
    grupos = _dos_zonas()
    c = curva(grupos, 10 * M, 0.0, 6)
    valores = [p["riesgo_reducido"] for p in c]
    assert c[0]["presupuesto"] == 0 and valores[0] == 0
    assert all(b >= a - 1e-9 for a, b in zip(valores, valores[1:]))
    assert valores[-1] == pytest.approx(resolver(grupos, 10 * M).riesgo_reducido_total)


def test_coincidencia_identica_es_uno():
    s = resolver(_dos_zonas(), 10 * M)
    assert coincidencia(_dos_zonas(), s, s) == 1.0


def _req(**extra):
    base = {"presupuesto": 10 * M, "grupos": [
        {"id": "g1", "zona": "A", "viviendas": 1, "ocupantes_por_vivienda": 11, "riesgo_base": 0.7,
         "opciones": [{"nombre": "r", "costo_por_vivienda": 6 * M, "riesgo_residual": 0.1}]},
        {"id": "g2", "zona": "A", "viviendas": 2, "ocupantes_por_vivienda": 10, "riesgo_base": 0.6,
         "opciones": [{"nombre": "r", "costo_por_vivienda": 5 * M, "riesgo_residual": 0.1}]}]}
    base.update(extra)
    return PriorizacionRequest(**base)


def test_asignacion_inestable_se_marca_en_borde():
    # Con costos +20 %, g2 cuesta 6 M y solo cabe una (5,0); g1 cuesta 7,2 M y rinde 6,6 → cambia toda la asignación.
    r = priorizar(_req())
    assert r["sensibilidad"]["costos_mas_20"]["coincidencia_asignacion"] == 0.0
    assert r["resultados"]["asignacion"]["en_borde_dominio"] is True
    assert any("cambia más del 20 %" in a for a in r["resultados"]["asignacion"]["advertencias"])


def test_salida_publica_lleva_avisos():
    r = priorizar(_req())
    assert "no asigna subsidios" in r["aviso_priorizacion"]
    for res in r["resultados"].values():
        assert res["aviso_responsabilidad_profesional"]
        assert any("no asigna subsidios" in a for a in res["advertencias"])


def test_presupuesto_insuficiente_no_interviene_y_lo_dice():
    r = priorizar(_req(presupuesto=1 * M))
    assert r["asignaciones"] == [] and r["riesgo_reducido_total"] == 0
    assert any("no alcanza" in a for a in r["resultados"]["resumen"]["advertencias"])


def test_equidad_imposible_devuelve_error():
    req = PriorizacionRequest(presupuesto=10 * M, reduccion_minima_por_zona=0.5, grupos=[g.model_dump() for g in _dos_zonas()])
    assert "error" in priorizar(req)


# ─── Validación de entradas (R2: nunca adivinar) ──────────────────────────

def test_opcion_que_no_reduce_es_rechazada():
    with pytest.raises(ValidationError, match="no reduce el riesgo"):
        grupo("g", "A", 1, 0.3, [("r", M, 0.3)])


def test_ids_repetidos_son_rechazados():
    g = grupo("g", "A", 1, 0.5, [("r", M, 0.1)]).model_dump()
    with pytest.raises(ValidationError, match="mismo id"):
        PriorizacionRequest(presupuesto=M, grupos=[g, g])


@pytest.mark.parametrize("campo,valor", [("presupuesto", 0), ("presupuesto", -1), ("reduccion_minima_por_zona", 1.5)])
def test_limites_del_pedido(campo, valor):
    with pytest.raises(ValidationError):
        _req(**{campo: valor})


# ─── Carteras grandes: heurística con brecha honesta ─────────────────────

@pytest.mark.parametrize("semilla", range(80))
def test_heuristica_nunca_supera_el_optimo_y_su_brecha_lo_cubre(semilla):
    # Sin óptimo exacto, la brecha reportada (contra la relajación lineal) debe cubrir la distancia real al óptimo.
    rng = random.Random(semilla)
    grupos = _cartera_aleatoria(rng)
    presupuesto = rng.randint(1, 30) * M
    optimo = optimo_por_enumeracion(grupos, presupuesto)
    s = resolver(grupos, presupuesto, exacto=False)
    assert s.exacta is False
    assert s.costo_total <= presupuesto * (1 + 1e-12)
    assert s.riesgo_reducido_total <= optimo + 1e-9
    if optimo > 0:
        assert (optimo - s.riesgo_reducido_total) / optimo <= s.brecha + 1e-9


def test_cartera_grande_responde_acotada_y_lo_advierte():
    rng = random.Random(0)
    grupos = []
    for i in range(200):
        rb = rng.uniform(0.3, 0.9)
        grupos.append({"id": f"g{i}", "zona": f"z{i % 50}", "viviendas": rng.randint(1, 100_000), "riesgo_base": rb,
                       "ocupantes_por_vivienda": rng.uniform(1, 6),
                       "opciones": [{"nombre": f"o{j}", "costo_por_vivienda": rng.uniform(1e6, 9e7),
                                     "riesgo_residual": rng.uniform(0, rb * 0.95)} for j in range(10)]})
    r = priorizar(PriorizacionRequest(grupos=grupos, presupuesto=5e12, puntos_curva=2))
    if not r["optimo_exacto"]:
        assert 0 <= r["brecha_optimalidad"] < 0.01
        assert any("se detuvo por tiempo" in a for a in r["resultados"]["asignacion"]["advertencias"])
        assert r["resultados"]["asignacion"]["en_borde_dominio"] is True
