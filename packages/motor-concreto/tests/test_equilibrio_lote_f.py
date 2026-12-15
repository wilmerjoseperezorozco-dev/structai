"""Lote F de la auditoría #933 (motor-concreto, equilibrio): #763 sifonamiento invertido, #765 muro anclado en ambos
sentidos, #767 zapata con P_serv nulo, #759 empotramiento del diagrama. Valores esperados calculados a mano."""
import math

import pytest

from src.muro_contencion import GeometriaMuro, Relleno, SueloApoyo, verificar_estabilidad
from src.tablestaca import CasoPantalla, Estrato, dimensionar_un_apoyo, dimensionar_voladizo
from src.tablestaca_fondo import revisar_sifonamiento
from src.zapata import CargasZapata, Suelo, presiones_servicio
from src.excavacion_contencion import dimensionar_voladizo as exc_voladizo
from src.excavacion_apuntalada import dimensionar_apuntalada
from src.excavacion_estabilidad import SueloExc

E = (Estrato(30.0, 18.0, 0.0, 32.0, 20.0),)


# ── #763 ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _sif(nf_act, nf_pas):
    c = CasoPantalla(E, 5.0, 10.0, nf_act, nf_pas)
    return revisar_sifonamiento(c, dimensionar_un_apoyo(c, 1.0, 1.5, factorizar="kp", factor_longitud=1.2))


def test_sifonamiento_invertido_no_se_reporta_como_seguro():
    s = _sif(6.0, 2.0)                       # excavación inundada con más carga que el lado retenido
    assert s.sentido_flujo == "excavacion_a_retenido" and s.dh_m == pytest.approx(4.0)
    assert s.fs_gradiente is None and s.fs_prisma is None
    assert any("NO evaluado" in a for a in s.advertencias)


def test_sifonamiento_sin_diferencia_conserva_fs_infinito_y_el_directo_se_evalua():
    s0 = _sif(5.0, 5.0)
    assert s0.sentido_flujo == "sin_flujo" and math.isinf(s0.fs_prisma)
    s1 = _sif(1.0, 5.0)
    assert s1.sentido_flujo == "retenido_a_excavacion" and s1.dh_m == pytest.approx(4.0) and math.isfinite(s1.fs_prisma)


# ── #765 ────────────────────────────────────────────────────────────────────────────────────────────────────────────
R, S = Relleno(18.0, 30.0), SueloApoyo(30.0, 200.0)


def _muro(t, y=2.5, ang=5.0):
    return verificar_estabilidad(GeometriaMuro(3.0, 0.5, 0.3, 0.3, 0.6, 1.6, anc_fuerza_kn_m=t, anc_y=y, anc_incl_deg=ang), R, S)


@pytest.mark.parametrize("t", [60.0, 150.0, 300.0])
def test_anclaje_que_invierte_la_resultante_no_cumple(t):
    v = _muro(t)
    assert not v.cumple
    assert v.fs_volcamiento == 0.0 and v.fs_deslizamiento == 0.0      # no infinitos por un signo no evaluado
    assert v.excentricidad_m < 0 and v.q_min_kpa >= 0.0               # sin presión de contacto negativa


def test_sin_anclaje_presiones_lineales_a_mano():
    v = _muro(0.0)
    B, e, V = 2.5, v.excentricidad_m, v.sum_v_kn_m
    assert abs(e) <= B / 6
    # sin sobrecarga, la carga vertical en la base es ΣV
    assert v.q_max_kpa == pytest.approx(V / B * (1 + 6 * abs(e) / B), rel=1e-9)
    assert v.q_min_kpa == pytest.approx(V / B * (1 - 6 * abs(e) / B), rel=1e-9)


def test_barrido_de_anclaje_nunca_cumple_con_resultante_fuera_del_tercio_medio():
    for t in [x * 5.0 for x in range(0, 41)]:
        v = _muro(t)
        if v.cumple:
            assert abs(v.excentricidad_m) <= 2.5 / 6 + 1e-12 and v.q_min_kpa >= 0
        if abs(v.excentricidad_m) >= 2.5 / 2:
            assert not v.cumple and any("fuera de la base" in m for m in v.motivos)


def test_contacto_parcial_usa_distribucion_triangular():
    # entre B/6 y B/2: q_max = 2V / (3(B/2 − |e|)), q_min = 0
    for t in [x * 2.0 for x in range(0, 60)]:
        v = _muro(t)
        e = abs(v.excentricidad_m)
        if 2.5 / 6 < e < 2.5 / 2:
            assert v.q_min_kpa == 0.0
            assert v.q_max_kpa == pytest.approx(2 * v.sum_v_kn_m / (3 * (1.25 - e)), rel=1e-9)
            assert not v.cumple
            return
    pytest.fail("el barrido no tocó la zona de contacto parcial")


# ── #767 ────────────────────────────────────────────────────────────────────────────────────────────────────────────
SZ = Suelo(200.0)


@pytest.mark.parametrize("p", [0.0, -10.0])
def test_zapata_con_p_serv_no_positivo_se_rechaza(p):
    with pytest.raises(ValueError, match="P_serv"):
        presiones_servicio(CargasZapata(p, 1.0, My_serv=200.0), SZ, 2.0, 2.0, 0.5)


def test_zapata_momento_entra_por_el_modulo_de_seccion():
    Lx, Ly, h, P, My, Mx = 2.0, 3.0, 0.5, 500.0, 120.0, -90.0
    qmax, qmin = presiones_servicio(CargasZapata(P, 700.0, Mx_serv=Mx, My_serv=My), SZ, Lx, Ly, h)
    N = P / (Lx * Ly) + 23.52 * h + 17.0 * (1.5 - h)      # γc = 23,52 kN/m³ (#464), relleno 17, desplante 1,5
    dq = 6 * abs(My) / (Lx ** 2 * Ly) + 6 * abs(Mx) / (Ly ** 2 * Lx)
    assert (qmax, qmin) == pytest.approx((N + dq, N - dq))
    # simetría de signos
    assert presiones_servicio(CargasZapata(P, 700.0, Mx_serv=-Mx, My_serv=-My), SZ, Lx, Ly, h) == pytest.approx((qmax, qmin))


# ── #759 ────────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("f", [1.0, 1.4])
def test_tablestaca_reporta_el_empotramiento_del_diagrama(f):
    c = CasoPantalla(E, 4.0)
    v = dimensionar_voladizo(c, 1.5, factorizar="kp", factor_longitud=f)
    a = dimensionar_un_apoyo(CasoPantalla(E, 5.0), 1.0, 1.5, factorizar="kp", factor_longitud=f)
    for r in (v, a):
        assert r.empotramiento_diagrama_m == pytest.approx(r.empotramiento_calculado_m)
        assert r.empotramiento_m == pytest.approx(f * r.empotramiento_calculado_m)
        assert abs(r.residuo_momentos_knm_por_m) < 1e-6                 # el diagrama reportado está en equilibrio


def test_momento_igual_con_y_sin_ampliar_y_con_empotramiento_minimo():
    c = CasoPantalla(E, 4.0)
    m1 = dimensionar_voladizo(c, 1.5, factorizar="kp", factor_longitud=1.0)
    m2 = dimensionar_voladizo(c, 1.5, factorizar="kp", factor_longitud=1.4)
    m3 = dimensionar_voladizo(c, 1.5, factorizar="kp", factor_longitud=1.0, empotramiento_min_m=3.0 * m1.empotramiento_m)
    assert m1.momento_max_knm_por_m == pytest.approx(m2.momento_max_knm_por_m) == pytest.approx(m3.momento_max_knm_por_m)
    assert m3.empotramiento_m == pytest.approx(3.0 * m1.empotramiento_m) and m3.empotramiento_diagrama_m < m3.empotramiento_m
    assert abs(m3.residuo_momentos_knm_por_m) < 1e-6                     # antes: diagrama sobre el mínimo, fuera de equilibrio


def test_excavacion_tambien_etiqueta_el_diagrama():
    s = SueloExc(18.0, 0.0, 30.0)
    v = exc_voladizo(s, 3.0, 10.0, 1.5, 6.0, 0.0, factorizar="kp", factor_longitud=1.3)
    a = dimensionar_apuntalada(s, 5.0, 1.0, 10.0, 1.5, factorizar="kp", factor_longitud=1.3)
    for r in (v, a):
        assert r.empotramiento_m == pytest.approx(1.3 * r.empotramiento_diagrama_m)


# ── #1098: sin γsat no se calcula el gradiente crítico con γ seco ───────────────────────────────────────────────────
def _sif_g(gsat, nf_act, nf_pas):
    est = (Estrato(30.0, 18.0, 0.0, 32.0, gsat),)
    c = CasoPantalla(est, 5.0, 10.0, nf_act, nf_pas)
    return revisar_sifonamiento(c, dimensionar_un_apoyo(c, 1.0, 1.5, factorizar="kp", factor_longitud=1.2))


def test_flujo_invertido_sin_gamma_sat_no_da_gradiente_critico():
    s = _sif_g(None, 6.0, 2.0)
    assert s.gradiente_critico is None
    assert any("γsat" in a for a in s.advertencias)
    con = _sif_g(20.0, 6.0, 2.0)
    assert con.gradiente_critico == pytest.approx((20.0 - 9.81) / 9.81, rel=1e-3)


def test_flujo_normal_sin_gamma_sat_avisa_que_uso_gamma():
    s = _sif_g(None, 2.0, 6.0)
    assert s.sentido_flujo == "retenido_a_excavacion"
    assert any("sin γsat" in a for a in s.advertencias)
