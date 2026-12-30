"""Preregistro de arcillas muy blandas: el programa se prueba con datos inventados, sin el registro real."""
import json
import math
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validacion"))
import arcillas_muy_blandas as a  # noqa: E402


def _ensayo(e0=3.0, razon=1.0, x=100_000.0, y=400_000.0, z=3.0, metodo="por_carga", gs=2.65, **mas):
    """Arcilla saturada cuya pendiente virgen es `razon` veces la de Azzouz, con preconsolidación en 40 kPa."""
    w = e0 / gs * 100
    cr = razon * a.cc_azzouz(e0) / (1 + e0) * 100
    env = [(s, 1.0 + 0.1 * cr * math.log10(s / 10) if s <= 40 else 1.0 + cr * (0.1 * math.log10(4) + math.log10(s / 40))) for s in (10, 20, 40, 80, 160, 320)]
    return {"perforacion": int(x + y), "x": x, "y": y, "z": z, "suelo": "klei", "organica": "nietOrganisch", "irregular": "nee", "metodo": metodo,
            "w": w, "densidad": gs * (1 + w / 100) / (1 + e0), "gs": gs, "env": env} | mas


def _campo(razon, e0, rng, n=20, x0=0.0):
    return [_ensayo(e0 + 0.1 * j, razon * math.exp(d + rng.normal(0, 0.1)), x=x0 + 10_000 * i + 100, z=j + 1.0)
            for i in range(n) for d in [rng.normal(0, 0.25)] for j in range(4)]


def test_vacios_y_formula():
    e, sr = a.vacios(100.0, 1.5, 2.7)
    assert e == pytest.approx(2.6) and sr == pytest.approx(2.7 / 2.6)
    assert a.vacios(100.0, 1.5, None)[0] == pytest.approx(2.65 * 2 / 1.5 - 1)
    assert a.cc_azzouz(3.0) == pytest.approx(1.10)


def test_envolvente_quita_descargas_y_recargas():
    p = [(10, 1.0), (20, 2.0), (40, 4.0), (20, 3.8), (40, 4.1), (80, 8.0), (None, 9.0), (160, None)]
    assert a.envolvente(p) == [(10, 1.0), (20, 2.0), (40, 4.0), (80, 8.0)]


def test_cc_recupera_la_pendiente_virgen():
    x = _ensayo(3.0, 1.5)
    assert a.cc_medido(x["env"], 3.0) == pytest.approx(1.5 * a.cc_azzouz(3.0), rel=1e-6)
    assert a.cc_medido(x["env"], 3.0, "final") == pytest.approx(1.5 * a.cc_azzouz(3.0), rel=1e-6)
    assert a.cc_medido(x["env"][:2], 3.0) is None                                     # sin tres cargas no hay ventana
    assert a.pendientes([(10, 1.0), (12, 2.0), (15, 3.0)]) == []                      # la ventana no llega al doble de carga


def test_curva_continua_da_la_misma_pendiente():
    s = np.geomspace(5, 700, 300)
    d = a.duplicar_carga([(float(v), float(1 + 30 * math.log10(v / 5))) for v in s])
    assert d[-1][0] == pytest.approx(700) and d[-2][0] == pytest.approx(350)
    assert max(a.pendientes(d)) == pytest.approx(0.30, rel=1e-3)
    assert a.duplicar_carga([(1.0, 0.1)]) == []


@pytest.mark.parametrize("cambio, esperado", [
    ({}, "blanda"), ({"suelo": "veen"}, None), ({"suelo": "kleiigVeen"}, None), ({"organica": "sterkOrganisch"}, None), ({"irregular": "ja"}, None),
    ({"gs": 2.1}, None), ({"w": None}, None), ({"densidad": 1.0}, None)])
def test_que_ensayos_entran(cambio, esperado):
    assert a.grupo(_ensayo() | cambio) == esperado


def test_grupos_por_vacios():
    assert [a.grupo(_ensayo(e)) for e in (0.5, 1.1, 2.0, 2.6, 6.5)] == [None, "normal", None, "blanda", None]


def test_utiles_sin_copias_ni_fracciones():
    x = _ensayo()
    fraccion = _ensayo(z=9.0) | {"env": [(s, e / 100) for s, e in x["env"]]}
    assert a.utiles([x, dict(x), fraccion, _ensayo(z=5.0) | {"env": []}], "blanda") == [x]


def test_una_zona_un_voto_y_minimo_de_tres():
    m = [{"x": 100.0, "y": 100.0, "y_ln": 1.0}] * 3 + [{"x": 30_100.0, "y": 100.0, "y_ln": 5.0}] * 2
    assert a.por_zona(m) == {(0, 0): 1.0}


@pytest.mark.parametrize("razon, esperado", [(1.6, "CONFIRMADA"), (0.95, "EN_CONTRA")])
def test_medida_reconoce_lo_que_se_puso(razon, esperado):
    rng = np.random.default_rng(3)
    ens = _campo(razon, 2.8, rng) + _campo(1.0, 0.9, rng, x0=500_000.0)
    r = a.medir(ens)
    assert r["veredictos"] == {"H1": esperado, "H2": esperado}
    assert r["blandas"]["razon"] == pytest.approx(razon, rel=0.25) and r["blandas"]["zonas"] == 20
    assert r["variantes"]["velocidad"] is None


@pytest.mark.parametrize("r, v", [
    ({"razon": 1.3, "inf95": 1.05, "sup95": 1.5}, "CONFIRMADA"), ({"razon": 1.3, "inf95": 0.95, "sup95": 1.5}, "NO_CONCLUYENTE"),
    ({"razon": 1.1, "inf95": 1.02, "sup95": 1.25}, "NO_CONCLUYENTE"), ({"razon": 1.05, "inf95": 1.01, "sup95": 1.15}, "EN_CONTRA")])
def test_reglas_de_veredicto(r, v):
    assert a.veredicto(r) == v


def test_contar_no_revela_resultados():
    rng = np.random.default_rng(1)
    uno, otro = (a.contar(_campo(r, 2.8, np.random.default_rng(1)) + _campo(1.0, 0.9, rng, x0=500_000.0), 0.4) for r in (1.0, 2.0))
    assert uno == otro and uno["blanda"]["zonas_con_3_o_mas"]["10"] == 20
    assert "razon" not in json.dumps(uno)


def test_potencia_crece_con_el_desfase():
    p = a.potencia(17, 0.4, np.random.default_rng(0), 200)
    assert p["1.0"]["CONFIRMADA"] < 0.12 < 0.85 < p["1.75"]["CONFIRMADA"]


def test_extraer_usa_la_curva_y_no_la_columna_resumida(tmp_path):
    """La columna strain_point24hours trae incrementos; la última lectura de cada curva trae lo acumulado."""
    ruta = tmp_path / "bro.gpkg"
    c = sqlite3.connect(ruta)
    c.executescript("""
    create table bro_point(bro_location_fk, x_or_lon, y_or_lat); insert into bro_point values(1,'123456.7','456789.1');
    create table bro_location(bro_location_pk, delivered_location_fk); insert into bro_location values(1,1);
    create table delivered_location(delivered_location_pk, borehole_research_fk); insert into delivered_location values(1,7);
    create table borehole_sample_analysis(borehole_sample_analysis_pk, borehole_research_fk); insert into borehole_sample_analysis values(1,7);
    create table investigated_interval(investigated_interval_pk, borehole_sample_analysis_fk, begin_depth, end_depth);
    insert into investigated_interval values(1,1,2.0,2.2),(2,1,3.0,3.2);
    create table investigated_material(investigated_interval_fk, geotechnical_soil_name, organic_matter_content_class);
    create table water_content_determination(water_content_determination_pk, investigated_interval_fk); insert into water_content_determination values(1,1),(2,2);
    create table determination_result(water_content_determination_fk, water_content); insert into determination_result values(1,110.0),(2,40.0);
    create table volumetric_mass_density_determination(investigated_interval_fk, volumetric_mass_density);
    insert into volumetric_mass_density_determination values(1,1.42),(2,1.8);
    create table volumetric_mass_density_solids_determination(investigated_interval_fk, volumetric_mass_density_solids);
    insert into volumetric_mass_density_solids_determination values(1,2.6);
    create table borehole_sample_description(borehole_sample_description_pk, borehole_research_fk); insert into borehole_sample_description values(1,7);
    create table descriptive_borehole_log(descriptive_borehole_log_pk, borehole_sample_description_fk); insert into descriptive_borehole_log values(1,1);
    create table layer(layer_pk, descriptive_borehole_log_fk, upper_boundary, lower_boundary); insert into layer values(1,1,0.0,2.5),(2,1,2.5,4.0);
    create table soil(layer_fk, geotechnical_soil_name, organic_matter_content_class); insert into soil values(1,'klei','zwakOrganisch'),(2,'veen',null);
    create table settlement_characteristics_determination(settlement_characteristics_determination_pk, investigated_interval_fk, determination_method, irregular_result);
    insert into settlement_characteristics_determination values(1,1,'samendrukkenBelastinggestuurd','nee'),(2,2,'samendrukkenSnelheidgestuurd',null);
    create table determination_step(determination_step_pk, settlement_characteristics_determination_fk, step_number, vertical_stress, strain_point24hours);
    insert into determination_step values(12,1,2,20.0,1.0),(11,1,1,10.0,2.0),(13,1,3,40.0,3.0),(21,2,1,null,null);
    create table height_change_during_settlement(height_change_during_settlement_pk, determination_step_fk); insert into height_change_during_settlement values(1,11),(2,12),(3,13);
    create table height_at_specific_state(height_change_during_settlement_fk, elapsed_time, vertical_strain);
    insert into height_at_specific_state values(1,86400,2.0),(1,0,0.0),(2,0,2.0),(2,86400,3.0),(3,86400,6.0),(3,0,3.0);
    create table stress_change_during_settlement(stress_change_during_settlement_pk, determination_step_fk); insert into stress_change_during_settlement values(1,21);
    create table stress_at_specific_settlement(stress_change_during_settlement_fk, elapsed_time, vertical_effective_stress, vertical_strain);
    insert into stress_at_specific_settlement values(1,1,10.0,1.0),(1,2,20.0,2.0),(1,3,19.0,2.1),(1,4,40.0,3.0),(1,5,80.0,4.0);
    """)
    c.commit()
    c.close()
    uno, dos = a.extraer(ruta)
    assert uno["env"] == [(10.0, 2.0), (20.0, 3.0), (40.0, 6.0)]
    assert (uno["suelo"], uno["organica"], uno["w"], uno["gs"], uno["x"], uno["metodo"]) == ("klei", "zwakOrganisch", 110.0, 2.6, 123456.7, "por_carga")
    assert (dos["suelo"], dos["gs"], dos["metodo"]) == ("veen", None, "velocidad")
    assert dos["env"] == [(pytest.approx(s), pytest.approx(e)) for s, e in ((10, 1), (20, 2), (40, 3), (80, 4))]


def test_resultados_publicados_cumplen_las_reglas():
    """Los veredictos guardados salen de las cifras guardadas."""
    d = json.loads((Path(a.__file__).parent / "arcillas_muy_blandas_resultados.json").read_text(encoding="utf-8"))
    assert d["veredictos"] == {"H1": a.veredicto(d["blandas"]), "H2": a.veredicto(d["blandas_frente_a_normales"])}
    assert d["veredictos"] == {"H1": "EN_CONTRA", "H2": "CONFIRMADA"}
    assert np.median(d["por_zona"]) == pytest.approx(d["blandas"]["razon"])
