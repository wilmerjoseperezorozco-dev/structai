"""Lector, selección y estadística de validacion/medir_chile.py con fichas inventadas: ningún dato de Chile."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "validacion"))

import pytest

import medir_chile as m

ENC = [None, "SPT_ID", "Sample_ID", "Initial Depth (m)", "Final Depth (m)", "Percentage Passing (%)", None, None, None,
       "USCS Classification", "Moisture Content (%)", "Liquid Limit (%)", "Plastic Limit (%)", "Plasticity Index (%)"]
SUB = [None, None, None, None, None, "Sieve Nº4", "Sieve Nº10", "Sieve Nº 40", "Sieve Nº 200"] + [None] * 5


def ficha(golpes, nf=1.0, uscs="SM", ip="NP", finos=12, energia=60):
    spt = [[None, "SUMMARY"] + [None] * 6,
           [None, "SPT_ID", "Latitude", "Longitude", "Groundwater Table Depth (m)", "Hammer Energy (%)", "Bar Diameter (mm)", None],
           [None, 1, -36.0, -73.0, nf, energia, 60, None],
           [None, "SPT_ID", "Initial Depth (m)", "Final Depth (m)", "N1", "N2", "N3", "Nm"]]
    mu = [ENC, SUB]
    for i, n in enumerate(golpes):
        spt.append([None, 1, i + 0.5, i + 0.95, "-", "-", "-", n])
        mu.append([None, 1, f"M-{i}", i + 0.4, i + 1.0, 100, 90, 60, finos, uscs, "-", "-", "-", ip])
    return m.sondeos_de_ficha(spt, mu)


def sitio(golpes, licuo, pga=0.3, **k):
    return {"licuo": licuo, "sismo": "2010 Mw 8.8 Inventado", "mw": 8.8, "pga": pga, "lat": -36.0, "lon": -73.0,
            "sondeos": ficha(golpes, **k)}


def test_lee_golpes_agua_y_finos():
    b = ficha([5] * 12)["1"]
    assert len(b["golpes"]) == 12 and b["nf"] == 1.0 and b["muestras"][0][2:] == (12.0, "SM", None)
    assert m.perfil_completo(b) and m.freatico_valido(b) and m.fraccion_finos(b) == 1.0


@pytest.mark.parametrize("nf", [0, "-", None, 40])
def test_el_cero_y_la_casilla_vacia_no_son_nivel_freatico(nf):
    assert not m.freatico_valido(ficha([5] * 12, nf=nf)["1"])


def test_perfil_corto_solo_vale_si_llega_a_rechazo():
    assert not m.perfil_completo(ficha([5] * 7)["1"])
    assert m.perfil_completo(ficha([5] * 6 + [60])["1"])


def test_un_perfil_todo_plastico_no_es_evaluable():
    assert not m.evaluable(ficha([5] * 12, uscs="CL")["1"])
    assert not m.evaluable(ficha([5] * 12, ip=15)["1"])
    assert m.evaluable(ficha([5] * 12)["1"])


def test_las_copias_y_los_repetidos_no_cuentan_dos_veces():
    s = {"206": sitio([5] * 12, False), "88": sitio([5] * 12, True)}
    s["88"]["sondeos"]["2"] = s["88"]["sondeos"]["1"]
    assert m.seleccionar(s) == {"88": ["1"]}


def test_las_capas_son_contiguas_y_no_pasan_de_20_m():
    c = m.capas(ficha([5] * 30)["1"])
    assert c[0]["z0"] == 0.0 and c[-1]["z1"] <= 20.0
    assert all(a["z1"] == b["z0"] for a, b in zip(c, c[1:]))


def test_un_sondeo_con_mas_de_40_golpes_cabe_en_el_motor_sin_perder_la_capa_debil():
    b = ficha([20] * 12)["1"]
    b["golpes"] = [(0.2 + 0.4 * i, 0.6 + 0.4 * i, 3 if i == 20 else 20) for i in range(48)]
    c = m.capas(b)
    assert len(c) == 40 and min(x["n"] for x in c) == 3 and all(x["z1"] == y["z0"] for x, y in zip(c, c[1:]))
    assert len(m.solicitud(b, pga=0.3, mw=8.8).estratos) == 40


def test_el_motor_separa_una_arena_suelta_de_una_densa():
    suelta, densa = sitio([4] * 14, True), sitio([45] * 14, False)
    a, b = m.evaluar_sitio(suelta, ["1"]), m.evaluar_sitio(densa, ["1"])
    assert a["fs"] and a["lpi"] > 15 and not b["fs"] and b["lpi"] == 0


def test_energia_y_agua_mueven_el_resultado_en_el_sentido_fisico():
    d = sitio([14] * 14, True)
    assert m.evaluar_sitio(d, ["1"], f_pga=0.8)["lpi"] < m.evaluar_sitio(d, ["1"])["lpi"] < m.evaluar_sitio(d, ["1"], f_pga=1.25)["lpi"]
    assert m.solicitud(ficha([14] * 14, energia=90)["1"], pga=0.3, mw=8.8).estratos[5].n1_60 == pytest.approx(
        1.5 * m.solicitud(ficha([14] * 14)["1"], pga=0.3, mw=8.8).estratos[5].n1_60)


def test_estadistica_contra_valores_conocidos():
    assert m.cola_binomial(2, 2, 0.5) == 0.25
    lo, hi = m.intervalo_exacto(5, 10, 0.95)                       # Clopper–Pearson tabulado: 0,187–0,813
    assert (round(lo, 3), round(hi, 3)) == (0.187, 0.813)
    assert m.auc([3, 4], [1, 2]) == 1.0 and m.auc([1, 2], [1, 2]) == 0.5
    assert m.limites_decision(16, 23) == {"H1_min_detectados": 14, "H2_min_reconocidos": 16, "H2_max_en_contra": 7}


def test_resumen_completo_con_un_motor_que_acierta_y_con_datos_sin_senal():
    s = {f"A{i}": sitio([4] * 14, True) for i in range(16)} | {f"B{i}": sitio([45] * 14, False) for i in range(23)}
    sel = {k: ["1"] for k in s}
    r = m.resumir(s, sel)
    assert r["veredictos"] == {"H1": "CONFIRMADA", "H2": "CONFIRMADA", "H3": "CONFIRMADA", "H4": "NO_CONFIRMADA"}
    for i, v in enumerate(s.values()):                             # la misma arena suelta en todos: nada que separar
        v["sondeos"] = ficha([4] * 14)
    r = m.resumir(s, sel)
    assert r["veredictos"] == {"H1": "CONFIRMADA", "H2": "EN_CONTRA", "H3": "NO_CONFIRMADA", "H4": "NO_CONFIRMADA"}


def test_la_seleccion_publicada_es_la_de_las_reglas():
    e = json.load(open(m.AQUI / "chile_estructura.json", encoding="utf-8"))
    p = e["principal"]
    assert (p["sitios"], p["licuaron"], p["no_licuaron"], p["sondeos"]) == (42, 16, 23, 76)
    assert not {(s, k) for s, ks in p["seleccion"].items() for k in ks} & m.COPIAS


def test_el_informe_dice_lo_que_dio_la_medida():
    r = json.load(open(m.AQUI / "chile_resultados.json", encoding="utf-8"))
    p = r["principal"]
    assert p["veredictos"] == {"H1": "CONFIRMADA", "H2": "EN_CONTRA", "H3": "NO_CONFIRMADA", "H4": "NO_CONFIRMADA"}
    assert (p["detectados_fs"], p["licuaron"], p["reconocidos_fs"], p["no_licuaron"]) == (15, 16, 1, 23)
    assert {v["veredictos"]["H2"] for v in r.values()} == {"EN_CONTRA"}
    texto = (m.RAIZ / "docs/investigacion/RESULTADOS_LICUACION_CHILE.md").read_text(encoding="utf-8")
    assert "1 de 23 (4 %)" in texto and "15 de 16 (94 %)" in texto
