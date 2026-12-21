import math

import pytest
from pydantic import ValidationError

from motor_fluidos import (
    Continuidad, EstadoHidrostatico, FuerzaHidrostatica, PropiedadesFluido,
    energia_entre_secciones, fuerza_sobre_plano_vertical, momento_lineal_1d, presion_a_profundidad,
)
from motor_fluidos import calculos

G = 9.80665


def agua():
    return PropiedadesFluido(densidad_kg_m3=1000, viscosidad_dinamica_pa_s=0.001,
                             fuente_propiedades="Supuesto explícito de agua a 20 °C; valor de ensayo declarado")


def test_hidrostatica_a_mano_y_por_integral():
    """2 m de agua: p_man = 1000·9,80665·2 = 19 613,3 Pa; la integral de Gauss da lo mismo."""
    r = presion_a_profundidad(EstadoHidrostatico(propiedades=agua(), profundidad_m=2, presion_superficie_pa_abs=101325))
    assert r.presion_manometrica_pa == pytest.approx(19613.3)
    assert r.presion_integrada_pa_abs == pytest.approx(101325 + 19613.3)
    assert r.carga_m == pytest.approx(2) and abs(r.residuo_equilibrio_pa) <= r.tolerancia_residuo_pa


def test_compuerta_rectangular_a_mano():
    """1 m × 2 m con el borde superior en la superficie: A = 2, h̄ = 1, I_G = 1·2³/12 = 2/3,
    F = ρg·1·2 = 19 613,3 N, y_CP = 1 + (2/3)/(1·2) = 4/3 m (= 2/3 de la altura, triángulo de presiones)."""
    r = fuerza_sobre_plano_vertical(FuerzaHidrostatica(propiedades=agua(), ancho_m=1, alto_m=2,
                                                       profundidad_borde_superior_m=0))
    assert r.area_m2 == 2 and r.segundo_momento_area_centroidal_m4 == pytest.approx(2 / 3)
    assert r.fuerza_normal_n == pytest.approx(19613.3) and r.fuerza_integrada_n == pytest.approx(19613.3)
    assert r.profundidad_centro_presion_m == pytest.approx(4 / 3)
    assert r.profundidad_centro_presion_integrada_m == pytest.approx(4 / 3)


def test_compuerta_sumergida_con_presion_superficial():
    """Borde superior a 3 m, 2 m × 1,5 m, Δp₀ = 10 kPa: h̄ = 3,75, F = (10 000 + ρg·3,75)·3 = 140 324,8 N;
    I_G = 2·1,5³/12 = 0,5625; y_CP = 3,75 + ρg·0,5625/F."""
    r = fuerza_sobre_plano_vertical(FuerzaHidrostatica(propiedades=agua(), ancho_m=2, alto_m=1.5,
                                                       profundidad_borde_superior_m=3,
                                                       presion_superficie_diferencial_pa=10_000))
    F = (10_000 + 1000 * G * 3.75) * 3
    assert r.fuerza_normal_n == pytest.approx(F) and F == pytest.approx(140324.8, abs=0.1)
    assert r.profundidad_centro_presion_m == pytest.approx(3.75 + 1000 * G * 0.5625 / F)
    assert r.profundidad_centro_presion_integrada_m == pytest.approx(r.profundidad_centro_presion_m, rel=1e-12)


def test_la_verificacion_detecta_una_formula_cerrada_alterada(monkeypatch):
    """Si la integral se calcula con una presión distinta (error simulado), el motor se abstiene."""
    original = calculos._gauss
    monkeypatch.setattr(calculos, "_gauss", lambda f, a, b: 1.001 * original(f, a, b))
    with pytest.raises(ValueError, match="Abstención"):
        fuerza_sobre_plano_vertical(FuerzaHidrostatica(propiedades=agua(), ancho_m=1, alto_m=2,
                                                       profundidad_borde_superior_m=0))
    with pytest.raises(ValueError, match="Abstención"):
        presion_a_profundidad(EstadoHidrostatico(propiedades=agua(), profundidad_m=2, presion_superficie_pa_abs=0))


def test_energia_a_mano():
    """v₁ = 1, v₂ = 0,5 m/s; p₂ = 200 000 + 500·(1 − 0,25) + ρg·(3 − 1 − 0,5) = 215 085,4 Pa."""
    r = energia_entre_secciones(agua(), Continuidad(caudal_m3_s=0.01, area_1_m2=0.01, area_2_m2=0.02),
                                presion_1_pa_abs=200000, elevacion_1_m=3, elevacion_2_m=1, perdida_carga_m=0.5)
    assert r.velocidad_1_m_s == pytest.approx(1) and r.velocidad_2_m_s == pytest.approx(0.5)
    assert r.presion_2_pa_abs == pytest.approx(200000 + 375 + 1000 * G * 1.5)
    assert r.carga_1_m == pytest.approx(r.carga_2_m + 0.5)
    assert abs(r.residuo_energia_m) <= r.tolerancia_residuo_m and r.residuo_continuidad_m3_s == pytest.approx(0)


def test_momento_lineal_codo_con_inversion_de_velocidad():
    """ṁ = 10 kg/s, V₁ = 2, V₂ = −1: ΣF = 10·(−3) = −30 N; sale −10 N, entra 20 N."""
    r = momento_lineal_1d(1000, 0.01, 2, -1, fuerzas_no_pared_x_n=0)
    assert r.gasto_masico_kg_s == pytest.approx(10) and r.fuerza_pared_sobre_fluido_n == pytest.approx(-30)
    assert r.flujo_salida_n == pytest.approx(-10) and r.flujo_entrada_n == pytest.approx(20)
    assert abs(r.residuo_balance_n) <= r.tolerancia_residuo_n
    r2 = momento_lineal_1d(1000, 0.01, 2, -1, fuerzas_no_pared_x_n=-12)
    assert r2.fuerza_pared_sobre_fluido_n == pytest.approx(-18)


@pytest.mark.parametrize("kwargs", [
    {"densidad_kg_m3": 0, "viscosidad_dinamica_pa_s": 0.001, "fuente_propiedades": "lab"},
    {"densidad_kg_m3": 1000, "viscosidad_dinamica_pa_s": -0.001, "fuente_propiedades": "lab"},
    {"densidad_kg_m3": 25_000, "viscosidad_dinamica_pa_s": 0.001, "fuente_propiedades": "lab"},
    {"densidad_kg_m3": 1000, "viscosidad_dinamica_pa_s": 5_000, "fuente_propiedades": "lab"},
    {"densidad_kg_m3": 1000, "viscosidad_dinamica_pa_s": 0.001, "fuente_propiedades": "lab", "gravedad_m_s2": 1.6},
    {"densidad_kg_m3": 1000, "viscosidad_dinamica_pa_s": 0.001, "fuente_propiedades": "lab", "temperatura_c": 20},
    {"densidad_kg_m3": math.nan, "viscosidad_dinamica_pa_s": 0.001, "fuente_propiedades": "lab"},
])
def test_rechaza_propiedades_fuera_de_dominio(kwargs):
    with pytest.raises(ValidationError):
        PropiedadesFluido(**kwargs)


def test_rechaza_geometria_y_caudal_fuera_de_dominio():
    with pytest.raises(ValidationError):
        EstadoHidrostatico(propiedades=agua(), profundidad_m=12_000, presion_superficie_pa_abs=0)
    with pytest.raises(ValidationError):
        Continuidad(caudal_m3_s=1e6, area_1_m2=1, area_2_m2=1)
    with pytest.raises(ValidationError):
        FuerzaHidrostatica(propiedades=agua(), ancho_m=0, alto_m=1, profundidad_borde_superior_m=0)
    with pytest.raises(ValueError, match="velocidades"):
        momento_lineal_1d(1000, 0.01, 2_000, 1, 0)


def test_rechaza_perdida_negativa_y_presion_absoluta_invalida():
    c = Continuidad(caudal_m3_s=0.01, area_1_m2=0.01, area_2_m2=0.02)
    with pytest.raises(ValueError, match="perdida_carga_m"):
        energia_entre_secciones(agua(), c, presion_1_pa_abs=100000, elevacion_1_m=0, elevacion_2_m=0,
                                perdida_carga_m=-0.1)
    with pytest.raises(ValueError, match="presion_1_pa_abs"):
        energia_entre_secciones(agua(), c, presion_1_pa_abs=0, elevacion_1_m=0, elevacion_2_m=0, perdida_carga_m=0)
    with pytest.raises(ValueError, match="presión absoluta no positiva"):
        energia_entre_secciones(agua(), c, presion_1_pa_abs=1000, elevacion_1_m=0, elevacion_2_m=10, perdida_carga_m=0)
