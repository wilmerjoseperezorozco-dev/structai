import pytest
from pydantic import ValidationError

from motor_suelos import EntradaFases, Estrato, resolver_fases, resolver_perfil
from motor_suelos import perfil as _perfil
from motor_suelos.perfil import SolicitudPerfil


def _fases(**kw):
    base = dict(gravedad_especifica_solidos=2.65, indice_vacios=0.65, contenido_agua=0.20,
                peso_especifico_agua_kn_m3=9.81, fuente_datos="Ejemplo calculado manualmente")
    return EntradaFases(**{**base, **kw})


def test_relaciones_de_fase_a_mano_y_por_diagrama():
    """Gs 2,65, e 0,65, w 0,20: n = 0,3939, S = 0,8154, γd = 2,65·9,81/1,65 = 15,755, γ = 18,906,
    γsat = 3,30·9,81/1,65 = 19,620, γ′ = 9,810. Diagrama: Ws = 25,997 kN, Ww = 5,199 kN, Vw = 0,530 m³."""
    r = resolver_fases(_fases())
    assert r.porosidad == pytest.approx(0.3939, abs=1e-4) and r.saturacion == pytest.approx(0.8154, abs=1e-4)
    assert r.peso_especifico_seco_kn_m3 == pytest.approx(15.755, abs=1e-3)
    assert r.peso_especifico_natural_kn_m3 == pytest.approx(18.906, abs=1e-3)
    assert r.peso_especifico_saturado_kn_m3 == pytest.approx(19.620, abs=1e-3)
    assert r.peso_especifico_sumergido_kn_m3 == pytest.approx(9.810, abs=1e-3)
    d = r.diagrama
    assert d.peso_solidos_kn == pytest.approx(25.9965) and d.volumen_agua_m3 == pytest.approx(0.53)
    assert r.residuo_maximo <= r.tolerancia_residuo


def test_suelo_seco_y_saturado():
    assert resolver_fases(_fases(contenido_agua=0)).saturacion == 0
    r = resolver_fases(_fases(contenido_agua=0.65 / 2.65))
    assert r.saturacion == pytest.approx(1) and r.peso_especifico_natural_kn_m3 == pytest.approx(
        r.peso_especifico_saturado_kn_m3)


def test_la_verificacion_detecta_una_formula_alterada(monkeypatch):
    """Si el diagrama de fases no coincide con las fórmulas (error simulado en γw), el motor se abstiene."""
    import motor_suelos.fases as f
    real = f.resolver_fases.__globals__["TOL_REL"]
    monkeypatch.setitem(f.resolver_fases.__globals__, "TOL_REL", -1.0)     # cualquier residuo ≥ 0 supera −tol
    with pytest.raises(ValueError, match="Abstención"):
        resolver_fases(_fases())
    monkeypatch.setitem(f.resolver_fases.__globals__, "TOL_REL", real)


@pytest.mark.parametrize("kw,msg", [({"indice_vacios": 0.5, "contenido_agua": 0.25}, "S>1"),
                                    ({"gravedad_especifica_solidos": 6.0}, ""),
                                    ({"indice_vacios": 20.0}, ""),
                                    ({"peso_especifico_agua_kn_m3": 1.0}, "")])
def test_rechaza_estados_fuera_de_dominio(kw, msg):
    with pytest.raises(ValidationError, match=msg):
        _fases(**kw)


def _dos_estratos(**kw):
    base = dict(estratos=(Estrato(espesor_m=2, peso_especifico_natural_kn_m3=18, peso_especifico_saturado_kn_m3=20,
                                  fuente_datos="Estrato superior, ejemplo manual"),
                          Estrato(espesor_m=3, peso_especifico_natural_kn_m3=19, peso_especifico_saturado_kn_m3=21,
                                  fuente_datos="Estrato inferior, ejemplo manual")),
                puntos_profundidad_m=(1, 2, 4), profundidad_freatico_m=2, peso_especifico_agua_kn_m3=9.81,
                sobrecarga_superficie_kn_m2=5)
    return SolicitudPerfil(**{**base, **kw})


def test_perfil_a_mano_con_freatico_en_la_interfaz():
    """σv(4) = 5 + 18·2 + 21·2 = 83; u = 9,81·2 = 19,62; σ′ = 63,38 = 5 + 36 + (21 − 9,81)·2.
    Base (5 m): 5 + 36 + 21·3 = 104 kPa."""
    r = resolver_perfil(_dos_estratos())
    assert [p.esfuerzo_total_kn_m2 for p in r.puntos] == pytest.approx([23, 41, 83])
    assert [p.presion_poros_kn_m2 for p in r.puntos] == pytest.approx([0, 0, 19.62])
    assert [p.esfuerzo_efectivo_kn_m2 for p in r.puntos] == pytest.approx([23, 41, 63.38])
    assert [p.esfuerzo_efectivo_independiente_kn_m2 for p in r.puntos] == pytest.approx([23, 41, 63.38])
    assert r.esfuerzo_total_base_kn_m2 == pytest.approx(104) and r.suma_gamma_h_base_kn_m2 == pytest.approx(104)


def test_freatico_dentro_de_un_estrato():
    """Freático a 1,2 m dentro del estrato 1: σv(3) = 5 + 18·1,2 + 20·0,8 + 21·1 = 63,6; u = 9,81·1,8 = 17,658;
    σ′ = 5 + 21,6 + 10,19·0,8 + 11,19·1 = 45,942."""
    r = resolver_perfil(_dos_estratos(puntos_profundidad_m=(3,), profundidad_freatico_m=1.2))
    p = r.puntos[0]
    assert p.esfuerzo_total_kn_m2 == pytest.approx(63.6) and p.presion_poros_kn_m2 == pytest.approx(17.658)
    assert p.esfuerzo_efectivo_independiente_kn_m2 == pytest.approx(45.942)


def test_la_verificacion_detecta_un_perfil_alterado(monkeypatch):
    monkeypatch.setattr(_perfil, "_efectivo_independiente", lambda s, z: 0.0)
    with pytest.raises(ValueError, match="Abstención"):
        resolver_perfil(_dos_estratos())


def test_rechaza_profundidad_sin_cobertura_de_estrato():
    with pytest.raises(ValidationError, match="fuera del perfil"):
        SolicitudPerfil(estratos=(Estrato(espesor_m=1, peso_especifico_natural_kn_m3=18,
                                          peso_especifico_saturado_kn_m3=20, fuente_datos="Ejemplo manual"),),
                        puntos_profundidad_m=(1.01,), profundidad_freatico_m=0.5, peso_especifico_agua_kn_m3=9.81,
                        sobrecarga_superficie_kn_m2=0)


def test_rechaza_gamma_saturado_menor_que_natural_o_fuera_de_rango():
    with pytest.raises(ValidationError, match="γsat"):
        Estrato(espesor_m=1, peso_especifico_natural_kn_m3=20, peso_especifico_saturado_kn_m3=19,
                fuente_datos="Ejemplo manual")
    with pytest.raises(ValidationError):
        Estrato(espesor_m=1, peso_especifico_natural_kn_m3=50, peso_especifico_saturado_kn_m3=51,
                fuente_datos="Ejemplo manual")
