"""#1242 F2: Darcy-Weisbach, Colebrook y medidores."""
import math

import pytest
from pydantic import ValidationError

from motor_fluidos import (PerdidaMenor, PropiedadesFluido, SolicitudCompuertaFondo, SolicitudMedidorPresion,
                           SolicitudOrificio, SolicitudTuberia, SolicitudVertedero, compuerta_fondo_contrato,
                           medidor_presion_contrato, orificio_contrato, tuberia_contrato, vertedero_contrato)
from motor_fluidos.tuberias import colebrook, colebrook_wright, swamee_jain

G = 9.81
AGUA = PropiedadesFluido(densidad_kg_m3=1000, viscosidad_dinamica_pa_s=1e-3, fuente_propiedades="caso", gravedad_m_s2=G)
ACEITE = PropiedadesFluido(densidad_kg_m3=900, viscosidad_dinamica_pa_s=0.1, fuente_propiedades="caso", gravedad_m_s2=G)


def tubo(**kw):
    base = dict(propiedades=AGUA, fluido_newtoniano=True, incognita="perdida", longitud_m=100, rugosidad_m=1e-4,
                fuente_rugosidad="caso", caudal_m3_s=0.05, diametro_m=0.2)
    return SolicitudTuberia(**{**base, **kw})


def test_colebrook_contra_moody_y_forma_cerrada():
    """Valores conocidos del diagrama de Moody (tres cifras)."""
    for re, rel, f in ((1e5, 0, 0.0180), (1e5, 1e-4, 0.0185), (1e6, 1e-3, 0.0199), (1e8, 0.01, 0.0379)):
        assert colebrook(re, rel) == pytest.approx(f, abs=6e-5)
    for re in (2e3, 4e3, 1e5, 1e7, 1e9):
        for rel in (0, 1e-6, 1e-3, 0.05):
            assert colebrook(re, rel) == pytest.approx(colebrook_wright(re, rel), rel=1e-10)
    assert swamee_jain(1e5, 1e-4) == pytest.approx(colebrook(1e5, 1e-4), rel=0.03)
    assert swamee_jain(3000, 1e-4) is None


def test_laminar_a_mano():
    """Aceite, D = 0,1, Q = 0,005: V = 0,6366; Re = 573; hf = 128μLQ/(πρgD⁴)."""
    v = tuberia_contrato(tubo(propiedades=ACEITE, diametro_m=0.1, caudal_m3_s=0.005)).valor
    assert v.regimen == "laminar" and v.factor_friccion == pytest.approx(64 / v.reynolds)
    assert v.perdida_friccion_m == pytest.approx(128 * 0.1 * 100 * 0.005 / (math.pi * 900 * G * 1e-4))
    assert v.valor_verificacion == pytest.approx(0.005)


def test_tres_problemas_son_consistentes_y_monotonos():
    k = dict(perdidas_menores=(PerdidaMenor(descripcion="codo", k=0.9, cantidad=2),), fuente_perdidas_menores="caso")
    a = tuberia_contrato(tubo(**k)).valor
    hv = a.velocidad_m_s ** 2 / (2 * G)
    assert a.perdidas_menores_m == pytest.approx(1.8 * hv)
    assert a.perdida_friccion_m == pytest.approx(a.factor_friccion * 500 * hv)
    h = a.perdida_total_m
    q = tuberia_contrato(tubo(**k, incognita="caudal", caudal_m3_s=None, perdida_disponible_m=h)).valor
    d = tuberia_contrato(tubo(**k, incognita="diametro", diametro_m=None, perdida_disponible_m=h)).valor
    assert q.caudal_m3_s == pytest.approx(0.05, rel=1e-6) and d.diametro_m == pytest.approx(0.2, rel=1e-6)
    assert tuberia_contrato(tubo(**k, rugosidad_m=1e-3)).valor.perdida_total_m > h


def test_transicion_y_hazen_williams():
    r = tuberia_contrato(tubo(diametro_m=0.1, caudal_m3_s=3000 * math.pi * 0.1 * 1e-3 / 4 / 1000))
    assert r.valor.regimen == "transicion" and r.en_borde_dominio and any("transición" in x for x in r.advertencias)
    assert r.valor.factor_friccion > r.valor.factor_friccion_laminar_en_transicion
    c = tuberia_contrato(tubo(coeficiente_hazen_williams=130)).valor
    ig = tuberia_contrato(tubo(coeficiente_hazen_williams=c.c_hazen_williams_equivalente)).valor
    assert ig.diferencia_hazen_williams == pytest.approx(0, abs=1e-9)


def test_abstenciones_de_tuberia():
    with pytest.raises(ValueError, match="newtonianos"):
        tuberia_contrato(tubo(fluido_newtoniano=False))
    with pytest.raises(ValueError, match="Moody"):
        tuberia_contrato(tubo(rugosidad_m=0.02))
    # pérdida entre la laminar y la turbulenta en Re = 2000: ningún caudal la produce
    lam = 64 / 2000 * 100 / 0.1 * (0.02 ** 2) / (2 * G)
    with pytest.raises(ValueError, match="salto"):
        tuberia_contrato(tubo(diametro_m=0.1, incognita="caudal", caudal_m3_s=None, perdida_disponible_m=1.2 * lam))
    with pytest.raises(ValidationError, match="faltan"):
        tubo(diametro_m=None)
    with pytest.raises(ValidationError, match="fuente"):
        tubo(perdidas_menores=(PerdidaMenor(descripcion="codo", k=1, cantidad=1),))


def venturi(**kw):
    base = dict(propiedades=AGUA, tipo="venturi", diametro_tuberia_m=0.2, diametro_garganta_m=0.1,
                diferencia_presion_pa=30_000, presion_entrada_pa_abs=200_000, presion_vapor_pa_abs=2339,
                coeficiente_descarga=0.98, fuente_coeficiente="caso")
    return SolicitudMedidorPresion(**{**base, **kw})


def test_venturi():
    """β = 0,5: Q ideal = 0,007854·√(60/(1 − 0,0625)) = 0,062832 m³/s."""
    v = medidor_presion_contrato(venturi()).valor
    assert v.caudal_ideal_m3_s == pytest.approx(math.pi * 0.0025 * 8, rel=1e-9)
    assert v.caudal_m3_s == pytest.approx(0.98 * v.caudal_ideal_m3_s)
    with pytest.raises(ValueError, match="cavita"):
        medidor_presion_contrato(venturi(diferencia_presion_pa=199_000))


def test_venturi_vertical_usa_la_presion_fisica_1242():
    """Garganta 10 m más alta, Δp piezométrica 50 kPa: p₂ = 200 000 − 50 000 − 1000·g·10; el caudal no cambia."""
    g = AGUA.gravedad_m_s2
    kw = dict(presion_entrada_pa_abs=200_000, diferencia_presion_pa=50_000)
    v, h = (medidor_presion_contrato(venturi(**kw, **e)).valor for e in (dict(desnivel_garganta_m=10), {}))
    assert v.presion_garganta_pa_abs == pytest.approx(150_000 - 1e4 * g) and h.presion_garganta_pa_abs == pytest.approx(150_000)
    assert v.caudal_m3_s == h.caudal_m3_s and v.residuo_relativo < 1e-9
    with pytest.raises(ValueError, match="cavita"):
        medidor_presion_contrato(venturi(**kw, desnivel_garganta_m=10, presion_vapor_pa_abs=60_000))
    with pytest.raises(ValidationError):
        venturi(**kw, desnivel_garganta_m=20)


def test_diametro_con_tuberia_muy_rugosa_ida_y_vuelta_1242():
    """ε = 3,7 mm: el diámetro mínimo del motor queda fuera de Moody y antes dividía por cero."""
    from motor_fluidos.tuberias import SolicitudTuberia, resolver_tuberia
    agua = PropiedadesFluido(densidad_kg_m3=1000, viscosidad_dinamica_pa_s=0.001, gravedad_m_s2=AGUA.gravedad_m_s2, fuente_propiedades="caso")
    base = dict(fluido_newtoniano=True, propiedades=agua, longitud_m=100, rugosidad_m=0.0037, fuente_rugosidad="caso", caudal_m3_s=0.1)
    for d in (0.08, 0.5, 2.0):
        ida = resolver_tuberia(SolicitudTuberia(**base, incognita="perdida", diametro_m=d))
        h = ida.perdida_total_m
        vuelta = resolver_tuberia(SolicitudTuberia(**base, incognita="diametro", perdida_disponible_m=h))
        assert vuelta.diametro_m == pytest.approx(d, rel=1e-6)
    with pytest.raises(ValueError, match="Abstención"):
        resolver_tuberia(SolicitudTuberia(**base, incognita="diametro", perdida_disponible_m=1e4))


def orificio(**kw):
    base = dict(forma="circular", alto_m=0.1, carga_centro_m=2, sumergido=False, gravedad_m_s2=G,
                coeficiente_descarga=0.61, fuente_coeficiente="caso")
    return SolicitudOrificio(**{**base, **kw})


def test_orificio():
    """Serie para el círculo: Q_exacto/Q = 1 − k²/32 − 5k⁴/1024, con k = r/h."""
    v = orificio_contrato(orificio()).valor
    assert v.caudal_m3_s == pytest.approx(0.61 * math.pi * 0.0025 * math.sqrt(4 * G))
    w = orificio_contrato(orificio(carga_centro_m=0.1)).valor
    assert w.caudal_integrado_m3_s / w.caudal_m3_s == pytest.approx(1 - 0.25 / 32 - 5 * 0.0625 / 1024, abs=3e-5)
    assert orificio_contrato(orificio(sumergido=True, carga_centro_m=0.02)).valor.diferencia_relativa < 1e-9
    with pytest.raises(ValueError, match="carga es muy baja"):
        orificio_contrato(orificio(forma="rectangular", ancho_m=1, alto_m=0.2, carga_centro_m=0.1))
    with pytest.raises(ValidationError, match="vertedero"):
        orificio(carga_centro_m=0.04)


def vert(**kw):
    base = dict(tipo="rectangular", carga_m=0.25, ancho_cresta_m=2, contracciones_laterales=0, altura_cresta_m=1,
                ancho_canal_m=2, descarga_libre=True, gravedad_m_s2=G, coeficiente_descarga=0.62,
                fuente_coeficiente="caso")
    return SolicitudVertedero(**{**base, **kw})


def test_vertederos():
    r2g = math.sqrt(2 * G)
    assert vertedero_contrato(vert()).valor.caudal_m3_s == pytest.approx(2 / 3 * 0.62 * r2g * 2 * 0.125)
    f = vertedero_contrato(vert(contracciones_laterales=2, ancho_canal_m=4)).valor
    assert f.ancho_efectivo_m == pytest.approx(1.95)
    t = vertedero_contrato(vert(tipo="triangular", ancho_cresta_m=None, contracciones_laterales=None,
                                angulo_vertice_grados=90)).valor
    assert t.caudal_m3_s == pytest.approx(8 / 15 * 0.62 * r2g * 0.25 ** 2.5)
    c = vertedero_contrato(vert(tipo="cipolletti", contracciones_laterales=None, ancho_canal_m=4)).valor
    assert c.caudal_m3_s == pytest.approx(2 / 3 * 0.62 * r2g * 2 * 0.125) and c.residuo_relativo < 1e-9
    with pytest.raises(ValueError, match="ahogado"):
        vertedero_contrato(vert(descarga_libre=False))
    with pytest.raises(ValueError, match="b/3"):
        vertedero_contrato(vert(contracciones_laterales=2, carga_m=0.8, ancho_canal_m=4))
    with pytest.raises(ValidationError, match="solo angulo"):
        vert(tipo="triangular")


def test_compuerta_de_fondo():
    """y1 = 2, a = 0,5, Cc = 0,6: y2 = 0,3; q = 0,6·√(2g/2,3) = 1,7524 m²/s."""
    base = dict(propiedades=AGUA, ancho_m=1, apertura_m=0.5, profundidad_aguas_arriba_m=2, profundidad_aguas_abajo_m=0.5,
                coeficiente_contraccion=0.6, fuente_coeficiente="caso")
    v = compuerta_fondo_contrato(SolicitudCompuertaFondo(**base)).valor
    q = 0.6 * math.sqrt(2 * G / 2.3)
    assert v.caudal_m3_s == pytest.approx(q)
    assert v.coeficiente_descarga_equivalente == pytest.approx(0.6 / math.sqrt(1 + 0.6 * 0.25))
    assert v.fuerza_sobre_compuerta_n == pytest.approx(1000 * G * (4 - 0.09) / 2 - 1000 * q * (q / 0.3 - q / 2))
    assert 0 < v.fuerza_sobre_compuerta_n < v.fuerza_hidrostatica_n
    with pytest.raises(ValueError, match="se ahoga"):
        compuerta_fondo_contrato(SolicitudCompuertaFondo(**{**base, "profundidad_aguas_abajo_m": 1.8}))
