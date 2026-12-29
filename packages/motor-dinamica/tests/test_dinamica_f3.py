"""F3 de motor-dinamica (#1241): edificio de cortante y 1 GDL elastoplástico, contra soluciones a mano."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import (SolicitudEdificioCortante, SolicitudElastoplastico, edificio_contrato,  # noqa: E402
                 elastoplastico_contrato)
from src import edificio as edi, inelastico as ine  # noqa: E402

NSR = dict(aa=0.1, av=0.1, fa=1.6, fv=2.4, coef_importancia=1.0)
G = 9.80665


def acel(valores, dt=0.01, unidad="m/s2"):
    return dict(paso_s=dt, valores=valores, unidad=unidad, fuente="registro sintético de prueba")


def edif(**kw):
    return edificio_contrato(SolicitudEdificioCortante(**kw)).valor


# ───────── edificio de cortante ─────────
def test_un_piso_es_el_1gdl():
    v = edif(masas_kg=[1000], rigideces_n_m=[1e5], razon_amortiguamiento=0.05, nsr10=NSR)
    m = v.modos[0]
    assert m.periodo_s == pytest.approx(2 * math.pi / 10) and m.factor_participacion == pytest.approx(1)
    assert m.fraccion_masa == pytest.approx(1)
    # T = 0,628 s ≤ TC = 0,72 s: Sa = 2,5·0,16 = 0,40 → Vb = m·Sa·g; u = Sa·g/ωn²
    assert v.espectral.cortante_basal_cqc_n == pytest.approx(1000 * 0.40 * G)
    assert v.espectral.desplazamientos_srss_m[0] == pytest.approx(0.40 * G / 100)


def test_dos_pisos_iguales_a_mano():
    """m y k iguales: ω² = (k/m)(3 ∓ √5)/2 = 0,381966 y 2,618034 (k/m); formas [0,618; 1] y [−1,618; 1];
    Γ1 = 1,618/1,382 = 1,17082; M̄1 = 1,618²/1,382·m = 1,89443·m (94,7 %)."""
    v = edif(masas_kg=[1000, 1000], rigideces_n_m=[1e5, 1e5], razon_amortiguamiento=0.05)
    m1, m2 = v.modos
    assert m1.frecuencia_rad_s ** 2 == pytest.approx(0.381966 * 100, rel=1e-6)
    assert m2.frecuencia_rad_s ** 2 == pytest.approx(2.618034 * 100, rel=1e-6)
    assert m1.forma == pytest.approx([0.618034, 1], abs=1e-6) and m2.forma == pytest.approx([-1.618034, 1], abs=1e-6)
    assert m1.factor_participacion == pytest.approx(1.170820, abs=1e-6)
    assert m1.masa_efectiva_kg == pytest.approx(1894.43, abs=0.01) and v.suma_fraccion_masa == pytest.approx(1)


def test_cqc_tiende_a_srss_con_modos_separados_y_cubre_el_90_por_ciento():
    v = edif(masas_kg=[2e5] * 5, rigideces_n_m=[2e8] * 5, razon_amortiguamiento=0.05, nsr10=NSR)
    e = v.espectral
    assert e.cortante_basal_cqc_n == pytest.approx(e.cortante_basal_srss_n, rel=0.02)
    assert sum(m.fraccion_masa for m in v.modos[:e.modos_para_90_por_ciento]) >= 0.90
    assert sum(m.fraccion_masa for m in v.modos[:e.modos_para_90_por_ciento - 1]) < 0.90


def test_tiempo_un_piso_con_escalon_de_aceleracion():
    """ag = 1 m/s² constante, ξ = 0: u_max = 2·ag/ωn² = 0,02 m; Vb = k·u_max = 2000 N (T/2 = 0,1π s ≈ muestra)."""
    v = edif(masas_kg=[1000], rigideces_n_m=[1e5], razon_amortiguamiento=0,
             acelerograma=acel([1.0] * 1001, dt=0.001))
    assert v.tiempo.desplazamiento_max_m[0] == pytest.approx(0.02, rel=1e-5)
    assert v.tiempo.cortante_basal_max_n == pytest.approx(2000, rel=1e-5)
    assert v.tiempo.error_integracion_directa < 1e-3


def test_tiempo_varios_pisos_y_deriva_relativa():
    ag = [0.2 * math.sin(2 * math.pi * i * 0.01 / 0.7) for i in range(801)]
    v = edif(masas_kg=[2e5] * 3, rigideces_n_m=[3e8, 2.5e8, 2e8], razon_amortiguamiento=0.05,
             alturas_entrepiso_m=[3, 3, 3], acelerograma=acel(ag, unidad="g"))
    t = v.tiempo
    assert t.deriva_relativa_max == pytest.approx([d / 3 for d in t.deriva_max_m])
    assert t.desplazamiento_max_m[2] >= t.desplazamiento_max_m[0] and len(t.historia) == 801


def test_edificio_abstiene_si_la_integracion_directa_no_coincide(monkeypatch):
    monkeypatch.setattr(edi, "_directa", lambda M, K, C, ag, dt, sub: __import__("numpy").zeros((len(ag), M.shape[0])))
    with pytest.raises(ValueError, match="Abstención"):
        edif(masas_kg=[1000], rigideces_n_m=[1e5], razon_amortiguamiento=0.05, acelerograma=acel([1.0] * 101))


def test_edificio_rechaza_datos_incoherentes():
    with pytest.raises(ValidationError, match="una rigidez"):
        SolicitudEdificioCortante(masas_kg=[1, 1], rigideces_n_m=[1], razon_amortiguamiento=0.05)
    with pytest.raises(ValidationError, match="ξ = 5 %"):
        SolicitudEdificioCortante(masas_kg=[1], rigideces_n_m=[1], razon_amortiguamiento=0.02, nsr10=NSR)


# ───────── elastoplástico ─────────
def plast(**kw):
    base = dict(sistema=dict(masa_kg=1000, rigidez_n_m=1e5, razon_amortiguamiento=0), rigidez_post_fluencia_relativa=0.0)
    return elastoplastico_contrato(SolicitudElastoplastico(**{**base, **kw})).valor


def test_escalon_de_aceleracion_perfectamente_plastico():
    """Fuerza constante F = m·a0 sin amortiguamiento: u0 = 2F/k. Con fy = 2F/R y v = 0 en el máximo,
    F·umax = fy²/(2k) + fy·(umax − uy) → μ = 1/(2 − R). R = 1,5 → μ = 2."""
    v = plast(acelerograma=acel([1.0] * 1501, dt=0.001), resistencia="factor_reduccion", factor_reduccion=1.5)
    assert v.desplazamiento_elastico_max_m == pytest.approx(0.02, rel=1e-5)
    assert v.ductilidad == pytest.approx(2.0, rel=5e-3)
    assert v.ductilidad_igual_desplazamiento == pytest.approx(1.5) and v.ductilidad_igual_energia == pytest.approx(1.625)
    assert v.energia.residuo_relativo < 1e-9 and v.energia.histeretica_j > 0


def test_resistencia_muy_alta_es_elastico():
    ag = [0.2 * math.sin(2 * math.pi * i * 0.005 / 0.6) for i in range(2001)]
    v = plast(sistema=dict(masa_kg=1000, rigidez_n_m=1e5, razon_amortiguamiento=0.05),
              acelerograma=acel(ag, dt=0.005, unidad="g"), resistencia="fuerza_fluencia", fuerza_fluencia_n=1e9)
    assert v.incursiones_fluencia == 0 and v.desplazamiento_residual_m == pytest.approx(0, abs=1e-12)
    assert v.desplazamiento_max_m == pytest.approx(v.desplazamiento_elastico_max_m, rel=2e-3)
    assert v.energia.histeretica_j == pytest.approx(0, abs=1e-6 * v.energia.entrada_j)


def test_mas_reduccion_mas_ductilidad_y_endurecimiento():
    ag = [0.3 * math.sin(2 * math.pi * i * 0.01 / 0.5) * math.exp(-i * 0.01 / 5) for i in range(2001)]
    mus = [plast(sistema=dict(masa_kg=1000, rigidez_n_m=1e5, razon_amortiguamiento=0.05), acelerograma=acel(ag, unidad="g"),
                 resistencia="factor_reduccion", factor_reduccion=r).ductilidad for r in (2, 8)]
    assert mus[1] > mus[0] > 1
    h = plast(sistema=dict(masa_kg=1000, rigidez_n_m=1e5, razon_amortiguamiento=0.05), acelerograma=acel(ag, unidad="g"),
              resistencia="factor_reduccion", factor_reduccion=4, rigidez_post_fluencia_relativa=0.1)
    assert h.verificacion.residuo_max <= h.verificacion.tolerancia


def test_elastoplastico_abstiene_si_la_referencia_no_coincide(monkeypatch):
    monkeypatch.setattr(ine, "_diferencia_central", lambda *a: 0.0)
    with pytest.raises(ValueError, match="Abstención"):
        plast(acelerograma=acel([1.0] * 501, dt=0.002), resistencia="factor_reduccion", factor_reduccion=1.5)


def test_elastoplastico_rechaza_datos_cruzados():
    with pytest.raises(ValidationError, match="exige factor_reduccion"):
        plast(acelerograma=acel([1.0] * 11), resistencia="factor_reduccion", fuerza_fluencia_n=10)


@pytest.mark.parametrize("alfa", [0.0, 0.05, 0.2])
def test_la_energia_disipada_no_incluye_la_que_guarda_el_endurecimiento(alfa):
    """#1241: la disipada es ∫ fy·|dp| con p = u − f/k, calculada aparte sobre la historia completa."""
    ag = [0.3 * math.sin(2 * math.pi * i * 0.002 / 0.7) for i in range(1500)]
    v = plast(rigidez_post_fluencia_relativa=alfa, acelerograma=acel(ag, dt=0.002, unidad="g"),
              resistencia="factor_reduccion", factor_reduccion=4)
    p = [h.u_m - h.fuerza_resistente_n / 1e5 for h in v.historia]
    disipada = v.fuerza_fluencia_n * sum(abs(b - a) for a, b in zip(p, p[1:]))
    assert v.incursiones_fluencia > 1 and v.energia.histeretica_j == pytest.approx(disipada, rel=0.02)
    assert v.energia.almacenada_endurecimiento_j == pytest.approx(0.5 * alfa * 1e5 / (1 - alfa) * p[-1] ** 2, rel=1e-6, abs=1e-12)
