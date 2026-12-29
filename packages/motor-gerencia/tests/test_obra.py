"""Flujo de caja, curva S y recursos (#1244 F2)."""
import itertools
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import obra as o


def _act(i, d, *pred):
    return dict(id=i, duracion_dias=d, predecesoras=[dict(predecesora=p) if isinstance(p, str) else
                                                     dict(predecesora=p[0], tipo=p[1], desfase_dias=p[2]) for p in pred])


PAGO = dict(anticipo=0.30, retencion_garantia=0.10, deducciones=0.0, desfase_actas_periodos=1,
            devolucion_retencion_periodos=2)


def _flujo(acts, valores, **kw):
    base = dict(programacion=dict(actividades=acts), valores=[dict(id=i, costo_directo=c, valor_contrato=v)
                                                              for i, c, v in valores],
                dias_laborables_por_periodo=20, fechas="tempranas", forma_pago=PAGO, costo_indirecto_por_periodo=0,
                desfase_pago_costos_periodos=0)
    return o.SolicitudFlujoObra(**{**base, **kw})


def test_flujo_a_mano():
    """Una actividad de 60 días, contrato 300 y costo 240, 3 meses. Anticipo 30 % = 90; actas de 100 con neto 60 pagadas un
    mes después; retención 30 a los 2 meses. Saldo: 90, 10, −10, −30, 30, 60."""
    v = o.resolver_flujo_obra(_flujo([_act("A", 60)], [("A", 240, 300)]))
    assert [f.saldo_acumulado for f in v.flujo] == pytest.approx([90, 10, -10, -30, 30, 60])
    assert (v.capital_de_trabajo_maximo, v.periodo_de_mayor_deficit) == (pytest.approx(30), 3)
    assert v.margen == pytest.approx(60) and v.costo_financiacion == 0
    # al 2 % mensual: intereses 0,2 en el mes 3 y 30,2·0,02 = 0,604 en el mes 4
    f = o.resolver_flujo_obra(_flujo([_act("A", 60)], [("A", 240, 300)], tasa_financiacion=0.02))
    assert f.costo_financiacion == pytest.approx(0.804) and f.capital_de_trabajo_maximo == pytest.approx(30.2)
    assert f.margen_con_financiacion == pytest.approx(60 - 0.804)


def test_reparto_parcial_hito_y_deducciones():
    """A de 30 días y B de 10 en paralelo con periodos de 20: A aporta 2/3 y 1/3. El hito H cae en el periodo que cierra."""
    acts = [_act("A", 30), _act("B", 10), _act("H", 0, "A")]
    s = _flujo(acts, [("A", 90, 120), ("B", 30, 40), ("H", 0, 20)], costo_indirecto_por_periodo=5,
               forma_pago={**PAGO, "deducciones": 0.05})
    v = o.resolver_flujo_obra(s)
    assert [f.acta for f in v.flujo[1:3]] == pytest.approx([120, 60])
    assert [p.planeado_temprano for p in v.curva_s] == pytest.approx([0, 90, 120])
    assert [p.planeado_tardio for p in v.curva_s] == pytest.approx([0, 60, 120])      # B puede ir al final
    assert v.margen == pytest.approx(180 - 9 - 120 - 10)


def test_avance_real():
    v = o.resolver_flujo_obra(_flujo([_act("A", 60)], [("A", 240, 300)],
                                     avance_real=[dict(valor_ganado_acumulado=60, costo_real_acumulado=75)]))
    a = v.avance[0]
    assert (a.pv, a.sv, a.cv) == pytest.approx((80, -20, -15)) and (a.spi, a.cpi) == pytest.approx((0.75, 0.8))


def test_flujo_rechaza():
    with pytest.raises(ValidationError, match="exactamente las actividades"):
        _flujo([_act("A", 5), _act("B", 5)], [("A", 1, 2)])
    with pytest.raises(ValidationError, match="100 %"):
        _flujo([_act("A", 5)], [("A", 1, 2)], forma_pago={**PAGO, "deducciones": 0.7})
    with pytest.raises(ValueError, match="valor ganado supera"):
        o.resolver_flujo_obra(_flujo([_act("A", 5)], [("A", 1, 2)],
                                     avance_real=[dict(valor_ganado_acumulado=5, costo_real_acumulado=1)]))


def _rec(acts, dem, modo="limitada", cap=None):
    return o.SolicitudRecursos(programacion=dict(actividades=acts), modo=modo,
                               demandas=[dict(actividad=a, recurso=r, cantidad=q) for a, r, q in dem],
                               capacidades=[dict(recurso=r, capacidad=c) for r, c in (cap or {}).items()])


def test_limitada_a_mano():
    """Tres actividades libres de 2 días que piden 2 oficiales. Con 4 disponibles caben dos a la vez: 4 días (la cota,
    12/4 = 3, no se alcanza)."""
    acts = [_act("A", 2), _act("B", 2), _act("C", 2)]
    dem = [(x, "oficial", 2) for x in "ABC"]
    v = o.resolver_recursos(_rec(acts, dem, cap={"oficial": 4}))
    assert (v.duracion_cpm, v.duracion_final, v.cota_inferior_duracion, v.optimo_demostrado) == (2, 4, 3, False)
    v = o.resolver_recursos(_rec(acts, dem, cap={"oficial": 2}))
    assert v.duracion_final == 6 and v.optimo_demostrado and v.recursos[0].pico_final == 2
    with pytest.raises(ValueError, match="ningún programa"):
        o.resolver_recursos(_rec(acts, dem, cap={"oficial": 1}))
    with pytest.raises(ValidationError, match="capacidad de cada recurso"):
        _rec(acts, dem)


def test_nivelacion_a_mano():
    """A crítica de 4 días; B y C de 2 días y libres, 1 oficial cada una. Tempranas: pico 3. Nivelado: B y C en serie, pico 2."""
    v = o.resolver_recursos(_rec([_act("A", 4), _act("B", 2), _act("C", 2)], [(x, "oficial", 1) for x in "ABC"],
                                 modo="nivelacion"))
    p = v.recursos[0]
    assert (p.pico_inicial, p.pico_final) == (3, 2) and p.uso_diario == (2, 2, 2, 2) and v.duracion_final == 4


def _optimo(acts, dem, cap, tope):
    """Fuerza bruta: menor duración probando todos los inicios."""
    ids = [a["id"] for a in acts]
    dur = {a["id"]: a["duracion_dias"] for a in acts}
    mejor = tope
    for ini in itertools.product(range(tope), repeat=len(ids)):
        s = dict(zip(ids, ini))
        T = max(s[k] + dur[k] for k in ids)
        if T >= mejor or any(s[a["id"]] < s[p["predecesora"]] + dur[p["predecesora"]] for a in acts
                             for p in a["predecesoras"]):
            continue
        if all(sum(q for a, _, q in dem if s[a] <= t < s[a] + dur[a]) <= cap for t in range(T)):
            mejor = T
    return mejor


def test_limitada_contra_fuerza_bruta():
    """El programa nunca baja del óptimo (sería infactible) y el óptimo declarado lo es de verdad."""
    rng = random.Random(7)
    iguales = 0
    for _ in range(25):
        acts = [_act("A", rng.randint(1, 2)), _act("B", rng.randint(1, 2)),
                _act("C", rng.randint(1, 2), *(["A"] if rng.random() < 0.6 else [])),
                _act("D", rng.randint(1, 2), *(["B"] if rng.random() < 0.6 else []))]
        dem = [(a["id"], "r", rng.randint(1, 3)) for a in acts]
        v = o.resolver_recursos(_rec(acts, dem, cap={"r": 3}))
        real = _optimo(acts, dem, 3, 9)
        assert v.cota_inferior_duracion <= real <= v.duracion_final
        assert not v.optimo_demostrado or v.duracion_final == real
        iguales += v.duracion_final == real
    assert iguales >= 20


def test_redes_aleatorias_con_todas_las_relaciones():
    """Las revisiones internas (relaciones, plazo, capacidad, trabajo total) no se disparan y la nivelación nunca empeora."""
    rng = random.Random(11)
    for _ in range(60):
        acts = [_act(f"a{j}", rng.randint(0, 6), *{f"a{p}": (f"a{p}", rng.choice(["FC", "CC", "FF", "CF"]), rng.randint(-1, 3))
                                                   for p in rng.sample(range(j), min(j, rng.randint(0, 2)))}.values())
                for j in range(12)]
        dem = [(f"a{j}", r, rng.randint(1, 3)) for j in range(12) for r in ("x", "y") if rng.random() < 0.6]
        if not dem:
            continue
        cap = {r: 4 for r in {d[1] for d in dem}}
        assert o.resolver_recursos(_rec(acts, dem, cap=cap)).duracion_final >= 0
        for p in [o.resolver_recursos(_rec(acts, dem, modo="nivelacion"))]:
            if len(p.recursos) == 1:
                assert p.recursos[0].suma_cuadrados_final <= p.recursos[0].suma_cuadrados_inicial + 1e-9
