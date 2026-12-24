"""#1243 F2 punto 4: empujes de Rankine y de Coulomb (cuña de prueba) contra casos a mano."""
import math

import pytest
from pydantic import ValidationError

from motor_suelos.empujes import (EstratoEmpuje, SolicitudCoulomb, SolicitudRankine, resolver_coulomb,
                                  resolver_rankine)

GW = 9.81


def _e(h, g, phi, c=0.0, gsat=None):
    return EstratoEmpuje(espesor_m=h, peso_especifico_natural_kn_m3=g, peso_especifico_saturado_kn_m3=gsat or g,
                         angulo_friccion_grados=phi, cohesion_kn_m2=c, fuente_datos="caso")


def rk(estado, estratos, zw=None, q=0.0, ocr=None):
    return resolver_rankine(SolicitudRankine(estado=estado, estratos=tuple(estratos), profundidad_freatico_m=zw,
                                             sobrecarga_kn_m2=q, peso_especifico_agua_kn_m3=GW, ocr=ocr))


def test_rankine_activo_seco_con_sobrecarga():
    """H = 6, γ = 18, φ = 30 (Ka = 1/3), q = 10: P = ½·18·36/3 + 10·6/3 = 108 + 20 = 128 kN/m;
    brazo = (108·2 + 20·3)/128 = 2,156 m."""
    r = rk("activo", [_e(6, 18, 30)], q=10)
    assert r.coeficientes[0] == pytest.approx(1 / 3)
    assert r.empuje_total_kn_m == pytest.approx(128) and r.brazo_desde_base_m == pytest.approx(276 / 128)
    assert r.residuo_mohr_coulomb_maximo < 1e-12 and r.residuo_integral < 1e-9


def test_rankine_pasivo_y_reposo():
    p = rk("pasivo", [_e(3, 18, 30)])
    assert p.empuje_total_kn_m == pytest.approx(0.5 * 18 * 9 * 3)
    r = rk("reposo", [_e(4, 18, 30)], ocr=1)
    assert r.coeficientes[0] == pytest.approx(0.5) and r.empuje_total_kn_m == pytest.approx(0.5 * 18 * 16 * 0.5)
    sc = rk("reposo", [_e(4, 18, 30)], ocr=4)
    assert sc.coeficientes[0] == pytest.approx(0.5 * 4 ** 0.5)


def test_rankine_freatico_y_dos_estratos():
    """Arena 3 m (γ 17, φ 30) sobre arena 3 m (γsat 20, φ 36), freático a 3 m.
    Ka1 = 1/3, Ka2 = tan²(27°) = 0,25963. σv′(3) = 51; σv′(6) = 51 + 3·10,19 = 81,57; u(6) = 29,43.
    P = ½·51·3/3 + 3·(51 + 81,57)/2·Ka2 + ½·29,43·3."""
    r = rk("activo", [_e(3, 17, 30), _e(3, 20, 36, gsat=20)], zw=3)
    ka2 = math.tan(math.radians(27)) ** 2
    esperado = 0.5 * 51 * 3 / 3 + 3 * (51 + 81.57) / 2 * ka2
    assert r.empuje_suelo_kn_m == pytest.approx(esperado, rel=1e-9)
    assert r.empuje_agua_kn_m == pytest.approx(0.5 * GW * 9)


def test_rankine_cohesion_y_grieta():
    """Arcilla H = 6, γ = 18, φ = 0, c = 20: Ka = 1, σh = 18z − 40, grieta zc = 40/18 = 2,222 m;
    P = ½·(108 − 40)·(6 − 2,222) = 128,44 kN/m."""
    r = rk("activo", [_e(6, 18, 0, c=20)])
    zc = 40 / 18
    assert r.profundidad_grieta_m == pytest.approx(zc)
    assert r.empuje_total_kn_m == pytest.approx(0.5 * 68 * (6 - zc))
    assert r.brazo_desde_base_m == pytest.approx((6 - zc) / 3)


@pytest.mark.parametrize("espesores", [(3.0,), (1.5, 1.5), (0.5, 0.7, 1.8), (1.9, 1.1), (1.95, 1.05)])
def test_grieta_no_depende_de_como_se_parta_el_perfil(espesores):
    """#1382: γ = 18, φ′ = 30°, c′ = 10: σh′ = 6z − 20·√(1/3), cero en 1,9245 m con cualquier división de capas iguales."""
    r = rk("activo", [_e(h, 18, 30, c=10) for h in espesores])
    zc = 20 * math.sqrt(1 / 3) / 6
    assert r.profundidad_grieta_m == pytest.approx(zc, rel=1e-9)
    assert r.empuje_total_kn_m == pytest.approx(0.5 * 6 * (3 - zc) ** 2, rel=1e-9)
    assert r.brazo_desde_base_m == pytest.approx((3 - zc) / 3, rel=1e-9)


def test_grieta_con_el_cero_en_la_interfaz_y_sin_cruce():
    # φ = 0, c = 18, γ = 18: σh = 18z − 36, cero exacto en z = 2, que es la interfaz
    assert rk("activo", [_e(2, 18, 0, c=18), _e(3, 18, 0, c=18)]).profundidad_grieta_m == pytest.approx(2.0)
    # la arcilla no llega a comprimir el muro: la zona en tracción ocupa toda la altura y no hay empuje
    r = rk("activo", [_e(1, 18, 0, c=30), _e(1, 18, 0, c=30)])
    assert r.profundidad_grieta_m == pytest.approx(2.0) and r.empuje_total_kn_m == 0
    assert rk("activo", [_e(3, 18, 30)]).profundidad_grieta_m is None


def test_grieta_que_cierra_en_un_estrato_granular_y_no_se_reabre():
    """Arcilla (σh = 18z − 40, negativa hasta 1 m) sobre arena (σh′ > 0 desde la interfaz) sobre arcilla otra vez en tracción:
    se informa el fin de la primera zona, 1 m, no el de la segunda."""
    r = rk("activo", [_e(1, 18, 0, c=20), _e(1, 18, 30), _e(1, 18, 0, c=40)])
    assert r.profundidad_grieta_m == pytest.approx(1.0)
    assert r.residuo_integral < 1e-4


def co(**kw):
    base = dict(estado="activo", altura_m=6, peso_especifico_kn_m3=18, angulo_friccion_grados=30, friccion_muro_grados=0,
                inclinacion_trasdos_grados=0, inclinacion_relleno_grados=0, sobrecarga_kn_m2=0, fuente_datos="caso")
    return resolver_coulomb(SolicitudCoulomb(**{**base, **kw}))


def test_coulomb_igual_a_rankine_en_el_caso_base():
    a = co()
    assert a.coeficiente == pytest.approx(1 / 3) and a.coeficiente_cuna == pytest.approx(1 / 3, rel=1e-7)
    assert a.angulo_plano_falla_grados == pytest.approx(60, abs=1e-3)         # 45 + φ/2
    p = co(estado="pasivo")
    assert p.coeficiente == pytest.approx(3) and p.angulo_plano_falla_grados == pytest.approx(30, abs=1e-3)


def test_coulomb_con_delta_y_relleno_inclinado():
    """φ = 30, δ = 20: Ka = 0,2973 (valor de tabla). Con α = δ = 15° y θ = 0 coincide con Rankine inclinado:
    Ka = cos α·(cos α − √(cos²α − cos²φ))/(cos α + √(cos²α − cos²φ))."""
    assert co(friccion_muro_grados=20).coeficiente == pytest.approx(0.2973, abs=1e-4)
    al = math.radians(15); ph = math.radians(30)
    r = math.sqrt(math.cos(al) ** 2 - math.cos(ph) ** 2)
    rank = math.cos(al) * (math.cos(al) - r) / (math.cos(al) + r)
    assert co(friccion_muro_grados=15, inclinacion_relleno_grados=15).coeficiente == pytest.approx(rank, rel=1e-9)


def test_coulomb_trasdos_inclinado_sobrecarga_y_monotonia():
    base = co(friccion_muro_grados=20)
    incl = co(friccion_muro_grados=20, inclinacion_trasdos_grados=10, sobrecarga_kn_m2=15)
    assert incl.coeficiente > base.coeficiente                  # el relleno sobre el trasdós empuja más
    assert incl.residuo_cuna < 1e-6


def test_mononobe_okabe():
    """φ = 30, δ = 15, kh = 0,2, kv = 0: ψ = 11,31°, K_AE ≈ 0,4527 (cálculo directo de la fórmula de M-O)."""
    r = co(friccion_muro_grados=15, kh=0.2)
    f, d, psi = math.radians(30), math.radians(15), math.atan(0.2)
    esperado = math.cos(f - psi) ** 2 / (math.cos(psi) * math.cos(d + psi)
                                         * (1 + math.sqrt(math.sin(f + d) * math.sin(f - psi) / math.cos(d + psi))) ** 2)
    assert r.coeficiente == pytest.approx(esperado) and r.coeficiente > co(friccion_muro_grados=15).coeficiente
    assert r.residuo_cuna < 1e-6
    with pytest.raises(ValueError, match="sin solución"):
        co(kh=0.6, inclinacion_relleno_grados=20)


def test_abstenciones_empujes():
    with pytest.raises(ValidationError, match="δ > φ"):
        co(friccion_muro_grados=35)
    with pytest.raises(ValidationError, match="ocr"):
        SolicitudRankine(estado="reposo", estratos=(_e(3, 18, 30),), sobrecarga_kn_m2=0, peso_especifico_agua_kn_m3=GW)
    with pytest.raises(ValidationError, match="no tiene resistencia"):
        _e(3, 18, 0, c=0)
