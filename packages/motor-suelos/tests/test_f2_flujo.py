"""#1243 F2: permeámetros, estratos, filtración vertical y red de flujo bajo tablestaca."""
import cmath
import math

import pytest
from pydantic import ValidationError
from scipy.integrate import quad
from scipy.special import ellipk

from motor_suelos.flujo import (EstratoFlujo, SolicitudFiltracion, SolicitudPermeametro, resolver_filtracion,
                                resolver_permeametro)
from motor_suelos.red_flujo import SolicitudRedFlujo, _malla, _resolver, exacta_simetrica, resolver_red_flujo

GW = 9.81


def test_permeametros():
    """Constante: V = 0,5 L en 300 s, L = 0,2, A = 0,01, h = 0,5 → k = 5e-4·0,2/(0,01·0,5·300) = 6,667e-5 m/s.
    Variable: a = 1e-4, A = 0,01, L = 0,15, de 1,0 a 0,5 m en 600 s → k = 1e-4·0,15/(0,01·600)·ln 2 = 1,733e-6."""
    c = resolver_permeametro(SolicitudPermeametro(tipo="carga_constante", longitud_muestra_m=0.2, area_muestra_m2=0.01,
                                                  tiempo_s=300, volumen_recogido_m3=5e-4, carga_m=0.5, fuente_datos="lab"))
    assert c.permeabilidad_m_s == pytest.approx(5e-4 * 0.2 / (0.01 * 0.5 * 300))
    v = resolver_permeametro(SolicitudPermeametro(tipo="carga_variable", longitud_muestra_m=0.15, area_muestra_m2=0.01,
                                                  tiempo_s=600, area_tubo_m2=1e-4, carga_inicial_m=1.0, carga_final_m=0.5,
                                                  fuente_datos="lab"))
    assert v.permeabilidad_m_s == pytest.approx(1e-4 * 0.15 / (0.01 * 600) * math.log(2))
    assert v.verificacion_valor == pytest.approx(0.5, rel=1e-9)
    with pytest.raises(ValidationError, match="menor que la inicial"):
        SolicitudPermeametro(tipo="carga_variable", longitud_muestra_m=0.15, area_muestra_m2=0.01, tiempo_s=600,
                             area_tubo_m2=1e-4, carga_inicial_m=0.5, carga_final_m=1.0, fuente_datos="lab")


def _e(h, kv, kh=None, g=20.0):
    return EstratoFlujo(espesor_m=h, permeabilidad_vertical_m_s=kv, permeabilidad_horizontal_m_s=kh or kv,
                        peso_especifico_saturado_kn_m3=g, fuente_datos="caso")


def test_permeabilidad_equivalente_y_flujo_descendente():
    """Dos estratos 2 m (k 1e-5) y 1 m (k 1e-6): kv = 3/(2e5 + 1e6) = 2,5e-6, kh = (2e-5 + 1e-6)/3 = 7e-6.
    Lámina 1 m, piezómetro en la base a 1 m: Δh = 4 − 1 = 3 m, v = 2,5e-6 m/s; pérdidas 0,5 y 2,5 m."""
    r = resolver_filtracion(SolicitudFiltracion(estratos=(_e(2, 1e-5), _e(1, 1e-6)), lamina_agua_superior_m=1,
                                                carga_piezometrica_base_m=1, peso_especifico_agua_kn_m3=GW,
                                                gradiente_horizontal=0.1))
    assert r.direccion == "descendente"
    assert r.permeabilidad_vertical_equivalente_m_s == pytest.approx(2.5e-6)
    assert r.permeabilidad_horizontal_equivalente_m_s == pytest.approx(7e-6)
    assert [x.perdida_carga_m for x in r.estratos] == pytest.approx([0.5, 2.5])
    base = r.puntos[-1]
    assert base.presion_poros_kn_m2 == pytest.approx(GW * 1) and base.esfuerzo_total_kn_m2 == pytest.approx(GW + 60)
    assert base.esfuerzo_efectivo_kn_m2 == pytest.approx(60)    # 60 + 9,81 − 9,81


def test_flujo_ascendente_y_sifonamiento():
    """Arena de 2 m con γsat 20 (γ′ = 10,19, ic = 1,0387), sin lámina; piezómetro en la base a h: i = (h − 2)/2.
    Con h = 4,5 m, i = 1,25 > ic: σ′ base = 2·10,19 − 1,25·2·9,81 < 0 → sifonamiento."""
    ok = resolver_filtracion(SolicitudFiltracion(estratos=(_e(2, 1e-4),), lamina_agua_superior_m=0,
                                                 carga_piezometrica_base_m=3.0, peso_especifico_agua_kn_m3=GW))
    assert ok.direccion == "ascendente" and not ok.sifonamiento
    assert ok.estratos[0].factor_seguridad_sifonamiento == pytest.approx((20 - GW) / GW / 0.5)
    mal = resolver_filtracion(SolicitudFiltracion(estratos=(_e(2, 1e-4),), lamina_agua_superior_m=0,
                                                  carga_piezometrica_base_m=4.5, peso_especifico_agua_kn_m3=GW))
    assert mal.sifonamiento and mal.estratos[0].factor_seguridad_sifonamiento < 1


def _red(**kw):
    base = dict(espesor_estrato_m=10, ancho_aguas_arriba_m=40, ancho_aguas_abajo_m=40, hincado_m=5,
                carga_aguas_arriba_m=4, carga_aguas_abajo_m=0, permeabilidad_horizontal_m_s=1e-5,
                permeabilidad_vertical_m_s=1e-5, peso_especifico_saturado_kn_m3=20, peso_especifico_agua_kn_m3=GW,
                divisiones_hincado=20)
    return resolver_red_flujo(SolicitudRedFlujo(**{**base, **kw}))


def test_red_simetrica_carga_media_en_la_punta_y_masa():
    r = _red()
    assert r.carga_punta_m == pytest.approx(2.0, abs=1e-6)        # antisimetría: (H1 + H2)/2
    assert r.residuo_masa < 1e-8
    assert r.caudal_entrada_m3_s_m == pytest.approx(r.caudal_salida_m3_s_m, rel=1e-8)


def test_red_contra_solucion_conforme():
    """Tablestaca en estrato de espesor T, dominio extenso: q/(kΔH) = K(m′)/(2K(m)) con m = sin²(πd/2T) (forma de
    Polubarinova-Kochina; scipy usa el parámetro m = k²). Con d/T = 0,5: ≈ 0,5. Malla fina: error < 3 %."""
    r = _red(divisiones_hincado=30, ancho_aguas_arriba_m=50, ancho_aguas_abajo_m=50)
    m = math.sin(math.pi * 5 / 20) ** 2
    exacto = ellipk(1 - m) / (2 * ellipk(m))
    assert r.factor_forma == pytest.approx(exacto, rel=0.03)


def test_red_anisotropia_y_monotonia():
    iso = _red()
    mas_hondo = _red(hincado_m=7)
    assert mas_hondo.caudal_m3_s_m < iso.caudal_m3_s_m                 # más hincado, menos caudal
    assert mas_hondo.factor_seguridad_levantamiento > iso.factor_seguridad_levantamiento
    ani = _red(permeabilidad_horizontal_m_s=4e-5)
    assert ani.caudal_m3_s_m > iso.caudal_m3_s_m


def test_red_abstenciones():
    with pytest.raises(ValidationError, match="base impermeable"):
        _red(hincado_m=10)
    with pytest.raises(ValidationError, match="aguas arriba debe superar"):
        _red(carga_aguas_abajo_m=5)


def test_red_informa_convergencia_y_se_abstiene_si_no_converge():
    r = _red()
    assert r.diferencia_malla_caudal < 0.03 and r.diferencia_malla_gradiente < 0.03
    # hueco de 0,2 m bajo la punta con malla gruesa: la malla de control difiere más del 10 %
    with pytest.raises(ValueError, match="no ha convergido"):
        _red(hincado_m=9.8, divisiones_hincado=8)


# ───────── #1325: error real de malla contra la solución exacta ─────────
def _solicitud_barrido(d_T, b1, b2, razon, nd=20):
    return SolicitudRedFlujo(espesor_estrato_m=10, hincado_m=10 * d_T, ancho_aguas_arriba_m=10 * b1,
                             ancho_aguas_abajo_m=10 * b2, carga_aguas_arriba_m=1, carga_aguas_abajo_m=0,
                             permeabilidad_horizontal_m_s=razon * 1e-5, permeabilidad_vertical_m_s=1e-5,
                             peso_especifico_saturado_kn_m3=20, peso_especifico_agua_kn_m3=GW, divisiones_hincado=nd)


def _barrido(d_T, b1, b2, razon, nd=20):
    return resolver_red_flujo(_solicitud_barrido(d_T, b1, b2, razon, nd))


def _ha_exacta(T, d, f):
    """Exceso de carga medio en la base del prisma con dominio ancho e isótropo tras x′ = f·x, integrando el potencial
    complejo desde la tablestaca: h − H2 = Im ∫ C dr/√((r² − a²)(b² − r²)), r = √(tanh²(πZ/2T) + a²)."""
    a = math.tan(math.pi * d / (2 * T))
    b = math.hypot(1, a)
    C = b / (2 * ellipk((a / b) ** 2))

    def h(x):
        s = cmath.tanh(math.pi * complex(x * f, d) / (2 * T))
        r = cmath.sqrt(s * s + a * a)

        def g(u):
            z = a + (r - a) * u * u
            return (2 * C * (r - a) * u / (cmath.sqrt(z - a) * cmath.sqrt(z + a) * cmath.sqrt(b - z) * cmath.sqrt(b + z))).imag
        return abs(quad(g, 0, 1, limit=200)[0])
    return quad(h, 1e-9, d / 2, limit=100)[0] / (d / 2)


def test_exacta_tiende_a_la_solucion_de_estrato_infinito():
    """T → ∞: i_salida = ΔH/(πd). Y el dominio ancho finito tiende al infinito."""
    assert exacta_simetrica(1000, 1, 1e5, 1, 1)[1] == pytest.approx(1 / math.pi, rel=1e-5)
    a, b = exacta_simetrica(10, 5, 49.9, 1, 1), exacta_simetrica(10, 5, 1000, 1, 1)
    assert a == pytest.approx(b, rel=1e-5)
    assert b[0] == pytest.approx(0.5, rel=1e-9)            # d = T/2: K = K′, q/(kΔH) = 1/2


def test_la_malla_subestima_y_el_resultado_corregido_no():
    """El defecto de #1325: con la punta cerca de la base la malla sola se queda más de 5 % corta en i_salida."""
    v = _barrido(0.95, 3, 3, 1)
    assert v.gradiente_salida_malla < 0.95 * v.gradiente_salida_exacto <= 0.95 * v.gradiente_salida
    assert v.factor_seguridad_sifonamiento == pytest.approx(v.gradiente_critico / v.gradiente_salida)


@pytest.mark.parametrize("d_T", [0.1, 0.3, 0.5, 0.8, 0.95])
@pytest.mark.parametrize("razon", [0.25, 1, 10])
def test_barrido_contra_la_exacta(d_T, razon):
    for b in (1, 3):
        try:
            v = _barrido(d_T, b, b, razon)
        except ValueError as e:
            assert "Abstención" in str(e) and d_T > 0.9
            continue
        assert v.diferencia_con_exacta <= 0.03
        assert v.gradiente_salida >= v.gradiente_salida_exacto
        assert v.gradiente_salida <= 1.03 * v.gradiente_salida_exacto
        if b * razon ** -0.5 >= 2.5:
            ha = _ha_exacta(10, 10 * d_T, razon ** -0.5)
            assert ha <= v.exceso_carga_medio_prisma_m <= 1.05 * ha


@pytest.mark.parametrize("d_T,b1,b2,razon", [(0.3, 1, 3, 1), (0.3, 3, 0.5, 1), (0.5, 3, 0.5, 10), (0.5, 1, 3, 10),
                                             (0.8, 3, 0.5, 1), (0.8, 1, 3, 1)])
def test_anchos_distintos_contra_malla_fina(d_T, b1, b2, razon):
    """Sin solución cerrada: la referencia es Richardson con mallas de 60 y 30 divisiones. El margen debe cubrir el error."""
    v = _barrido(d_T, b1, b2, razon)
    s = _solicitud_barrido(d_T, b1, b2, razon, 60)
    m = _malla(s)
    f, g = _resolver(s, m), _resolver(s, tuple(n // 2 for n in m))
    for campo in ("gradiente_salida", "exceso_carga_medio_prisma_m"):
        ref = 2 * getattr(f, campo) - getattr(g, campo)
        assert ref <= getattr(v, campo) <= 1.05 * ref, campo


def test_dominio_angosto_se_abstiene():
    with pytest.raises(ValueError, match="amplíe los anchos"):
        _barrido(0.5, 0.5, 0.5, 50)


@pytest.mark.parametrize("escala", [1e-15, 1e-9, 1e-3])
def test_permeabilidades_extremas_1326(escala):
    """#1326: el factor de forma y el gradiente no dependen de multiplicar kx y kz por lo mismo, y el caudal es proporcional."""
    base = _red(permeabilidad_horizontal_m_s=4e-5, permeabilidad_vertical_m_s=1e-5)
    v = _red(permeabilidad_horizontal_m_s=4 * escala, permeabilidad_vertical_m_s=escala)
    assert v.factor_forma == pytest.approx(base.factor_forma, rel=1e-9)
    assert v.gradiente_salida == pytest.approx(base.gradiente_salida, rel=1e-9) and v.residuo_masa < 1e-6
    assert v.caudal_m3_s_m == pytest.approx(base.caudal_m3_s_m * escala / 1e-5, rel=1e-9)
    with pytest.raises(ValidationError):
        _red(permeabilidad_vertical_m_s=1e-200)
