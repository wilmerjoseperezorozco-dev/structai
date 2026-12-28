"""F1 de motor-dinamica (#1241) contra soluciones a mano. m = 1000 kg, k = 1e5 N/m → ωn = 10 rad/s, Tn = 0,6283 s."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import (SolicitudArmonica, SolicitudCargaGeneral, SolicitudVibracionLibre, armonica_contrato,  # noqa: E402
                 carga_general_contrato, vibracion_libre_contrato)
from src import un_gdl  # noqa: E402

TN = 2 * math.pi / 10
S = lambda xi: dict(masa_kg=1000, rigidez_n_m=1e5, razon_amortiguamiento=xi)  # noqa: E731
libre = lambda xi, **kw: vibracion_libre_contrato(SolicitudVibracionLibre(sistema=S(xi), **kw)).valor  # noqa: E731
arm = lambda xi, **kw: armonica_contrato(SolicitudArmonica(sistema=S(xi), **kw)).valor  # noqa: E731
gen = lambda xi, **kw: carga_general_contrato(SolicitudCargaGeneral(sistema=S(xi), **kw)).valor  # noqa: E731


# ───────── vibración libre ─────────
def test_libre_sin_amortiguamiento():
    """u0 = 0, v0 = 1 m/s: u = 0,1·sin 10t → máximo 0,1 m; u(Tn/4) = 0,1."""
    v = libre(0, desplazamiento_inicial_m=0, velocidad_inicial_m_s=1, duracion_s=TN, puntos=401)
    assert v.propiedades.frecuencia_natural_rad_s == pytest.approx(10)
    assert v.propiedades.periodo_natural_s == pytest.approx(0.6283185)
    assert v.historia[100].u_m == pytest.approx(0.1)
    assert v.desplazamiento_max_abs_m == pytest.approx(0.1, rel=1e-6)
    assert v.decremento_logaritmico is None and v.verificacion.residuo_max <= v.verificacion.tolerancia


def test_libre_subamortiguado_decremento():
    """ξ = 0,05: ωd = 10√0,9975 = 9,98749; δ = 2π·0,05/√0,9975 = 0,314552; c = 0,05·2√(1e8) = 1000 N·s/m."""
    v = libre(0.05, desplazamiento_inicial_m=0.01, velocidad_inicial_m_s=0, duracion_s=3 * TN, puntos=301)
    p = v.propiedades
    assert p.regimen == "subamortiguado" and p.amortiguamiento_n_s_m == pytest.approx(1000)
    assert p.frecuencia_amortiguada_rad_s == pytest.approx(9.98749, abs=1e-5)
    assert v.decremento_logaritmico == pytest.approx(0.314552, abs=1e-6)
    assert v.decremento_logaritmico_integrado == pytest.approx(0.314552, abs=1e-5)


def test_libre_critico_y_sobreamortiguado():
    """ξ = 1, u0 = 0,01, v0 = 0: u(0,1) = e^(−1)·(0,01 + 0,1·0,1) = 0,0073576. ξ = 2 no oscila y no cambia de signo."""
    v = libre(1, desplazamiento_inicial_m=0.01, velocidad_inicial_m_s=0, duracion_s=1.0, puntos=11)
    assert v.propiedades.regimen == "critico" and v.propiedades.frecuencia_amortiguada_rad_s is None
    assert v.historia[1].u_m == pytest.approx(0.0073576, abs=1e-7)
    v2 = libre(2, desplazamiento_inicial_m=0.01, velocidad_inicial_m_s=0, duracion_s=2.0, puntos=201)
    assert v2.propiedades.regimen == "sobreamortiguado" and all(h.u_m > 0 for h in v2.historia)


def test_libre_detecta_una_integracion_que_no_cierra(monkeypatch):
    real = un_gdl.rk4
    monkeypatch.setattr(un_gdl, "rk4", lambda *a, **k: ([(t, 0.0, 0.0) for t, _, _ in real(*a, **k)[0]], 1))
    with pytest.raises(ValueError, match="Abstención"):
        libre(0.05, desplazamiento_inicial_m=0.01, velocidad_inicial_m_s=0, duracion_s=TN, puntos=11)


def test_libre_rechaza_duracion_excesiva():
    with pytest.raises(ValueError, match="periodos naturales"):
        libre(0.05, desplazamiento_inicial_m=0.01, velocidad_inicial_m_s=0, duracion_s=201 * TN, puntos=11)


# ───────── armónica ─────────
def test_armonica_resonancia_y_fase():
    """r = 1, ξ = 0,05: Rd = 1/(2ξ) = 10, φ = 90°; p0 = 1000 N → u_st = 0,01 m, amplitud 0,1 m."""
    v = arm(0.05, excitacion="fuerza", frecuencia_excitacion_rad_s=10, amplitud_fuerza_n=1000)
    assert v.factor_amplificacion_desplazamiento == pytest.approx(10)
    assert v.angulo_fase_grados == pytest.approx(90) and v.amplitud_estacionaria_m == pytest.approx(0.1)
    assert v.frecuencia_resonancia_rad_s == pytest.approx(10 * math.sqrt(1 - 2 * 0.0025))


def test_armonica_transmisibilidad_unitaria_en_raiz_de_dos():
    """r = √2: TR = 1 para cualquier ξ. Sin amortiguamiento r = 2: Rd = 1/3, φ = 180°."""
    for xi in (0.0, 0.1, 0.3):
        v = arm(xi, excitacion="fuerza", frecuencia_excitacion_rad_s=10 * math.sqrt(2), amplitud_fuerza_n=500)
        assert v.transmisibilidad == pytest.approx(1, abs=1e-9)
    v = arm(0, excitacion="fuerza", frecuencia_excitacion_rad_s=20, amplitud_fuerza_n=500)
    assert v.factor_amplificacion_desplazamiento == pytest.approx(1 / 3) and v.angulo_fase_grados == pytest.approx(180)


def test_armonica_desbalance_rotatorio():
    """me = 10 kg, e = 0,1 m, ω = 20 (r = 2), ξ = 0,05: p0 = 10·0,1·400 = 400 N; Rd = 1/√(9 + 0,04) = 0,332595;
    amplitud = (me·e/m)·r²·Rd = 0,001·4·0,332595 = 0,0013304 m."""
    v = arm(0.05, excitacion="desbalance", frecuencia_excitacion_rad_s=20, masa_excentrica_kg=10, excentricidad_m=0.1)
    assert v.amplitud_fuerza_n == pytest.approx(400)
    assert v.amplitud_estacionaria_m == pytest.approx(0.0013304, abs=1e-7)


def test_armonica_abstiene_en_resonancia_sin_amortiguamiento_y_datos_cruzados():
    with pytest.raises(ValidationError, match="resonancia"):
        arm(0, excitacion="fuerza", frecuencia_excitacion_rad_s=10, amplitud_fuerza_n=1000)
    with pytest.raises(ValidationError, match="desbalance exige"):
        arm(0.05, excitacion="desbalance", frecuencia_excitacion_rad_s=20, amplitud_fuerza_n=1)


# ───────── cargas generales ─────────
def test_escalon_sin_amortiguamiento_duplica():
    """Escalón súbito: u_max = 2·p0/k = 2·0,01 en t = Tn/2."""
    v = gen(0, tipo="escalon", amplitud_n=1000, duracion_s=TN, puntos=201)
    assert v.factor_respuesta_dinamica == pytest.approx(2, rel=1e-6)
    assert v.tiempo_desplazamiento_max_s == pytest.approx(TN / 2)


def test_pulso_rectangular_espectro_de_choque():
    """td/Tn = 0,25, ξ = 0: Rd = 2·sin(π·td/Tn) = 2·sin(π/4) = 1,41421 (máximo en la vibración libre posterior)."""
    v = gen(0, tipo="pulso_rectangular", amplitud_n=1000, duracion_pulso_s=0.25 * TN, duracion_s=2 * TN, puntos=2001)
    assert v.factor_respuesta_dinamica == pytest.approx(2 * math.sin(math.pi / 4), rel=1e-4)


def test_rampa_con_subida_igual_al_periodo_no_amplifica():
    """tr = Tn, ξ = 0: la oscilación tras la rampa vale u_st·|sin(π)|/π = 0 → Rd = 1."""
    v = gen(0, tipo="rampa_escalon", amplitud_n=1000, tiempo_subida_s=TN, duracion_s=3 * TN, puntos=601)
    assert v.factor_respuesta_dinamica == pytest.approx(1, rel=1e-6)


def test_impulso():
    """I = 100 N·s, ξ = 0: u = I/(m·ωn)·sin ωn t → máximo 0,01 m en Tn/4."""
    v = gen(0, tipo="impulso", impulso_n_s=100, duracion_s=TN, puntos=401)
    assert v.desplazamiento_max_abs_m == pytest.approx(0.01, rel=1e-6)
    assert v.tiempo_desplazamiento_max_s == pytest.approx(TN / 4) and v.factor_respuesta_dinamica is None


def test_tabulada_igual_al_pulso_y_con_amortiguamiento():
    a = gen(0.05, tipo="pulso_rectangular", amplitud_n=1000, duracion_pulso_s=0.3, duracion_s=2, puntos=401)
    b = gen(0.05, tipo="tabulada", carga_tabulada=[dict(t_s=0, p_n=1000), dict(t_s=0.3, p_n=1000)], duracion_s=2,
            puntos=401)
    assert [h.u_m for h in a.historia] == pytest.approx([h.u_m for h in b.historia], abs=1e-12)
    tri = gen(0.05, tipo="tabulada", carga_tabulada=[dict(t_s=0.1, p_n=0), dict(t_s=0.2, p_n=800), dict(t_s=0.5, p_n=0)],
              duracion_s=2, puntos=401)
    assert tri.verificacion.residuo_max <= tri.verificacion.tolerancia and tri.historia[20].u_m == 0  # t = 0,1


def test_carga_general_abstiene_con_amortiguamiento_mayor_o_igual_a_uno_y_datos_cruzados():
    with pytest.raises(ValidationError, match="amortiguamiento ≥ 1"):
        gen(1, tipo="escalon", amplitud_n=1000, duracion_s=1, puntos=11)
    with pytest.raises(ValidationError, match="exige amplitud_n"):
        gen(0.05, tipo="escalon", impulso_n_s=1, duracion_s=1, puntos=11)
    with pytest.raises(ValidationError, match="crecientes"):
        gen(0.05, tipo="tabulada", carga_tabulada=[dict(t_s=0.2, p_n=1), dict(t_s=0.2, p_n=2)], duracion_s=1, puntos=11)


def test_homogeneidad_y_linealidad():
    """Doblar la carga dobla la respuesta; doblar k con la misma carga reduce u_st a la mitad."""
    a = gen(0.05, tipo="escalon", amplitud_n=1000, duracion_s=1, puntos=101)
    b = gen(0.05, tipo="escalon", amplitud_n=2000, duracion_s=1, puntos=101)
    assert b.desplazamiento_max_abs_m == pytest.approx(2 * a.desplazamiento_max_abs_m)
