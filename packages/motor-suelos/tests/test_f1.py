import pytest
from pydantic import ValidationError

from motor_suelos import EntradaFases, Estrato, resolver_fases, resolver_perfil
from motor_suelos.perfil import SolicitudPerfil


def test_relaciones_de_fase_con_solucion_a_mano():
    r = resolver_fases(EntradaFases(gravedad_especifica_solidos=2.65, indice_vacios=0.65,
                                    contenido_agua=0.20, peso_especifico_agua_kn_m3=9.81,
                                    fuente_datos="Ejemplo calculado manualmente"))
    assert r.porosidad == pytest.approx(0.65 / 1.65)
    assert r.saturacion == pytest.approx(0.20 * 2.65 / 0.65)
    assert r.peso_especifico_seco_kn_m3 == pytest.approx(2.65 * 9.81 / 1.65)
    assert r.peso_especifico_natural_kn_m3 == pytest.approx(r.peso_especifico_seco_kn_m3 * 1.2)
    assert r.residuo_saturacion == pytest.approx(0)


def test_rechaza_grado_de_saturacion_imposible():
    with pytest.raises(ValidationError, match="S>1"):
        EntradaFases(gravedad_especifica_solidos=2.65, indice_vacios=0.5,
                     contenido_agua=0.25, peso_especifico_agua_kn_m3=9.81,
                     fuente_datos="Ejemplo calculado manualmente")


def test_perfil_de_tres_esfuerzos_con_freatico_en_interfaz():
    s = SolicitudPerfil(estratos=(Estrato(espesor_m=2, peso_especifico_natural_kn_m3=18,
        peso_especifico_saturado_kn_m3=20, fuente_datos="Estrato superior, ejemplo manual"), Estrato(espesor_m=3, peso_especifico_natural_kn_m3=19,
        peso_especifico_saturado_kn_m3=21, fuente_datos="Estrato inferior, ejemplo manual")), puntos_profundidad_m=(1, 2, 4), profundidad_freatico_m=2,
        peso_especifico_agua_kn_m3=9.81, sobrecarga_superficie_kn_m2=5)
    r = resolver_perfil(s)
    assert [p.esfuerzo_total_kn_m2 for p in r.puntos] == pytest.approx([23, 41, 83])
    assert [p.presion_poros_kn_m2 for p in r.puntos] == pytest.approx([0, 0, 19.62])
    assert [p.esfuerzo_efectivo_kn_m2 for p in r.puntos] == pytest.approx([23, 41, 63.38])
    assert all(p.residuo_tension_kn_m2 == pytest.approx(0) for p in r.puntos)


def test_rechaza_profundidad_sin_cobertura_de_estrato():
    with pytest.raises(ValidationError, match="fuera del perfil"):
        SolicitudPerfil(estratos=(Estrato(espesor_m=1, peso_especifico_natural_kn_m3=18,
            peso_especifico_saturado_kn_m3=20, fuente_datos="Ejemplo manual"),), puntos_profundidad_m=(1.01,), profundidad_freatico_m=0.5,
            peso_especifico_agua_kn_m3=9.81, sobrecarga_superficie_kn_m2=0)


def test_rechaza_gamma_saturado_menor_que_natural():
    with pytest.raises(ValidationError, match="γsat"):
        Estrato(espesor_m=1, peso_especifico_natural_kn_m3=20, peso_especifico_saturado_kn_m3=19,
                fuente_datos="Ejemplo manual")

