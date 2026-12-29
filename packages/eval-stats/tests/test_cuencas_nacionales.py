"""Drenaje, ubicación y criterios de #1568, con casos resueltos a mano."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "scripts", "hidro"))

import cuencas_nacionales as cn
import revalidar_cuencas as rv


def test_acumular_confluencia_y_pesos():
    # Dos afluentes bajan a la celda central, que sale por el sur; la esquina es «sin dato».
    d = np.array([[2, 255, 8], [1, 4, 16], [255, 0, 255]], dtype=np.uint8)
    uno, dos = cn.acumular(d, np.ones((3, 3)), np.full((3, 3), 2.0))
    assert uno.tolist() == [[1, 0, 1], [1, 5, 1], [0, 6, 0]]
    assert (dos == 2 * uno).all()


def test_acumular_conserva_el_area_en_una_red_al_azar():
    # Todas bajan una fila (S, SE u SO): lo que llega a la última fila es el total que no salió por los lados.
    rng = np.random.default_rng(1)
    d = rng.choice([2, 4, 8], size=(30, 20)).astype(np.uint8)
    d[:, 0], d[:, -1], d[-1] = 4, 4, 0
    a, = cn.acumular(d, np.ones(d.shape))
    assert a[-1].sum() == d.size


def test_ubicar_prefiere_el_rio_grande_solo_si_esta_cerca():
    assert cn.ubicar([10, 10_000], [0.1, 1.0]) == 1        # 1.000 veces más grande a 0,9 km
    assert cn.ubicar([10, 40], [0.1, 1.0]) == 0
    assert cn.ubicar([10, 1e9], [0.1, 5.1]) == 0           # fuera del radio


def test_celda_en_el_ecuador():
    alto, ancho = cn.tamano_celda(0.0)
    assert abs(alto - 110.574) < 0.01 and abs(ancho - 111.320) < 0.01


def test_rio_repartido():
    assert cn.rio_repartido("MAGDALENA (LOBA)", "BOLIVAR") and cn.rio_repartido("CAÑO CORREA", "BOLIVAR")
    assert not cn.rio_repartido("CAÑO CAMOA", "META") and not cn.rio_repartido("MAGDALENA", "HUILA")


def test_veredictos_en_los_bordes():
    ap = {"cobertura": 0.90, "por_region": {"Andina": {"n": 30, "cobertura": 0.80}, "Caribe": {"n": 5, "cobertura": 0.2}}}
    v = rv.veredictos(ap, 7.9, 1.69, {"n": 29, "cobertura": 1.0}, [-0.2, -0.01])
    assert v == {"H1": "CONFIRMADA", "H2": "CONFIRMADA", "H3": "CONFIRMADA", "H4": "NO_EVALUABLE", "H5": "CONFIRMADA"}
    ap["por_region"]["Andina"]["cobertura"] = 0.79
    v = rv.veredictos(ap, 8, 1.70, {"n": 30, "cobertura": 0.84}, [-0.2, 0.0])
    assert set(v.values()) == {"NO_CONFIRMADA"}


def test_los_veredictos_publicados_salen_de_las_cifras_publicadas():
    import json
    p = json.loads((rv.AQUI / "revalidar_cuencas_resultados.json").read_text(encoding="utf-8"))["principal"]
    c = p["ciega"]["10"]
    assert p["veredictos"] == rv.veredictos(p["aparte"]["10"], p["constantes"]["10"]["factor_superior"], c["factor_tipico"],
                                            c["por_region"]["Caribe"], p["M1_menos_B0_T10"]["ic95"])
    assert p["veredictos"]["H1"] == "NO_CONFIRMADA" and round(p["aparte"]["10"]["cobertura"] * p["n_aparte"]) == 121
    utiles = [r for r in cn.leer(rv.AQUI / "cuencas_nacionales.csv") if not r["motivo_exclusion"]]
    assert len(utiles) == p["n_calibracion"] + p["n_aparte"] == 398


def test_revision_de_ubicacion():
    import revision_ubicacion as ru
    assert ru.al_minuto(2.8333, -75.3167) and not ru.al_minuto(9.4339, -75.4314)
    lat, lon = np.array([2.90, 2.91, 2.92, 5.0]), np.full(4, -75.0)
    pares = ru.gemelas(lat, lon, np.array(["MICOS", "CEIBAS", "CEIBAS", "OTRO"]), np.array([225.0, 218.0, 100.0, 225.0]))
    assert pares == [(0, 1), (1, 0)]       # ni la misma corriente, ni otra área, ni la lejana


def test_la_revision_cubre_justo_las_estaciones_en_uso_sin_agua():
    from collections import Counter
    rev = cn.leer(cn.AQUI / "revision_falta_agua.csv")
    fila = {r["codigo"]: r for a in ("cuencas_nacionales.csv", "cuencas_sin_usar.csv") for r in cn.leer(cn.AQUI / a)}
    for r in rev:
        f = fila[r["codigo"]]
        assert not f["motivo_exclusion"] and f["conjunto"] == r["conjunto"]
        assert abs(float(f["escorrentia_mm"]) / float(f["lluvia_mm"]) - float(r["coeficiente"])) < 0.002
    viejas = {k for k, f in fila.items() if f["conjunto"] != "nueva" and not f["motivo_exclusion"] and float(f["escorrentia_mm"]) < 0.1 * float(f["lluvia_mm"])}
    assert viejas == {r["codigo"] for r in rev if r["conjunto"] != "nueva"}
    assert Counter(r["clase"] for r in rev) == {"area_de_otro_rio": 9, "agua_regulada_o_captada": 2, "registro_contradictorio": 1, "sin_resolver": 3}


def _est(codigo, rio, celda, camino, dist=0.1, cerca=1.0):
    return {"codigo": codigo, "rio": rio, "celda": celda, "camino": camino, "dist_km": dist, "cerca_km2": cerca}


def test_revision_red_marca_a_la_intrusa():
    import revision_red as rr
    # Canal 0→1→2 con áreas 100, 105 y 300 (en 2 recibe un río mayor); la quebrada cayó en la celda 1 del Ceibas.
    area = np.array([100.0, 105.0, 300.0])
    m = rr.revisar([_est("a", "CEIBAS", 0, [0, 1, 2]), _est("b", "QUEBRADA LOS MICOS", 1, [1, 2]), _est("c", "CEIBAS", 2, [2])], area)
    assert m == {"a": set(), "b": {"canal_ajeno"}, "c": {"paso_a_rio_mayor"}}


def test_revision_red_disputa_grande_y_salto():
    import revision_red as rr
    area = np.array([600.0, 610.0])
    m = rr.revisar([_est("a", "SALDANA", 0, [0, 1]), _est("b", "MECHE", 1, [1])], area)
    assert m == {"a": {"canal_disputado"}, "b": {"canal_disputado"}}
    m = rr.revisar([_est("q", "QUEBRADA SATE", 0, [0], dist=1.3, cerca=0.2)], area)
    assert m == {"q": {"menor_grande", "salto_lejano"}}


def test_aguas_abajo_y_salto_de_area():
    import revision_red as rr
    d = np.array([[1, 4], [255, 0]], dtype=np.uint8)
    assert rr.aguas_abajo(d, 0, 0) == [0, 1, 3]
    assert rr.entra_a_rio_mayor([10, 21]) and not rr.entra_a_rio_mayor([10, 20]) and not rr.entra_a_rio_mayor([10])


def test_la_revision_a_ciegas_encuentra_las_nueve_de_la_primera():
    clase = {r["codigo"]: r["clase"] for r in cn.leer(cn.AQUI / "revision_area_estaciones.csv")}
    primera = [r["codigo"] for r in cn.leer(cn.AQUI / "revision_falta_agua.csv") if r["clase"] == "area_de_otro_rio"]
    assert len(clase) == 494 and len(primera) == 9 and {clase[k] for k in primera} == {"area_ajena"}
    assert (list(clase.values()).count("area_ajena"), list(clase.values()).count("dudosa")) == (12, 12)


def test_un_ciclo_de_direcciones_se_rechaza():
    with pytest.raises(ValueError, match="2 celdas no se pudieron acumular"):
        cn.acumular(np.array([[1, 16]], dtype=np.uint8), np.ones((1, 2)))
