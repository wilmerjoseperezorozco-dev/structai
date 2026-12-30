"""F2 de motor-dinamica (#1241): integración numérica y espectro, contra soluciones a mano.
m = 1000 kg, k = 1e5 N/m → ωn = 10 rad/s, Tn = 0,6283 s."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import SolicitudEspectro, SolicitudIntegracion, espectro_contrato, integracion_contrato  # noqa: E402
from src import espectro as esp  # noqa: E402

TN = 2 * math.pi / 10
S = lambda xi: dict(masa_kg=1000, rigidez_n_m=1e5, razon_amortiguamiento=xi)  # noqa: E731
NSR = dict(aa=0.1, av=0.1, fa=1.6, fv=2.4, coef_importancia=1.0)


def integ(xi=0.0, **kw):
    base = dict(sistema=S(xi), desplazamiento_inicial_m=0, velocidad_inicial_m_s=0)
    return integracion_contrato(SolicitudIntegracion(**{**base, **kw})).valor


def acel(valores, dt=0.01, unidad="m/s2"):
    return dict(paso_s=dt, valores=valores, unidad=unidad, fuente="registro sintético de prueba")


# ───────── integración ─────────
def test_aceleracion_promedio_conserva_la_amplitud_sin_amortiguamiento():
    """Newmark γ = 1/2, β = 1/4 no disipa energía: con u0 = 0,01 y Δt = Tn/10 la amplitud no crece ni decae
    (solo se alarga el periodo, ≈ (π²/12)(0,1)² = 0,82 %)."""
    v = integ(metodo="newmark_promedio", paso_s=TN / 10, duracion_s=TN * 10, excitacion="fuerza",
              carga_tabulada=[dict(t_s=0, p_n=0), dict(t_s=1, p_n=0)], desplazamiento_inicial_m=0.01)
    assert v.desplazamiento_max_abs_m == pytest.approx(0.01, rel=1e-9)
    assert v.estabilidad.alargamiento_periodo_estimado == pytest.approx(math.pi * 0.1 / math.atan(math.pi * 0.1) - 1)      # #1357: exacto; antes π²/12, cuatro veces menor
    assert v.verificacion.residuo_max <= v.verificacion.tolerancia


@pytest.mark.parametrize("metodo", ["newmark_promedio", "newmark_lineal", "diferencia_central"])
def test_escalon_duplica_y_el_error_es_de_segundo_orden(metodo):
    """Escalón de 1000 N sin amortiguamiento: u_max = 2·p0/k = 0,02 m. Al dividir Δt por 2 el error contra la
    referencia baja ≈ 4 veces (métodos de 2.º orden)."""
    carga = [dict(t_s=0, p_n=1000), dict(t_s=10, p_n=1000)]
    a = integ(metodo=metodo, paso_s=TN / 40, duracion_s=TN * 2, excitacion="fuerza", carga_tabulada=carga)
    b = integ(metodo=metodo, paso_s=TN / 80, duracion_s=TN * 2, excitacion="fuerza", carga_tabulada=carga)
    assert a.desplazamiento_max_abs_m == pytest.approx(0.02, rel=5e-3)
    assert 3.0 < a.error_max_contra_referencia_m / b.error_max_contra_referencia_m < 5.0


def test_aceleracion_de_base_constante():
    """ag = 1 m/s² constante: p = −m·ag, u_max = 2·ag/ωn² = 0,02 m (relativo a la base)."""
    v = integ(metodo="newmark_promedio", paso_s=TN / 100, duracion_s=TN, excitacion="aceleracion_base",
              acelerograma=acel([1.0] * 101, dt=TN / 100))
    assert v.desplazamiento_max_abs_m == pytest.approx(0.02, rel=1e-3)


@pytest.mark.parametrize("metodo,rel", [("diferencia_central", 0.33), ("newmark_lineal", 0.56)])
def test_abstiene_si_el_paso_viola_la_estabilidad(metodo, rel):
    """Diferencia central: Δt/Tn < 1/π = 0,318; aceleración lineal: Δt/Tn < √3/π = 0,551."""
    with pytest.raises(ValueError, match="Abstención \\(estabilidad\\)"):
        integ(metodo=metodo, paso_s=rel * TN, duracion_s=rel * TN * 10, excitacion="fuerza",
              carga_tabulada=[dict(t_s=0, p_n=1000), dict(t_s=10, p_n=1000)])
    v = integ(metodo="newmark_promedio", paso_s=rel * TN, duracion_s=rel * TN * 10, excitacion="fuerza",
              carga_tabulada=[dict(t_s=0, p_n=1000), dict(t_s=10, p_n=1000)])
    assert not v.estabilidad.condicional


def test_integracion_rechaza_datos_cruzados_y_duracion_no_multiplo():
    with pytest.raises(ValidationError, match="exige acelerograma"):
        integ(metodo="newmark_promedio", paso_s=0.01, duracion_s=1, excitacion="aceleracion_base",
              carga_tabulada=[dict(t_s=0, p_n=1), dict(t_s=1, p_n=1)])
    with pytest.raises(ValidationError, match="múltiplo"):
        integ(metodo="newmark_promedio", paso_s=0.03, duracion_s=1, excitacion="fuerza",
              carga_tabulada=[dict(t_s=0, p_n=1), dict(t_s=1, p_n=1)])


# ───────── espectro ─────────
def test_espectro_de_un_escalon_de_aceleracion():
    """ag = 0,1 g constante y ξ = 0: Sd = 2·ag/ωn² → PSa = 2·ag = 0,2 g en todos los periodos (T/2 cae en una muestra)."""
    v = espectro_contrato(SolicitudEspectro(acelerograma=acel([0.1] * 1001, unidad="g"), razon_amortiguamiento=0,
                                            periodos_s=[0.2, 0.5, 1.0, 2.0])).valor
    assert [p.psa_g for p in v.puntos] == pytest.approx([0.2] * 4, rel=1e-9)
    assert v.puntos[2].sd_m == pytest.approx(2 * 0.1 * 9.80665 / (2 * math.pi) ** 2, rel=1e-9)
    assert v.aceleracion_maxima_terreno_g == pytest.approx(0.1) and v.comparacion_nsr10 is None


def test_periodo_corto_tiende_a_la_aceleracion_del_terreno():
    """Registro de 1 Hz: un oscilador de T = 0,02 s es casi rígido, PSa ≈ PGA (dentro de 1 %)."""
    ag = [2.0 * math.sin(2 * math.pi * i * 0.002) for i in range(5001)]
    v = espectro_contrato(SolicitudEspectro(acelerograma=acel(ag, dt=0.002), razon_amortiguamiento=0.05,
                                            periodos_s=[0.02])).valor
    assert v.puntos[0].psa_m_s2 == pytest.approx(2.0, rel=0.01)


def test_espectro_de_diseno_nsr10_a_mano():
    """Aa = Av = 0,10, Fa = 1,6, Fv = 2,4, I = 1: TC = 0,48·0,24/0,16 = 0,72 s; TL = 5,76 s; T0 = 0,15 s.
    Sa(0,5) = 2,5·0,16 = 0,40; Sa(1) = 1,2·0,24 = 0,288; Sa(8) = 1,2·0,24·5,76/64 = 0,02592."""
    e = esp.EspectroNSR10(**NSR)
    assert [esp.sa_nsr10(t, e) for t in (0.5, 1.0, 8.0)] == pytest.approx([0.40, 0.288, 0.02592])
    v = espectro_contrato(SolicitudEspectro(acelerograma=acel([0.05] * 501, unidad="g"), razon_amortiguamiento=0.05,
                                            periodos_s=[0.5, 1.0, 8.0], nsr10=NSR)).valor
    assert v.periodos_nsr10.tc_s == pytest.approx(0.72) and v.periodos_nsr10.tl_s == pytest.approx(5.76)
    assert v.periodos_nsr10.t0_s == pytest.approx(0.15)
    assert v.puntos[0].relacion_registro_diseno == pytest.approx(v.puntos[0].psa_g / 0.40)
    sin = espectro_contrato(SolicitudEspectro(acelerograma=acel([0.05] * 501, unidad="g"), razon_amortiguamiento=0.02,
                                              periodos_s=[0.5], nsr10=NSR)).valor
    assert sin.puntos[0].sa_diseno_nsr10_g is None and "ξ = 5 %" in sin.comparacion_nsr10


def test_espectro_detecta_una_recurrencia_que_no_cierra(monkeypatch):
    monkeypatch.setattr(esp, "sd_rk4", lambda *a: 0.0)
    with pytest.raises(ValueError, match="Abstención"):
        espectro_contrato(SolicitudEspectro(acelerograma=acel([0.1] * 101, unidad="g"), razon_amortiguamiento=0.05,
                                            periodos_s=[0.5]))


def test_acelerograma_sin_unidad_o_fuera_de_rango_se_rechaza():
    with pytest.raises(ValidationError):
        SolicitudEspectro(acelerograma=dict(paso_s=0.01, valores=[0.1, 0.2], fuente="x registro"),
                          razon_amortiguamiento=0.05, periodos_s=[0.5])
    with pytest.raises(ValidationError, match="revise la unidad"):
        SolicitudEspectro(acelerograma=acel([50.0, 0.0], unidad="g"), razon_amortiguamiento=0.05, periodos_s=[0.5])
    with pytest.raises(ValidationError, match="crecientes"):
        SolicitudEspectro(acelerograma=acel([0.1, 0.2]), razon_amortiguamiento=0.05, periodos_s=[1.0, 0.5])


def test_menos_de_un_paso_se_rechaza():
    """#1241: con 1e-8 s y paso de 1 s la respuesta era un solo punto en t = 0."""
    with pytest.raises(ValueError, match="múltiplo entero"):
        integ(paso_s=1.0, duracion_s=1e-8, metodo="newmark_promedio", excitacion="fuerza",
              carga_tabulada=[dict(t_s=0, p_n=0), dict(t_s=1, p_n=1)])
