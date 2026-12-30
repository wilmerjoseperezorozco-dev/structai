"""#418 F2: el cortante del nudo DES (C.21.7) dentro del orquestador de pórtico plano. Preregistro en el issue."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import diseno_integral as di
from src.diseno_portico import ProyectoPortico

GRILLA = ((250.0, 300.0, 350.0), (500.0, 600.0, 700.0, 800.0))
COLS = (400, 500, 600)


def proyecto(**kw):
    base = dict(luces_m=(6.0, 6.0), alturas_piso_m=(3.2, 3.0), carga_muerta_kn_m=22.0, carga_viva_kn_m=8.0,
                municipio="Pereira", departamento="Risaralda", perfil_suelo="D", capacidad="DES")
    base.update(kw)
    return ProyectoPortico(**base)


@pytest.fixture(scope="module")
def informe():
    return di.diseno_integral(proyecto(), grilla=GRILLA, columnas_mm=COLS)


def _mat():
    return di._viga.Materiales(fc=21.0, fy=420.0, fyt=420.0)


def _a_mano(dv, c, mat, h_m, interior):
    """Cuenta independiente de la utilización de un nudo (C.21.7.2.1, C.21.7.4.1, C.9.3.4(c))."""
    a = di._viga.AREA_MM2[dv.dia]
    an, ap = dv.n_sup * a, dv.n_inf * a
    d = dv.h - 40 - di._viga.DIAMETRO_MM[dv.estribo_dia] - di._viga.DIAMETRO_MM[dv.dia] / 2

    def mpr(As):
        aa = As * 1.25 * mat.fy / (0.85 * mat.fc * dv.b)
        return As * 1.25 * mat.fy * (d - aa / 2) / 1e6
    if interior:
        vu = 1.25 * mat.fy * (an + ap) - (mpr(an) + mpr(ap)) / h_m * 1000
        gamma = 1.2 if dv.b >= 0.75 * c else 1.0
    else:
        vu = 1.25 * mat.fy * max(an, ap) - max(mpr(an), mpr(ap)) / h_m * 1000
        gamma = 1.0
    return vu / (0.85 * gamma * math.sqrt(mat.fc) * c * c)


def test_optimo_des_cumple_el_nudo_c_21_7_4_1(informe):
    o = informe.optimo
    assert o is not None
    u = di.nudos_des(o.viga, o.c, _mat(), 3.2, 3, 40.0)
    assert u <= 1.0
    esperado = max(_a_mano(o.viga, o.c, _mat(), 3.2, True), _a_mano(o.viga, o.c, _mat(), 3.2, False))
    assert u == pytest.approx(esperado, rel=1e-9)


def test_un_solo_vano_solo_tiene_nudos_exteriores_c_21_7_2_1(informe):
    o = informe.optimo
    assert di.nudos_des(o.viga, o.c, _mat(), 3.2, 2, 40.0) == pytest.approx(_a_mano(o.viga, o.c, _mat(), 3.2, False), rel=1e-9)


def test_vcol_cero_es_mas_exigente_c_21_7_2_1(informe, monkeypatch):
    o = informe.optimo
    u = di.nudos_des(o.viga, o.c, _mat(), 3.2, 3, 40.0)
    monkeypatch.setattr(di, "VCOL_COMPATIBLE", False)
    assert di.nudos_des(o.viga, o.c, _mat(), 3.2, 3, 40.0) > u


def test_quitar_el_nudo_nunca_encarece_c_21_7_4_1(informe, monkeypatch):
    monkeypatch.setattr(di, "nudos_des", lambda *a, **k: 0.0)
    sin = di.diseno_integral(proyecto(), grilla=GRILLA, columnas_mm=COLS)
    assert sin.optimo.costo_directo <= informe.optimo.costo_directo + 1e-6


def test_dmo_no_chequea_el_nudo(monkeypatch):
    llamadas = []
    monkeypatch.setattr(di, "nudos_des", lambda *a, **k: llamadas.append(1) or 0.0)
    di.diseno_integral(proyecto(capacidad="DMO", municipio="Barranquilla", departamento="Atlántico"), grilla=GRILLA,
                       columnas_mm=COLS)
    assert not llamadas


def test_supuestos_declaran_el_nudo():
    assert any("C.21.7.4.1" in s and "#418" in s for s in di.SUPUESTOS)
    assert not any("No se diseñan nudos" in s for s in di.SUPUESTOS)


def test_optimo_des_incluye_los_estribos_del_nudo_c_21_7_3_1(informe):
    o = informe.optimo
    r = di.refuerzo_nudo_des(o.columna, o.viga, _mat(), 40.0)
    assert not r.reducido and r.cumple and o.juegos_nudo == r.n_juegos > 0     # pórtico plano: nunca C.21.7.3.2
    assert o.costo_columnas == pytest.approx(di.costo_columnas(proyecto(), o.columna, 3, o.juegos_nudo))
    assert o.costo_columnas > di.costo_columnas(proyecto(), o.columna, 3, 0)


def test_dmo_suma_los_estribos_de_c_11_10_2_516():
    # #516 reemplaza el «DMO no suma estribos de nudo» de #418
    inf = di.diseno_integral(proyecto(capacidad="DMO", municipio="Barranquilla", departamento="Atlántico"), grilla=GRILLA,
                             columnas_mm=COLS)
    o = inf.optimo
    r = di.refuerzo_nudo_dmo(o.columna, o.viga, _mat())
    assert r.cumple and o.juegos_nudo == r.n_juegos > 0
    assert o.costo_columnas == pytest.approx(di.costo_columnas(proyecto(), o.columna, 3, o.juegos_nudo))


def test_dmi_no_suma_estribos_de_nudo_ni_ancla():
    assert di._juegos_nudo("DMI", None, None, None, 40.0) == 0
    assert di.anclaje_nudo("DMI", None, 100.0, None, 40.0)


@pytest.mark.parametrize("cap", ["DES", "DMO"])
def test_el_optimo_ancla_el_gancho_en_la_columna_516(cap, informe):
    kw = {} if cap == "DES" else dict(capacidad="DMO", municipio="Barranquilla", departamento="Atlántico")
    o = informe.optimo if cap == "DES" else di.diseno_integral(proyecto(**kw), grilla=GRILLA, columnas_mm=COLS).optimo
    a = di._nudo.anclaje_gancho_nudo(nivel=cap, dia=o.viga.dia, fy=420.0, fc=21.0, hc=o.c, recubrimiento=40.0)
    assert a.cumple


def test_quitar_el_anclaje_nunca_encarece_516(informe, monkeypatch):
    monkeypatch.setattr(di, "anclaje_nudo", lambda *a, **k: True)
    sin = di.diseno_integral(proyecto(), grilla=GRILLA, columnas_mm=COLS)
    assert sin.optimo.costo_directo <= informe.optimo.costo_directo + 1e-6


def test_supuestos_declaran_el_refuerzo_del_nudo():
    assert any("C.21.7.3.1" in s and "C.21.7.5.1" in s and "C.11.10.2" in s and "#516" in s for s in di.SUPUESTOS)
    assert not any("No se verifica el anclaje" in s for s in di.SUPUESTOS)


def test_pareto_cuenta_el_acero_del_nudo_c_21_7_3(informe):
    import dataclasses
    from src import optimizador_pareto as op
    o = informe.optimo
    con, sin = op.cantidades_portico(proyecto(), o), op.cantidades_portico(proyecto(), dataclasses.replace(o, juegos_nudo=0))
    esperado = 3 * 2 * o.juegos_nudo * op._cc.acero_juego_columna_kg(o.columna, 40.0)    # 3 ejes × 2 entrepisos
    assert con.acero_kg - sin.acero_kg == pytest.approx(esperado)
