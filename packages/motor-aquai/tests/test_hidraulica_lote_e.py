"""Lote E de la auditoría #933 (AquAI hidráulica): #721 diámetro interior, #722 NPSH, #755 ariete, #756 paralelo.

Los valores esperados se calculan aquí con las fórmulas escritas a mano (Hazen-Williams, Bernoulli, ISA, Tetens),
no llamando a otra función del motor.
"""
import math

import pytest
from pydantic import ValidationError

from src.ariete import calcular_ariete
from src.bombeo import calcular_bombeo
from src.hidraulica import calcular_hazen_williams
from src.ras2000_tablas import COEF_HAZEN_WILLIAMS, DIAMETROS_NOMINALES_MM
from src.schemas import HazenWilliamsRequest
from src.schemas_hidraulica_avanzada import ArieteRequest, BombeoRequest, MaterialTuberia

G, RHO = 9.81, 1000.0


def _patm(z):
    return 101325 * (1 - 2.2558e-5 * z) ** 5.2559


def _pvap(t):
    return 611.0 * math.exp(17.27 * t / (t + 237.3))


def _hw(q_m3s, l_m, d_m, c):
    return 10.67 * l_m * q_m3s ** 1.852 / (c ** 1.852 * d_m ** 4.871)


# ── #721 ────────────────────────────────────────────────────────────────────────────────────────────────────────────
HW = dict(caudal_ls=20.0, longitud_m=500.0, cota_inicio_m=40.0, material="PVC")


def test_hw_usa_el_diametro_interior_declarado():
    r = calcular_hazen_williams(HazenWilliamsRequest(**HW, diametro_mm=150, diametro_interior_mm=141.0))
    c = COEF_HAZEN_WILLIAMS["PVC"]
    assert r.estado_diametro == "interior_declarado" and r.diametro_hidraulico_mm == pytest.approx(141.0)
    assert r.perdida_total_mca == pytest.approx(_hw(0.02, 500, 0.141, c), abs=1e-3)
    assert r.velocidad_ms == pytest.approx(0.02 / (math.pi * 0.141 ** 2 / 4), abs=1e-3)


def test_hw_mismo_nominal_dos_interiores_distintos_dan_perdidas_distintas():
    a = calcular_hazen_williams(HazenWilliamsRequest(**HW, diametro_mm=150, diametro_interior_mm=145.0))
    b = calcular_hazen_williams(HazenWilliamsRequest(**HW, diametro_mm=150, diametro_interior_mm=135.0))
    assert b.perdida_total_mca > a.perdida_total_mca and b.velocidad_ms > a.velocidad_ms


def test_hw_sin_interior_es_preliminar_y_lo_advierte():
    r = calcular_hazen_williams(HazenWilliamsRequest(**HW, diametro_mm=150))
    assert r.estado_diametro == "preliminar_nominal_como_interior"
    assert any("PRELIMINAR" in a for a in r.advertencias)


def test_hw_nominal_sobre_el_catalogo_se_rechaza_no_se_sustituye():
    maximo = DIAMETROS_NOMINALES_MM[-1]
    calcular_hazen_williams(HazenWilliamsRequest(**HW, diametro_mm=maximo))          # en el borde: se acepta
    with pytest.raises(ValueError, match="no se sustituye"):
        calcular_hazen_williams(HazenWilliamsRequest(**HW, diametro_mm=maximo + 1))


@pytest.mark.parametrize("kw", [dict(diametro_interior_mm=140.0), dict(diametro_mm=150, diametro_interior_mm=160.0)])
def test_hw_interior_incoherente_se_rechaza(kw):
    with pytest.raises(ValidationError):
        HazenWilliamsRequest(**HW, **kw)


# ── #755 ────────────────────────────────────────────────────────────────────────────────────────────────────────────
AR = dict(caudal_ls=30, diametro_interno_mm=150, longitud_m=1500, velocidad_cierre_s=0.5, material=MaterialTuberia.ACERO,
          espesor_pared_mm=6, temperatura_agua_c=20.0)


def test_ariete_sin_altitud_no_evalua_cavitacion():
    r = calcular_ariete(ArieteRequest(**AR, presion_estatica_m=5))
    assert r.riesgo_cavitacion is None and r.estado_cavitacion == "no_evaluable_sin_altitud"
    assert r.carga_vapor_manometrica_m is None


def test_ariete_limite_de_vapor_depende_de_altitud_y_temperatura():
    base = calcular_ariete(ArieteRequest(**AR, presion_estatica_m=5, altitud_msnm=0))
    alto = calcular_ariete(ArieteRequest(**AR, presion_estatica_m=5, altitud_msnm=3000))
    caliente = calcular_ariete(ArieteRequest(**{**AR, "temperatura_agua_c": 40.0}, presion_estatica_m=5, altitud_msnm=0))
    assert base.carga_vapor_manometrica_m == pytest.approx((_pvap(20) - _patm(0)) / (RHO * G), abs=1e-3)
    assert alto.carga_vapor_manometrica_m > base.carga_vapor_manometrica_m          # menos margen en altura
    assert caliente.carga_vapor_manometrica_m > base.carga_vapor_manometrica_m      # menos margen con agua caliente


def test_ariete_frontera_de_vapor_a_ambos_lados():
    r0 = calcular_ariete(ArieteRequest(**AR, presion_estatica_m=50, altitud_msnm=2600))
    dh = 50 - r0.presion_minima_m                                       # ΔH no depende de la presión estática
    lim = (_pvap(20) - _patm(2600)) / (RHO * G)
    arriba = calcular_ariete(ArieteRequest(**AR, presion_estatica_m=dh + lim + 0.05, altitud_msnm=2600))
    abajo = calcular_ariete(ArieteRequest(**AR, presion_estatica_m=dh + lim - 0.05, altitud_msnm=2600))
    assert arriba.riesgo_cavitacion is False and arriba.estado_cavitacion == "sobre_presion_de_vapor"
    assert abajo.riesgo_cavitacion is True and abajo.estado_cavitacion == "presion_llega_a_vapor"


@pytest.mark.parametrize("altitud_ft, publicado_ft", [(0.0, -33.4), (5332.0, -27.4)])
def test_ariete_limite_de_vapor_contra_usace(altitud_ft, publicado_ft):
    """USACE EM 1110-2-1602 §2-15(b): agua a 60 °F, carga manométrica de cavitación al nivel del mar y en Denver.
    Tolerancia 1 %: el manual da tres cifras y otra atmósfera estándar."""
    r = calcular_ariete(ArieteRequest(**{**AR, "temperatura_agua_c": (60 - 32) / 1.8}, presion_estatica_m=50,
                                      altitud_msnm=altitud_ft * 0.3048))
    assert r.carga_vapor_manometrica_m == pytest.approx(publicado_ft * 0.3048, rel=0.01)


def test_ariete_la_advertencia_de_velocidad_llega_a_la_respuesta():
    # V = 0,06/(π·0,15²/4) = 3,40 m/s; antes se calculaba el aviso y se perdía
    assert any("3.40 m/s" in a for a in calcular_ariete(ArieteRequest(**{**AR, "caudal_ls": 60}, presion_estatica_m=50)).advertencias)


def test_ariete_presion_fisica_no_baja_del_vapor():
    bajo = calcular_ariete(ArieteRequest(**AR, presion_estatica_m=5, altitud_msnm=0))
    assert bajo.presion_minima_m < bajo.carga_vapor_manometrica_m
    assert bajo.presion_minima_fisica_m == pytest.approx((_pvap(20) - _patm(0)) / (RHO * G), abs=0.006)
    assert any("MAYOR que presion_maxima_total_m" in a for a in bajo.advertencias)
    dh = 5 - bajo.presion_minima_m
    alto = calcular_ariete(ArieteRequest(**AR, presion_estatica_m=dh + 20, altitud_msnm=0))
    assert alto.presion_minima_fisica_m == alto.presion_minima_m == pytest.approx(20, abs=0.02)
    assert calcular_ariete(ArieteRequest(**AR, presion_estatica_m=5)).presion_minima_fisica_m is None


# ── #722 ────────────────────────────────────────────────────────────────────────────────────────────────────────────
BO = dict(caudal_diseno_ls=20, altura_geometrica_m=15, longitud_succion_m=6, longitud_descarga_m=300,
          diametro_succion_mm=150, diametro_descarga_mm=100, material_succion=MaterialTuberia.HDPE, altitud_msnm=1500)


@pytest.mark.parametrize("falta", ["npshr_fabricante_m", "altura_eje_sobre_agua_min_m", "temperatura_agua_c"])
def test_bombeo_sin_datos_de_succion_no_emite_veredicto(falta):
    geo = dict(npshr_fabricante_m=3.0, altura_eje_sobre_agua_min_m=2.0, temperatura_agua_c=20.0)
    geo.pop(falta)
    r = calcular_bombeo(BombeoRequest(**BO, **geo))
    assert r.estado_cavitacion == "no_evaluable" and r.alerta_cavitacion is None
    assert any(falta in a for a in r.advertencias)


def test_bombeo_npsha_por_bernoulli_y_frontera():
    geo = dict(altura_eje_sobre_agua_min_m=3.0, temperatura_agua_c=25.0, suma_k_succion=3.4)
    r = calcular_bombeo(BombeoRequest(**BO, **geo, npshr_fabricante_m=1.0))
    hf = _hw(0.02, 6, 0.150, 150)
    v = 0.02 / (math.pi * 0.150 ** 2 / 4)
    npsha = (_patm(1500) - _pvap(25)) / (RHO * G) - 3.0 - hf - 3.4 * v ** 2 / (2 * G)
    assert r.npsh_disponible_m == pytest.approx(npsha, abs=0.01)
    justo_bajo = calcular_bombeo(BombeoRequest(**BO, **geo, npshr_fabricante_m=round(npsha - 0.05, 3)))
    justo_sobre = calcular_bombeo(BombeoRequest(**BO, **geo, npshr_fabricante_m=round(npsha + 0.05, 3)))
    assert justo_bajo.estado_cavitacion == "margen_suficiente" and justo_bajo.alerta_cavitacion is False
    assert justo_sobre.estado_cavitacion == "riesgo_cavitacion" and justo_sobre.alerta_cavitacion is True


def test_bombeo_margen_npsh_se_suma():
    geo = dict(altura_eje_sobre_agua_min_m=3.0, temperatura_agua_c=25.0, npshr_fabricante_m=2.0, suma_k_succion=0.5)
    r = calcular_bombeo(BombeoRequest(**BO, **geo, margen_npsh_m=1.5))
    assert r.npsh_recomendado_min_m == pytest.approx(3.5)


# ── #756 ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_paralelo_sin_topologia_se_rechaza():
    with pytest.raises(ValidationError, match="tramo_succion"):
        BombeoRequest(**BO, n_bombas_paralelo=2)


def test_colector_comun_usa_el_caudal_total_y_ramal_el_de_una_bomba():
    com = calcular_bombeo(BombeoRequest(**BO, n_bombas_paralelo=2, tramo_succion="ramal_por_bomba",
                                        tramo_descarga="colector_comun"))
    ram = calcular_bombeo(BombeoRequest(**BO, n_bombas_paralelo=2, tramo_succion="ramal_por_bomba",
                                        tramo_descarga="ramal_por_bomba"))
    assert com.caudal_descarga_ls == pytest.approx(20.0) and ram.caudal_descarga_ls == pytest.approx(10.0)
    assert com.perdidas_friccion_descarga_m == pytest.approx(_hw(0.020, 300, 0.100, 150), abs=1e-3)
    assert ram.perdidas_friccion_descarga_m == pytest.approx(_hw(0.010, 300, 0.100, 150), abs=1e-3)
    assert com.perdidas_friccion_succion_m == pytest.approx(ram.perdidas_friccion_succion_m)   # succión: Q/2 en ambos


def test_colector_comun_no_cambia_con_el_numero_de_bombas():
    tdh = [calcular_bombeo(BombeoRequest(**BO, n_bombas_paralelo=n, tramo_succion="colector_comun",
                                         tramo_descarga="colector_comun")).perdidas_totales_m for n in (2, 3, 4)]
    una = calcular_bombeo(BombeoRequest(**BO)).perdidas_totales_m
    assert tdh == pytest.approx([una] * 3)


# ── #1059: pérdidas locales de la succión ─────────────────────────────────────────────────────────────────────────
GEO_1059 = dict(altura_eje_sobre_agua_min_m=3.0, temperatura_agua_c=25.0, npshr_fabricante_m=1.0)


def test_mas_k_en_la_succion_baja_npsha_y_sube_la_tdh():
    poco = calcular_bombeo(BombeoRequest(**BO, **GEO_1059, suma_k_succion=0.5))
    mucho = calcular_bombeo(BombeoRequest(**BO, **GEO_1059, suma_k_succion=8.0))
    assert mucho.npsh_disponible_m < poco.npsh_disponible_m
    assert mucho.tdh_m > poco.tdh_m and mucho.perdidas_locales_succion_m > poco.perdidas_locales_succion_m
    assert mucho.perdidas_menores_m == poco.perdidas_menores_m          # la impulsión no cambia


def test_sin_k_de_succion_no_hay_veredicto_de_cavitacion():
    r = calcular_bombeo(BombeoRequest(**BO, **GEO_1059))
    assert r.estado_cavitacion == "no_evaluable" and r.npsh_disponible_m is None and r.alerta_cavitacion is None
    assert any("suma_k_succion" in a for a in r.advertencias)


def test_tdh_suma_las_perdidas_locales_de_succion_una_sola_vez():
    r = calcular_bombeo(BombeoRequest(**BO, **GEO_1059, suma_k_succion=3.4))
    suma = r.perdidas_friccion_succion_m + r.perdidas_locales_succion_m + r.perdidas_friccion_descarga_m + r.perdidas_menores_m
    assert r.perdidas_totales_m == pytest.approx(suma, abs=0.002)
    assert r.tdh_m == pytest.approx(BO["altura_geometrica_m"] + r.perdidas_totales_m, abs=0.01)


def test_k_de_succion_usa_el_caudal_de_su_tramo():
    par = dict(n_bombas_paralelo=2, tramo_descarga="colector_comun", suma_k_succion=4.0)
    ramal = calcular_bombeo(BombeoRequest(**BO, **par, tramo_succion="ramal_por_bomba"))
    comun = calcular_bombeo(BombeoRequest(**BO, **par, tramo_succion="colector_comun"))
    # V² escala con Q²: el colector lleva 2 veces el caudal del ramal
    assert comun.perdidas_locales_succion_m == pytest.approx(4 * ramal.perdidas_locales_succion_m, rel=0.02)


def test_tdh_no_positiva_no_da_potencia_negativa_723():
    with pytest.raises(ValueError, match="gravedad"):
        calcular_bombeo(BombeoRequest(**{**BO, "altura_geometrica_m": -500.0}))


def test_bombeo_altitud_fuera_del_modelo_se_rechaza():
    """FZ1: con 1.500.000 msnm (metros escritos en mm) la presión atmosférica salía compleja y la API daba 500."""
    BombeoRequest(**{**BO, "altitud_msnm": 6000})
    with pytest.raises(ValidationError):
        BombeoRequest(**{**BO, "altitud_msnm": 1_500_000})
