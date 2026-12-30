"""Tests para Motor GeoPot — geotecnia y laboratorio (NSR-10 / INV / NTC / ACI).

Mismo patrón que motor-aquai: cada aserción recalcula el valor esperado
con la fórmula documentada en el propio módulo, no con un número supuesto.
"""
import math
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pytest
from datetime import date

from src.sismica import zona_sismica, listar_zonas
from src.lab_suelos import ClasificadorUSCS, LimitesAtterberg, EnsayoProctor, EnsayoCBR, GranulometriaAgregado
from src.lab_concreto import CilindroConcreto, EnsayoSlump, AnalisisConcreto
from src.lab_agregados import AgregadoGrueso, AgregadoFino, DisenoMezclaACI

from src import (
    ZonaSismicaRequest, ConcretoRequest, CilindroInput, SlumpInput,
    USCSRequest, AASHTORequest, ProctorRequest, CBRRequest, GranulometriaRequest,
    AgregadoGruesoRequest, AgregadoFinoRequest, MezclaACIRequest,
    consultar_zona_sismica, resumen_zonas_sismicas, analizar_concreto,
    clasificar_suelo_uscs, clasificar_suelo_aashto, analizar_proctor, analizar_cbr,
    analizar_granulometria, verificar_agregado_grueso, verificar_agregado_fino, disenar_mezcla_aci,
)


# ─── sismica.py ────────────────────────────────────────────────────────────

def test_capital_sola_devuelve_los_coeficientes_del_apendice_a4():
    # Antes la tabla por departamento daba Aa 0,15 / Av 0,20 (Intermedia) para Barranquilla; el A-4 dice 0,10 / 0,10.
    r = zona_sismica("Barranquilla")
    assert r["tipo"] == "municipio" and r["departamento"] == "Atlántico"
    assert (r["aa"], r["av"], r["zona"], r["capacidad_minima"]) == (0.10, 0.10, "Baja", "DMI")


@pytest.mark.parametrize("municipio,departamento,zona", [
    ("Villavicencio", "Meta", "Alta"), ("Yopal", "Casanare", "Alta"),   # la tabla vieja decía Intermedia
    ("Medellín", "Antioquia", "Intermedia"), ("Bogotá", None, "Intermedia"), ("Cúcuta", None, "Alta"),
])
def test_municipios_que_la_tabla_vieja_clasificaba_mal(municipio, departamento, zona):
    r = zona_sismica(departamento, municipio)
    assert r["zona"] == zona, r


def test_departamento_solo_devuelve_rango_y_pide_municipio():
    r = zona_sismica("Antioquia")
    assert r["tipo"] == "departamento" and r["requiere_municipio"] is True
    assert r["aa_min"] < r["aa_max"] and sum(r["municipios_por_zona"].values()) == r["municipios"]


def test_departamento_sin_tildes_encuentra_igual():
    assert zona_sismica("Atlantico")["departamento"] == "Atlántico"


def test_zona_sismica_no_encontrado():
    assert "error" in zona_sismica("Marte")
    assert "error" in zona_sismica(None, "Municipio Inexistente")


def test_listar_zonas_suma_los_1117_municipios():
    resumen = listar_zonas()
    assert sum(resumen["totales_municipios"].values()) == 1117


def test_consultar_zona_sismica_agrega_contrato():
    r = consultar_zona_sismica(ZonaSismicaRequest(municipio="Villavicencio", departamento="Meta"))
    assert r["resultados"]["zona_amenaza"]["valor"]["zona"] == "Alta"
    assert "Apéndice A-4" in r["resultados"]["coeficientes"]["referencia_normativa"]


# ─── lab_suelos.py — ClasificadorUSCS ───────────────────────────────────────

# Casos derivados a mano de los criterios de ASTM D2487 (carta de plasticidad,
# línea A: IP = 0,73·(LL − 20); Cu ≥ 4 grava / ≥ 6 arena y 1 ≤ Cc ≤ 3) y de la
# tabla de AASHTO M145, no de la salida del código.

@pytest.mark.parametrize("p200,p4,ll,ip,esperado", [
    (65, 95, 42, 18, "CL"),     # LL < 50, IP 18 ≥ 0,73·22 = 16,1 (sobre la A) y > 7
    (65, 95, 25, 6, "CL-ML"),   # 0,73·5 = 3,65 ≤ 6: sobre la A, 4 ≤ IP ≤ 7
    (65, 95, 30, 6, "ML"),      # 0,73·10 = 7,3 > 6: bajo la A
    (65, 95, 30, 3, "ML"),      # IP < 4
    (70, 98, 60, 35, "CH"),     # LL ≥ 50, IP 35 ≥ 0,73·40 = 29,2
    (70, 98, 60, 20, "MH"),     # LL ≥ 50, IP 20 < 29,2
])
def test_uscs_suelos_finos_por_carta_de_plasticidad(p200, p4, ll, ip, esperado):
    r = ClasificadorUSCS.clasificar(pasa_200_pct=p200, pasa_4_pct=p4, d10=None, d30=None, d60=None, ll=ll, ip=ip)
    assert r["simbolo_uscs"] == esperado


def test_uscs_ip_7_es_cl_ml_no_cl():
    # Frontera: ASTM D2487 pone IP = 7 en la zona CL-ML (4 ≤ IP ≤ 7).
    r = ClasificadorUSCS.clasificar(pasa_200_pct=60, pasa_4_pct=95, d10=None, d30=None, d60=None, ll=25, ip=7)
    assert r["simbolo_uscs"] == "CL-ML"


def test_uscs_grava_bien_gradada():
    # d10=0.1, d30=0.3, d60=0.5 -> Cu=5.0 (>=4), Cc=1.8 (entre 1 y 3) -> GW
    r = ClasificadorUSCS.clasificar(pasa_200_pct=2, pasa_4_pct=20, d10=0.1, d30=0.3, d60=0.5, ll=None, ip=None)
    assert r["cu"] == pytest.approx(5.0)
    assert r["cc"] == pytest.approx(1.8)
    assert r["simbolo_uscs"] == "GW"


def test_uscs_arena_con_cu_5_es_mal_gradada():
    # Cu = 5 alcanza para grava (≥ 4) pero no para arena (≥ 6).
    r = ClasificadorUSCS.clasificar(pasa_200_pct=2, pasa_4_pct=90, d10=0.1, d30=0.3, d60=0.5, ll=None, ip=None)
    assert r["simbolo_uscs"] == "SP"


def test_uscs_grava_con_finos_de_alta_plasticidad_bajo_la_a_es_gm():
    # Antes daba GC: LL ≥ 50 con IP bajo la línea A son finos MH → grava limosa.
    r = ClasificadorUSCS.clasificar(pasa_200_pct=20, pasa_4_pct=30, d10=None, d30=None, d60=None, ll=60, ip=20)
    assert r["simbolo_uscs"] == "GM"


def test_uscs_arena_con_finos_cl_ml_es_simbolo_doble():
    r = ClasificadorUSCS.clasificar(pasa_200_pct=20, pasa_4_pct=90, d10=None, d30=None, d60=None, ll=25, ip=6)
    assert r["simbolo_uscs"] == "SC-SM"


def test_uscs_entre_5_y_12_por_ciento_de_finos_es_doble():
    r = ClasificadorUSCS.clasificar(pasa_200_pct=8, pasa_4_pct=90, d10=0.08, d30=0.4, d60=1.0, ll=30, ip=15)
    # Cu = 12,5 ≥ 6 y Cc = 2,0 → W; IP 15 > 7 y sobre la A → C
    assert r["simbolo_uscs"] == "SW-SC"


@pytest.mark.parametrize("kw,falta", [
    (dict(pasa_200_pct=60, pasa_4_pct=90), "LL e IP"),              # fino sin Atterberg
    (dict(pasa_200_pct=2, pasa_4_pct=20), "D10, D30 y D60"),        # < 5 % sin granulometría
    (dict(pasa_200_pct=20, pasa_4_pct=40), "LL e IP"),              # > 12 % sin Atterberg
])
def test_uscs_sin_los_datos_que_pide_la_norma_no_adivina(kw, falta):
    from src.lab_suelos import DatosInsuficientes
    base = dict(d10=None, d30=None, d60=None, ll=None, ip=None)
    with pytest.raises(DatosInsuficientes, match=falta):
        ClasificadorUSCS.clasificar(**{**base, **kw})


def test_uscs_organico_solo_con_ll_secado_al_horno():
    sin = ClasificadorUSCS.clasificar(pasa_200_pct=80, pasa_4_pct=99, d10=None, d30=None, d60=None, ll=60, ip=20)
    assert sin["organico"] is None and sin["advertencias"]
    con = ClasificadorUSCS.clasificar(pasa_200_pct=80, pasa_4_pct=99, d10=None, d30=None, d60=None, ll=60, ip=20,
                                      ll_secado_horno=40)
    assert con["simbolo_uscs"] == "OH"          # 40 / 60 = 0,67 < 0,75


# IG = (F − 35)[0,2 + 0,005(LL − 40)] + 0,01(F − 15)(IP − 10), calculado a mano;
# A-2-6 y A-2-7 solo con el término del IP; A-1, A-3, A-2-4 y A-2-5 valen 0.
@pytest.mark.parametrize("kw,grupo,ig", [
    (dict(ll=60, ip=40, pasa_200_pct=95), "A-7-6", 42),   # 60(0,3) + 0,01(80)(30) = 18 + 24 = 42
    (dict(ll=42, ip=18, pasa_200_pct=65), "A-7-6", 10),   # IP 18 > LL − 30 = 12; 6,3 + 4,0 = 10,3
    (dict(ll=55, ip=20, pasa_200_pct=60), "A-7-5", 11),   # IP 20 ≤ 25; 25(0,275) + 0,01(45)(10) = 6,875 + 4,5
    (dict(ll=33, ip=12, pasa_200_pct=30), "A-2-6", 0),    # 0,01(15)(2) = 0,3
    (dict(ll=45, ip=15, pasa_200_pct=30), "A-2-7", 1),    # 0,01(15)(5) = 0,75
    (dict(ll=45, ip=8, pasa_200_pct=30), "A-2-5", 0),
    (dict(ll=30, ip=8, pasa_200_pct=50), "A-4", 2),       # 15(0,15) + 0,01(35)(−2) = 2,25 − 0,70 = 1,55
    (dict(ll=35, ip=15, pasa_200_pct=40), "A-6", 2),      # 5(0,175) + 0,01(25)(5) = 0,875 + 1,25 = 2,125
    (dict(ll=40, ip=16, pasa_200_pct=40), "A-6", 3),      # 5(0,2) + 0,01(25)(6) = 1 + 1,5 = 2,5: el empate sube (round() daría 2)
    (dict(ll=20, ip=0, pasa_200_pct=5, pasa_40_pct=80), "A-3", 0),
    (dict(ll=20, ip=4, pasa_200_pct=10, pasa_40_pct=25, pasa_10_pct=40), "A-1-a", 0),
    (dict(ll=20, ip=4, pasa_200_pct=20, pasa_40_pct=45), "A-1-b", 0),
])
def test_aashto_m145_grupo_e_indice(kw, grupo, ig):
    r = ClasificadorUSCS.aashto(**kw)
    assert (r["grupo"], r["indice_grupo"]) == (grupo, ig)


def test_aashto_ig_del_ejemplo_clasico():
    # F = 95, LL = 60, IP = 40 → A-7-6 (42): ejemplo de texto de mecánica de suelos.
    assert ClasificadorUSCS.aashto(ll=60, ip=40, pasa_200_pct=95)["grupo_aashto"] == "A-7-6 (IG=42)"


def test_aashto_sin_tamiz_40_no_adivina_a1():
    from src.lab_suelos import DatosInsuficientes
    with pytest.raises(DatosInsuficientes, match="N.º 40"):
        ClasificadorUSCS.aashto(ll=20, ip=4, pasa_200_pct=20)


def test_aashto_granular_con_ip_alto_no_necesita_tamices():
    # IP > 6 descarta A-1 y A-3: se clasifica A-2 sin los tamices N.º 10 y 40.
    assert ClasificadorUSCS.aashto(ll=33, ip=12, pasa_200_pct=20)["grupo"] == "A-2-6"


# ─── lab_suelos.py — Atterberg / Proctor / CBR / Granulometría ─────────────

def test_atterberg_ip_y_clasificacion():
    l = LimitesAtterberg(id_muestra="M1", ll=42.0, lp=24.0)
    assert l.ip == pytest.approx(18.0)
    assert l.clasificacion_ip == "Media plasticidad"   # 15 <= 18 < 30


def test_proctor_optimo_coincide_con_ajuste_numpy_directo():
    puntos = [(8.0, 1.82), (10.0, 1.93), (12.0, 1.97), (14.0, 1.94), (16.0, 1.88)]
    proctor = EnsayoProctor(id_muestra="M-01", tipo="MODIFICADO", puntos=puntos)
    opt = proctor.optimo

    import numpy as np
    ws = [p[0] for p in puntos]; rds = [p[1] for p in puntos]
    a, b, c = np.polyfit(ws, rds, 2)
    wopt_esperado = -b / (2 * a)
    rdmax_esperado = a * wopt_esperado**2 + b * wopt_esperado + c

    assert opt["wopt_%"] == pytest.approx(round(wopt_esperado, 1))
    assert opt["rdmax_gcm3"] == pytest.approx(round(rdmax_esperado, 3))


def test_proctor_verificar_compactacion_conforme_y_no_conforme():
    proctor = EnsayoProctor(
        id_muestra="M-01", tipo="MODIFICADO",
        puntos=[(8.0, 1.82), (10.0, 1.93), (12.0, 1.97), (14.0, 1.94), (16.0, 1.88)],
    )
    rdmax = proctor.optimo["rdmax_gcm3"]
    conforme = proctor.verificar_compactacion(densidad_campo_gcm3=rdmax, porcentaje_minimo=95.0)
    no_conforme = proctor.verificar_compactacion(densidad_campo_gcm3=rdmax * 0.80, porcentaje_minimo=95.0)
    assert conforme["cumple"] is True
    assert no_conforme["cumple"] is False


def test_proctor_menos_de_3_puntos_da_error():
    proctor = EnsayoProctor(id_muestra="M-02", tipo="ESTANDAR", puntos=[(10.0, 1.9), (12.0, 1.95)])
    assert "error" in proctor.optimo


def test_cbr_formula_directa():
    cbr = EnsayoCBR(id_muestra="CBR-01", carga_254_kN=5.2, carga_508_kN=7.8, densidad_seca=1.90, humedad_pct=11.5)
    assert cbr.cbr_254 == pytest.approx(round(5.2 / 13.34 * 100, 1))
    assert cbr.cbr_508 == pytest.approx(round(7.8 / 20.01 * 100, 1))
    assert cbr.cbr_diseno == cbr.cbr_254 and cbr.criterio_cbr == "2.54mm"   # #791: 2,54 mm salvo repetición


def test_cbr_clasificacion_subrasante_limites():
    def cbr_con(carga_254):
        return EnsayoCBR(id_muestra="X", carga_254_kN=carga_254, carga_508_kN=0.01, densidad_seca=1.8, humedad_pct=10)

    assert "MUY MALA" in cbr_con(13.34 * 0.02).clasificacion_subrasante     # cbr ~2 < 3
    assert "EXCELENTE" in cbr_con(13.34 * 0.35).clasificacion_subrasante    # cbr ~35 >= 30


def test_cbr_no_da_espesor_de_pavimento():
    """#1006: con CBR 8 % y 5 millones de ejes respondía 3 cm de base y lo llamaba AASHTO 93."""
    assert "esal_millones" not in CBRRequest.model_fields and "pavimento" not in EnsayoCBR(
        id_muestra="X", carga_254_kN=1.1, carga_508_kN=1.6, densidad_seca=1.8, humedad_pct=12).resumen()


@pytest.mark.parametrize("puntos", [[(8.0, 1.8), (10.0, 1.9)], [(8.0, 1.8), (10.0, 1.9), (12.0, 1e308)], [(-1.0, 1.8), (10.0, 1.9), (12.0, 1.8)],
                                    [(0.0, 1.8), (0.0, 1.9), (0.0, 1.8)]])
def test_proctor_exige_tres_puntos_posibles(puntos):
    with pytest.raises(ValueError):
        ProctorRequest(id_muestra="M", puntos=puntos)


@pytest.mark.parametrize("mm,clase", [(4, "Menor que S1"), (10, "S1"), (44, "S1"), (45, "S2"), (94, "S2"), (95, "S3"),
                                      (154, "S3"), (155, "S4"), (214, "S4"), (215, "S5"), (260, "S5")])
def test_clases_de_asentamiento_en_206(mm, clase):
    """Límites de EN 206 tabla 3 con redondeo a 10 mm (#1009); S5 no significa autocompactante."""
    c = EnsayoSlump(id_muestra="S", slump_mm=mm, temperatura_C=25, hora_toma="08:00").clasificacion
    assert c.startswith(clase) and "utocompactante" not in c


def test_granulometria_interpolacion_y_derivados():
    # Construido para que d10/d30/d60 caigan en puntos exactos de interpolación lineal
    tamices = [
        (0.075, 5), (0.15, 10), (0.3, 20), (0.6, 40), (1.18, 60),
        (2.36, 80), (4.75, 90), (9.5, 100),
    ]
    g = GranulometriaAgregado(id_muestra="G-01", tamices=tamices)
    assert g.pasa_200 == 5
    assert g.d10 is not None and g.d30 is not None and g.d60 is not None
    cu_esperado = round(g.d60 / g.d10, 2)
    assert g.cu == pytest.approx(cu_esperado)
    assert g.modulo_finura is not None   # los 7 tamices de MF están todos presentes


# ─── lab_concreto.py ─────────────────────────────────────────────────────────

def test_cilindro_resistencia_formula():
    c = CilindroConcreto(
        id_cilindro="CIL-01", edad_dias=28, diametro_mm=152.0, carga_kN=260.0,
        fecha_colada=date(2026, 6, 1), fecha_ensayo=date(2026, 6, 29),
    )
    area_esperada = math.pi * (152.0 / 2) ** 2
    fc_esperado = (260.0 * 1000) / area_esperada
    assert c.area_mm2 == pytest.approx(area_esperada)
    assert c.resistencia_MPa == pytest.approx(fc_esperado)
    assert c.resistencia_kgcm2 == pytest.approx(fc_esperado * 10.197)


def test_slump_clasificacion_y_alertas():
    s_media = EnsayoSlump(id_muestra="S-1", slump_mm=95, temperatura_C=28, hora_toma="08:30")
    assert s_media.clasificacion == "S3 (EN 206, informativa)"
    assert "aquí no se verifica" in s_media.resumen()["alerta"] and "⚠️" not in s_media.resumen()["alerta"]

    s_excesivo = EnsayoSlump(id_muestra="S-2", slump_mm=210, temperatura_C=35, hora_toma="09:00")
    r = s_excesivo.resumen()
    assert "Asentamiento alto" in r["alerta"]
    assert "Temperatura alta" in r["alerta"]


def test_analisis_concreto_conformidad_cilindros_sobre_diseno():
    """
    Nota: los valores del demo original del módulo (__main__, cargas 260/268/255 kN
    sobre cilindros de 152mm) en realidad dan fc ≈ 14-15 MPa, MUY por debajo de
    fc_diseno=21 MPa -- ese demo no ilustra un caso conforme pese a la carga alta
    en kN (el área de 152mm es grande, ~18146 mm²). Se usan cargas reales más altas
    aquí para construir un caso efectivamente conforme, verificado por cálculo.
    """
    analisis = AnalisisConcreto(fc_diseno_MPa=21.0, zona_sismica="ALTA", proyecto="Test", elemento="Columna")
    for id_, carga in [("CIL-04", 455.0), ("CIL-05", 460.0), ("CIL-06", 450.0)]:
        analisis.agregar_cilindro(CilindroConcreto(
            id_cilindro=id_, edad_dias=28, diametro_mm=152, carga_kN=carga,
            fecha_colada=date(2026, 6, 1), fecha_ensayo=date(2026, 6, 29),
        ))
    # Todas las resistencias individuales quedan bien por encima de fc_diseno=21 MPa
    assert all(c.resistencia_MPa > 21.0 for c in analisis.cilindros)

    conformidad = analisis.verificar_conformidad()
    # #524 F0 (cambio declarado): 3 cilindros de una colada son UN ensayo (C.5.6.2.4); con menos de 3 ensayos el
    # criterio (a) de C.5.6.3.3 no es evaluable, así que el veredicto ya no dice "CONFORME" a secas.
    assert len(conformidad["ensayos"]) == 1
    assert conformidad["criterio_1_ok"] is None
    assert conformidad["criterio_2_ok"] is True
    assert "NO CONFORME" not in conformidad["veredicto"]


def test_analisis_concreto_no_conforme_por_cilindro_bajo():
    analisis = AnalisisConcreto(fc_diseno_MPa=21.0, zona_sismica="ALTA")
    # Cilindro con carga muy baja -> resistencia << fc_diseno - 3.5
    for id_, d, carga in [("A", 152, 260.0), ("B", 152, 50.0)]:
        analisis.agregar_cilindro(CilindroConcreto(
            id_cilindro=id_, edad_dias=28, diametro_mm=d, carga_kN=carga,
            fecha_colada=date(2026, 6, 1), fecha_ensayo=date(2026, 6, 29),
        ))
    conformidad = analisis.verificar_conformidad()
    assert conformidad["criterio_2_ok"] is False
    assert "NO CONFORME" in conformidad["veredicto"]


def test_analisis_concreto_proyeccion_28d_desde_7d():
    analisis = AnalisisConcreto(fc_diseno_MPa=21.0, zona_sismica="ALTA")
    analisis.agregar_cilindro(CilindroConcreto(
        id_cilindro="C7", edad_dias=7, diametro_mm=152, carga_kN=185.0,
        fecha_colada=date(2026, 6, 1), fecha_ensayo=date(2026, 6, 8),
    ))
    fc7 = analisis.cilindros[0].resistencia_MPa
    proyeccion = analisis.proyectar_28_dias(7)
    assert proyeccion == pytest.approx(round(fc7 / 0.65, 2))   # FACTORES_MADUREZ[7] = 0.65


# ─── lab_agregados.py ────────────────────────────────────────────────────────

def test_agregado_grueso_densidad_y_absorcion():
    ag = AgregadoGrueso(
        id_muestra="AG-01", origen="Triturado",
        masa_sss_g=2000.0, masa_seca_g=1958.0, masa_sumergida_g=1222.0, perdida_LA_pct=28.5,
    )
    vol = 2000.0 - 1222.0
    assert ag.densidad_sss == pytest.approx(round(2000.0 / vol, 3))
    assert ag.densidad_aparente == pytest.approx(round(1958.0 / vol, 3))
    assert ag.absorcion_pct == pytest.approx(round((2000.0 - 1958.0) / 1958.0 * 100, 2))


def test_agregado_grueso_verificar_ntc174_cumple_caso_documentado():
    ag = AgregadoGrueso(
        id_muestra="AG-01", origen="Triturado",
        masa_sss_g=2000.0, masa_seca_g=1958.0, masa_sumergida_g=1222.0, perdida_LA_pct=28.5,
    )
    r = ag.verificar_ntc174("CONCRETO")
    assert r["veredicto"] == "CUMPLE NTC 174"
    assert r["fallas"] == []


def test_agregado_grueso_falla_por_absorcion_alta():
    ag = AgregadoGrueso(
        id_muestra="AG-02", origen="Rodado",
        masa_sss_g=2100.0, masa_seca_g=1900.0, masa_sumergida_g=1222.0, perdida_LA_pct=20.0,
    )
    r = ag.verificar_ntc174("CONCRETO")   # absorción ~10.5% > 3.0% máx
    assert r["veredicto"].startswith("NO CUMPLE")
    assert any("Absorción" in f for f in r["fallas"])


def test_agregado_fino_densidad_y_clasificacion_mf():
    af = AgregadoFino(
        id_muestra="AF-01", masa_sss_g=500.0, masa_seca_g=487.0,
        masa_frasco_agua=670.0, masa_frasco_agua_muestra=984.0,
        modulo_finura=2.75, impurezas_organicas="CLARO",
    )
    vol = 500.0 - (984.0 - 670.0)
    assert af.densidad_sss == pytest.approx(round(500.0 / vol, 3))
    assert af.clasificacion_mf() == "Arena MEDIA"   # 2.6 <= 2.75 < 2.9


def test_agregado_fino_falla_por_impurezas_oscuras():
    af = AgregadoFino(
        id_muestra="AF-02", masa_sss_g=500.0, masa_seca_g=487.0,
        masa_frasco_agua=670.0, masa_frasco_agua_muestra=984.0,
        modulo_finura=2.75, impurezas_organicas="OSCURO",
    )
    r = af.verificar_ntc174()
    assert r["veredicto"].startswith("NO CUMPLE")
    assert any("OSCURO" in f for f in r["fallas"])


def test_diseno_mezcla_relacion_ac_interpolada():
    d = DisenoMezclaACI(fc_MPa=21.0, tamaño_max_agregado_mm=19.0, asentamiento_mm=75.0, zona_sismica="ALTA")
    # fc=21.0 cae exactamente en la tabla ACI -> a/c = 0.68
    assert d._relacion_ac(21.0) == pytest.approx(0.68)          # #524 F0: se llama con la resistencia (f'cr en calcular)


def test_diseno_mezcla_fc_bajo_minimo_nsr10_se_ajusta():
    d = DisenoMezclaACI(fc_MPa=15.0, zona_sismica="ALTA")   # < 21 MPa mínimo NSR-10 zona ALTA
    resultado = d.calcular()
    assert resultado["fc_diseno_MPa"] == 21.0
    assert "aumentado" in resultado["nota_nsr10"]


def test_diseno_mezcla_relacion_masa_coherente_con_proporciones():
    d = DisenoMezclaACI(fc_MPa=28.0, tamaño_max_agregado_mm=19.0, asentamiento_mm=75.0, zona_sismica="ALTA")
    r = d.calcular()
    prop = r["proporciones_por_m3"]
    rel = r["relacion_masa"]
    assert rel["agua"] == pytest.approx(round(prop["agua_kg"] / prop["cemento_kg"], 2))
    assert rel["grueso"] == pytest.approx(round(prop["agregado_grueso_kg"] / prop["cemento_kg"], 2))


# ─── src/__init__.py — capa pública que consume apps/api/routers/geopot.py ──
# No reverifica fórmulas (ya cubiertas arriba): solo confirma que cada wrapper
# recibe el Request Pydantic real y delega correctamente sin romperse.

def test_wrapper_consultar_zona_sismica():
    r = consultar_zona_sismica(ZonaSismicaRequest(departamento="Atlántico"))
    assert r["tipo"] == "departamento" and "rango_departamento" in r["resultados"]


def test_wrapper_resumen_zonas_sismicas():
    r = resumen_zonas_sismicas()
    assert "totales_municipios" in r and "Atlántico" in r["por_departamento"]


def test_wrapper_analizar_concreto_con_cilindros_y_slumps():
    req = ConcretoRequest(
        fc_diseno_MPa=21.0, zona_sismica="ALTA", proyecto="P1", elemento="E1",
        cilindros=[CilindroInput(
            id_cilindro="C1", edad_dias=28, diametro_mm=152, carga_kN=455.0,
            fecha_colada="2026-06-01", fecha_ensayo="2026-06-29",
        )],
        slumps=[SlumpInput(id_muestra="S1", slump_mm=95, temperatura_C=28, hora_toma="08:30")],
    )
    r = analizar_concreto(req)
    assert r["conformidad"]["fc_diseno_MPa"] == 21.0
    assert len(r["cilindros"]) == 1
    assert len(r["slumps"]) == 1


def test_wrapper_clasificar_suelo_uscs_y_aashto():
    req_u = USCSRequest(pasa_200_pct=65, pasa_4_pct=95, ll=42, ip=18)
    assert clasificar_suelo_uscs(req_u)["simbolo_uscs"] == "CL"

    req_a = AASHTORequest(ll=42, ip=18, pasa_200_pct=65)
    assert clasificar_suelo_aashto(req_a)["aptitud_subrasante"] == "Regular a mala"


def test_wrapper_analizar_proctor_con_verificacion_campo():
    req = ProctorRequest(
        id_muestra="M-01", tipo="MODIFICADO",
        puntos=[(8.0, 1.82), (10.0, 1.93), (12.0, 1.97), (14.0, 1.94), (16.0, 1.88)],
        densidad_campo_gcm3=1.95, porcentaje_minimo=95.0,
    )
    r = analizar_proctor(req)
    assert "verificacion_campo" in r
    assert "cumple" in r["verificacion_campo"]


def test_wrapper_analizar_granulometria():
    req = GranulometriaRequest(id_muestra="G-01", tamices=[(0.075, 5), (2.36, 80), (9.5, 100)])
    r = analizar_granulometria(req)
    assert r["id"] == "G-01"


def test_wrapper_verificar_agregados():
    req_g = AgregadoGruesoRequest(
        id_muestra="AG-01", masa_sss_g=2000.0, masa_seca_g=1958.0, masa_sumergida_g=1222.0,
    )
    r_g = verificar_agregado_grueso(req_g)          # #559: sin el desgaste no se declara el cumplimiento
    assert r_g["veredicto"].startswith("SIN FALLAS") and "Los Ángeles" in r_g["pendientes"][0]
    assert verificar_agregado_grueso(req_g.model_copy(update={"perdida_LA_pct": 28.5}))["veredicto"] == "CUMPLE NTC 174"

    req_f = AgregadoFinoRequest(
        id_muestra="AF-01", masa_sss_g=500.0, masa_seca_g=487.0,
        masa_frasco_agua=670.0, masa_frasco_agua_muestra=984.0, modulo_finura=2.75,
    )
    r_f = verificar_agregado_fino(req_f)
    assert "clasificacion_mf" in r_f


def test_wrapper_disenar_mezcla_aci():
    req = MezclaACIRequest(fc_MPa=21.0, zona_sismica="ALTA")
    r = disenar_mezcla_aci(req)
    assert r["fc_diseno_MPa"] == 21.0


# Auditoría 2026-11-09 (Fase 1): zona sísmica desconocida no recibe un mínimo por defecto
def test_zona_sismica_desconocida_lanza_valueerror_con_norma():
    with pytest.raises(ValueError, match="NSR-10"):
        AnalisisConcreto(fc_diseno_MPa=21.0, zona_sismica="MARTE")


def test_fc_minimo_por_zona_es_el_de_la_tabla():
    assert AnalisisConcreto(fc_diseno_MPa=21.0, zona_sismica="baja").verificar_conformidad()["fc_min_nsr10_MPa"] == 17.0   # C.5.1.1 (#524 F0)


def test_diseno_mezcla_zona_desconocida_lanza_valueerror_con_norma():
    with pytest.raises(ValueError, match="NSR-10"):
        DisenoMezclaACI(fc_MPa=21.0, zona_sismica="MARTE").calcular()


def test_agregado_grueso_uso_desconocido_lanza_valueerror_con_norma():
    ag = AgregadoGrueso(id_muestra="AG-01", origen="Triturado", masa_sss_g=2000.0, masa_seca_g=1958.0,
                        masa_sumergida_g=1222.0, perdida_LA_pct=28.5)
    with pytest.raises(ValueError, match="NTC 174"):
        ag.verificar_ntc174("PLATINO")


def test_solicitudes_exigen_zona_sismica_explicita():
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        ConcretoRequest(fc_diseno_MPa=21.0)
    with pytest.raises(ValidationError):
        MezclaACIRequest(fc_MPa=21.0)
