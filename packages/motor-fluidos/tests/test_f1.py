import pytest
from pydantic import ValidationError

from motor_fluidos import (
    Continuidad, EstadoHidrostatico, FuerzaHidrostatica, PropiedadesFluido,
    energia_entre_secciones, fuerza_sobre_plano_vertical, momento_lineal_1d, presion_a_profundidad,
)


def agua():
    return PropiedadesFluido(densidad_kg_m3=1000, viscosidad_dinamica_pa_s=0.001, temperatura_c=20,
                             fuente_propiedades="Supuesto explícito de agua a 20 °C; valor de ensayo declarado")


def test_hidrostatica_presion_y_carga_cuadran_con_solucion_a_mano():
    r = presion_a_profundidad(EstadoHidrostatico(propiedades=agua(), profundidad_m=2,
                                                  presion_superficie_pa_abs=101325))
    assert r.presion_manometrica_pa == pytest.approx(1000 * 9.80665 * 2)
    assert r.carga_m == pytest.approx(2)
    assert r.residuo_equilibrio_pa == pytest.approx(0)


def test_fuerza_y_centro_de_presion_placa_vertical():
    # Rectángulo 1 m × 2 m, superficie libre en el borde superior: h̄=1 m, I_G=1·2³/12.
    r = fuerza_sobre_plano_vertical(FuerzaHidrostatica(propiedades=agua(), area_m2=2,
        profundidad_centroide_m=1, segundo_momento_area_centroidal_m4=2/3,
        presion_superficie_diferencial_pa=0))
    assert r.fuerza_normal_n == pytest.approx(19613.3)
    assert r.profundidad_centro_presion_m == pytest.approx(1 + (2/3)/2)
    assert r.residuo_momento_nm == pytest.approx(0, abs=1e-10)


def test_energia_con_cambio_de_area_y_perdida_declara_cierre():
    r = energia_entre_secciones(agua(), Continuidad(caudal_m3_s=0.01, area_1_m2=0.01, area_2_m2=0.02),
        presion_1_pa_abs=200000, elevacion_1_m=3, elevacion_2_m=1, perdida_carga_m=0.5)
    assert r.velocidad_1_m_s == pytest.approx(1)
    assert r.velocidad_2_m_s == pytest.approx(0.5)
    assert r.residuo_energia_m == pytest.approx(0, abs=1e-12)


def test_momento_lineal_codo_con_inversion_de_velocidad():
    r = momento_lineal_1d(1000, 0.01, 2, -1, fuerzas_no_pared_x_n=0)
    assert r.gasto_masico_kg_s == pytest.approx(10)
    assert r.fuerza_pared_sobre_fluido_n == pytest.approx(-30)
    assert r.residuo_balance_n == pytest.approx(0)


@pytest.mark.parametrize("kwargs", [
    {"densidad_kg_m3": 0, "viscosidad_dinamica_pa_s": 0.001, "temperatura_c": 20, "fuente_propiedades": "lab"},
    {"densidad_kg_m3": 1000, "viscosidad_dinamica_pa_s": -0.001, "temperatura_c": 20, "fuente_propiedades": "lab"},
])
def test_rechaza_propiedades_no_fisicas(kwargs):
    with pytest.raises(ValidationError):
        PropiedadesFluido(**kwargs)


def test_rechaza_perdida_negativa_y_presion_absoluta_invalida():
    with pytest.raises(ValueError, match="perdida_carga_m"):
        energia_entre_secciones(agua(), Continuidad(caudal_m3_s=0.01, area_1_m2=0.01, area_2_m2=0.02),
            presion_1_pa_abs=100000, elevacion_1_m=0, elevacion_2_m=0, perdida_carga_m=-0.1)
    with pytest.raises(ValueError, match="presion_1_pa_abs"):
        energia_entre_secciones(agua(), Continuidad(caudal_m3_s=0.01, area_1_m2=0.01, area_2_m2=0.02),
            presion_1_pa_abs=0, elevacion_1_m=0, elevacion_2_m=0, perdida_carga_m=0)

