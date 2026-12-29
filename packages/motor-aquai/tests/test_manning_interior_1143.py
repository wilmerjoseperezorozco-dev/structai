"""#1143: el diámetro interior de Manning se declara o sale como estimación advertida, y se ve cuánto pesa."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src.manning import DIAMETROS_SANEAMIENTO_MM, FACTOR_DIAMETRO_INTERNO, calcular_manning
from src.schemas_hidraulica_avanzada import ManningRequest, MaterialTuberia

BASE = dict(caudal_diseno_ls=15.0, pendiente_m_m=0.01, material=MaterialTuberia.PVC)


def _calc(**kw):
    return calcular_manning(ManningRequest(**{**BASE, **kw}))


def _por_integracion(d_D, D, S, n, N=20_000):
    """Q y V con el área y el perímetro mojados sumados por franjas: no usa la fórmula en θ del motor."""
    y = d_D * D
    area = perimetro = 0.0
    previo = 0.0
    for i in range(N):
        h1 = y * (i + 1) / N
        hm = y * (i + 0.5) / N
        area += 2 * math.sqrt(max(hm * (D - hm), 0)) * y / N
        ancho = math.sqrt(max(h1 * (D - h1), 0))
        perimetro += 2 * math.hypot(ancho - previo, y / N)
        previo = ancho
    v = (area / perimetro) ** (2 / 3) * math.sqrt(S) / n
    return v * area, v


@pytest.mark.parametrize("interior", [180.0, 190.25, 200.0])
def test_usa_exactamente_el_interior_declarado(interior):
    r = _calc(diametro_nominal_mm=200, diametro_interior_mm=interior, referencia_diametro_interior="ficha de prueba")
    assert r.diametro_interno_mm == interior
    assert r.estado_diametro == "interior_declarado" and r.factor_diametro_interior is None
    assert r.referencia_diametro_interior == "ficha de prueba"
    assert not any("PRELIMINAR" in a for a in r.advertencias)
    q, v = _por_integracion(r.relacion_tirante_d_D, interior / 1000, 0.01, r.coeficiente_manning_n)
    assert q * 1000 == pytest.approx(15.0, rel=2e-3)
    assert v == pytest.approx(r.velocidad_real_ms, rel=2e-3)


@pytest.mark.parametrize("material", list(MaterialTuberia))
@pytest.mark.parametrize("nominal", [None, 300])
def test_sin_interior_sale_preliminar_con_su_factor(material, nominal):
    r = _calc(material=material, diametro_nominal_mm=nominal)
    f = FACTOR_DIAMETRO_INTERNO[material]
    assert r.estado_diametro == "preliminar_factor_material" and r.factor_diametro_interior == f
    assert r.diametro_interno_mm == pytest.approx(r.diametro_nominal_mm * f, abs=0.01)
    assert sum("PRELIMINAR" in a for a in r.advertencias) == 1


def test_dar_el_interior_del_factor_no_cambia_la_hidraulica():
    a, b = _calc(diametro_nominal_mm=200), _calc(diametro_nominal_mm=200, diametro_interior_mm=191.0)
    for campo in ("caudal_llena_seccion_ls", "relacion_q_qf", "relacion_tirante_d_D", "velocidad_real_ms", "pendiente_minima_m_m"):
        assert getattr(a, campo) == getattr(b, campo)


def test_sensibilidad_sigue_la_potencia_ocho_tercios():
    r = _calc(diametro_nominal_mm=200, diametro_interior_mm=190.0)
    menos, mas = r.sensibilidad_diametro
    assert (menos.variacion_pct, mas.variacion_pct) == (-5.0, 5.0)
    assert menos.caudal_llena_seccion_ls / r.caudal_llena_seccion_ls == pytest.approx(0.95 ** (8 / 3), rel=1e-3)
    assert mas.caudal_llena_seccion_ls / r.caudal_llena_seccion_ls == pytest.approx(1.05 ** (8 / 3), rel=1e-3)
    assert menos.relacion_tirante_d_D > r.relacion_tirante_d_D > mas.relacion_tirante_d_D
    # la fila de la sensibilidad es el mismo cálculo que declarar ese interior
    s = _calc(diametro_nominal_mm=200, diametro_interior_mm=menos.diametro_interno_mm)
    assert s.velocidad_real_ms == menos.velocidad_real_ms and s.relacion_tirante_d_D == menos.relacion_tirante_d_D


def test_avisa_cuando_la_eleccion_depende_del_interior():
    qf = _calc(diametro_nominal_mm=200).caudal_llena_seccion_ls
    justo, holgado = _calc(caudal_diseno_ls=0.88 * qf), _calc(caudal_diseno_ls=0.4 * qf, diametro_nominal_mm=200)
    assert justo.diametro_nominal_mm == 200 and justo.estado_seleccion == "cumple_capacidad_y_tirante"
    assert not justo.sensibilidad_diametro[0].cumple_capacidad_y_tirante
    assert any("5 % menor" in a for a in justo.advertencias)
    assert not any("5 % menor" in a for a in holgado.advertencias)


def test_sensibilidad_con_tubo_insuficiente_va_lleno():
    r = _calc(caudal_diseno_ls=500.0, diametro_nominal_mm=200)
    for s in r.sensibilidad_diametro:
        assert s.relacion_tirante_d_D == 1.0 and not s.cumple_capacidad_y_tirante
        assert s.velocidad_real_ms == pytest.approx(0.5 / (math.pi * (s.diametro_interno_mm / 1000) ** 2 / 4), rel=1e-2)


@pytest.mark.parametrize("kw", [
    dict(diametro_interior_mm=190.0),                                    # sin nominal
    dict(diametro_nominal_mm=200, diametro_interior_mm=1900.0),          # digitación
    dict(diametro_nominal_mm=200, referencia_diametro_interior="ficha"),  # fuente sin valor
    dict(diametro_nominal_mm=200, diametro_interior_mm=0.0),
    dict(diametro_nominal_mm=200, diametro_interior_mm=True),
    dict(diametro_nominal_mm=200, diametro_interior_mm=math.nan),
])
def test_rechaza_interior_incoherente(kw):
    with pytest.raises(ValidationError):
        ManningRequest(**BASE, **kw)


def test_interior_algo_mayor_que_el_nominal_se_acepta_y_se_advierte():
    r = _calc(material=MaterialTuberia.CONCRETO, diametro_nominal_mm=600, diametro_interior_mm=605.0)
    assert r.diametro_interno_mm == 605.0 and any("supera el nominal" in a for a in r.advertencias)


@pytest.mark.parametrize("q", [2.0, 15.0, 80.0, 400.0])
def test_la_seleccion_automatica_sigue_siendo_el_minimo_que_cumple(q):
    r = _calc(caudal_diseno_ls=q)
    menores = [d for d in DIAMETROS_SANEAMIENTO_MM if d < r.diametro_nominal_mm]
    assert all(_calc(caudal_diseno_ls=q, diametro_nominal_mm=d).estado_seleccion != "cumple_capacidad_y_tirante" for d in menores)
