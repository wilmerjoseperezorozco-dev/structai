"""#524 F0: conformidad del concreto por ENSAYOS (NSR-10 C.5.6.2.4 y C.5.6.3.3) y f'cr (Tabla C.5.3.2.2).

Casos calculados a mano y preregistrados en el issue antes de implementar."""
import math
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.lab_agregados import DisenoMezclaACI, fcr_sin_historial
from src.lab_concreto import FC_MIN_GENERAL_MPA, AnalisisConcreto, CilindroConcreto

D150 = 150.0
AREA150 = math.pi * 75.0 ** 2


def _cil(id_, fc_mpa, muestra, dia, d=D150):
    """Cilindro cuya resistencia es exactamente fc_mpa (carga = fc·A)."""
    area = math.pi * (d / 2) ** 2
    colada = date(2026, 6, 1) + timedelta(days=dia)
    return CilindroConcreto(id_cilindro=id_, edad_dias=28, diametro_mm=d, carga_kN=fc_mpa * area / 1000.0,
                            fecha_colada=colada, fecha_ensayo=colada + timedelta(days=28), muestra=muestra)


def _analisis(fc, ensayos, d=D150):
    """ensayos: lista de listas con las resistencias de los cilindros de cada muestra, en orden de colada."""
    a = AnalisisConcreto(fc_diseno_MPa=fc, zona_sismica="ALTA")
    for k, cils in enumerate(ensayos):
        for j, f in enumerate(cils):
            a.agregar_cilindro(_cil(f"M{k}-{j}", f, f"M{k}", k, d))
    return a


def test_caso_a_tres_ensayos_conformes_c_5_6_3_3():
    r = _analisis(21.0, [[23, 23], [22, 22], [24, 24]]).verificar_conformidad()
    assert [e["fc_MPa"] for e in r["ensayos"]] == [23.0, 22.0, 24.0]
    assert r["criterio_1_ok"] is True and r["criterio_2_ok"] is True
    assert r["veredicto"].startswith("CONFORME")


def test_caso_b_promedio_de_tres_consecutivos_bajo_c_5_6_3_3_a():
    r = _analisis(21.0, [[22, 22], [20, 20], [20, 20]]).verificar_conformidad()
    assert r["criterio_2_ok"] is True                         # todos ≥ 21 − 3,5 = 17,5
    assert r["criterio_1_ok"] is False                        # (22+20+20)/3 = 20,67 < 21
    assert "NO CONFORME" in r["veredicto"]


def test_caso_c_se_evalua_el_ensayo_no_el_cilindro_suelto_c_5_6_2_4():
    """Cilindros de 25 y 16 MPa de una muestra: ensayo = 20,5 ≥ 17,5. Antes se rechazaba por el cilindro de 16."""
    r = _analisis(21.0, [[25, 16]]).verificar_conformidad()
    assert r["ensayos"][0]["fc_MPa"] == pytest.approx(20.5)
    assert r["criterio_2_ok"] is True
    assert r["criterio_1_ok"] is None
    assert "NO CONFORME" not in r["veredicto"] and "(a) NO EVALUABLE" in r["veredicto"]
    assert any("C.5.6.2.2" in n for n in r["notas"])


def test_caso_d_limite_0_90_fc_sobre_35_mpa_c_5_6_3_3_b():
    a = _analisis(42.0, [[37.5, 37.5]])
    assert a.limite_ensayo_individual() == pytest.approx(37.8)
    r = a.verificar_conformidad()
    assert r["criterio_2_ok"] is False and "NO CONFORME" in r["veredicto"]


@pytest.mark.parametrize("fc,fcr", [(18.0, 25.0), (21.0, 29.3), (35.0, 43.3), (40.0, 49.0)])
def test_caso_e_fcr_tabla_c_5_3_2_2(fc, fcr):
    assert fcr_sin_historial(fc) == pytest.approx(fcr)


def test_caso_f_dos_cilindros_de_100_no_forman_ensayo_c_5_6_2_4():
    r = _analisis(21.0, [[25, 25]], d=100.0).verificar_conformidad()
    assert r["ensayos"] == [] and r["criterio_2_ok"] is None
    assert "NO EVALUABLE" in r["veredicto"]
    r3 = _analisis(21.0, [[25, 25, 25]], d=100.0).verificar_conformidad()
    assert r3["ensayos"][0]["formato"] == "100x200"


def test_sin_muestra_agrupa_por_fecha_de_colada_y_lo_declara():
    a = AnalisisConcreto(fc_diseno_MPa=21.0, zona_sismica="ALTA")
    for j, f in enumerate((24, 26)):
        c = _cil(f"C{j}", f, None, 0)
        a.agregar_cilindro(c)
    r = a.verificar_conformidad()
    assert r["ensayos"][0]["fc_MPa"] == pytest.approx(25.0)
    assert any("fecha de colada" in n for n in r["notas"])


def test_fc_minimo_17_mpa_c_5_1_1():
    assert FC_MIN_GENERAL_MPA == 17.0


def test_mezcla_se_dosifica_para_fcr_c_5_3_2():
    m = DisenoMezclaACI(21.0, zona_sismica="ALTA").calcular()
    assert m["fcr_MPa"] == pytest.approx(29.3)
    tabla = dict(DisenoMezclaACI.TABLA_AC)
    esperado = tabla[28.0] + (29.3 - 28.0) / (31.5 - 28.0) * (tabla[31.5] - tabla[28.0])
    assert m["relacion_a_c"] == pytest.approx(round(esperado, 3))
