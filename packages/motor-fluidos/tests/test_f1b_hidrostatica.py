"""#1242 F1 (resto): manómetro, planos inclinados, superficie curva, flotación, aceleración rígida y codo."""
import math

import pytest
from pydantic import ValidationError

from motor_fluidos.calculos import PropiedadesFluido
from motor_fluidos.hidrostatica import (SolicitudAceleracion, SolicitudCodo, SolicitudFlotacion, SolicitudManometro,
                                        SolicitudPlanoInclinado, SolicitudSuperficieCurva, TramoManometro,
                                        resolver_aceleracion, resolver_codo, resolver_flotacion, resolver_manometro,
                                        resolver_plano_inclinado, resolver_superficie_curva)

G = 9.81
AGUA = PropiedadesFluido(densidad_kg_m3=1000, viscosidad_dinamica_pa_s=1e-3, fuente_propiedades="agua 20 °C",
                         gravedad_m_s2=G)
GAMMA = 1000 * G


def test_manometro_diferencial_de_mercurio():
    """De A (agua) baja 0,5 m, sube 0,2 m en mercurio, baja 0,2 m en agua hasta B... pB = pA + γ(0,5) − γHg(0,2) − γ(−0,2)."""
    r = resolver_manometro(SolicitudManometro(referencia="manometrica", presion_a_pa=50_000, gravedad_m_s2=G, fuente_propiedades="tabla", tramos=(
        TramoManometro(densidad_kg_m3=1000, cambio_elevacion_m=-0.5, descripcion="agua"),
        TramoManometro(densidad_kg_m3=13_600, cambio_elevacion_m=0.2, descripcion="mercurio"),
        TramoManometro(densidad_kg_m3=1000, cambio_elevacion_m=0.3, descripcion="agua"))))
    assert r.presion_b_pa == pytest.approx(50_000 + GAMMA * 0.5 - 13_600 * G * 0.2 - GAMMA * 0.3)
    assert r.residuo_pa < 1e-9


def _plano(**kw):
    base = dict(propiedades=AGUA, forma="rectangulo", ancho_m=2, alto_m=3, angulo_con_horizontal_grados=90,
                distancia_borde_superior_m=1, presion_superficie_pa=0)
    return resolver_plano_inclinado(SolicitudPlanoInclinado(**{**base, **kw}))


def test_planos_vertical_inclinado_circulo_triangulo():
    """Rectángulo 2 × 3 vertical a 1 m: F = γ·2,5·6 = 147,15 kN; yp = 2,5 + 4,5/(2,5·6) = 2,8.
    A 30°: hc = 2,5·0,5, F = γ·1,25·6; yp igual (no depende de θ con p0 = 0).
    Círculo D = 2 a 1 m vertical: F = γ·2·π; yp = 2 + (π/4)/(2π) = 2,125. Triángulo vértice arriba: yc = 1 + 2."""
    r = _plano()
    assert r.fuerza_n == pytest.approx(GAMMA * 15) and r.distancia_centro_presion_m == pytest.approx(2.8)
    i = _plano(angulo_con_horizontal_grados=30)
    assert i.fuerza_n == pytest.approx(GAMMA * 1.25 * 6) and i.distancia_centro_presion_m == pytest.approx(2.8)
    c = _plano(forma="circulo", alto_m=None)
    assert c.fuerza_n == pytest.approx(GAMMA * 2 * math.pi) and c.distancia_centro_presion_m == pytest.approx(2.125)
    t = _plano(forma="triangulo_vertice_arriba")
    assert t.distancia_centroide_m == pytest.approx(3) and t.residuo_relativo < 1e-9


def test_superficie_curva_cuarto_de_circulo():
    """Compuerta de cuarto de círculo R = 2 m, ancho 3, de 180° a 270° (abajo a la izquierda del centro), con la
    superficie libre al nivel del centro y el agua sobre la compuerta (lado cóncavo):
    Fh = γ·b·R²/2 = 58,86 kN hacia −x; Fv = γ·b·πR²/4 = 92,46 kN hacia abajo."""
    r = resolver_superficie_curva(SolicitudSuperficieCurva(propiedades=AGUA, radio_m=2, ancho_m=3, centro_x_m=0,
                                                           centro_z_m=0, angulo_inicial_grados=180,
                                                           angulo_final_grados=270, elevacion_superficie_libre_m=0,
                                                           lado_fluido="concavo"))
    assert r.fuerza_horizontal_n == pytest.approx(-GAMMA * 3 * 2, rel=1e-9)
    assert r.fuerza_vertical_n == pytest.approx(-GAMMA * 3 * math.pi, rel=1e-9)
    assert abs(r.momento_respecto_centro_nm) < 1e-6 * r.fuerza_resultante_n
    with pytest.raises(ValidationError, match="sobre la superficie"):
        SolicitudSuperficieCurva(propiedades=AGUA, radio_m=2, ancho_m=3, centro_x_m=0, centro_z_m=0,
                                 angulo_inicial_grados=0, angulo_final_grados=90, elevacion_superficie_libre_m=1,
                                 lado_fluido="concavo")


def test_flotacion_cajon():
    """Cajón 10 × 4 × 2 m, W = 400 kN: d = 400e3/(γ·40) = 1,0194 m; BM = 16/(12d) = 1,308; KB = 0,5097.
    Con KG = 1,2: GM = 0,618 > 0, estable. Con KG = 2: inestable."""
    base = dict(propiedades=AGUA, eslora_m=10, manga_m=4, puntal_m=2, peso_n=400e3)
    r = resolver_flotacion(SolicitudFlotacion(**base, altura_centro_gravedad_m=1.2))
    d = 400e3 / (GAMMA * 40)
    assert r.calado_m == pytest.approx(d) and r.gm_m == pytest.approx(d / 2 + 16 / (12 * d) - 1.2)
    assert r.estable and r.residuo_relativo < 1e-8
    assert not resolver_flotacion(SolicitudFlotacion(**base, altura_centro_gravedad_m=2.0)).estable
    with pytest.raises(ValueError, match="se hunde"):
        resolver_flotacion(SolicitudFlotacion(**{**base, "peso_n": 900e3}, altura_centro_gravedad_m=1))
    with pytest.raises(ValidationError, match="altura_centro_gravedad_m"):
        SolicitudFlotacion(**base)


def test_aceleracion_lineal_y_rotacion():
    """Tanque de 4 m con 1 m de agua, ax = 2: pendiente −2/9,81; niveles 1 ± 0,4077.
    Cilindro R = 0,5, ω = 10: subida ω²R²/2g = 1,2742 m; vértice h0 − 0,6371."""
    lin = resolver_aceleracion(SolicitudAceleracion(propiedades=AGUA, tipo="lineal", profundidad_inicial_m=1,
                                                    altura_tanque_m=2, largo_m=4, aceleracion_horizontal_m_s2=2,
                                                    aceleracion_vertical_m_s2=0))
    assert lin.nivel_maximo_m == pytest.approx(1 + 2 * 2 / G) and lin.residuo_volumen < 1e-12
    rot = resolver_aceleracion(SolicitudAceleracion(propiedades=AGUA, tipo="rotacion", profundidad_inicial_m=1,
                                                    altura_tanque_m=2, radio_m=0.5, velocidad_angular_rad_s=10))
    assert rot.nivel_minimo_m == pytest.approx(1 - 100 * 0.25 / (4 * G))
    assert rot.nivel_maximo_m - rot.nivel_minimo_m == pytest.approx(100 * 0.25 / (2 * G))
    with pytest.raises(ValueError, match="fondo"):
        resolver_aceleracion(SolicitudAceleracion(propiedades=AGUA, tipo="lineal", profundidad_inicial_m=0.2,
                                                  altura_tanque_m=2, largo_m=4, aceleracion_horizontal_m_s2=5,
                                                  aceleracion_vertical_m_s2=0))


def test_codo_90_grados():
    """Q = 0,1, D = 0,2 (V = 3,183), p1 = 200 kPa, hL = 0, codo de 90° en planta: p2 = p1.
    Rx = −ṁV − p1A = −(100·3,183 + 200e3·0,031416); Ry = ṁV + p2A."""
    r = resolver_codo(SolicitudCodo(propiedades=AGUA, caudal_m3_s=0.1, diametro_entrada_m=0.2, diametro_salida_m=0.2,
                                    presion_entrada_pa=200e3, angulo_desvio_grados=90, perdida_carga_m=0))
    A = math.pi * 0.01
    V = 0.1 / A
    assert r.presion_salida_pa == pytest.approx(200e3)
    assert r.fuerza_anclaje_x_n == pytest.approx(-(100 * V + 200e3 * A))
    assert r.fuerza_anclaje_y_n == pytest.approx(100 * V + 200e3 * A)
    recto = resolver_codo(SolicitudCodo(propiedades=AGUA, caudal_m3_s=0.1, diametro_entrada_m=0.2, diametro_salida_m=0.2,
                                        presion_entrada_pa=200e3, angulo_desvio_grados=0, perdida_carga_m=0))
    assert recto.fuerza_anclaje_n == pytest.approx(0, abs=1e-6)


def test_manometro_referencia_1340():
    """#1340: 20 kPa y 5 m de agua hacia arriba dan −29 kPa: válido desde la atmósfera, imposible en absoluto."""
    s = dict(presion_a_pa=20_000, gravedad_m_s2=G, fuente_propiedades="tabla")
    sube = TramoManometro(densidad_kg_m3=1000, cambio_elevacion_m=5, descripcion="agua")
    baja = TramoManometro(densidad_kg_m3=1000, cambio_elevacion_m=-5, descripcion="agua")
    r = resolver_manometro(SolicitudManometro(**s, referencia="manometrica", tramos=(sube,)))
    assert r.presion_b_pa == pytest.approx(20_000 - 5 * GAMMA) and r.referencia == "manometrica"
    for tramos in ((sube,), (sube, baja)):                     # también si solo un punto intermedio es negativo
        with pytest.raises(ValueError, match="no puede ser negativa"):
            resolver_manometro(SolicitudManometro(**s, referencia="absoluta", tramos=tramos))
    with pytest.raises(ValueError, match="vacío total"):
        resolver_manometro(SolicitudManometro(**s, referencia="manometrica", tramos=(sube,) * 3))
    with pytest.raises(ValidationError, match="referencia"):
        SolicitudManometro(**s, tramos=(baja,))
