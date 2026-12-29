"""#1242: propiedades del agua (IAPWS), teorema π y similitud."""
import math

import pytest
from pydantic import ValidationError

from motor_fluidos import (PropiedadesFluido, SolicitudAgua, SolicitudBuckingham, SolicitudSimilitud,
                           VariableDimensional, agua_contrato, buckingham_contrato, similitud_contrato)
from motor_fluidos import agua as a


def test_valores_de_control_de_iapws():
    """SR6-08(2011) tabla 8, SR1-86(1992) tabla 1 y R1-76(2014) tabla 1, tal como están impresos."""
    for t, rho, mu in ((260, 997.068360, 3058.36075), (298.15, 997.047013, 889.996774), (375, 957.009710, 276.207245)):
        assert a.densidad(t) == pytest.approx(rho, abs=6e-7)
        assert a.viscosidad(t) * 1e6 == pytest.approx(mu, abs=6e-6)
    for t, pv, rs in ((273.16, 611.657, 999.789), (373.1243, 101325, 958.365)):
        assert a.presion_vapor(t) == pytest.approx(pv, rel=2e-6)
        assert a.densidad_saturada(t) == pytest.approx(rs, abs=6e-4)
    for c, sig in ((0.01, 75.65), (10, 74.22), (20, 72.74), (30, 71.19), (40, 69.60)):
        assert a.tension_superficial(c + 273.15) * 1e3 == pytest.approx(sig, abs=0.0051)


def test_agua_en_todo_el_rango():
    antes = None
    for c in (0.01, 4, 10, 20, 28, 40, 60, 80, 99):
        v = agua_contrato(SolicitudAgua(temperatura_c=c)).valor
        assert v.residuo_relativo_densidad < 1e-4
        nu = v.viscosidad_cinematica_m2_s
        assert antes is None or nu < antes
        antes = nu
    for c in (-1, 100):
        with pytest.raises(ValidationError):
            SolicitudAgua(temperatura_c=c)


V = VariableDimensional


def _v(n, m, l, t, val=None, q=0):
    return V(nombre=n, masa=m, longitud=l, tiempo=t, temperatura=q, valor=val)


ARRASTRE = (_v("F", 1, 1, -2, 50), _v("ρ", 1, -3, 0, 1000), _v("V", 0, 1, -1, 2), _v("D", 0, 1, 0, 0.1),
            _v("μ", 1, -1, -1, 1e-3))


def test_buckingham_arrastre():
    """F(ρ, V, D, μ): π1 = F/(ρV²D²) = 50/(1000·4·0,01) = 1,25; π2 = μ/(ρVD) = 1/Re = 5e-6."""
    v = buckingham_contrato(SolicitudBuckingham(variables=ARRASTRE, variable_dependiente="F",
                                                variables_repetidas=("ρ", "V", "D"))).valor
    assert (v.rango, v.numero_grupos) == (3, 2)
    assert {e.variable: e.exponente for e in v.grupos[0].exponentes} == {"F": 1, "ρ": -1, "V": -2, "D": -2}
    assert v.grupos[0].valor == pytest.approx(1.25) and v.grupos[1].valor == pytest.approx(5e-6)


def test_buckingham_pendulo_y_exponente_fraccionario():
    """Péndulo: T·√(g/L); la masa no entra en ningún grupo."""
    r = buckingham_contrato(SolicitudBuckingham(variable_dependiente="t", variables=(
        _v("t", 0, 0, 1), _v("L", 0, 1, 0), _v("g", 0, 1, -2), _v("m", 1, 0, 0))))
    assert r.valor.numero_grupos == 1 and r.valor.variables_sin_grupo == ("m",)
    assert {e.variable: e.exponente_exacto for e in r.valor.grupos[0].exponentes} == {"t": "1", "L": "-1/2", "g": "1/2"}


def test_buckingham_abstenciones():
    with pytest.raises(ValueError, match="independientes; no hay grupo"):
        buckingham_contrato(SolicitudBuckingham(variables=ARRASTRE[1:4], variable_dependiente="ρ"))
    with pytest.raises(ValueError, match="3 variables repetidas"):
        buckingham_contrato(SolicitudBuckingham(variables=ARRASTRE, variable_dependiente="F",
                                                variables_repetidas=("V", "D")))
    with pytest.raises(ValidationError, match="dependiente"):
        SolicitudBuckingham(variables=ARRASTRE, variable_dependiente="F", variables_repetidas=("F", "V", "D"))


AGUA = PropiedadesFluido(densidad_kg_m3=1000, viscosidad_dinamica_pa_s=1e-3, fuente_propiedades="caso")


def _sim(**kw):
    base = dict(criterio="froude", superficie_libre=True, escala_longitud=25, longitud_prototipo_m=5,
                velocidad_prototipo_m_s=10, propiedades_prototipo=AGUA, propiedades_modelo=AGUA, que_longitud="tirante")
    return SolicitudSimilitud(**{**base, **kw})


def test_similitud_froude():
    """λ = 25: λv = 5, λt = 5, λQ = λ^2,5 = 3125, λF = λ³ = 15 625, λP = λ^3,5."""
    v = similitud_contrato(_sim()).valor
    assert v.velocidad_modelo_m_s == pytest.approx(2) and v.escala_tiempo == pytest.approx(5)
    assert v.escala_caudal == pytest.approx(3125) and v.escala_fuerza == pytest.approx(15625)
    assert v.escala_potencia == pytest.approx(25 ** 3.5) and v.froude_modelo == pytest.approx(v.froude_prototipo)
    assert v.reynolds_modelo == pytest.approx(v.reynolds_prototipo / 125)


def test_similitud_reynolds_y_abstenciones():
    """Mismo fluido: Vm = λ·Vp y la fuerza es igual en modelo y prototipo."""
    v = similitud_contrato(_sim(criterio="reynolds", superficie_libre=False, escala_longitud=5)).valor
    assert v.velocidad_modelo_m_s == pytest.approx(50) and v.escala_fuerza == pytest.approx(1)
    with pytest.raises(ValueError, match="superficie libre"):
        similitud_contrato(_sim(criterio="reynolds"))
    with pytest.raises(ValueError, match="sería laminar"):
        similitud_contrato(_sim(escala_longitud=500, longitud_prototipo_m=1, velocidad_prototipo_m_s=1))


def test_similitud_efectos_viscosos_y_weber_1339():
    """#1339: Froude idéntico no basta. Con λ = 25 el Re del modelo es 1/125 del prototipo, aunque ambos sean turbulentos."""
    r = similitud_contrato(_sim())
    assert r.valor.efectos_viscosos == "no_evaluados" and r.valor.razon_reynolds == pytest.approx(1 / 125)
    assert any("no demuestra" in a for a in r.advertencias) and any("Weber" in a for a in r.advertencias)
    cri = dict(fuente_reynolds_minimo="criterio del laboratorio")
    assert similitud_contrato(_sim(reynolds_minimo_modelo=1e5, **cri)).valor.efectos_viscosos == "criterio_declarado_cumple"
    mal = similitud_contrato(_sim(reynolds_minimo_modelo=1e6, **cri))
    assert mal.valor.efectos_viscosos == "criterio_declarado_no_cumple"
    assert any("DISTORSIÓN VISCOSA" in a for a in mal.advertencias)
    w = similitud_contrato(_sim(tension_superficial_prototipo_n_m=0.073, tension_superficial_modelo_n_m=0.073)).valor
    assert w.weber_modelo == pytest.approx(w.weber_prototipo / 25 ** 2)
    rey = similitud_contrato(_sim(criterio="reynolds", superficie_libre=False, escala_longitud=5)).valor
    assert rey.efectos_viscosos == "a_escala"
    for mal in (dict(reynolds_minimo_modelo=1e5), dict(tension_superficial_modelo_n_m=0.07)):
        with pytest.raises(ValidationError):
            _sim(**mal)


def test_buckingham_con_factores_intermedios_enormes_1242():
    """π = c·a^−54·b^66 = 10^−72: a^−54 = 10^324 no cabe en doble precisión, pero el producto sí."""
    def var(n, m, l, v):
        return VariableDimensional(nombre=n, masa=m, longitud=l, tiempo=0, temperatura=0, valor=v)

    def pi(va, vb):
        return buckingham_contrato(SolicitudBuckingham(variables=(var("a", 6, 5, va), var("b", 5, 4, vb), var("c", -6, 6, 1)),
                                                       variable_dependiente="c", variables_repetidas=("a", "b"))).valor.grupos[0]
    g = pi(1e-6, 1e-6)
    assert {e.variable: e.exponente for e in g.exponentes} == {"c": 1, "a": -54, "b": 66}
    assert g.valor == pytest.approx(1e-72, rel=1e-9)
    with pytest.raises(ValueError, match="Abstención"):
        pi(1e-10, 1)
