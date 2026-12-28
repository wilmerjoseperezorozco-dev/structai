"""Pruebas de motor-escombros (#391).

Criterio (el mismo del #378): el óptimo coincide con la ENUMERACIÓN de todos los subconjuntos de plantas abiertas.
- Sin capacidades, la referencia es cerrada: cada tonelada va al destino más barato y el rechazo de la planta a la
  escombrera más barata desde la planta.
- Con capacidades, cada subconjunto se resuelve con un LP denso propio (scipy.optimize.linprog), construido aparte.

Caso a mano (CASO): una edificación de 100 m² en (0,0), 0,5 t/m² → 50 t, de las cuales pétreo 45, acero 1 y resto 4.
Escombrera en (10,0) a 20.000/t; planta en (2,0) con costo fijo 500.000, proceso 15.000/t, rendimiento 0,8 y
agregado a 30.000/t. Transporte 1.000/t·km, factor de ruta 1.
- Convencional: 50 t × (10 km × 1.000 + 20.000) = 1.500.000, más demolición 100 × 50.000 = 5.000.000 → 6.500.000.
- Mina urbana: demolición 100 × 60.000 = 6.000.000; chatarra −800.000; resto 4 × 30.000 = 120.000.
  Pétreo a la planta: 45 × (2.000 + 15.000 − 24.000) = −315.000; rechazo 9 t × (8.000 + 20.000) = 252.000; fijo 500.000.
  Eso suma 437.000, menos que llevarlo a la escombrera (45 × 30.000 = 1.350.000) → total 5.757.000.
  Aprovechamiento (36 + 1) / 50 = 0,74.
"""
import itertools
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest
from pydantic import ValidationError
from scipy.optimize import linprog

from src import EscombrosRequest, calcular_escombros, estimar, resolver_estrategia

COEF = {"tipologia": "mamposteria", "t_por_m2": 0.5, "m3_por_m2": 0.4, "fraccion_petreo": 0.9, "fraccion_acero": 0.02,
        "fraccion_resto": 0.08, "fuente": "caso de prueba"}
COSTOS = {"costo_transporte_tkm": 1000, "factor_ruta": 1.0, "costo_demolicion_m2": 50_000, "sobrecosto_selectiva_m2": 10_000,
          "precio_chatarra_t": 800_000, "costo_celda_asbesto_t": 1_000_000}


def _caso(fijo=500_000, **extra):
    d = {"edificaciones": [{"id": "e1", "zona": "z", "tipologia": "mamposteria", "area_m2": 100, "anio_construccion": 2022,
                            "x_km": 0, "y_km": 0}],
         "coeficientes": [COEF],
         "escombreras": [{"id": "E", "x_km": 10, "y_km": 0, "costo_disposicion_t": 20_000}],
         "plantas": [{"id": "P", "x_km": 2, "y_km": 0, "costo_fijo": fijo, "capacidad_t": 1000, "costo_proceso_t": 15_000,
                      "rendimiento": 0.8, "valor_agregado_t": 30_000}],
         "costos": dict(COSTOS)}
    d.update(extra)
    return EscombrosRequest(**d)


def test_caso_a_mano():
    r = calcular_escombros(_caso())
    assert r["convencional"]["costo_total"] == pytest.approx(6_500_000)
    m = r["mina_urbana"]
    assert m["costo_total"] == pytest.approx(5_757_000)
    assert m["plantas_abiertas"] == ["P"]
    assert m["aprovechamiento"] == pytest.approx(0.74)
    assert m["desglose"]["transporte"] == pytest.approx(4 * 10_000 + 45 * 2_000 + 9 * 8_000)
    assert m["desglose"]["credito_agregado"] == pytest.approx(-36 * 30_000)
    assert r["ahorro_mina_urbana"] == pytest.approx(743_000)
    assert r["resultados"]["comparacion"]["valor"]["mas_barata"] == "mina urbana"


def test_planta_cara_no_se_abre():
    # Con costo fijo 2.000.000 la ruta por planta cuesta 1.937.000 > 1.350.000 → todo el pétreo a escombrera.
    m = calcular_escombros(_caso(fijo=2_000_000))["mina_urbana"]
    assert m["plantas_abiertas"] == []
    assert m["costo_total"] == pytest.approx(6_000_000 - 800_000 + 120_000 + 1_350_000)
    assert m["aprovechamiento"] == pytest.approx(1 / 50)


def test_meta_exigida_obliga_a_abrir_la_planta():
    # Meta 0,7: hace falta agregado ≥ 0,7·50 − 1 = 34 t. Con la planta abierta, cada tonelada a planta cuesta −1.400
    # (−7.000 + 0,2 × 28.000), así que van las 45 t: 6.000.000 − 800.000 + 120.000 + 1.937.000 = 7.257.000.
    sin = calcular_escombros(_caso(fijo=2_000_000, meta_aprovechamiento=0.7))
    assert sin["mina_urbana"]["cumple_meta"] is False
    assert any("por debajo de la meta" in a for a in sin["resultados"]["comparacion"]["advertencias"])
    con = calcular_escombros(_caso(fijo=2_000_000, meta_aprovechamiento=0.7, exigir_meta=True))["mina_urbana"]
    assert con["plantas_abiertas"] == ["P"] and con["cumple_meta"] is True
    assert con["costo_total"] == pytest.approx(7_257_000)


def test_asbesto_va_aparte_y_se_marca():
    # 50 m² de fibrocemento a 18 kg/m² = 0,9 t × 1.000.000 en las dos estrategias.
    costos = dict(COSTOS, kg_fibrocemento_m2=18)
    req = _caso(costos=costos, edificaciones=[{"id": "e1", "zona": "z", "tipologia": "mamposteria", "area_m2": 100,
                                               "anio_construccion": 1990, "fibrocemento_m2": 50, "x_km": 0, "y_km": 0},
                                              {"id": "e2", "zona": "z", "tipologia": "mamposteria", "area_m2": 10, "x_km": 0, "y_km": 1}])
    r = calcular_escombros(req)
    e1, e2 = r["edificaciones"]
    assert e1["asbesto_t"] == pytest.approx(0.9) and e1["sospecha_asbesto"]
    assert e2["sospecha_asbesto"] and e2["asbesto_t"] == 0
    assert r["convencional"]["desglose"]["asbesto"] == pytest.approx(900_000)
    assert r["mina_urbana"]["desglose"]["asbesto"] == pytest.approx(900_000)
    assert any("no declaran fibrocemento" in a for a in r["resultados"]["comparacion"]["advertencias"])


def test_capacidad_insuficiente_es_infactible():
    req = _caso(escombreras=[{"id": "E", "x_km": 10, "y_km": 0, "costo_disposicion_t": 20_000, "capacidad_t": 10}], plantas=[])
    r = calcular_escombros(req)
    assert r["convencional"]["factible"] is False and r["ahorro_mina_urbana"] is None


@pytest.mark.parametrize("cambio,mensaje", [
    ({"coeficientes": [dict(COEF, fraccion_resto=0.5)]}, "deben sumar 1"),
    ({"coeficientes": [dict(COEF, tipologia="otra")]}, "faltan coeficientes"),
    ({"edificaciones": [{"id": "e1", "zona": "z", "tipologia": "mamposteria", "area_m2": 1, "fibrocemento_m2": 5, "x_km": 0, "y_km": 0}]},
     "kg_fibrocemento_m2"),
    ({"exigir_meta": True}, "requiere meta_aprovechamiento"),
    ({"coeficientes": [dict(COEF, fuente="")]}, "fuente"),
])
def test_entradas_invalidas(cambio, mensaje):
    with pytest.raises(ValidationError, match=mensaje):
        _caso(**cambio)


def test_salida_no_autoriza_demoler():
    r = calcular_escombros(_caso())
    assert "no autoriza ninguna demolición" in r["aviso_escombros"]
    assert r["resultados"]["comparacion"]["advertencias"][0] == r["aviso_escombros"]


# ─── Referencias independientes ─────────────────────────────

def _d(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _constantes(req, masas, mina):
    c = req.costos
    area = sum(m.area for m in masas)
    k = area * (c.costo_demolicion_m2 + (c.sobrecosto_selectiva_m2 if mina else 0)) + sum(m.asbesto_t for m in masas) * c.costo_celda_asbesto_t
    return k - (sum(m.acero_t for m in masas) * c.precio_chatarra_t if mina else 0)


def _ref_sin_capacidad(req, mina):
    masas = estimar(req)
    tau = req.costos.costo_transporte_tkm * req.costos.factor_ruta
    E, P = req.escombreras, (req.plantas if mina else [])
    ce = lambda o: min(tau * _d(o, (e.x_km, e.y_km)) + e.costo_disposicion_t for e in E)
    mejor = math.inf
    for S in itertools.chain.from_iterable(itertools.combinations(range(len(P)), k) for k in range(len(P) + 1)):
        tot = sum(P[i].costo_fijo for i in S)
        for m in masas:
            o = (m.x, m.y)
            pet = m.petreo_t if mina else m.petreo_t + m.acero_t + m.resto_t
            op = [ce(o)] + [tau * _d(o, (P[i].x_km, P[i].y_km)) + P[i].costo_proceso_t - P[i].rendimiento * P[i].valor_agregado_t
                            + (1 - P[i].rendimiento) * ce((P[i].x_km, P[i].y_km)) for i in S]
            tot += pet * min(op) + (m.resto_t * ce(o) if mina else 0)
        mejor = min(mejor, tot)
    return mejor + _constantes(req, masas, mina)


def _ref_con_capacidad(req):
    """LP denso por subconjunto de plantas abiertas (solo mina urbana). Devuelve None si ninguno es factible."""
    masas = estimar(req)
    tau = req.costos.costo_transporte_tkm * req.costos.factor_ruta
    E, P = req.escombreras, req.plantas
    B, nE = len(masas), len(E)
    mejor = None
    for S in itertools.chain.from_iterable(itertools.combinations(range(len(P)), k) for k in range(len(P) + 1)):
        S = list(S); nS = len(S)
        # variables: pétreo b→planta s (B·nS), pétreo b→e (B·nE), resto b→e (B·nE), rechazo s→e (nS·nE)
        n = B * nS + 2 * B * nE + nS * nE
        iP = lambda b, s: b * nS + s
        iE = lambda b, e: B * nS + b * nE + e
        iR = lambda b, e: B * nS + B * nE + b * nE + e
        iG = lambda s, e: B * nS + 2 * B * nE + s * nE + e
        cst = np.zeros(n)
        for b, m in enumerate(masas):
            for s, p in enumerate(S):
                pl = P[p]; cst[iP(b, s)] = tau * _d((m.x, m.y), (pl.x_km, pl.y_km)) + pl.costo_proceso_t - pl.rendimiento * pl.valor_agregado_t
            for e, es in enumerate(E):
                cst[iE(b, e)] = cst[iR(b, e)] = tau * _d((m.x, m.y), (es.x_km, es.y_km)) + es.costo_disposicion_t
        for s, p in enumerate(S):
            for e, es in enumerate(E):
                cst[iG(s, e)] = tau * _d((P[p].x_km, P[p].y_km), (es.x_km, es.y_km)) + es.costo_disposicion_t
        Aeq, beq, Aub, bub = [], [], [], []
        for b, m in enumerate(masas):
            row = np.zeros(n); row[[iP(b, s) for s in range(nS)] + [iE(b, e) for e in range(nE)]] = 1; Aeq.append(row); beq.append(m.petreo_t)
            row = np.zeros(n); row[[iR(b, e) for e in range(nE)]] = 1; Aeq.append(row); beq.append(m.resto_t)
        for s, p in enumerate(S):
            row = np.zeros(n); row[[iG(s, e) for e in range(nE)]] = 1; row[[iP(b, s) for b in range(B)]] = -(1 - P[p].rendimiento)
            Aeq.append(row); beq.append(0)
            row = np.zeros(n); row[[iP(b, s) for b in range(B)]] = 1; Aub.append(row); bub.append(P[p].capacidad_t)
        for e, es in enumerate(E):
            if es.capacidad_t is not None:
                row = np.zeros(n); row[[iE(b, e) for b in range(B)] + [iR(b, e) for b in range(B)] + [iG(s, e) for s in range(nS)]] = 1
                Aub.append(row); bub.append(es.capacidad_t)
        r = linprog(cst, A_ub=np.array(Aub) if Aub else None, b_ub=bub or None, A_eq=np.array(Aeq), b_eq=beq, bounds=(0, None), method="highs")
        if r.status == 0:
            v = r.fun + sum(P[p].costo_fijo for p in S)
            mejor = v if mejor is None else min(mejor, v)
    return None if mejor is None else mejor + _constantes(req, masas, True)


def _aleatorio(rng, capacidades):
    nB, nP, nE = rng.randint(1, 4), rng.randint(0, 3), rng.randint(1, 2)
    tips = [dict(COEF, tipologia="m", t_por_m2=rng.uniform(0.3, 0.7)),
            dict(COEF, tipologia="c", t_por_m2=rng.uniform(0.8, 1.4), fraccion_petreo=0.85, fraccion_acero=0.08, fraccion_resto=0.07)]
    edif = [{"id": f"b{i}", "zona": "z", "tipologia": rng.choice("mc"), "area_m2": rng.uniform(50, 2000),
             "anio_construccion": 2023, "x_km": rng.uniform(0, 20), "y_km": rng.uniform(0, 20)} for i in range(nB)]
    tot = sum(e["area_m2"] for e in edif) * 1.4
    esc = [{"id": f"E{j}", "x_km": rng.uniform(0, 30), "y_km": rng.uniform(0, 30), "costo_disposicion_t": rng.uniform(5_000, 40_000),
            **({"capacidad_t": rng.uniform(0.2, 1.2) * tot} if capacidades and rng.random() < 0.7 else {})} for j in range(nE)]
    pl = [{"id": f"P{j}", "x_km": rng.uniform(0, 20), "y_km": rng.uniform(0, 20), "costo_fijo": rng.uniform(0, 3e7),
           "capacidad_t": rng.uniform(0.1, 1.0) * tot if capacidades else 1e9, "costo_proceso_t": rng.uniform(5_000, 25_000),
           "rendimiento": rng.uniform(0.5, 0.95), "valor_agregado_t": rng.uniform(0, 50_000)} for j in range(nP)]
    costos = dict(COSTOS, costo_transporte_tkm=rng.uniform(500, 2500), factor_ruta=rng.uniform(1, 1.6))
    return EscombrosRequest(edificaciones=edif, coeficientes=tips, escombreras=esc, plantas=pl, costos=costos)


@pytest.mark.parametrize("semilla", range(150))
def test_sin_capacidad_contra_enumeracion(semilla):
    req = _aleatorio(random.Random(semilla), capacidades=False)
    masas = estimar(req)
    for mina in (False, True):
        r = resolver_estrategia(req, masas, mina)
        assert r.factible
        assert r.costo_total == pytest.approx(_ref_sin_capacidad(req, mina), rel=1e-6, abs=1.0)


@pytest.mark.parametrize("semilla", range(60))
def test_con_capacidad_contra_lp_por_subconjunto(semilla):
    req = _aleatorio(random.Random(1000 + semilla), capacidades=True)
    ref = _ref_con_capacidad(req)
    r = resolver_estrategia(req, estimar(req), True)
    if ref is None:
        assert not r.factible
    else:
        assert r.factible and r.costo_total == pytest.approx(ref, rel=1e-6, abs=1.0)


def test_desglose_suma_el_total():
    for s in range(20):
        req = _aleatorio(random.Random(5000 + s), capacidades=False)
        for mina in (False, True):
            r = resolver_estrategia(req, estimar(req), mina)
            assert sum(r.desglose.values()) == pytest.approx(r.costo_total)


def test_cartera_maxima_responde_rapido():
    import time
    rng = random.Random(7)
    edif = [{"id": f"b{i}", "zona": f"z{i % 10}", "tipologia": "m", "area_m2": rng.uniform(50, 3000), "anio_construccion": 2023,
             "x_km": rng.uniform(0, 30), "y_km": rng.uniform(0, 30)} for i in range(300)]
    esc = [{"id": f"E{j}", "x_km": rng.uniform(0, 40), "y_km": rng.uniform(0, 40), "costo_disposicion_t": rng.uniform(5_000, 40_000),
            "capacidad_t": 2e5} for j in range(20)]
    pl = [{"id": f"P{j}", "x_km": rng.uniform(0, 30), "y_km": rng.uniform(0, 30), "costo_fijo": rng.uniform(1e7, 5e8),
           "capacidad_t": rng.uniform(1e4, 1e5), "costo_proceso_t": 15_000, "rendimiento": 0.8, "valor_agregado_t": 30_000} for j in range(15)]
    req = EscombrosRequest(edificaciones=edif, coeficientes=[dict(COEF, tipologia="m")], escombreras=esc, plantas=pl,
                           costos=COSTOS, meta_aprovechamiento=0.5)
    t = time.perf_counter()
    r = calcular_escombros(req)
    assert r["mina_urbana"]["factible"]
    assert time.perf_counter() - t < 60


def test_agotar_el_tiempo_no_es_inviable_739(monkeypatch):
    from types import SimpleNamespace

    from src import modelo
    monkeypatch.setattr(modelo, "milp", lambda *a, **k: SimpleNamespace(status=1, x=None, message="Time limit reached"))
    with pytest.raises(modelo.SinResolver, match="No significa que sea inviable"):
        calcular_escombros(_caso())


def test_la_masa_repartida_suma_la_generada_990():
    c = {**COEF, "fraccion_petreo": 0.9, "fraccion_acero": 0.02, "fraccion_resto": 0.075}
    m = estimar(_caso(coeficientes=[c]))[0]
    assert m.petreo_t + m.acero_t + m.resto_t == pytest.approx(m.toneladas, rel=1e-12) and m.toneladas == pytest.approx(50.0)


def test_sin_estrategia_factible_no_hay_mas_barata_777():
    chica = [{"id": "E", "x_km": 10, "y_km": 0, "costo_disposicion_t": 20_000, "capacidad_t": 6.0}]
    r = calcular_escombros(_caso(escombreras=chica))                       # 50 t no caben, pero el rechazo (9 + 4 t) tampoco
    assert r["resultados"]["comparacion"]["valor"]["mas_barata"] is None
    media = [{**chica[0], "capacidad_t": 20.0}]
    r = calcular_escombros(_caso(escombreras=media))                       # solo cabe el rechazo de la mina urbana
    c = r["resultados"]["comparacion"]
    assert not r["convencional"]["factible"] and c["valor"]["mas_barata"] == "mina urbana"


# ─── Balance del asbesto (#707) ─────────────────────────────

def _con_fibrocemento(anio, m2=500, **extra):
    # 500 m² a 20 kg/m² = 10 t, aparte de las 50 t de los coeficientes.
    return _caso(costos=dict(COSTOS, kg_fibrocemento_m2=20), edificaciones=[
        {"id": "e1", "zona": "z", "tipologia": "mamposteria", "area_m2": 100, "anio_construccion": anio, "fibrocemento_m2": m2,
         "x_km": 0, "y_km": 0}], **extra)


def test_el_asbesto_pesa_en_el_total_de_rcd_707():
    # A mano: agregado 36 + acero 1 = 37 t útiles. Sobre 60 t generadas, 0,6167; sobre las 50 t sin asbesto, 0,74.
    r = calcular_escombros(_con_fibrocemento(1990, meta_aprovechamiento=0.7))
    m = r["mina_urbana"]
    assert (r["toneladas_totales"], r["toneladas_asbesto"], r["toneladas_rcd"]) == pytest.approx((50, 10, 60))
    assert m["aprovechamiento"] == pytest.approx(37 / 60) and m["aprovechamiento_sin_asbesto"] == pytest.approx(0.74)
    assert m["cumple_meta"] is False
    assert any("depende del asbesto" in a for a in r["resultados"]["comparacion"]["advertencias"])


def test_exigir_la_meta_usa_el_total_con_asbesto_707():
    assert calcular_escombros(_con_fibrocemento(1990, meta_aprovechamiento=0.7, exigir_meta=True))["mina_urbana"]["factible"] is False
    assert calcular_escombros(_con_fibrocemento(1990, meta_aprovechamiento=0.6, exigir_meta=True))["mina_urbana"]["cumple_meta"] is True


@pytest.mark.parametrize("anio", [1990, None, 2023])
def test_cada_tonelada_llega_una_vez_a_un_destino_707(anio):
    r = calcular_escombros(_con_fibrocemento(anio))
    assert r["toneladas_rcd"] == pytest.approx(60)
    for nombre, vendido in (("convencional", 0.0), ("mina_urbana", 1.0)):          # 1 t de acero va a chatarra
        fl = r[nombre]["flujos"]
        assert sum(f["toneladas"] for f in fl if f["origen"] == "e1") + vendido == pytest.approx(60)
        celda = [f for f in fl if f["destino"] == "celda de seguridad"]
        assert sum(f["toneladas"] for f in celda) == pytest.approx(0 if anio == 2023 else 10)
        assert sum(f["toneladas"] for f in fl if f["destino"] == "P") <= 45 + 1e-9  # a la planta solo entra pétreo
