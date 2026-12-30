"""#1243 F3: consolidación, tiempo de Terzaghi, trayectorias de esfuerzo y envolvente."""
import math

import pytest
from pydantic import ValidationError

from motor_suelos.consolidacion import SolicitudConsolidacion, grado_consolidacion, resolver_consolidacion, tv_de_u
from motor_suelos.trayectorias import (EnsayoFalla, SolicitudEnvolvente, SolicitudTrayectoria, resolver_envolvente,
                                       resolver_trayectoria)


def con(**kw):
    base = dict(espesor_m=4, subcapas=1, indice_vacios_inicial=1.0, indice_compresion=0.4, indice_recompresion=0.05,
                esfuerzo_efectivo_inicial_superior_kn_m2=100, peso_especifico_sumergido_kn_m3=0,
                presion_preconsolidacion_superior_kn_m2=100, preconsolidacion="constante_ocr",
                incremento_superior_kn_m2=100, incremento_inferior_kn_m2=100, fuente_datos="caso")
    return resolver_consolidacion(SolicitudConsolidacion(**{**base, **kw}))


def test_asentamiento_nc_sc_y_cruzando():
    """H = 4, e0 = 1: NC σ′0 = 100 → 200: s = 0,4·4/2·log 2 = 0,24082 m.
    SC con σ′p = 300: s = 0,05·2·log 2 = 0,030103. Cruzando con σ′p = 150: 2·(0,05 log 1,5 + 0,4 log(4/3))."""
    assert con().asentamiento_primario_m == pytest.approx(0.8 * math.log10(2))
    assert con(presion_preconsolidacion_superior_kn_m2=300).asentamiento_primario_m == pytest.approx(0.1 * math.log10(2))
    r = con(presion_preconsolidacion_superior_kn_m2=150)
    assert r.asentamiento_primario_m == pytest.approx(2 * (0.05 * math.log10(1.5) + 0.4 * math.log10(4 / 3)))
    assert r.subcapas[0].tramo == "ambos" and r.residuo_curva < 1e-12


def test_subcapas_convergen():
    gruesa = con(peso_especifico_sumergido_kn_m3=8, subcapas=1).asentamiento_primario_m
    fina = con(peso_especifico_sumergido_kn_m3=8, subcapas=40).asentamiento_primario_m
    mas = con(peso_especifico_sumergido_kn_m3=8, subcapas=80).asentamiento_primario_m
    assert abs(fina - mas) < abs(gruesa - mas)


def test_terzaghi_valores_de_tabla_y_numerico():
    assert tv_de_u(0.5) == pytest.approx(0.197, abs=1e-3)
    assert tv_de_u(0.9) == pytest.approx(0.848, abs=1e-3)
    assert grado_consolidacion(0.05) == pytest.approx(math.sqrt(4 * 0.05 / math.pi), abs=1e-4)
    r = con(coeficiente_consolidacion_m2_s=1e-7, drenaje="doble", tiempos_s=(1e6, 1e7, 4e7))
    assert r.altura_drenaje_m == 2 and r.tiempo_50_s == pytest.approx(0.197 * 4 / 1e-7, rel=2e-3)
    assert r.residuo_tiempo_maximo < 5e-3
    assert [p.asentamiento_m for p in r.tiempos] == sorted(p.asentamiento_m for p in r.tiempos)


def test_secundaria():
    r = con(coeficiente_consolidacion_m2_s=1e-7, drenaje="doble", indice_compresion_secundaria=0.01,
            tiempo_servicio_s=1e9)
    # H inicial con e0 (#1243): H/(1 + e0) = Hp/(1 + ep). Antes la prueba fijaba H/(1 + ep), que mezcla los dos estados.
    assert r.asentamiento_secundario_m == pytest.approx(0.01 * 4 / (1 + 1.0) * math.log10(1e9 / r.tiempo_95_s))


def test_consolidacion_abstenciones():
    with pytest.raises(ValidationError, match="σ′p < σ′0"):
        con(presion_preconsolidacion_superior_kn_m2=80)
    with pytest.raises(ValidationError, match="Cr debe ser menor"):
        con(indice_recompresion=0.5)
    with pytest.raises(ValidationError, match="cv y drenaje"):
        con(tiempos_s=(1e6,))


def tr(**kw):
    base = dict(condicion="drenado", esfuerzo_consolidacion_kn_m2=100, angulo_friccion_grados=30, cohesion_kn_m2=0,
                fuente_datos="caso")
    return resolver_trayectoria(SolicitudTrayectoria(**{**base, **kw}))


def test_trayectoria_drenada_y_no_drenada():
    """Drenado, φ = 30, c = 0, σ′3 = 100: σ′1f = Kp·100 = 300, Δσ1 = 200.
    No drenado con A = 1, B = 1: Δ/2 = (100 − Δ/2)·½ → Δ = 66,67; u = 66,67; Su = 33,33 kPa."""
    d = tr()
    assert d.desviador_falla_kn_m2 == pytest.approx(200) and d.sigma1_efectivo_falla_kn_m2 == pytest.approx(300)
    assert d.pendiente_m_cambridge == pytest.approx(1.2)
    u = tr(condicion="no_drenado", skempton_a=1, skempton_b=1)
    assert u.desviador_falla_kn_m2 == pytest.approx(200 / 3)
    assert u.resistencia_no_drenada_kn_m2 == pytest.approx(100 / 3) and u.presion_poros_falla_kn_m2 == pytest.approx(200 / 3)
    dil = tr(condicion="no_drenado", skempton_a=-0.3, skempton_b=1)     # dilatante: más resistencia que drenada
    assert dil.desviador_falla_kn_m2 > d.desviador_falla_kn_m2
    assert u.residuo_mohr_coulomb < 1e-12


def test_envolvente_desde_ensayos():
    """Tres ensayos generados con φ′ = 28°, c′ = 10: σ′1 = σ′3·Kp + 2c√Kp. El ajuste los recupera."""
    kp = math.tan(math.radians(45 + 14)) ** 2
    ens = tuple(EnsayoFalla(sigma3_efectivo_kn_m2=s3, sigma1_efectivo_kn_m2=s3 * kp + 2 * 10 * math.sqrt(kp),
                            identificador=f"T{k}") for k, s3 in enumerate((50, 100, 200)))
    r = resolver_envolvente(SolicitudEnvolvente(ensayos=ens, cohesion_nula_declarada=False, fuente_datos="caso"))
    assert r.angulo_friccion_grados == pytest.approx(28) and r.cohesion_kn_m2 == pytest.approx(10)
    assert r.coeficiente_determinacion == pytest.approx(1) and max(map(abs, r.residuos_tangencia_kn_m2)) < 1e-9
    with pytest.raises(ValidationError, match="un solo ensayo"):
        SolicitudEnvolvente(ensayos=ens[:1], cohesion_nula_declarada=False, fuente_datos="caso")
    uno = resolver_envolvente(SolicitudEnvolvente(
        ensayos=(EnsayoFalla(sigma1_efectivo_kn_m2=300, sigma3_efectivo_kn_m2=100, identificador="T"),),
        cohesion_nula_declarada=True, fuente_datos="caso"))
    assert uno.angulo_friccion_grados == pytest.approx(30)


def test_capilaridad_en_el_perfil():
    """Arena 6 m, γ = 17, γsat = 20, freático a 4 m, franja capilar de 1,5 m (desde 2,5 m).
    En z = 3: σ = 17·2,5 + 20·0,5 = 52,5; u = −9,81·1 = −9,81; σ′ = 62,31. En z = 6: σ = 42,5 + 20·3,5 = 112,5;
    u = 19,62; σ′ = 92,88."""
    from motor_suelos import Estrato, resolver_perfil
    from motor_suelos.perfil import SolicitudPerfil
    est = Estrato(espesor_m=6, peso_especifico_natural_kn_m3=17, peso_especifico_saturado_kn_m3=20, fuente_datos="caso")
    r = resolver_perfil(SolicitudPerfil(estratos=(est,), puntos_profundidad_m=(1, 3, 4, 6), profundidad_freatico_m=4,
                                        peso_especifico_agua_kn_m3=9.81, sobrecarga_superficie_kn_m2=0,
                                        altura_capilar_m=1.5))
    p1, p3, p4, p6 = r.puntos
    assert p1.presion_poros_kn_m2 == 0 and p1.esfuerzo_efectivo_kn_m2 == pytest.approx(17)
    assert p3.esfuerzo_total_kn_m2 == pytest.approx(52.5) and p3.presion_poros_kn_m2 == pytest.approx(-9.81)
    assert p3.esfuerzo_efectivo_kn_m2 == pytest.approx(62.31)
    assert p4.presion_poros_kn_m2 == pytest.approx(0)
    assert p6.esfuerzo_total_kn_m2 == pytest.approx(112.5) and p6.esfuerzo_efectivo_kn_m2 == pytest.approx(112.5 - 19.62)
    with pytest.raises(ValidationError, match="franja capilar"):
        SolicitudPerfil(estratos=(est,), puntos_profundidad_m=(1,), profundidad_freatico_m=1, peso_especifico_agua_kn_m3=9.81,
                        sobrecarga_superficie_kn_m2=0, altura_capilar_m=2)


def test_se_abstiene_si_la_curva_da_vacios_negativos_1243():
    import pytest as _pt

    from motor_suelos.consolidacion import SolicitudConsolidacion, resolver_consolidacion
    base = dict(espesor_m=10, subcapas=1, indice_vacios_inicial=0.2, indice_compresion=0.5, indice_recompresion=0.05,
                esfuerzo_efectivo_inicial_superior_kn_m2=10, peso_especifico_sumergido_kn_m3=1e-6, preconsolidacion="constante_ocr",
                presion_preconsolidacion_superior_kn_m2=10, fuente_datos="caso",
                incremento_superior_kn_m2=1000, incremento_inferior_kn_m2=1000)
    campos = SolicitudConsolidacion.model_fields
    assert set(base) <= set(campos), set(base) - set(campos)
    with _pt.raises(ValueError, match="vacíos final"):
        resolver_consolidacion(SolicitudConsolidacion(**base))
    assert resolver_consolidacion(SolicitudConsolidacion(**{**base, "indice_vacios_inicial": 1.5})).indice_vacios_final > 0
