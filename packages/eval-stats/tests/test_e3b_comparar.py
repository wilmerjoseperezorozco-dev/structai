"""Análisis fijado de E3b (#302), con registros inventados y resultado conocido."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts", "evaluacion"))

import e3b_comparar as e3b


def _res(prueba, ok, intento=1):
    return {"tipo": "resultado", "prueba": prueba, "intento": intento, "resultado": "passed" if ok else "failed"}


def _llam(prueba, **k):
    return {"tipo": "llamada", "prueba": prueba, "http": 200, "error": None, "segundos": 10.0, "tokens_entrada": 100, "fin": "stop",
            "respuesta": "x", **k}


def _brazo(aciertos, **k):
    ps = [f"tests/test_rag_nsr10_regresion.py::t[{i}]" for i in range(len(aciertos))]
    return [_res(p, a) for p, a in zip(ps, aciertos)], [_llam(p, **k) for p in ps]


def test_gana_el_reintento_y_se_conserva_el_primero():
    c = e3b.por_caso([_res("a", False), _res("a", True, 2), _res("b", True)])
    assert c["a"] == {"primero": False, "final": True, "intentos": 2} and c["b"]["intentos"] == 1
    with pytest.raises(ValueError, match="mezcla corridas"):
        e3b.por_caso([_res("a", True), _res("a", True)])


def test_mejora_peor_y_sin_diferencia():
    b, c = _brazo([0] * 20 + [1] * 20), _brazo([1] * 38 + [0] * 2)
    r = e3b.comparar(b, c, 40)
    assert r["decision"] == "MEJORA" and r["principal"]["diferencia"] == pytest.approx(18 / 40)
    assert (len(r["solo_candidato"]), len(r["solo_base"])) == (20, 2) == (r["principal"]["mcnemar"]["n01_solo_b"], r["principal"]["mcnemar"]["n10_solo_a"])
    assert e3b.comparar(c, b, 40)["decision"] == "PEOR"
    assert e3b.comparar(b, b, 40)["decision"] == "SIN_DIFERENCIA_DETECTADA"


def test_no_compara_corridas_incompletas():
    with pytest.raises(ValueError, match="no son comparables"):
        e3b.comparar(_brazo([1] * 3), _brazo([1] * 2), 3)


def test_un_fallo_del_servicio_no_cuenta_como_fallo_del_modelo():
    b, c = _brazo([1, 1, 1]), _brazo([1, 1, 0])
    c[1][2].update(http=500, error="caído")
    r = e3b.comparar(b, c, 3)
    assert r["principal"]["n"] == 2 and len(r["infraestructura"]) == 1 and r["solo_base"] == []


def test_se_ve_si_la_ventana_o_el_tope_cortaron():
    d = e3b.describir([_llam("a", tokens_entrada=16300), _llam("b", fin="length", respuesta=" ")])
    assert (d["cerca_de_la_ventana"], d["cortadas_por_num_predict"], d["respuestas_vacias"]) == (1, 1, 1)


def test_techo_y_minimo_detectable():
    b = _brazo([1] * 138 + [0] * 4)
    p = e3b.comparar(b, _brazo([1] * 134 + [0] * 4 + [1] * 4))["principal"]
    assert p["mejora_maxima_posible"] == pytest.approx(4 / 142)
    assert p["minimo_detectable_80"] == pytest.approx(2.8016 * 8 ** 0.5 / 142, rel=1e-3)
    assert e3b.efecto_minimo_detectable(142, 0) is None
