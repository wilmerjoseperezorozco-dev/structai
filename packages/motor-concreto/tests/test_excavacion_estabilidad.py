"""Estabilidad de taludes de excavación (Fase 1a). Los valores esperados vienen de cierres teóricos independientes del código:
- talud infinito sin cohesión: FS -> tan(phi)/tan(beta) (límite al que tiende Bishop cuando la superficie crítica es superficial);
- corte vertical en suelo puramente cohesivo (phi=0, sin grieta): para un círculo, Bishop es el equilibrio de momentos exacto; se contrastó con un cálculo independiente por intersección de polígonos (disco ∩ suelo, momento del peso respecto al centro): Ns = gamma*Hc/c = 4,25 en ambos. La altura planar 4c/gamma (Ns 4,0) NO es cota de un mecanismo circular;
- altura crítica de Rankine, 4c/(gamma*sqrt(Ka)): fórmula cerrada;
- Tabla H.2.4-1 de la NSR-10, transcrita del PDF fuente."""
import math

import pytest

from src.excavacion_estabilidad import (SueloExc, altura_critica_bishop, altura_critica_vertical_rankine, angulo_maximo_con_fs, factor_seguridad_requerido,
                                        factor_seguridad_talud, perfil_talud)


def test_tabla_h24_valores_transcritos():
    assert factor_seguridad_requerido("diseno", sismo=False, analisis="efectivo") == 1.50
    assert factor_seguridad_requerido("construccion", sismo=False, analisis="efectivo") == 1.25
    assert factor_seguridad_requerido("diseno", sismo=True, analisis="efectivo") == 1.05
    assert factor_seguridad_requerido("construccion", sismo=True, analisis="efectivo") == 1.00
    assert factor_seguridad_requerido("diseno", sismo=False, analisis="no_drenado") == 1.80
    assert factor_seguridad_requerido("construccion", sismo=False, analisis="no_drenado") == 1.40


def test_no_drenado_con_sismo_no_se_permite():
    with pytest.raises(ValueError, match="no se permite"):
        factor_seguridad_requerido("construccion", sismo=True, analisis="no_drenado")


def test_altura_critica_rankine_cerrada():
    # c=20 kPa, gamma=18: phi=0 -> 4c/gamma = 4.444 m; phi=30 -> x tan(60) = 7.698 m
    assert altura_critica_vertical_rankine(SueloExc(gamma=18.0, c_kpa=20.0, phi_deg=0.0)) == pytest.approx(4 * 20 / 18, rel=1e-12)
    assert altura_critica_vertical_rankine(SueloExc(gamma=18.0, c_kpa=20.0, phi_deg=30.0)) == pytest.approx(4 * 20 / 18 * math.tan(math.radians(60.0)), rel=1e-12)


def test_talud_infinito_sin_cohesion_es_cota_inferior_de_bishop():
    suelo = SueloExc(gamma=18.0, c_kpa=0.0, phi_deg=35.0)
    fs = factor_seguridad_talud(perfil_talud(altura=5.0, angulo_deg=25.0), suelo).fs
    limite = math.tan(math.radians(35.0)) / math.tan(math.radians(25.0))        # 1.5016
    assert fs >= limite * 0.995          # no puede bajar del talud infinito (salvo tolerancia numérica)
    assert fs <= limite * 1.06           # y la búsqueda debe encontrar superficies casi superficiales


def test_corte_vertical_cohesivo_coincide_con_calculo_independiente_de_momentos():
    suelo = SueloExc(gamma=18.0, c_kpa=30.0, phi_deg=0.0)
    h_b = altura_critica_bishop(suelo, angulo_deg=90.0, grieta_traccion=False)
    ns = suelo.gamma * h_b / suelo.c_kpa
    assert 4.15 <= ns <= 4.35            # 4,25 con intersección de polígonos (shapely) y búsqueda en malla + Nelder-Mead
    # el mecanismo planar (Culmann, Ns=4,0) es más crítico que el mejor círculo: el módulo lo reporta aparte con la altura de Rankine
    assert altura_critica_vertical_rankine(suelo) < h_b


def test_la_grieta_de_traccion_baja_el_fs_del_corte_vertical_cohesivo():
    # phi=0, corte vertical: la grieta seca (z0 = 2c/gamma = 3,33 m) recorta la masa y reduce la altura crítica; se reporta la profundidad de grieta usada
    suelo = SueloExc(gamma=18.0, c_kpa=30.0, phi_deg=0.0)
    p = perfil_talud(altura=6.4, angulo_deg=90.0)
    con = factor_seguridad_talud(p, suelo, grieta_traccion=True)
    sin = factor_seguridad_talud(p, suelo, grieta_traccion=False)
    assert con.profundidad_grieta_m == pytest.approx(2 * 30.0 / 18.0, rel=1e-9)
    assert con.fs < sin.fs


@pytest.mark.parametrize("variante", ["altura", "agua", "sobrecarga", "sismo"])
def test_monotonia_empeora_con_cada_accion(variante):
    suelo = SueloExc(gamma=18.0, c_kpa=15.0, phi_deg=28.0, gamma_sat=19.5)
    base = factor_seguridad_talud(perfil_talud(altura=5.0, angulo_deg=55.0), suelo).fs
    if variante == "altura":
        peor = factor_seguridad_talud(perfil_talud(altura=7.0, angulo_deg=55.0), suelo).fs
    elif variante == "agua":
        peor = factor_seguridad_talud(perfil_talud(altura=5.0, angulo_deg=55.0), suelo, prof_freatico=1.5).fs
    elif variante == "sobrecarga":
        peor = factor_seguridad_talud(perfil_talud(altura=5.0, angulo_deg=55.0), suelo, sobrecarga_kpa=20.0, sobrecarga_x=(5.0 / math.tan(math.radians(55.0)), 10.0)).fs
    else:
        peor = factor_seguridad_talud(perfil_talud(altura=5.0, angulo_deg=55.0), suelo, kh=0.15).fs
    assert peor < base


def test_mas_cohesion_o_mas_friccion_mejoran_el_fs():
    p = perfil_talud(altura=5.0, angulo_deg=60.0)
    a = factor_seguridad_talud(p, SueloExc(gamma=18.0, c_kpa=10.0, phi_deg=25.0)).fs
    assert factor_seguridad_talud(p, SueloExc(gamma=18.0, c_kpa=20.0, phi_deg=25.0)).fs > a
    assert factor_seguridad_talud(p, SueloExc(gamma=18.0, c_kpa=10.0, phi_deg=32.0)).fs > a


def test_bermas_mejoran_el_fs_a_igual_angulo_de_cara():
    suelo = SueloExc(gamma=18.0, c_kpa=12.0, phi_deg=26.0)
    sin = factor_seguridad_talud(perfil_talud(altura=8.0, angulo_deg=60.0), suelo).fs
    con = factor_seguridad_talud(perfil_talud(altura=8.0, angulo_deg=60.0, bermas=((4.0, 2.0),)), suelo).fs
    assert con > sin


def test_angulo_maximo_con_fs_cumple_y_el_siguiente_grado_no():
    suelo = SueloExc(gamma=18.0, c_kpa=8.0, phi_deg=28.0)
    req = factor_seguridad_requerido("construccion", sismo=False, analisis="efectivo")        # 1.25
    a = angulo_maximo_con_fs(altura=6.0, suelo=suelo, fs_requerido=req)
    assert 25.0 < a < 90.0
    assert factor_seguridad_talud(perfil_talud(altura=6.0, angulo_deg=a), suelo).fs >= req - 1e-3
    assert factor_seguridad_talud(perfil_talud(altura=6.0, angulo_deg=min(a + 2.0, 90.0)), suelo).fs < req


def test_suelo_muy_resistente_permite_corte_vertical():
    suelo = SueloExc(gamma=18.0, c_kpa=80.0, phi_deg=30.0)
    assert angulo_maximo_con_fs(altura=2.0, suelo=suelo, fs_requerido=1.25) == 90.0


def test_suelo_sin_resistencia_suficiente_devuelve_none():
    # arena suelta saturada con phi 20 y H grande: ni siquiera un talud suave cumple FS = 1.5 con nivel freático en la corona
    suelo = SueloExc(gamma=17.0, c_kpa=0.0, phi_deg=20.0, gamma_sat=19.0)
    assert angulo_maximo_con_fs(altura=8.0, suelo=suelo, fs_requerido=1.5, prof_freatico=0.0, angulo_min_deg=30.0) is None


def test_validacion_de_entradas():
    with pytest.raises(ValueError):
        SueloExc(gamma=-1.0, c_kpa=0.0, phi_deg=30.0)
    with pytest.raises(ValueError):
        perfil_talud(altura=0.0, angulo_deg=45.0)
    with pytest.raises(ValueError):
        perfil_talud(altura=5.0, angulo_deg=95.0)
    with pytest.raises(ValueError):
        perfil_talud(altura=5.0, angulo_deg=45.0, bermas=((6.0, 1.0),))


def test_selector_talud_si_cabe_y_contencion_si_no():
    suelo = SueloExc(gamma=18.0, c_kpa=8.0, phi_deg=28.0)
    from src.excavacion_estabilidad import decidir_talud_o_contencion
    d = decidir_talud_o_contencion(6.0, suelo, distancia_lindero=50.0)
    assert d.alternativa == "talud" and 25.0 < d.angulo_deg < 90.0
    assert d.retiro_horizontal_m == pytest.approx(6.0 / math.tan(math.radians(d.angulo_deg)))
    assert decidir_talud_o_contencion(6.0, suelo, distancia_lindero=1.0).alternativa == "contencion"
    assert d.fs_requerido == 1.25


def test_agua_no_produce_fs_absurdo_y_la_caida_es_moderada():
    # regresión: la presión de poros no debe exceder la columna de agua bajo el terreno (antes: FS = 0,0013 en este caso)
    suelo = SueloExc(gamma=18.0, c_kpa=5.0, phi_deg=30.0, gamma_sat=19.5)
    p = perfil_talud(altura=8.0, angulo_deg=60.0)
    seco = factor_seguridad_talud(p, suelo, grieta_traccion=False).fs
    medio = factor_seguridad_talud(p, suelo, prof_freatico=4.0, grieta_traccion=False).fs
    alto = factor_seguridad_talud(p, suelo, prof_freatico=3.0, grieta_traccion=False).fs
    assert medio < seco and 0.2 < alto <= medio + 1e-9 and medio > 0.3 * seco


def test_phi_cero_con_sismo_depende_de_la_cota_y_lo_senala():
    # en phi=0 con sismo el FS decrece al profundizar el círculo: el resultado depende del estrato firme supuesto; el módulo debe señalarlo
    suelo, p = SueloExc(gamma=18.0, c_kpa=30.0, phi_deg=0.0), perfil_talud(6.0, 30.0)
    por_defecto = factor_seguridad_talud(p, suelo, kh=0.1, grieta_traccion=False)
    profundo = factor_seguridad_talud(p, suelo, kh=0.1, grieta_traccion=False, prof_estrato_firme=18.0)
    assert por_defecto.en_borde_dominio and 0.5 < por_defecto.fs < 100.0
    assert profundo.fs < por_defecto.fs          # un estrato más profundo admite superficies más críticas (el tope por defecto era no conservador)


def test_selector_no_acepta_talud_cuyo_fs_depende_de_la_cota_de_busqueda():
    from src.excavacion_estabilidad import decidir_talud_o_contencion
    d = decidir_talud_o_contencion(6.0, SueloExc(gamma=18.0, c_kpa=30.0, phi_deg=0.0), 50.0, sismo=True, kh=0.12, grieta_traccion=False)
    assert d.alternativa == "contencion" and d.advertencia is not None


def test_selector_exige_kh_coherente_con_sismo():
    from src.excavacion_estabilidad import decidir_talud_o_contencion, kh_construccion
    s = SueloExc(gamma=18.0, c_kpa=10.0, phi_deg=27.0)
    with pytest.raises(ValueError):
        decidir_talud_o_contencion(6.0, s, 20.0, sismo=True)
    with pytest.raises(ValueError):
        decidir_talud_o_contencion(6.0, s, 20.0, sismo=False, kh=0.1)
    d = decidir_talud_o_contencion(6.0, s, 20.0, sismo=True, kh=kh_construccion(0.15), grieta_traccion=False)
    assert d.fs_requerido == 1.0 and d.angulo_deg is not None


def test_empuje_del_agua_en_la_grieta_a_mano_1056():
    # El FS con la grieta llena es el de la grieta seca con un motor mayor en Pw·brazo/R: siempre menor
    suelo, p = SueloExc(gamma=18.0, c_kpa=25.0, phi_deg=20.0), perfil_talud(6.0, 60.0)
    seca = factor_seguridad_talud(p, suelo, prof_estrato_firme=6.0)
    llena = factor_seguridad_talud(p, suelo, prof_estrato_firme=6.0, grieta_llena=True)
    assert seca.agua_grieta_m == 0 and llena.agua_grieta_m == pytest.approx(llena.profundidad_grieta_m)
    assert llena.fs < seca.fs
    sin_grieta = factor_seguridad_talud(p, suelo, prof_estrato_firme=6.0, grieta_traccion=False, grieta_llena=True)
    assert sin_grieta.agua_grieta_m == 0


# ── #1208: la bisección no se usa con una franja en coordenadas fijas ───────────────────────────────────────────────
def test_franja_fija_hace_no_monotono_el_fs_y_la_busqueda_la_rechaza():
    """Franja en x = 7–10 m: a 35° (cresta en 8,6 m) carga la masa deslizante; a 55° (cresta en 4,2 m) queda detrás y el FS sube.
    La bisección miraba primero el ángulo mínimo, no cumplía, y respondía que ningún ángulo sirve aunque 55° sí cumple."""
    suelo = SueloExc(gamma=18.0, c_kpa=12.0, phi_deg=26.0)
    franja = dict(sobrecarga_kpa=120.0, sobrecarga_x=(7.0, 10.0))
    fs35, fs55 = (factor_seguridad_talud(perfil_talud(6.0, b), suelo, **franja).fs for b in (35.0, 55.0))
    assert fs35 < 1.22 < 1.25 < fs55
    with pytest.raises(ValueError, match="bisección no garantiza"):
        angulo_maximo_con_fs(6.0, suelo, 1.22, angulo_min_deg=35.0, **franja)
    with pytest.raises(ValueError, match="bisección no garantiza"):
        altura_critica_bishop(suelo, 60.0, **franja)


def test_con_la_franja_por_defecto_el_angulo_devuelto_cumple_y_el_siguiente_no():
    suelo = SueloExc(gamma=18.0, c_kpa=12.0, phi_deg=26.0)
    a = angulo_maximo_con_fs(6.0, suelo, 1.10, sobrecarga_kpa=20.0)
    fs = lambda b: factor_seguridad_talud(perfil_talud(6.0, b), suelo, sobrecarga_kpa=20.0).fs
    assert fs(a) >= 1.10 > fs(a + 1.0)


def test_un_fs_que_sube_con_el_angulo_detiene_la_busqueda(monkeypatch):
    import src.excavacion_estabilidad as ee
    from types import SimpleNamespace
    # pie de 6 m: x_cresta decrece al empinar; FS inventado con un valle a mitad de camino
    def falso(perfil, suelo, **kw):
        a = math.degrees(math.atan2(perfil.altura, perfil.x_cresta))
        return SimpleNamespace(fs=2.0 if a < 20 else 1.0 if a > 80 else 1.3 if a < 55 else 1.6)
    monkeypatch.setattr(ee, "factor_seguridad_talud", falso)
    with pytest.raises(ValueError, match="no decrece con el ángulo"):
        angulo_maximo_con_fs(6.0, SueloExc(gamma=18.0, c_kpa=12.0, phi_deg=26.0), 1.25)
