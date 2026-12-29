"""#1357: error por el tamaño del paso, contra soluciones cerradas y contra el mismo registro muestreado mucho más fino."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from src import (SolicitudEdificioCortante, SolicitudElastoplastico, SolicitudIntegracion,  # noqa: E402
                 edificio_contrato, elastoplastico_contrato, integracion_contrato)
from src.espectro import sd_exacto  # noqa: E402


def _registro(dt, semilla, dur=8.0):
    g = np.random.default_rng(semilla)
    t = np.arange(int(dur / dt)) * dt
    a = sum(np.sin(2 * math.pi * f * t + g.uniform(0, 2 * math.pi)) for f in g.uniform(0.5, min(15, 0.4 / dt), 30))
    return list(0.3 * a * np.exp(-((t / dur - 0.4) / 0.2) ** 2))


def _fino(a, m):
    """El mismo registro (lineal entre muestras) con m veces más puntos."""
    return list(np.interp(np.arange((len(a) - 1) * m + 1) / m, np.arange(len(a)), a))


@pytest.mark.parametrize("dt", [0.005, 0.01, 0.02])
@pytest.mark.parametrize("t_rel", [1.0, 2.5, 5, 10, 20, 50])
def test_el_espectro_no_pierde_el_pico_entre_muestras(dt, t_rel):
    T = max(t_rel * dt, 0.02)
    for semilla in range(4):
        a = _registro(dt, semilla)
        m = 40
        ref = sd_exacto(_fino(a, m), dt / m, T, 0.05)
        assert sd_exacto(a, dt, T, 0.05) == pytest.approx(ref, rel=1e-3)


def test_edificio_y_elastoplastico_no_pierden_el_pico():
    a, dt = _registro(0.02, 7), 0.02
    k, m = 4e7, 1e4                                       # un piso con T = 0,099 s: 5 muestras por periodo
    T = 2 * math.pi * math.sqrt(m / k)
    ref = sd_exacto(_fino(a, 40), dt / 40, T, 0.05)
    ac = dict(paso_s=dt, valores=a, unidad="m/s2", fuente="registro sintético de prueba")
    v = edificio_contrato(SolicitudEdificioCortante(masas_kg=[m], rigideces_n_m=[k], razon_amortiguamiento=0.05,
                                                    acelerograma=ac)).valor
    assert v.tiempo.desplazamiento_max_m[0] == pytest.approx(ref, rel=2.5e-3)
    assert v.tiempo.cortante_basal_max_n == pytest.approx(k * ref, rel=2.5e-3)
    p = elastoplastico_contrato(SolicitudElastoplastico(
        sistema=dict(masa_kg=m, rigidez_n_m=k, razon_amortiguamiento=0.05), acelerograma=ac,
        resistencia="fuerza_fluencia", fuerza_fluencia_n=10 * k * ref, rigidez_post_fluencia_relativa=0.0)).valor
    assert p.desplazamiento_max_m == pytest.approx(ref, rel=5e-3)      # no fluye: debe dar la respuesta lineal


def test_edificio_varios_pisos_contra_el_registro_fino():
    a, dt = _registro(0.02, 3), 0.02
    base = dict(masas_kg=[2e4, 2e4, 1.5e4], rigideces_n_m=[6e7, 5e7, 4e7], razon_amortiguamiento=0.05)
    def corre(val, paso):
        return edificio_contrato(SolicitudEdificioCortante(**base, acelerograma=dict(
            paso_s=paso, valores=val, unidad="m/s2", fuente="registro sintético de prueba"))).valor.tiempo
    g, f = corre(a, dt), corre(_fino(a, 20), dt / 20)
    assert g.desplazamiento_max_m == pytest.approx(f.desplazamiento_max_m, rel=3e-3)
    assert g.deriva_max_m == pytest.approx(f.deriva_max_m, rel=3e-3)


@pytest.mark.parametrize("metodo,cota", [("newmark_promedio", 0.35), ("newmark_lineal", 0.18), ("diferencia_central", 0.18)])
def test_el_error_que_informa_la_integracion_es_el_real(metodo, cota):
    """Vibración libre amortiguada, con solución cerrada. Con Δt = Tn/20 y tres ciclos el error es grande; el motor lo informa."""
    m, k, xi = 1000.0, 1000.0 * (2 * math.pi) ** 2, 0.02      # Tn = 1 s
    wd, w = 2 * math.pi * math.sqrt(1 - xi * xi), 2 * math.pi
    anterior = None
    for n in (20, 40, 80):
        v = integracion_contrato(SolicitudIntegracion(
            sistema=dict(masa_kg=m, rigidez_n_m=k, razon_amortiguamiento=xi), metodo=metodo, paso_s=1 / n, duracion_s=3.0,
            excitacion="fuerza", carga_tabulada=[dict(t_s=0, p_n=0), dict(t_s=3, p_n=0)],
            desplazamiento_inicial_m=0.01, velocidad_inicial_m_s=0.0)).valor
        real = max(abs(h.u_m - 0.01 * math.exp(-xi * w * h.t_s) * (math.cos(wd * h.t_s) + xi * w / wd * math.sin(wd * h.t_s)))
                   for h in v.historia) / 0.01
        assert v.error_relativo_contra_referencia == pytest.approx(real, rel=1e-3)
        assert real < cota
        if anterior:
            assert 3.5 < anterior / real < 4.5                 # segundo orden
        anterior = real
        print(metodo, n, real)


def test_el_maximo_incluye_la_vibracion_libre_tras_el_registro_1241():
    """Pulso triangular corto: el pico llega después de la última muestra. Referencia analítica √(u² + (v/ω)²) con ξ = 0."""
    import math

    from src.espectro import sd_exacto, sd_rk4
    w = 2 * math.pi / 4.0
    n = 20000                                              # u y v al final del pulso por la integral de Duhamel
    h = 0.2 / n
    ag = lambda t: t / 0.1 if t < 0.1 else (0.2 - t) / 0.1  # noqa: E731
    ts = [(i + 0.5) * h for i in range(n)]
    u = -sum(ag(t) * math.sin(w * (0.2 - t)) for t in ts) * h / w
    v = -sum(ag(t) * math.cos(w * (0.2 - t)) for t in ts) * h
    ref = math.hypot(u, v / w)
    assert abs(ref - 0.0635) < 1e-4
    for f in (sd_exacto, sd_rk4):
        assert abs(f([0.0, 1.0, 0.0], 0.1, 4.0, 0.0) / ref - 1) < 1e-4
    a, b = (f([0.0, 1.0, 0.0], 0.1, 4.0, 0.05) for f in (sd_exacto, sd_rk4))
    assert a < ref and abs(a / b - 1) < 1e-4
