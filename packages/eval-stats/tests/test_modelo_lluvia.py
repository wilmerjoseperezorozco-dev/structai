"""Prueba preparada del modelo de área y lluvia (#1568), con datos sintéticos de respuesta conocida."""
import os
import sys

import numpy as np
import pytest

RAIZ = os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts")
sys.path[:0] = [os.path.join(RAIZ, "hidro"), os.path.join(RAIZ, "satelite")]

import modelo_lluvia as ml


def test_ajustar_recupera_la_ley_exacta():
    rng = np.random.default_rng(0)
    a, p = rng.uniform(10, 1e4, 40), rng.uniform(800, 7000, 40)
    assert np.allclose(ml.ajustar(a, p, np.exp(-6) * a ** 0.6 * p ** 1.1), [-6, 0.6, 1.1])


def test_media_por_bloques_pesa_cada_estacion_igual():
    r = ml.media_por_bloques(np.array([1.0, 1.0, 1.0, 5.0]), np.array(["a", "a", "a", "b"]))
    assert r["media"] == 2.0 and r["bloques"] == 2 and r["ic95"] == [1.0, 5.0]


def _r(media, hi, n=100, b=30):
    return {"media": media, "ic95": [-1.0, hi], "n": n, "bloques": b}


def _c(c, andina=0.9, n=50):
    return {"cobertura": c, "por_region": {"Andina": {"n": n, "cobertura": andina}}}


@pytest.mark.parametrize("union,nuevas,cob,h1,h2", [
    (_r(-.1, -.01), _r(-.1, .1), _c(.85), "CONFIRMADA", "CONFIRMADA"),
    (_r(-.1, 0.0), _r(-.1, .1), _c(.849), "NO_CONFIRMADA", "NO_CONFIRMADA"),
    (_r(-.1, -.01), _r(.01, .1), _c(.98), "NO_CONFIRMADA", "NO_CONFIRMADA"),
    (_r(-.1, -.01), _r(-.1, .1), _c(.9, .79), "CONFIRMADA", "NO_CONFIRMADA"),
    (_r(-.1, -.01), _r(-.1, .1), _c(.9, .5, 29), "CONFIRMADA", "CONFIRMADA"),
    (_r(-.1, -.01), _r(-.1, .1, n=59), _c(.9), "NO_EVALUABLE", "NO_EVALUABLE"),
    (_r(-.1, -.01), _r(-.1, .1, b=19), _c(.9), "NO_EVALUABLE", "NO_EVALUABLE")])
def test_veredictos_en_los_bordes(union, nuevas, cob, h1, h2):
    assert ml.veredictos(union, nuevas, cob) == {"H1": h1, "H2": h2}


def test_crecientes_descarta_series_cortas_y_repetidas():
    assert ml.crecientes({2000 + i: 10.0 + i for i in range(14)}) == "menos_de_15_anios"
    assert ml.crecientes({2000 + i: 10.0 + i // 2 for i in range(20)}) == "valores_repetidos"


def test_crecientes_recupera_una_gumbel():
    x = np.random.default_rng(3).gumbel(100, 20, 2000)
    q = ml.crecientes(dict(enumerate(x.tolist())))
    assert q["10"] == pytest.approx(100 - 20 * np.log(-np.log(0.9)), rel=0.03)


def test_lo_congelado_sale_solo_de_la_calibracion_publicada():
    import json
    k = json.loads((ml.AQUI / "modelo_lluvia_congelado.json").read_text(encoding="utf-8"))
    b0 = json.loads((ml.AQUI / "revalidar_cuencas_resultados.json").read_text(encoding="utf-8"))["principal"]
    assert k["n"] == b0["n_calibracion"] and k["B0"] == b0["constantes"]


def test_las_estaciones_nuevas_no_estaban_en_ningun_ajuste():
    import json
    fq = json.loads((ml.AQUI.parent / "satelite" / "frecuencia_crecientes_ideam.json").read_text(encoding="utf-8"))
    nuevas = {r["codigo"] for r in ml.cn.leer(ml.AQUI / "cuencas_sin_usar.csv")}
    assert nuevas and not nuevas & {e["codigo"] for e in fq}


def test_los_veredictos_publicados_salen_de_las_cifras_publicadas():
    import json
    r = json.loads((ml.AQUI / "modelo_lluvia_resultados.json").read_text(encoding="utf-8"))
    u, n = r["union"]["10"], r["nuevas"]["10"]
    assert r["veredictos"] == ml.veredictos(u, n, n["cobertura_M1"]) == {"H1": "CONFIRMADA", "H2": "NO_CONFIRMADA"}
    andina = n["cobertura_M1"]["por_region"]["Andina"]
    assert (u["n"], n["n"], round(andina["cobertura"] * andina["n"]), andina["n"]) == (236, 95, 36, 46)
    assert n["ic95"][1] > 0     # la mejora no es concluyente en las nuevas solas: hay que decirlo


def test_contraste_de_areas_con_un_caso_a_mano():
    import causa_falla_intervalo as cf
    f = {"motivo_exclusion": "", "lluvia_mm": "2000", "escorrentia_mm": "1000", "area_km2": "100"}
    # A: área automática 10 veces mayor, el coeficiente aparente cae de 0,5 a 0,05. B: área correcta. C: no está en la referencia.
    r = cf.contraste_areas([{**f, "codigo": "A", "area_auto_km2": "1000"}, {**f, "codigo": "B", "area_auto_km2": "100"},
                            {**f, "codigo": "C", "area_auto_km2": "100"}], {"A": 100.0, "B": 100.0})
    assert (r["comparables"], r["infladas"], r["infladas_detectadas"], r["buenas"], r["falsas_alarmas"]) == (2, 1, 1, 1, 0)


def test_el_ruido_baja_con_mas_anios():
    import causa_falla_intervalo as cf
    x = np.random.default_rng(2).gumbel(100, 30, 200)
    assert cf.ruido_ln_q10((x, 1)) < 0.6 * cf.ruido_ln_q10((x[:15], 1))
