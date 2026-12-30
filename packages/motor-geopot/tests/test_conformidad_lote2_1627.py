"""Casos que daban CONFORME o una clase de más sin serlo (#524, #1007, #791, #357, #447)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from datetime import date, timedelta

import pytest
from pydantic import ValidationError

import src as g
from src.consolidacion import SolicitudConsolidacion, consolidacion
from src.lab_concreto import AnalisisConcreto, CilindroConcreto
from src.lab_suelos import EnsayoCBR
from src.resistencia_corte import SolicitudTriaxial, triaxial
from src.sismica import zona_sismica

D = date(2026, 6, 1)


def cil(id_, muestra, mpa, dia=D, dias=28, **k):
    return CilindroConcreto(id_, dias, 150.0, mpa * 3.141592653589793 * 75**2 / 1000, dia, dia + timedelta(days=28), muestra=muestra, **k)


def lote(muestras, fc=28.0):
    a = AnalisisConcreto(fc, "BAJA", capacidad_disipacion="DMI")
    for nombre, mpa, dia, sec in muestras:
        for k in (1, 2):
            a.agregar_cilindro(cil(f"{nombre}{k}", nombre, mpa, dia, secuencia=sec))
    return a.verificar_conformidad()


REAL = [("A", 25), ("D", 25), ("E", 30), ("B", 30), ("C", 30), ("F", 30)]      # el orden en que se tomaron


def test_mismo_dia_sin_orden_no_se_declara_conforme():
    r = lote([(n, f, D, None) for n, f in sorted(REAL)])
    assert r["criterio_1_ok"] is None and r["aceptacion_ensayos_c5633"] == "no_evaluable"
    assert not r["veredicto"].startswith("CONFORME") and any("secuencia" in n for n in r["notas"])


def test_con_el_orden_dado_manda_ese_orden_aunque_lleguen_revueltos():
    r = lote(sorted((n, f, D, k) for k, (n, f) in enumerate(REAL, 1)))
    assert r["criterio_1_ok"] is False and "26.667" in r["fallas"][0]
    assert [e["muestra"] for e in r["ensayos"]] == [n for n, _ in REAL]


def test_una_muestra_sin_orden_deja_dudoso_todo_el_dia():
    assert lote([(n, f, D, None if n == "F" else k) for k, (n, f) in enumerate(REAL, 1)])["criterio_1_ok"] is None


def test_si_ningun_orden_puede_fallar_o_cumplir_no_hace_falta_la_secuencia():
    assert lote([(n, 30, D, None) for n, _ in REAL])["veredicto"].startswith("CONFORME")
    assert lote([(n, 26, D, None) for n, _ in REAL])["criterio_1_ok"] is False


def test_dias_distintos_no_dependen_del_nombre():
    r = lote([(n, f, D + timedelta(days=k), None) for k, (n, f) in enumerate(REAL)])
    assert r["criterio_1_ok"] is False


def test_el_promedio_se_compara_sin_redondear():
    r = lote([("A", 27.996, D, 1), ("B", 27.996, D, 2), ("C", 27.996, D, 3)])
    assert r["criterio_1_ok"] is False and r["ensayos"][0]["fc_MPa"] == 28.0


def _cuerpo(**k):
    return dict(dict(id_cilindro="c", edad_dias=28, diametro_mm=150, carga_kN=550, fecha_colada="2026-01-01",
                     fecha_ensayo="2026-01-29", muestra="M"), **k)


def test_cilindro_repetido_se_rechaza_en_motor_y_esquema():
    with pytest.raises(ValidationError, match="repetido"):
        g.ConcretoRequest(fc_diseno_MPa=28, zona_sismica="BAJA", cilindros=[_cuerpo(), _cuerpo()])
    a = AnalisisConcreto(28, "BAJA")
    a.agregar_cilindro(cil("c", "M", 30))
    with pytest.raises(ValueError, match="repetido"):
        a.agregar_cilindro(cil("c", "M", 30))
    a.agregar_cilindro(cil("c", "N", 30))                 # los laboratorios repiten 1, 2, 3 en cada muestra


@pytest.mark.parametrize("ensayo,ok", [("2026-01-02", False), ("2025-12-31", False), ("2026-01-27", False), ("2026-01-28", True),
                                       ("2026-01-29", True), ("2026-01-30", True), ("2026-01-31", False)])
def test_la_edad_declarada_tiene_que_cuadrar_con_las_fechas(ensayo, ok):
    if ok:
        g.CilindroInput(**_cuerpo(fecha_ensayo=ensayo))
    else:
        with pytest.raises(ValidationError, match="edad declarada"):
            g.CilindroInput(**_cuerpo(fecha_ensayo=ensayo))


def test_cbr_decide_sin_redondear():
    c = EnsayoCBR("a", 13.34 * 0.0596, 20.01 * 0.05, 1.8, 10)
    assert c.cbr_diseno == 6.0 and c.clasificacion_subrasante.startswith("S1")
    assert EnsayoCBR("b", 13.34, 20.01 * 1.0004, 1.8, 10).criterio_cbr == "2.54mm_requiere_repeticion"
    assert EnsayoCBR("c", 13.34 * 0.06, 20.01 * 0.05, 1.8, 10).clasificacion_subrasante.startswith("S2")


@pytest.mark.parametrize("d", [dict(municipio="Villavicencio", departamento="Meta"), dict(municipio="Villavicencio"),
                               dict(departamento="Meta")])
def test_codigo_dane_que_contradice_el_nombre(d):
    with pytest.raises(ValidationError, match="corrija uno"):
        g.ZonaSismicaRequest(codigo_dane="11001", **d)
    assert "error" in zona_sismica(codigo_dane="11001", **d)


@pytest.mark.parametrize("d", [dict(codigo_dane="11001", municipio="Bogotá", departamento="Cundinamarca"),
                               dict(codigo_dane="13001", municipio="Cartagena", departamento="Bolívar"),
                               dict(codigo_dane="50001", municipio="villavicencio", departamento="META"),
                               dict(codigo_dane="54001", municipio="Cúcuta", departamento="Norte de Santander")])
def test_nombres_validos_con_su_codigo(d):
    assert g.consultar_zona_sismica(g.ZonaSismicaRequest(**d))["codigo_dane"] == d["codigo_dane"]


def test_uu_disperso_lleva_la_reserva_en_el_dato():
    def su(q):
        return triaxial(SolicitudTriaxial(tipo="UU", ensayos=[dict(sigma3_kpa=100 * (k + 1), desviador_falla_kpa=x) for k, x in enumerate(q)])).valor.para_motores
    assert any("15 %" in a for a in su((200, 400, 600)).advertencias) and su((200, 202, 204)).advertencias == []


T = [1, 2, 4, 8, 15, 30, 60, 120, 240]
SUBE = [.01, .04, .09, .16, .23, .30, .32, .33, .34]


def _consol(sigma, defs):
    pts = [(10, .98), (20, .95), (40, .92), (80, .85), (160, .78), (320, .71)]
    return consolidacion(SolicitudConsolidacion(e0=1.0, puntos=[dict(sigma_v_kpa=a, e=b) for a, b in pts], escalones_tiempo=[dict(
        sigma_v_kpa=sigma, altura_drenaje_mm=10, lecturas=[dict(t_min=t, deformacion_mm=d) for t, d in zip(T, defs)])]))


def test_cv_solo_de_escalones_virgenes_y_monotonos():
    bien = _consol(160, SUBE).valor.para_motores
    assert bien.cv_m2_dia > 0
    # del Cv no hay reservas; las de Cr y σ'p de esta curva sí viajan con el dato (#447)
    assert not any("Cv" in a or "recompresión, y" in a or "misma muestra" in a for a in bien.advertencias)
    recomp = _consol(10, SUBE)
    assert recomp.valor.cv_por_escalon[0].cv_taylor_m2_dia > 0                          # el laboratorio sí lo ve
    assert recomp.valor.para_motores.cv_m2_dia is None and any("son de recompresión" in a for a in recomp.valor.para_motores.advertencias)
    fuera = _consol(9999, SUBE).valor.para_motores
    assert fuera.cv_m2_dia > 0 and any("misma muestra" in a for a in fuera.advertencias)
    baja = _consol(160, SUBE[:7] + [.31, .33])
    assert baja.valor.para_motores.cv_m2_dia is None and any("No se calcula Cv" in a for a in baja.advertencias)
