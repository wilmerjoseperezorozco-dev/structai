"""Pruebas de las obras de grupo de motor-priorizacion (#394).

Criterio (el mismo de la V1): el óptimo coincide con la ENUMERACIÓN EXHAUSTIVA en el 100 % de las carteras de prueba.
La enumeración calcula el riesgo de cada vivienda directamente (r_o · f), sin la linealización del modelo, así que es una
referencia independiente. Los casos a mano tienen el valor esperado derivado en el comentario.
"""
import itertools
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import PriorizacionRequest, priorizar, resolver
from src.schemas import GrupoVivienda

M = 1_000_000


def grupo(id, zona, n, rb, opciones, obras=(), ocup=1.0):
    return GrupoVivienda(id=id, zona=zona, viviendas=n, ocupantes_por_vivienda=ocup, riesgo_base=rb,
                         opciones=[{"nombre": o[0], "costo_por_vivienda": o[1], "riesgo_residual": o[2]} for o in opciones],
                         obras_grupo=[{"nombre": k[0], "costo_total": k[1], "factor_riesgo": k[2]} for k in obras])


def _repartos(n, k):
    return [c for c in itertools.product(range(n + 1), repeat=k) if sum(c) <= n]


def optimo_por_enumeracion(grupos, presupuesto, alfa=0.0):
    """Recorre toda obra (ninguna o una) y todo reparto de viviendas; riesgo calculado vivienda por vivienda."""
    zonas = {g.zona for g in grupos}
    base = {z: sum(g.viviendas * g.ocupantes_por_vivienda * g.riesgo_base for g in grupos if g.zona == z) for z in zonas}
    por_grupo = []
    for g in grupos:
        alternativas = []
        for obra in [None] + list(g.obras_grupo):
            f = 1.0 if obra is None else obra.factor_riesgo
            c_obra = 0.0 if obra is None else obra.costo_total
            for reparto in _repartos(g.viviendas, len(g.opciones)):
                costo = c_obra + sum(x * o.costo_por_vivienda for o, x in zip(g.opciones, reparto))
                sin = g.viviendas - sum(reparto)
                riesgo_final = sin * g.riesgo_base * f + sum(x * o.riesgo_residual * f for o, x in zip(g.opciones, reparto))
                red = g.ocupantes_por_vivienda * (g.viviendas * g.riesgo_base - riesgo_final)
                alternativas.append((costo, red))
        por_grupo.append(alternativas)
    mejor = None
    for combo in itertools.product(*por_grupo):
        costo = sum(c for c, _ in combo)
        if costo > presupuesto * (1 + 1e-12):
            continue
        red_z = dict.fromkeys(zonas, 0.0)
        for g, (_, r) in zip(grupos, combo):
            red_z[g.zona] += r
        if alfa > 0 and any(red_z[z] < alfa * base[z] - 1e-9 for z in zonas):
            continue
        red = sum(r for _, r in combo)
        mejor = red if mejor is None else max(mejor, red)
    return mejor


def _cartera_aleatoria(rng):
    grupos = []
    for i in range(rng.randint(1, 3)):
        rb = round(rng.uniform(0.2, 0.9), 3)
        opciones = [(f"op{j}", rng.randint(1, 9) * M, round(rng.uniform(0, rb * 0.95), 3)) for j in range(rng.randint(1, 2))]
        obras = [(f"obra{j}", rng.randint(2, 20) * M, round(rng.uniform(0.1, 0.9), 3)) for j in range(rng.randint(0, 2))]
        grupos.append(grupo(f"g{i}", rng.choice(["A", "B"]), rng.randint(1, 3), rb, opciones, obras, ocup=rng.choice([1.0, 2.0, 3.5])))
    return grupos


@pytest.mark.parametrize("semilla", range(120))
def test_coincide_con_enumeracion_exhaustiva(semilla):
    rng = random.Random(1000 + semilla)
    grupos = _cartera_aleatoria(rng)
    presupuesto = rng.randint(1, 40) * M
    alfa = rng.choice([0.0, 0.0, 0.1, 0.3])
    optimo = optimo_por_enumeracion(grupos, presupuesto, alfa)
    if optimo is None:
        with pytest.raises(ValueError):
            resolver(grupos, presupuesto, alfa)
        return
    s = resolver(grupos, presupuesto, alfa)
    assert s.exacta
    assert s.riesgo_reducido_total == pytest.approx(optimo, abs=1e-9)
    assert s.costo_total <= presupuesto * (1 + 1e-12)
    # La suma de lo atribuido a cada asignación es el total (la obra se lleva su parte neta).
    assert sum(a.riesgo_reducido for a in s.asignaciones) == pytest.approx(s.riesgo_reducido_total, abs=1e-9)


def test_obra_de_grupo_gana_cuando_cubre_muchas_viviendas():
    # 10 viviendas, r = 0,6. Opción por vivienda: 10 M y deja 0,3 → reduce 0,3 cada una. Obra: 20 M y deja f = 0,5.
    # Presupuesto 20 M: dos viviendas reducen 2·0,3 = 0,6; la obra reduce 10·0,6·0,5 = 3,0. Gana la obra.
    g = grupo("ladera", "Z", 10, 0.6, [("refuerzo", 10 * M, 0.3)], [("drenaje", 20 * M, 0.5)])
    s = resolver([g], 20 * M)
    assert [(a.opcion, a.tipo, a.viviendas) for a in s.asignaciones] == [("drenaje", "grupo", 10)]
    assert s.riesgo_reducido_total == pytest.approx(3.0)


def test_obra_y_opcion_se_combinan_multiplicativamente():
    # Presupuesto 40 M: obra (20 M) + dos refuerzos (20 M).
    # Riesgo final: 8 sin refuerzo → 8·0,6·0,5 = 2,4; 2 reforzadas → 2·0,3·0,5 = 0,3. Total 2,7 de 6,0 → reduce 3,3.
    # Sin obra, 4 refuerzos reducirían 4·0,3 = 1,2. Con obra + 2 refuerzos = 3,3 (lo mejor).
    g = grupo("ladera", "Z", 10, 0.6, [("refuerzo", 10 * M, 0.3)], [("drenaje", 20 * M, 0.5)])
    s = resolver([g], 40 * M)
    conteo = {a.opcion: a.viviendas for a in s.asignaciones}
    assert conteo == {"drenaje": 10, "refuerzo": 2}
    assert s.riesgo_reducido_total == pytest.approx(3.3)
    # Atribución: la obra se lleva su efecto sobre las 10 viviendas, 10·0,6·0,5 = 3,0; el refuerzo, lo que agrega encima de
    # la obra, 2·(0,6·0,5 − 0,3·0,5) = 0,3.
    por = {a.opcion: a.riesgo_reducido for a in s.asignaciones}
    assert por["refuerzo"] == pytest.approx(0.3) and por["drenaje"] == pytest.approx(3.0)


def test_a_lo_sumo_una_obra_por_grupo():
    # Dos obras alcanzan en presupuesto, pero se elige una (la de factor menor: reduce 10·0,6·0,8 = 4,8).
    g = grupo("ladera", "Z", 10, 0.6, [("refuerzo", 50 * M, 0.3)], [("muro", 30 * M, 0.2), ("drenaje", 20 * M, 0.5)])
    s = resolver([g], 60 * M)
    obras = [a.opcion for a in s.asignaciones if a.tipo == "grupo"]
    assert obras == ["muro"]
    assert s.riesgo_reducido_total == pytest.approx(4.8)


def test_sin_obras_el_resultado_no_cambia():
    # Compatibilidad: un pedido sin obras_grupo se resuelve como antes (todas son opciones por vivienda).
    g = grupo("a", "Z", 3, 0.5, [("o", 4 * M, 0.1)])
    s = resolver([g], 9 * M)
    assert [(a.opcion, a.viviendas, a.tipo) for a in s.asignaciones] == [("o", 2, "vivienda")]
    assert s.riesgo_reducido_total == pytest.approx(0.8)


@pytest.mark.parametrize("semilla", range(60))
def test_heuristica_con_obras_no_supera_el_optimo_y_su_brecha_lo_cubre(semilla):
    rng = random.Random(5000 + semilla)
    grupos = _cartera_aleatoria(rng)
    presupuesto = rng.randint(1, 40) * M
    optimo = optimo_por_enumeracion(grupos, presupuesto)
    s = resolver(grupos, presupuesto, exacto=False)
    assert s.costo_total <= presupuesto * (1 + 1e-12)
    assert s.riesgo_reducido_total <= optimo + 1e-9
    if optimo > 0:
        assert (optimo - s.riesgo_reducido_total) / optimo <= s.brecha + 1e-9


def test_salida_publica_marca_el_tipo_y_lleva_avisos():
    req = PriorizacionRequest(grupos=[grupo("ladera", "Z", 10, 0.6, [("refuerzo", 10 * M, 0.3)], [("drenaje", 20 * M, 0.5)])],
                              presupuesto=20 * M, puntos_curva=3)
    r = priorizar(req)
    assert r["asignaciones"][0]["tipo"] == "grupo"
    assert r["resultados"]["asignacion"]["valor"][0]["tipo"] == "grupo"
    assert any("factor_riesgo" in s for s in r["resultados"]["asignacion"]["supuestos"])


@pytest.mark.parametrize("obra,mensaje", [
    ({"nombre": "x", "costo_total": 1e6, "factor_riesgo": 1.0}, "less than 1"),
    ({"nombre": "x", "costo_total": 1e6, "factor_riesgo": 0.0}, "greater than 0"),
    ({"nombre": "x", "costo_total": 0, "factor_riesgo": 0.5}, "greater than 0"),
    ({"nombre": "o", "costo_total": 1e6, "factor_riesgo": 0.5}, "nombre repetido"),
])
def test_obras_invalidas_son_rechazadas(obra, mensaje):
    with pytest.raises(ValidationError, match=mensaje):
        GrupoVivienda(id="g", zona="Z", viviendas=2, riesgo_base=0.5,
                      opciones=[{"nombre": "o", "costo_por_vivienda": 1e6, "riesgo_residual": 0.1}], obras_grupo=[obra])


def _cartera_grande(obras):
    rng = random.Random(0)
    grupos = []
    for i in range(200):
        rb = rng.uniform(0.3, 0.9)
        grupos.append({"id": f"g{i}", "zona": f"z{i % 50}", "viviendas": rng.randint(1, 100_000), "riesgo_base": rb,
                       "ocupantes_por_vivienda": rng.uniform(1, 6),
                       "opciones": [{"nombre": f"o{j}", "costo_por_vivienda": rng.uniform(1e6, 9e7),
                                     "riesgo_residual": rng.uniform(0, rb * 0.95)} for j in range(10)],
                       "obras_grupo": [{"nombre": f"k{j}", "costo_total": rng.uniform(1e8, 1e11),
                                        "factor_riesgo": rng.uniform(0.2, 0.9)} for j in range(obras)]})
    return grupos


def test_cartera_maxima_con_obras_responde_acotada_y_con_brecha_pequena():
    # 200 grupos × (10 opciones × 6 ramas + 5 obras) = 13 000 variables: va directo a la heurística con brecha certificada.
    import time
    t = time.perf_counter()
    r = priorizar(PriorizacionRequest(grupos=_cartera_grande(5), presupuesto=1e11, puntos_curva=10))
    assert time.perf_counter() - t < 15
    assert r["optimo_exacto"] is False
    assert 0 <= r["brecha_optimalidad"] < 0.01
    assert any("se detuvo por tiempo" in a for a in r["resultados"]["asignacion"]["advertencias"])


def test_curva_aproximada_se_advierte(monkeypatch):
    import src as motor
    monkeypatch.setattr(motor, "SEGUNDOS_PARA_REPETIR_EXACTO", -1.0)  # fuerza el camino lento
    g = grupo("ladera", "Z", 10, 0.6, [("refuerzo", 10 * M, 0.3)], [("drenaje", 20 * M, 0.5)])
    r = priorizar(PriorizacionRequest(grupos=[g], presupuesto=40 * M, puntos_curva=3))
    assert r["optimo_exacto"] is True
    assert any("curva de presupuesto y la sensibilidad se calcularon con la heurística" in a
               for a in r["resultados"]["asignacion"]["advertencias"])
