"""Lote 8 de la auditoría (#524, #559, #790, #1005, #1009, #135, #1629).

Mezclas a mano, por el método del volumen absoluto del ACI 211.1. El segundo caso es el ejemplo 2 publicado por la
Facultad de Ingeniería de la UNAM («ejemplos_dosificacion_aci»): TMA 25 mm, MF 2,8, 1 520 kg/m³ varillada → 1 018 kg de grava.
"""
import math
import os
import sys
from datetime import date

import pytest
from pydantic import ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import src as mg  # noqa: E402
from src.espectro import EspectroRequest, espectro_diseno  # noqa: E402
from src.lab_agregados import DisenoMezclaACI  # noqa: E402


def test_mezcla_a_mano_con_datos_por_defecto():
    m = DisenoMezclaACI(21.0, zona_sismica="ALTA").calcular()
    p = m["proporciones_por_m3"]
    # f'cr = 29,3 → a/c = 0,57 − 1,3/7·0,09 = 0,5533; agua 205 (TMA 19, 75 mm); grava 0,62·1600 = 992
    c = 205 / m["relacion_a_c"]
    assert m["relacion_a_c"] == pytest.approx(0.553)
    assert p["cemento_kg"] == pytest.approx(c, abs=0.1)
    assert p["agregado_grueso_kg"] == pytest.approx(992.0)
    assert p["agregado_fino_kg"] == pytest.approx((1 - 0.205 - c / 3150 - 992 / 2700 - 0.02) * 2650, abs=0.2)
    assert len(m["supuestos"]) == 2 and m["aire_atrapado_pct"] == 2.0


def test_contra_el_ejemplo_publicado_de_la_unam():
    assert DisenoMezclaACI.VOLUMEN_GRUESO[25.0] * 1520 == pytest.approx(1018, abs=1)
    arena = DisenoMezclaACI.volumen_arena(160, 320, 1018, 2.68, 0.05) * 2640
    assert arena == pytest.approx(813, abs=4)                    # publica 816 en el cálculo y 813 en el resumen


@pytest.mark.parametrize("mf,volumen", [(2.4, 0.66), (2.6, 0.64), (2.8, 0.62), (3.0, 0.60)])
def test_volumen_de_grava_segun_el_modulo_de_finura(mf, volumen):
    m = DisenoMezclaACI(21.0, zona_sismica="ALTA").calcular(modulo_finura=mf, masa_varillada_grueso_kgm3=1580)
    assert m["volumen_grueso_varillado_m3"] == pytest.approx(volumen)
    assert m["proporciones_por_m3"]["agregado_grueso_kg"] == pytest.approx(volumen * 1580)
    assert m["supuestos"] == []


@pytest.mark.parametrize("fc", [17, 21, 28, 35])
@pytest.mark.parametrize("tma", [9.5, 12.5, 19, 25, 37.5, 50])
def test_la_arena_queda_en_un_rango_real_y_los_volumenes_cierran(fc, tma):
    m = DisenoMezclaACI(fc, tamaño_max_agregado_mm=tma, zona_sismica="BAJA").calcular()
    p = m["proporciones_por_m3"]
    assert 400 < p["agregado_fino_kg"] < 1100
    v = p["agua_kg"] / 1000 + p["cemento_kg"] / 3150 + p["agregado_grueso_kg"] / 2700 + p["agregado_fino_kg"] / 2650
    assert v + m["aire_atrapado_pct"] / 100 == pytest.approx(1.0, abs=2e-4)


def test_mezcla_sin_espacio_para_la_arena_se_rechaza():
    with pytest.raises(ValueError, match="arena"):
        DisenoMezclaACI(35.0, tamaño_max_agregado_mm=9.5, asentamiento_mm=150, zona_sismica="BAJA").calcular(
            densidad_grueso=1.0, masa_varillada_grueso_kgm3=990, modulo_finura=1.0)
    with pytest.raises(ValueError, match="vacíos"):
        DisenoMezclaACI(21.0, zona_sismica="ALTA").calcular(masa_varillada_grueso_kgm3=2700)
    with pytest.raises(ValueError, match="finito"):
        DisenoMezclaACI(21.0, zona_sismica="ALTA").calcular(densidad_fino=math.nan)


def test_agregados_con_masas_imposibles_se_rechazan():
    with pytest.raises(ValidationError, match="masa seca"):
        mg.AgregadoGruesoRequest(id_muestra="A", masa_sss_g=2000, masa_seca_g=2200, masa_sumergida_g=1200)
    with pytest.raises(ValidationError, match="masa sumergida"):
        mg.AgregadoGruesoRequest(id_muestra="A", masa_sss_g=2000, masa_seca_g=1950, masa_sumergida_g=1980)
    with pytest.raises(ValidationError, match="masa seca"):
        mg.AgregadoFinoRequest(id_muestra="F", masa_sss_g=1000, masa_seca_g=1010, masa_frasco_agua=670, masa_frasco_agua_muestra=1290,
                               modulo_finura=2.7)
    with pytest.raises(ValidationError, match="picnómetro"):
        mg.AgregadoFinoRequest(id_muestra="F", masa_sss_g=500, masa_seca_g=490, masa_frasco_agua=670, masa_frasco_agua_muestra=1200,
                               modulo_finura=2.7)


def test_la_absorcion_se_compara_sin_redondear():
    # (2000 − 1941,67)/1941,67 = 3,0041 %: redondeado a 3,00 «cumplía» el máximo de 3 %
    r = mg.verificar_agregado_grueso(mg.AgregadoGruesoRequest(
        id_muestra="A", masa_sss_g=2000, masa_seca_g=1941.67, masa_sumergida_g=1210, perdida_LA_pct=30))
    assert r["veredicto"].startswith("NO CUMPLE") and "3.004" in r["fallas"][0]


def _cilindro(fecha, fc, muestra=None, n=1):
    area = math.pi * 150 ** 2 / 4
    return mg.CilindroInput(id_cilindro=f"C{fecha}-{n}", fecha_colada=fecha, fecha_ensayo=date.fromordinal(fecha.toordinal() + 28),
                            edad_dias=28, diametro_mm=150, carga_kN=fc * area / 1000, muestra=muestra)


def test_un_solo_cilindro_no_tiene_dispersion():
    r = mg.analizar_concreto(mg.ConcretoRequest(fc_diseno_MPa=21, zona_sismica="ALTA", cilindros=[_cilindro(date(2026, 1, 5), 25)]))
    e = next(iter(r["estadisticas"].values())) if isinstance(r["estadisticas"], dict) else r["estadisticas"][0]
    assert e["cv_pct"] is None and e["desv_std_MPa"] is None and "NO EVALUABLE" in e["calidad_control"]


def test_la_misma_etiqueta_en_dos_coladas_no_es_la_misma_muestra():
    cil = [_cilindro(f, fc, "M1", n) for f, fc in ((date(2026, 1, 5), 28), (date(2026, 2, 5), 16)) for n in (1, 2)]
    r = mg.analizar_concreto(mg.ConcretoRequest(fc_diseno_MPa=21, zona_sismica="ALTA", cilindros=cil))
    ens = r["conformidad"]["ensayos"]
    assert [round(e["fc_MPa"], 1) for e in ens] == [28.0, 16.0]      # antes un solo ensayo de 22 MPa


@pytest.mark.parametrize("cambio", [{"slump_mm": -10}, {"slump_mm": 400}, {"temperatura_C": -200}, {"hora_toma": "x"}])
def test_asentamiento_imposible(cambio):
    base = dict(id_muestra="S", hora_toma="08:00", slump_mm=75, temperatura_C=28)
    mg.SlumpInput(**base)
    mg.SlumpInput(**{**base, "hora_toma": "N/A"})          # lo que manda la web cuando no se anotó
    with pytest.raises(ValidationError, match=next(iter(cambio))):
        mg.SlumpInput(**{**base, **cambio})


def test_proctor_tipo_y_densidad_de_campo():
    pts = [(8.0, 1.82), (10.0, 1.93), (12.0, 1.90)]
    for malo in ({"tipo": "OTRO"}, {"densidad_campo_gcm3": 1e9}, {"densidad_campo_gcm3": 0}):
        with pytest.raises(ValidationError, match=next(iter(malo))):
            mg.ProctorRequest(id_muestra="P", puntos=pts, **malo)


def test_diametros_y_tamices_de_la_misma_curva():
    ok = dict(pasa_200_pct=4, pasa_4_pct=70, d10=0.2, d30=0.8, d60=3.0)
    mg.USCSRequest(**ok)
    with pytest.raises(ValidationError, match="D10"):
        mg.USCSRequest(**{**ok, "pasa_200_pct": 15, "d10": 1.0, "d30": 2.0})
    with pytest.raises(ValidationError, match="D60"):
        mg.USCSRequest(**{**ok, "d60": 9.0})
    mg.USCSRequest(pasa_200_pct=10, pasa_4_pct=60, d10=0.075, d30=0.8, d60=4.75)     # justo en los tamices


def test_espectro_rechaza_codigo_de_otro_municipio():
    with pytest.raises(ValueError, match="08001"):
        EspectroRequest(codigo_dane="08001", municipio="Cali", perfil_suelo="D", grupo_uso="I")


def test_espectro_con_periodos_criticos_mas_alla_de_10_s():
    # Av·Fv/(Aa·Fa) con Aa 0,01 y Av 0,30 pone TC cerca de 16 s: antes el propio motor se rechazaba
    r = espectro_diseno(EspectroRequest(aa=0.01, av=0.30, perfil_suelo="E", grupo_uso="I"))
    curva = r["curva"] if isinstance(r, dict) else r.curva
    ts = [p["T_s"] if isinstance(p, dict) else p.T_s for p in curva]
    assert ts and max(ts) <= 10.0
