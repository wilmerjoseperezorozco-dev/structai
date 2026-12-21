"""Programación CPM/PDM y calendario (#446 F1–F2). Criterios preregistrados en el issue antes de implementar.

1. Identidad con un Bellman-Ford de camino más largo escrito aquí, en 500 redes aleatorias con las 4 relaciones.
2. Propiedades: HT ≥ 0, HL ≤ HT, cada ruta crítica listada es apretada y llega a T, siempre hay al menos una.
3. Dos redes resueltas a mano.
4. Ciclos nombrados y rechazos.
5. Festivos 2025 y 2026 idénticos al calendario oficial.
Pendiente declarado: ≥ 5 redes de ejemplo de textos públicos.
"""
import os
import random
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import schemas_salida as sal
from src.programacion import SolicitudProgramacion, festivos_colombia, programar


def _red(filas, **kw):
    """filas: (id, duración, [(pred, tipo, desfase), ...])"""
    return SolicitudProgramacion(actividades=[dict(id=i, duracion_dias=dd, predecesoras=[
        dict(predecesora=p, tipo=t, desfase_dias=l) for p, t, l in pr]) for i, dd, pr in filas], **kw)


def _por_id(r):
    return {a.id: a for a in r.valor.actividades}


# ── 1. Identidad con Bellman-Ford ───────────────────────────────────────────

def _bellman_ford(filas):
    """Restricciones IC_j − IC_i ≥ w como camino más largo; luego IT máximo con IT_i ≤ IT_j − w e IT_i ≤ T − d_i."""
    d = {i: dd for i, dd, _ in filas}
    arcos = []
    for j, _, pr in filas:
        for i, tipo, l in pr:
            w = {"FC": d[i] + l, "CC": l, "FF": d[i] + l - d[j], "CF": l - d[j]}[tipo]
            arcos.append((i, j, w))
    ic = {i: 0 for i in d}
    for _ in range(len(d) + 1):
        cambio = False
        for i, j, w in arcos:
            if ic[i] + w > ic[j]:
                ic[j], cambio = ic[i] + w, True
        if not cambio:
            break
    t = max(ic[i] + d[i] for i in d)
    it = {i: t - d[i] for i in d}
    for _ in range(len(d) + 1):
        cambio = False
        for i, j, w in arcos:
            if it[j] - w < it[i]:
                it[i], cambio = it[j] - w, True
        if not cambio:
            break
    return ic, it, t


def _red_aleatoria(rnd):
    n = rnd.randint(2, 40)
    filas = []
    for k in range(n):
        preds = rnd.sample(range(k), min(k, rnd.randint(0, 3)))
        pr = [(f"A{p}", rnd.choice(["FC", "CC", "FF", "CF"]), rnd.randint(-5, 10)) for p in preds]
        filas.append((f"A{k}", rnd.choice([0] + list(range(1, 20))), pr))
    return filas


def test_identidad_bellman_ford_500_redes():
    rnd = random.Random(446)
    for _ in range(500):
        filas = _red_aleatoria(rnd)
        r = programar(_red(filas))
        ic, it, t = _bellman_ford(filas)
        a = _por_id(r)
        assert r.valor.duracion_proyecto_dias == t
        assert {k: v.inicio_temprano for k, v in a.items()} == ic
        assert {k: v.inicio_tardio for k, v in a.items()} == it


# ── 2. Propiedades ──────────────────────────────────────────────────────────

def _req(tipo, l, ic_i, d_i, d_j):
    return {"FC": ic_i + d_i + l, "CC": ic_i + l, "FF": ic_i + d_i + l - d_j, "CF": ic_i + l - d_j}[tipo]


def test_propiedades_500_redes():
    rnd = random.Random(4460)
    for _ in range(500):
        filas = _red_aleatoria(rnd)
        r = programar(_red(filas))
        a, t = _por_id(r), r.valor.duracion_proyecto_dias
        assert all(x.holgura_total >= 0 and x.holgura_libre <= x.holgura_total for x in a.values())
        assert r.valor.rutas_criticas
        rel = {(j, i): (tipo, l) for j, _, pr in filas for i, tipo, l in pr}
        for ruta in r.valor.rutas_criticas:
            assert a[ruta[0]].inicio_temprano == 0 and a[ruta[-1]].fin_temprano == t
            ic = 0
            for x, y in zip(ruta, ruta[1:]):  # recorre la ruta: cada relación debe ser la que fija el inicio
                tipo, l = rel[(y, x)]
                ic = _req(tipo, l, ic, a[x].duracion_dias, a[y].duracion_dias)
                assert ic == a[y].inicio_temprano
            assert ic + a[ruta[-1]].duracion_dias == t
            assert all(a[x].critica for x in ruta)


# ── 3. A mano ───────────────────────────────────────────────────────────────

def test_red_fc_a_mano():
    # A(3) → B(4) → D(2); A → C(6) → D.  Ruta A-C-D = 11; B tiene holgura 2.
    r = programar(_red([("A", 3, []), ("B", 4, [("A", "FC", 0)]), ("C", 6, [("A", "FC", 0)]),
                        ("D", 2, [("B", "FC", 0), ("C", "FC", 0)])]))
    a = _por_id(r)
    assert r.valor.duracion_proyecto_dias == 11
    assert (a["B"].inicio_temprano, a["B"].inicio_tardio, a["B"].holgura_total, a["B"].holgura_libre) == (3, 5, 2, 2)
    assert (a["D"].inicio_temprano, a["D"].fin_tardio) == (9, 11)
    assert r.valor.rutas_criticas == [["A", "C", "D"]]


def test_red_cc_ff_con_desfase_a_mano():
    # Excavación E(10); tubería T(8) CC+3 y FF+2 de E; relleno R(5) FC de T; prueba P(1) FF+0 de R.
    # IC_T = máx(0+3, 10+2−8=4) = 4 → TT_T = 12; IC_R = 12 → TT_R = 17; P: FF+0 → TT_P ≥ 17 → IC_P = 16. T = 17.
    r = programar(_red([("E", 10, []), ("T", 8, [("E", "CC", 3), ("E", "FF", 2)]), ("R", 5, [("T", "FC", 0)]),
                        ("P", 1, [("R", "FF", 0)])]))
    a = _por_id(r)
    assert r.valor.duracion_proyecto_dias == 17
    assert [a[k].inicio_temprano for k in "ETRP"] == [0, 4, 12, 16]
    assert all(a[k].holgura_total == 0 for k in "ETRP")
    assert r.valor.rutas_criticas == [["E", "T", "R", "P"]]


# ── 4. Ciclos y rechazos ────────────────────────────────────────────────────

def test_ciclos_nombrados():
    with pytest.raises(ValueError, match="ciclo: A → B → A"):
        programar(_red([("A", 2, [("B", "FC", 0)]), ("B", 3, [("A", "FC", 0)])]))
    with pytest.raises(ValueError, match="ciclo") as e:
        programar(_red([("X", 1, []), ("A", 2, [("X", "FC", 0), ("D", "CC", 0)]), ("B", 1, [("A", "FC", 0)]),
                        ("C", 1, [("B", "FF", 0)]), ("D", 1, [("C", "FC", 0)])]))
    assert all(k in str(e.value) for k in "ABCD") and "X" not in str(e.value).split("ciclo")[1]


@pytest.mark.parametrize("hacer", [
    lambda: _red([("A", 2, []), ("A", 3, [])]),
    lambda: _red([("A", 2, [("Z", "FC", 0)])]),
    lambda: _red([("A", 2, [("A", "FC", 0)])]),
    lambda: _red([("A", 2, []), ("B", 1, [("A", "FC", 0), ("A", "FC", 2)])]),
    lambda: _red([("A", -1, [])]),
    lambda: _red([("A", 2, []), ("B", 1, [("A", "XX", 0)])]),
    lambda: SolicitudProgramacion(actividades=[dict(id="A", duracion_dias=1)], campo_nuevo=1),
    lambda: _red([("A", 1, [])], calendario=dict(fecha_inicio="2026-01-05", dias_laborables=[0, 0])),
    lambda: _red([("A", 1, [])], calendario=dict(fecha_inicio="2026-01-05", dias_laborables=[7])),
])
def test_rechazos(hacer):
    with pytest.raises(ValidationError):
        hacer()


# ── 5. Festivos y calendario ────────────────────────────────────────────────

OFICIAL = {
    2025: ["01-01", "01-06", "03-24", "04-17", "04-18", "05-01", "06-02", "06-23", "06-30", "07-20", "08-07", "08-18",
           "10-13", "11-03", "11-17", "12-08", "12-25"],
    2026: ["01-01", "01-12", "03-23", "04-02", "04-03", "05-01", "05-18", "06-08", "06-15", "06-29", "07-20", "08-07",
           "08-17", "10-12", "11-02", "11-16", "12-08", "12-25"],
}


@pytest.mark.parametrize("anio", [2025, 2026])
def test_festivos_oficiales(anio):
    assert [d.strftime("%m-%d") for d, _ in festivos_colombia(anio)] == OFICIAL[anio]


def test_calendario_salta_fines_de_semana_y_festivos():
    # Inicio lunes 2026-03-16; lunes 23 es San José trasladado. 6 días laborables: 16,17,18,19,20,24 → fin martes 24.
    r = programar(_red([("A", 6, []), ("H", 0, [("A", "FC", 0)])],
                       calendario=dict(fecha_inicio="2026-03-16")))
    a = _por_id(r)
    assert a["A"].fecha_inicio_temprano == date(2026, 3, 16) and a["A"].fecha_fin_temprano == date(2026, 3, 24)
    assert r.valor.fecha_fin_proyecto == date(2026, 3, 24)
    assert a["H"].fecha_inicio_temprano == a["H"].fecha_fin_temprano == date(2026, 3, 24)  # #799: cierra el mismo día
    assert r.valor.festivos_en_el_periodo == [date(2026, 3, 23)]
    r = programar(_red([("A", 6, [])], calendario=dict(fecha_inicio="2026-03-16", dias_laborables=[0, 1, 2, 3, 4, 5],
                                                       festivos_colombia=False)))
    assert _por_id(r)["A"].fecha_fin_temprano == date(2026, 3, 21)


def test_salida_tipada_rechaza_claves_no_declaradas():
    d = programar(_red([("A", 3, [])])).model_dump()
    d["valor"]["actividades"][0]["campo_nuevo"] = 1
    with pytest.raises(ValidationError):
        sal.ResultadoProgramacion.model_validate(d)


def test_fin_del_proyecto_nunca_antes_de_un_hito_ni_de_una_actividad():
    """#799. Con hito intermedio, terminal, de arranque, desfase, y una red solo de hitos."""
    cal = dict(fecha_inicio="2026-03-20")            # viernes; el lunes 23 es festivo
    red = [("I", 0, []), ("A", 1, [("I", "FC", 0)]), ("H", 0, [("A", "FC", 0)]), ("B", 2, [("H", "FC", 0)]),
           ("F", 0, [("B", "FC", 1)])]
    r = programar(_red(red, calendario=cal))
    a = _por_id(r)
    assert a["I"].fecha_inicio_temprano == a["A"].fecha_inicio_temprano == date(2026, 3, 20)
    assert a["H"].fecha_fin_temprano == date(2026, 3, 20)                     # viernes, no el martes siguiente
    assert a["B"].fecha_inicio_temprano == date(2026, 3, 24)
    assert a["F"].fecha_fin_temprano == r.valor.fecha_fin_proyecto == date(2026, 3, 26)
    for tipo in ("FC", "CC", "FF", "CF"):
        r = programar(_red([("A", 3, []), ("M", 0, [("A", tipo, 2)])], calendario=cal))
        assert all(x.fecha_fin_temprano <= r.valor.fecha_fin_proyecto for x in r.valor.actividades), tipo
    r = programar(_red([("X", 0, []), ("Y", 0, [("X", "FC", 0)])], calendario=cal))
    assert r.valor.fecha_fin_proyecto == _por_id(r)["Y"].fecha_fin_temprano == date(2026, 3, 20)
