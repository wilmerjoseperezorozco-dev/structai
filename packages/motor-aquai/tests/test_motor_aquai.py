"""Tests para Motor AquAI — RAS 2000 / Resolución 0330-2017.

Cada aserción recalcula el valor esperado a partir de la fórmula
documentada en el módulo (o de las tablas normativas en ras2000_tablas.py),
no de un número supuesto — así una regresión real en la fórmula rompe
el test, no solo un cambio cosmético.
"""
import math
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pytest
from pydantic import ValidationError

from src.schemas import (
    PoblacionRequest, MetodoPoblacion, NivelComplejidad, ZonaIncendio,
    CaudalesRequest, HazenWilliamsRequest, HidrologiaRequest, MetodoConcentracion,
)
from src.schemas_hidraulica_avanzada import (
    ManningRequest, ArieteRequest, BombeoRequest, MaterialTuberia, TipoFluidoBombeo,
)
from src.schemas_saneamiento import (
    PTAPRequest, CoagulanteType, PTARRequest, TecnologiaPTAR, TipoCuerpoReceptor,
)
from src.schemas_tarifario import (
    TarifaRequest, TipoPrestador, ReporteSUIRequest, ServicioTarifario,
)

from src.poblacion import proyectar_poblacion
from src.caudales import calcular_caudales
from src.hidraulica import calcular_hazen_williams, _velocidad, _hazen_perdida_total
from src.hidrologia import calcular_hidrologia, _tc_kirpich
from src.manning import calcular_manning, _hidraulica_seccion_llena
from src.ariete import calcular_ariete, presion_vapor_pa, presion_atmosferica_pa
from src.bombeo import calcular_bombeo
from src.ptap import calcular_ptap
from src.ptar import calcular_ptar
from src.tarifario import calcular_tarifa
from src.sui_reporte import calcular_indicadores, generar_reporte_sui, categoria_irca, cumple_irca

from src.ras2000_tablas import (
    dotacion_neta_maxima, factores_consumo_maximos, caudal_incendio_minimo,
    PERIODO_DISENO_ANIOS, TASA_CRECIMIENTO_DEFAULT, CURVAS_IDF,
)


# ─── poblacion.py ──────────────────────────────────────────────────────────

def test_poblacion_aritmetico():
    req = PoblacionRequest(
        poblacion_censal=10_000, anio_censo=2010, anio_diseno=2020,
        tasa_crecimiento=0.03, nivel_complejidad=NivelComplejidad.MEDIO,
        metodo=MetodoPoblacion.ARITMETICO,
    )
    resp = proyectar_poblacion(req)
    esperado = 10_000 + 0.03 * 10_000 * 10
    assert resp.poblacion_diseno == round(esperado)


def test_poblacion_geometrico():
    req = PoblacionRequest(
        poblacion_censal=10_000, anio_censo=2010, anio_diseno=2020,
        tasa_crecimiento=0.03, nivel_complejidad=NivelComplejidad.MEDIO,
        metodo=MetodoPoblacion.GEOMETRICO,
    )
    resp = proyectar_poblacion(req)
    esperado = 10_000 * (1.03) ** 10
    assert resp.poblacion_diseno == round(esperado)


def test_poblacion_exponencial():
    req = PoblacionRequest(
        poblacion_censal=10_000, anio_censo=2010, anio_diseno=2020,
        tasa_crecimiento=0.03, nivel_complejidad=NivelComplejidad.MEDIO,
        metodo=MetodoPoblacion.EXPONENCIAL,
    )
    resp = proyectar_poblacion(req)
    esperado = 10_000 * math.exp(0.03 * 10)
    assert resp.poblacion_diseno == round(esperado)


def test_poblacion_tasa_y_periodo_por_defecto():
    req = PoblacionRequest(
        poblacion_censal=5_000, anio_censo=2015, anio_diseno=2030,
        nivel_complejidad=NivelComplejidad.BAJO,   # sin tasa_crecimiento explícita
    )
    resp = proyectar_poblacion(req)
    assert resp.tasa_usada == TASA_CRECIMIENTO_DEFAULT["bajo"]
    assert resp.periodo_diseno == PERIODO_DISENO_ANIOS


def test_poblacion_anio_diseno_debe_ser_mayor():
    with pytest.raises(ValidationError):
        PoblacionRequest(
            poblacion_censal=1_000, anio_censo=2020, anio_diseno=2015,
            nivel_complejidad=NivelComplejidad.BAJO,
        )


# ─── caudales.py ───────────────────────────────────────────────────────────

def test_caudales_dotacion_neta_maxima_por_altura():
    req = CaudalesRequest(
        poblacion_diseno=10_000,
        altura_msnm=800,   # < 1000 msnm -> tope 140 L/hab/dia (Art. 43 Tabla 1)
        zona_incendio=ZonaIncendio.UNIFAMILIAR,
    )
    resp = calcular_caudales(req)
    esperado = dotacion_neta_maxima(800)
    assert resp.dotacion_lhd == esperado
    assert esperado == 140.0

    dot_bruta = esperado / (1 - 0.25)   # perdidas_pct default = 25.0
    Qp = (dot_bruta * 10_000) / 86_400
    fmd, fmh = factores_consumo_maximos(10_000)   # <=12500 hab -> K1=1.3, K2=1.6
    assert resp.Qp_ls == pytest.approx(Qp, rel=1e-4)
    assert resp.Qmd_ls == pytest.approx(Qp * fmd, rel=1e-4)
    assert resp.Qmh_ls == pytest.approx(Qp * fmd * fmh, rel=1e-4)
    assert resp.Qci_ls == caudal_incendio_minimo(10_000, "unifamiliar")


def test_caudales_dotacion_neta_maxima_limites_altura():
    assert dotacion_neta_maxima(2500) == 120.0   # > 2000 msnm
    assert dotacion_neta_maxima(2000) == 130.0   # frontera: cae en el rango 1000-2000
    assert dotacion_neta_maxima(1500) == 130.0   # 1000-2000 msnm
    assert dotacion_neta_maxima(500) == 140.0    # < 1000 msnm


def test_caudales_dotacion_manual_omite_tabla():
    req = CaudalesRequest(
        poblacion_diseno=1_000,
        altura_msnm=2800, dotacion_manual=100.0, perdidas_pct=20.0,
    )
    resp = calcular_caudales(req)
    assert resp.dotacion_lhd == 100.0
    assert resp.dotacion_bruta_lhd == pytest.approx(100.0 / 0.8, rel=1e-6)


def _de_dotacion(r):
    """Las advertencias de la dotación; la de K1/K2 se prueba en test_memoria_1199.py (#1222)."""
    return [a for a in r.advertencias if "PRELIMINAR" not in a]


def test_caudales_sin_dotacion_usa_el_tope_y_lo_advierte():
    """#435: el Art. 43 pide consumos históricos; la Tabla 1 es un máximo. Sin dato se usa el tope, dicho explícitamente.
    A mano: 500 m s.n.m. → tope 140 L/hab·día; bruta = 140/(1−0,25) = 186,67; Qp = 186,67·1 000/86 400 = 2,1605 L/s."""
    resp = calcular_caudales(CaudalesRequest(poblacion_diseno=1_000, altura_msnm=500))
    assert resp.origen_dotacion == "tope_normativo"
    assert resp.dotacion_lhd == 140.0
    assert resp.Qp_ls == pytest.approx(140.0 / 0.75 * 1_000 / 86_400, abs=1e-4)
    assert len(_de_dotacion(resp)) == 1
    assert "TOPE" in _de_dotacion(resp)[0] and "Art. 43" in _de_dotacion(resp)[0] and "históricos" in _de_dotacion(resp)[0]


def test_caudales_dotacion_historica_no_advierte_y_por_encima_del_tope_si():
    """100 L/hab·día a 2 800 m (tope 120): sin advertencia. 150 a 2 800 m supera el máximo del Art. 43: se advierte."""
    bajo = calcular_caudales(CaudalesRequest(poblacion_diseno=1_000, altura_msnm=2800, dotacion_manual=100.0))
    assert bajo.origen_dotacion == "dato_del_usuario" and _de_dotacion(bajo) == []
    alto = calcular_caudales(CaudalesRequest(poblacion_diseno=1_000, altura_msnm=2800, dotacion_manual=150.0))
    assert alto.dotacion_lhd == 150.0
    assert len(_de_dotacion(alto)) == 1 and "supera el máximo" in _de_dotacion(alto)[0] and "120" in _de_dotacion(alto)[0]


def test_caudales_factores_consumo_por_tamano_poblacion():
    # Poblacion <= 12500 -> K1=1.3, K2=1.6 ; > 12500 -> K1=1.2, K2=1.5 (Art. 47 Par. 2)
    assert factores_consumo_maximos(12_500) == (1.3, 1.6)
    assert factores_consumo_maximos(12_501) == (1.2, 1.5)


def test_caudales_incendio_minimo_por_poblacion_y_zona():
    # < 12500 hab: 1 hidrante de 5 L/s, sin distincion de zona (Art. 70 num. 1-2)
    assert caudal_incendio_minimo(8_000, "unifamiliar") == 5.0
    assert caudal_incendio_minimo(8_000, "densa_multifamiliar_comercial_industrial") == 5.0

    # 12500-60000 hab: hidrantes de 10 L/s; 1 unifamiliar, 3 simultaneos zona densa (Art. 70 num. 3)
    assert caudal_incendio_minimo(30_000, "unifamiliar") == 10.0
    assert caudal_incendio_minimo(30_000, "densa_multifamiliar_comercial_industrial") == 30.0

    # > 60000 hab: hidrantes de 10 L/s; 2 unifamiliar, 3 simultaneos zona densa (Art. 70 num. 4)
    assert caudal_incendio_minimo(100_000, "unifamiliar") == 20.0
    assert caudal_incendio_minimo(100_000, "densa_multifamiliar_comercial_industrial") == 30.0


# ─── hidraulica.py — Hazen-Williams ─────────────────────────────────────────

def test_hazen_williams_helpers_formula_directa():
    Q_m3s, D_m, L_m, C = 0.02, 0.16, 500.0, 150
    v = _velocidad(Q_m3s, D_m)
    assert v == pytest.approx(Q_m3s / (math.pi * (D_m / 2) ** 2))

    hf = _hazen_perdida_total(Q_m3s, C, D_m, L_m)
    assert hf == pytest.approx(10.67 * L_m * Q_m3s ** 1.852 / (C ** 1.852 * D_m ** 4.871))


def test_hazen_williams_autoseleccion_cumple_velocidad():
    req = HazenWilliamsRequest(caudal_ls=10, longitud_m=200, cota_inicio_m=50.0, material="PVC")
    resp = calcular_hazen_williams(req)
    assert resp.cumple_velocidad is True
    assert 0.45 <= resp.velocidad_ms <= 5.00


# ─── hidrologia.py ───────────────────────────────────────────────────────────

def test_hidrologia_tc_kirpich_formula():
    L_m, S = 800.0, 0.02
    assert _tc_kirpich(L_m, S) == pytest.approx(0.0195 * (L_m ** 0.77) / (S ** 0.385))


def test_hidrologia_curva_idf_caribe_tr25_valores_de_tabla():
    req = HidrologiaRequest(
        area_cuenca_ha=50, longitud_cauce_m=800, pendiente_media=0.02,
        periodo_retorno=25, coeficiente_escorrentia=0.6, region_idf="caribe", acepta_idf_referencial=True,
        metodo_tc=MetodoConcentracion.KIRPICH,
    )
    resp = calcular_hidrologia(req)
    coef = CURVAS_IDF["caribe"][25]
    assert resp.parametros_idf["a"] == coef["a"]
    assert resp.parametros_idf["b"] == coef["b"]
    assert resp.parametros_idf["n"] == coef["n"]

    # Autoconsistencia: Q = C·I·A/360
    Q_m3s_esperado = 0.6 * resp.intensidad_mm_h * 50 / 360.0
    assert resp.caudal_diseno_m3s == pytest.approx(Q_m3s_esperado, rel=1e-3)


def test_hidrologia_region_no_reconocida():
    req = HidrologiaRequest(
        area_cuenca_ha=50, longitud_cauce_m=800, pendiente_media=0.02,
        coeficiente_escorrentia=0.5, region_idf="marte", acepta_idf_referencial=True,
    )
    with pytest.raises(ValueError):
        calcular_hidrologia(req)


def test_hidrologia_cuenca_grande_advierte():
    req = HidrologiaRequest(
        area_cuenca_ha=1_500, longitud_cauce_m=5_000, pendiente_media=0.01,
        coeficiente_escorrentia=0.5, region_idf="andina_norte", acepta_idf_referencial=True,
    )
    resp = calcular_hidrologia(req)
    assert "⚠" in resp.notas_region


# ─── manning.py ──────────────────────────────────────────────────────────────

def test_manning_seccion_llena_formula_directa():
    D_int_m, S, n = 0.20, 0.01, 0.010
    Qf, Vf = _hidraulica_seccion_llena(D_int_m, S, n)
    R = D_int_m / 4.0
    Vf_esperado = (1.0 / n) * R ** (2 / 3) * S ** 0.5
    A = math.pi * D_int_m ** 2 / 4.0
    assert Vf == pytest.approx(Vf_esperado)
    assert Qf == pytest.approx(Vf_esperado * A)


def test_manning_seleccion_diametro_cumple_restricciones():
    req = ManningRequest(caudal_diseno_ls=15, pendiente_m_m=0.01, material=MaterialTuberia.PVC)
    resp = calcular_manning(req)
    # El motor elige el primer diámetro comercial que cumple Q/Qf y tirante —
    # no filtra por el mínimo de 200mm recomendado (RAS D.3.3), solo advierte.
    assert resp.diametro_nominal_mm in [150, 200, 250, 300, 350, 400, 450, 500,
                                         600, 700, 800, 900, 1000, 1100, 1200, 1400, 1600, 1800, 2000]
    if resp.diametro_nominal_mm < 200:
        assert any("200 mm" in a for a in resp.advertencias)
    if resp.cumple_tirante:
        assert resp.relacion_tirante_d_D <= req.relacion_tirante_max


def test_manning_diametro_pedido_insuficiente_se_verifica_ese_y_advierte():
    """#1022: antes el respaldo cambiaba el 150 mm pedido por el 2000 mm del catálogo y lo reportaba como si fuera el
    verificado. Si el usuario fija el diámetro, la salida es la de ese diámetro."""
    req = ManningRequest(
        caudal_diseno_ls=500, pendiente_m_m=0.001,
        material=MaterialTuberia.PVC, diametro_nominal_mm=150,
    )
    resp = calcular_manning(req)
    assert resp.diametro_nominal_mm == 150
    assert resp.estado_seleccion == "capacidad_insuficiente" and resp.relacion_q_qf > 1.0
    assert any("supera la capacidad" in a for a in resp.advertencias)


# ─── ariete.py — Golpe de ariete ─────────────────────────────────────────────

def test_presion_atmosferica_nivel_del_mar():
    assert presion_atmosferica_pa(0.0) == pytest.approx(101_325.0)


def test_presion_vapor_crece_con_temperatura():
    assert presion_vapor_pa(40.0) > presion_vapor_pa(20.0)


def test_ariete_cierre_rapido_vs_lento():
    base = dict(
        caudal_ls=30, diametro_interno_mm=150, longitud_m=1000,
        material=MaterialTuberia.PVC, espesor_pared_mm=5, presion_estatica_m=40,
    )
    resp_rapido = calcular_ariete(ArieteRequest(**base, velocidad_cierre_s=0.5))
    resp_lento  = calcular_ariete(ArieteRequest(**base, velocidad_cierre_s=60.0))

    assert resp_rapido.cierre_rapido is True
    assert resp_lento.cierre_rapido is False
    # Autoconsistencia Joukowski: H_max = H_estatica + sobrepresion
    assert resp_rapido.presion_maxima_total_m == pytest.approx(
        40 + resp_rapido.sobrepresion_maxima_m, abs=0.05
    )


def test_ariete_riesgo_cavitacion_con_presion_estatica_baja():
    req = ArieteRequest(
        caudal_ls=50, diametro_interno_mm=100, longitud_m=2000,
        velocidad_cierre_s=0.2, material=MaterialTuberia.ACERO,
        espesor_pared_mm=4, presion_estatica_m=5, altitud_msnm=0,
    )
    resp = calcular_ariete(req)
    assert resp.presion_minima_m < 5   # H_min = H_estatica - ΔH, siempre por debajo
    assert resp.riesgo_cavitacion is (resp.presion_minima_m <= resp.carga_vapor_manometrica_m)


# ─── bombeo.py ────────────────────────────────────────────────────────────────

def test_bombeo_tdh_es_geometrica_mas_perdidas():
    req = BombeoRequest(
        caudal_diseno_ls=20, altura_geometrica_m=30,
        longitud_descarga_m=500, diametro_succion_mm=150, diametro_descarga_mm=100,
    )
    resp = calcular_bombeo(req)
    assert resp.tdh_m == pytest.approx(
        30 + resp.perdidas_friccion_succion_m + resp.perdidas_locales_succion_m + resp.perdidas_friccion_descarga_m
        + resp.perdidas_menores_m,
        abs=0.01,
    )
    assert resp.n_bombas_reserva == 1   # RAS B.8.4: siempre 1 de reserva


def test_bombeo_altitud_alta_reduce_npsh_y_advierte():
    base = dict(
        caudal_diseno_ls=20, altura_geometrica_m=15,
        longitud_descarga_m=300, diametro_succion_mm=150, diametro_descarga_mm=100,
    )
    geo = dict(npshr_fabricante_m=3.0, altura_eje_sobre_agua_min_m=2.0, temperatura_agua_c=20.0, suma_k_succion=0.5)
    resp_bajo = calcular_bombeo(BombeoRequest(**base, **geo, altitud_msnm=0))
    resp_alto = calcular_bombeo(BombeoRequest(**base, **geo, altitud_msnm=3000))
    assert resp_alto.npsh_disponible_m < resp_bajo.npsh_disponible_m
    assert any("Altitud" in a for a in resp_alto.advertencias)


# ─── ptap.py ──────────────────────────────────────────────────────────────────

def test_ptap_dosis_coagulante_tabla_alumbre():
    req = PTAPRequest(caudal_diseno_ls=50, turbidez_cruda_ntu=30, color_crudo_uc=15, ph_crudo=7.0, temperatura_c=20,
                      coagulante=CoagulanteType.ALUMBRE)
    resp = calcular_ptap(req)
    assert resp.dosis_coagulante_mg_l == 28.0   # tabla DOSIS_ALUMBRE, tramo (10,50], factor alumbre=1.0
    assert len(resp.unidades) == 5              # coagulación, floculación, sedimentación, filtración, desinfección
    assert resp.cumple_res2115 is None   # #236: un diseño no demuestra calidad; antes se afirmaba True


def test_ptap_ph_fuera_de_rango_advierte():
    req = PTAPRequest(caudal_diseno_ls=50, turbidez_cruda_ntu=30, color_crudo_uc=15, ph_crudo=5.0, temperatura_c=20)
    resp = calcular_ptap(req)
    assert any("pH crudo" in a for a in resp.advertencias)


# ─── ptar.py ──────────────────────────────────────────────────────────────────

def test_ptar_caudal_es_acueducto_por_factor_retorno():
    req = PTARRequest(
        poblacion_diseno=5_000, caudal_acueducto_ls=50, factor_retorno=0.8,
        dbo5_cruda_mg_l=250, tecnologia=TecnologiaPTAR.UASB,
        tipo_cuerpo_receptor=TipoCuerpoReceptor.RIO, temperatura_agua_c=24.0,
    )
    resp = calcular_ptar(req)
    assert resp.caudal_ar_ls == pytest.approx(50 * 0.8)
    # UASB: eficiencia DBO fija en 70% -> efluente = cruda * 0.30
    assert resp.dbo_efluente_mg_l == pytest.approx(250 * 0.30, rel=1e-6)
    assert resp.limite_res0631_dbo == 90.0   # Res. 0631 art. 8, carga ≤ 3.000 kg/d


def test_ptar_estima_dbo_per_capita_si_no_se_provee():
    req = PTARRequest(
        poblacion_diseno=5_000, caudal_acueducto_ls=50, factor_retorno=0.8,
        tecnologia=TecnologiaPTAR.UASB, tipo_cuerpo_receptor=TipoCuerpoReceptor.RIO, temperatura_agua_c=24.0,
    )
    resp = calcular_ptar(req)
    assert resp.dbo5_cruda_mg_l > 0
    assert any("DBO₅ estimada per cápita" in a for a in resp.advertencias)


# ─── tarifario.py ─────────────────────────────────────────────────────────────

def test_tarifa_cmlp_formula():
    req = TarifaRequest(
        tipo_prestador=TipoPrestador.GRANDE, clima="calido",
        costo_medio_inversion_cmi=1000, costo_medio_operacion_cmo=800,
        costo_medio_administracion_cma=15000, consumo_medio_facturado_m3=15,
        factor_perdidas=0.25,
    )
    resp = calcular_tarifa(req)
    factor = 1 / (1 - 0.25)
    cmlp_esperado = 1000 * factor + 800 * factor + (15000 / 15)
    assert resp.cmlp_m3 == pytest.approx(cmlp_esperado, rel=1e-4)
    assert resp.tarifa_base.consumo_basico_limite_m3 == 16.0   # CONSUMO_BASICO["calido"]
    assert len(resp.tarifas_por_estrato) == 9                  # 9 entradas en FACTORES_ESTRATO


def test_tarifa_estrato1_subsidiado_y_estrato4_contribuye():
    req = TarifaRequest(
        tipo_prestador=TipoPrestador.PEQUENO, clima="templado",
        costo_medio_inversion_cmi=500, costo_medio_operacion_cmo=400,
        costo_medio_administracion_cma=10000,
    )
    resp = calcular_tarifa(req)
    por_estrato = {t.estrato: t for t in resp.tarifas_por_estrato}
    assert por_estrato["1"].tipo == "subsidio"
    assert por_estrato["1"].cargo_consumo_basico_aplicado < resp.tarifa_base.cargo_consumo_basico_m3
    assert por_estrato["4"].tipo == "contribucion"
    assert por_estrato["4"].cargo_consumo_basico_aplicado > resp.tarifa_base.cargo_consumo_basico_m3


def test_tarifa_clima_invalido():
    req = TarifaRequest(
        tipo_prestador=TipoPrestador.GRANDE, clima="tropical_invalido",
        costo_medio_inversion_cmi=500, costo_medio_operacion_cmo=400,
        costo_medio_administracion_cma=10000,
    )
    with pytest.raises(ValueError):
        calcular_tarifa(req)


# ─── sui_reporte.py ────────────────────────────────────────────────────────────

def test_categoria_irca_limites():
    assert categoria_irca(0) == "Sin riesgo"
    assert categoria_irca(5) == "Sin riesgo"
    assert categoria_irca(14) == "Riesgo bajo"
    assert categoria_irca(35) == "Riesgo medio"
    assert categoria_irca(80) == "Riesgo alto"
    assert categoria_irca(81) == "Inviable para consumo humano"


def test_cumple_irca_solo_sin_riesgo():
    assert cumple_irca(5.0) is True
    assert cumple_irca(5.01) is False


def _sui_request(**overrides):
    base = dict(
        municipio="Barranquilla", departamento="Atlántico", nit_prestador="900123456",
        periodo="2026-06", servicio=ServicioTarifario.ACUEDUCTO,
        suscriptores_totales=1_000, suscriptores_por_estrato={"1": 400, "2": 400, "3": 200},
        volumen_producido_m3=50_000, volumen_facturado_m3=40_000,
        recaudo_total_cop=80_000_000,
        tarifa_cargo_fijo_estrato3=15_000, tarifa_cargo_consumo_basico_estrato3=3_000,
    )
    base.update(overrides)
    return ReporteSUIRequest(**base)


def test_sui_ianc_formula():
    req = _sui_request()
    resp = generar_reporte_sui(req)
    ianc_esperado = (50_000 - 40_000) / 50_000 * 100
    assert resp.ianc_pct == pytest.approx(ianc_esperado)
    assert resp.ianc_pct <= 25   # no debería disparar la alerta de IANC


def test_sui_ianc_alto_genera_alerta():
    req = _sui_request(volumen_producido_m3=100_000, volumen_facturado_m3=60_000)  # IANC=40%
    resp = generar_reporte_sui(req)
    assert resp.ianc_pct == pytest.approx(40.0)
    assert any("IANC" in a for a in resp.alertas_regulatorias)


def test_sui_irca_alto_genera_alerta_de_reporte():
    req = _sui_request(irca_promedio=45.0)
    resp = generar_reporte_sui(req)
    assert resp.irca_categoria == "Riesgo alto"
    assert any("IRCA" in a for a in resp.alertas_regulatorias)


# Auditoría 2026-11-09 (Fase 1): sin valores por defecto silenciosos
def test_hazen_material_desconocido_lanza_valueerror_con_norma():
    req = HazenWilliamsRequest(caudal_ls=15, longitud_m=300, diametro_mm=160, material="TITANIO")
    with pytest.raises(ValueError, match="RAS 2000"):
        calcular_hazen_williams(req)


# Auditoría 2026-11-09 (Fase 1): IDF no verificadas exigen reconocimiento explícito
_BASE_HIDRO = dict(area_cuenca_ha=50, longitud_cauce_m=800, pendiente_media=0.02,
                   coeficiente_escorrentia=0.6, region_idf="caribe")


def test_hidrologia_sin_reconocer_idf_ilustrativa_lanza_valueerror():
    with pytest.raises(ValueError, match="Res. 0330/2017 Art. 135"):
        calcular_hidrologia(HidrologiaRequest(**_BASE_HIDRO))


def test_hidrologia_reconociendo_idf_ilustrativa_calcula_y_marca_borde():
    resp = calcular_hidrologia(HidrologiaRequest(acepta_idf_referencial=True, **_BASE_HIDRO))
    assert resp.caudal_diseno_m3s > 0
    assert "ilustrativos" in resp.notas_region and "NO sustituyen" in resp.notas_region


def test_hidrologia_tr_mayor_al_maximo_tabulado_lanza_valueerror():
    with pytest.raises(ValueError, match="no se extrapola"):
        calcular_hidrologia(HidrologiaRequest(periodo_retorno=500, acepta_idf_referencial=True, **_BASE_HIDRO))


# Regla 7 (#132): propiedades físicas de Hazen-Williams
def test_hazen_perdida_monotona_y_homogenea():
    import sys as _s
    from pathlib import Path as _P
    _s.path.insert(0, str(_P(__file__).resolve().parents[2] / "contrato-motor"))
    from contrato_motor.propiedades import verificar_homogeneidad, verificar_monotonia
    base = dict(Q_m3s=0.02, C=140, D_m=0.2, L_m=300.0)
    verificar_monotonia(lambda q: _hazen_perdida_total(q, 140, 0.2, 300.0), [0.005, 0.01, 0.02, 0.04], estricta=True)
    verificar_monotonia(lambda d: _hazen_perdida_total(0.02, 140, d, 300.0), [0.1, 0.15, 0.2, 0.3], creciente=False, estricta=True)
    verificar_homogeneidad(_hazen_perdida_total, base, "Q_m3s", 1.852)
    verificar_homogeneidad(_hazen_perdida_total, base, "D_m", -4.871)
    verificar_homogeneidad(_hazen_perdida_total, base, "L_m", 1.0)
    verificar_homogeneidad(_hazen_perdida_total, base, "C", -1.852)


# #901: el RAS 2000 (Res. 1096/2000) está derogado; toda mención en una superficie de producto lo rotula como histórico
def test_ningun_texto_de_salida_presenta_el_ras_2000_como_vigente():
    import pathlib
    import re
    raiz = pathlib.Path(__file__).resolve().parents[3]
    archivos = sorted((raiz / "packages/motor-aquai/src").glob("*.py")) + [
        raiz / "apps/api/routers/aquai.py", raiz / "apps/web/src/components/aquai/moduleSpecs.ts"]
    sin_rotulo = []
    for f in archivos:
        for i, linea in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if "RAS 2000" not in linea or linea.lstrip().startswith(("#", "Referencia", "Norma de diseño")):
                continue
            if f.name in ("marco_normativo.py",) or "VIGENCIA" in linea:
                continue
            if not re.search(r"hist[óo]ric|derog|reemplaz", linea):
                sin_rotulo.append(f"{f.relative_to(raiz)}:{i}: {linea.strip()[:90]}")
    assert not sin_rotulo, "\n".join(sin_rotulo)


# ── #1087 / #1088: dominio de dotación manual y período de retorno ───────────────────────────────────────────────
@pytest.mark.parametrize("dot", [0.0, -50.0, float("nan"), float("inf")])
def test_dotacion_manual_invalida_se_rechaza(dot):
    with pytest.raises(ValidationError):
        CaudalesRequest(poblacion_diseno=10_000, altura_msnm=800, zona_incendio=ZonaIncendio.UNIFAMILIAR, dotacion_manual=dot)


def test_dotacion_manual_positiva_se_usa():
    r = calcular_caudales(CaudalesRequest(poblacion_diseno=10_000, altura_msnm=800,
                                          zona_incendio=ZonaIncendio.UNIFAMILIAR, dotacion_manual=120.0))
    assert r.dotacion_lhd == 120.0


@pytest.mark.parametrize("tr", [0, -1, 1])
def test_periodo_retorno_bajo_el_minimo_tabulado_se_rechaza(tr):
    with pytest.raises(ValidationError):
        HidrologiaRequest(periodo_retorno=tr, acepta_idf_referencial=True, **_BASE_HIDRO)


@pytest.mark.parametrize("tr", [2, 7, 100])
def test_periodo_retorno_valido_calcula(tr):
    r = calcular_hidrologia(HidrologiaRequest(periodo_retorno=tr, acepta_idf_referencial=True, **_BASE_HIDRO))
    assert r.caudal_diseno_m3s > 0


# ── #843: TR solicitado vs. aplicado; el núcleo rechaza TR fuera del dominio aunque se salte el esquema ──────────
@pytest.mark.parametrize("tr, aplicado", [(2, 2), (3, 5), (7, 10), (25, 25), (60, 100), (100, 100)])
def test_tr_solicitado_y_aplicado_quedan_separados(tr, aplicado):
    r = calcular_hidrologia(HidrologiaRequest(periodo_retorno=tr, acepta_idf_referencial=True, **_BASE_HIDRO))
    assert r.periodo_retorno_solicitado_anos == tr
    assert r.periodo_retorno_aplicado_anos == aplicado == r.parametros_idf["TR_usado"]
    if tr == aplicado:
        assert r.criterio_periodo_retorno is None
    else:
        assert f"{aplicado} años" in r.criterio_periodo_retorno and str(tr) in r.criterio_periodo_retorno


@pytest.mark.parametrize("tr", [-5, 0, 1, True, 2.5])
def test_nucleo_rechaza_tr_fuera_de_dominio_sin_esquema(tr):
    # model_construct salta la validación de Pydantic: simula un caller Python interno.
    req = HidrologiaRequest.model_construct(**{**HidrologiaRequest(acepta_idf_referencial=True, **_BASE_HIDRO).model_dump(),
                                               "periodo_retorno": tr})
    with pytest.raises(ValueError, match="[Pp]eríodo de retorno"):
        calcular_hidrologia(req)


@pytest.mark.parametrize("tr", [-1, 0, 1, 101])
def test_intensidad_idf_no_sustituye_curva(tr):
    from src.hidrologia import _intensidad_idf
    with pytest.raises(ValueError, match="fuera del dominio"):
        _intensidad_idf("caribe", tr, 10.0)


# ── #1091: Tc calculado y adoptado trazables; #1090: rango de Kirpich ─────────────────────────────────────────────
def _hid(L, S=0.05, A=20.0):
    return calcular_hidrologia(HidrologiaRequest(area_cuenca_ha=A, longitud_cauce_m=L, pendiente_media=S,
                                                 coeficiente_escorrentia=0.6, region_idf="caribe", acepta_idf_referencial=True))


@pytest.mark.parametrize("L,menor_que_5", [(100, True), (200, True), (500, False), (800, False)])
def test_tc_calculado_y_adoptado_trazables(L, menor_que_5):
    r = _hid(L)
    assert r.tiempo_concentracion_adoptado_min == r.tiempo_concentracion_min == max(r.tiempo_concentracion_calculado_min, 5.0)
    assert (r.criterio_tc_adoptado is not None) is menor_que_5
    if menor_que_5:
        assert "no literal del Art. 135" in r.criterio_tc_adoptado
    for k in ("tc_3_min", "tc_10_min"):
        sc = r.sensibilidad_tc[k]
        assert sc["variacion_caudal_pct"] == pytest.approx((sc["caudal_m3s"] / r.caudal_diseno_m3s - 1) * 100, abs=0.05)


def test_kirpich_fuera_de_rango_se_advierte():
    assert _hid(500, S=0.05, A=20.0).advertencias_tc == []
    r = _hid(500, S=0.01, A=300.0)
    assert len(r.advertencias_tc) == 2 and any("1–200 acres" in a for a in r.advertencias_tc)


# ── #993: dominio de la tasa y población física ───────────────────────────────────────────────────────────────────
from src.schemas import PoblacionRequest, NivelComplejidad, MetodoPoblacion  # noqa: E402


def _pob(r, metodo, t=20):
    return proyectar_poblacion(PoblacionRequest(poblacion_censal=10_000, anio_censo=2020, anio_diseno=2020 + t,
                                                tasa_crecimiento=r, nivel_complejidad=NivelComplejidad.MEDIO, metodo=metodo))


@pytest.mark.parametrize("r", [-1.0, -1.5, float("nan"), float("inf"), 2.0])
def test_tasa_fuera_de_dominio_se_rechaza(r):
    with pytest.raises(ValidationError):
        _pob(r, MetodoPoblacion.GEOMETRICO)


def test_descenso_aritmetico_que_lleva_a_cero_se_rechaza():
    with pytest.raises(ValueError, match="no física"):
        _pob(-0.06, MetodoPoblacion.ARITMETICO)            # 1 + r·t = −0,2


def test_descenso_valido_se_proyecta():
    assert _pob(-0.01, MetodoPoblacion.GEOMETRICO).poblacion_diseno == round(10_000 * 0.99 ** 20)


# ── #742: la conformidad del TR con la Tabla 16 siempre se declara ─────────────────────────────────────────────────
def test_sin_tipo_tramo_la_conformidad_del_tr_queda_no_evaluada():
    r = calcular_hidrologia(HidrologiaRequest(periodo_retorno=25, acepta_idf_referencial=True, **_BASE_HIDRO))
    assert r.conformidad_periodo_retorno == "no_evaluada"
    v = [x for x in r.verificaciones_normativas if x.regla == "periodo_retorno_minimo"]
    assert len(v) == 1 and v[0].estado == "no_evaluado" and "tipo_tramo" in v[0].detalle


@pytest.mark.parametrize("tr, esperado", [(5, "no_cumple"), (10, "cumple"), (25, "cumple")])
def test_con_tipo_tramo_la_conformidad_sigue_a_la_tabla_16(tr, esperado):
    from src.verificador_res0330 import TABLA_16
    tramo = next(k for k, (_, m) in TABLA_16.items() if m == 10)
    r = calcular_hidrologia(HidrologiaRequest(periodo_retorno=tr, acepta_idf_referencial=True, tipo_tramo=tramo,
                                              **_BASE_HIDRO))
    assert r.conformidad_periodo_retorno == esperado
