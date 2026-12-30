"""Contrato uniforme de motor-estructural (#357) y verificación del nudo con NSR-10 C.21.7 (#418 F3c): caso A de F1
(cortante) y caso A de F3b (refuerzo transversal), publicados en el issue antes de implementar."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import numpy as np
import pytest

from src.contrato_api import resultados_estribos, resultados_nudo
from src.load_engine import CARGAS_GRAVEDAD_DEFAULT, ZONA_SISMICA_ATLANTICO, calcular_demanda_cortante_nudo
from src.models import AnalisisNudoResponse, ChequeoNSR10, InspeccionEstribosResponse
from src.nudo_c217 import EntradaNudo, verificar_nudo
from src.vision_engine import InfracortexVisionSensor

# caso A de F1: nudo interior 500×500 confinado en las cuatro caras, vigas 400×600 con As⁻ 1136 y As⁺ 852, Vcol 150 kN
CASO_A = EntradaNudo(fc=28, fy=420, fyt=420, hc=500, bc=500, bw=400, h_viga=600, confinamiento="cuatro_caras",
                     bw_otro_lado=400, bw_ortogonal_1=400, bw_ortogonal_2=400,       # #559 N-03: geometría de las 4 caras
                     as_neg_izq=1136, as_pos_izq=852, as_neg_der=1136, as_pos_der=852, vcol_kn=150)


def _nudo(e=CASO_A, xi_pct=5.0):
    demanda = calcular_demanda_cortante_nudo(CARGAS_GRAVEDAD_DEFAULT, ZONA_SISMICA_ATLANTICO, altura_piso_mm=3000.0,
                                             xi_pct=xi_pct)
    chequeo = verificar_nudo(e)
    return demanda, chequeo, resultados_nudo(demanda, chequeo, e, num_pisos=3)


def test_caso_a_cortante_y_refuerzo_c_21_7():
    _, ch, r = _nudo()
    assert ch["Vu_nudo_kN"] == pytest.approx(893.70, abs=0.01)             # 1,25·420·(1136 + 852) − 150 000 N
    assert ch["phi_Vn_kN"] == pytest.approx(1911.56, abs=0.01)             # 0,85·1,7·√28·500·500
    assert ch["gamma"] == 1.7 and ch["cumple_cortante"]
    assert (ch["s_nudo_mm"], ch["juegos_en_nudo"], ch["refuerzo_reducido_c21732"]) == (150, 4, True)   # C.21.7.3.2
    assert ch["cumple"] and ChequeoNSR10(**ch).cumple
    assert set(r) == {"aceleracion_espectral", "demanda_cortante", "verificacion_cortante_nudo",
                      "refuerzo_transversal_nudo"}
    assert r["verificacion_cortante_nudo"].valor["Vu_kN"] == ch["Vu_nudo_kN"]
    assert r["refuerzo_transversal_nudo"].valor["juegos_en_nudo"] == 4


def test_sin_cuatro_caras_pide_el_refuerzo_completo_c_21_7_3_1():
    e = EntradaNudo(**{**CASO_A.__dict__, "confinamiento": "tres_caras_o_dos_opuestas", "bw_ortogonal_2": None})
    ch = verificar_nudo(e)
    assert (ch["s_nudo_mm"], ch["juegos_en_nudo"], ch["refuerzo_reducido_c21732"]) == (75, 8, False)
    assert ch["gamma"] == 1.2


def test_nudo_que_no_cumple_el_cortante_c_21_7_4_1():
    # caso C de F1: viga excéntrica en columna ancha, 1000 mm² a un lado, γ 1,0 → φVn 467,4 kN < Vu 525 kN
    e = EntradaNudo(fc=21, fy=420, fyt=420, hc=400, bc=600, bw=250, h_viga=500, confinamiento="otro",
                    as_neg_izq=1000, as_pos_izq=500, x_mm=150)
    ch = verificar_nudo(e)
    assert ch["Vu_nudo_kN"] == pytest.approx(525.0) and ch["phi_Vn_kN"] == pytest.approx(467.42, abs=0.01)
    assert not ch["cumple_cortante"] and not ch["cumple"]


def test_viga_mas_ancha_que_la_columna_c_21_7_3_3():
    ch = verificar_nudo(EntradaNudo(**{**CASO_A.__dict__, "bw": 550, "confinamiento": "otro"}))
    assert not ch["cumple_refuerzo"]
    assert [v["norma"] for v in ch["verificaciones_refuerzo"] if not v["cumple"]] == ["C.21.7.3.3"]


def test_dmo_verifica_c_11_10_2_sin_cortante_516():
    # #516 reemplaza el rechazo de DMO de #418: C.21.3.5.12 → C.11.10.2, so = mín(8·19,1; 16·9,5; 500/3; 150) = 150
    e = EntradaNudo(**{**CASO_A.__dict__, "fc": 21, "h_viga": 500})
    ch = verificar_nudo(e, nivel="DMO")
    assert ch["Vu_nudo_kN"] is None and ch["cumple_cortante"] is None and ch["ldh_gancho_mm"] is None   # interior
    assert (ch["s_nudo_mm"], ch["juegos_en_nudo"]) == (150, 4)
    assert ch["Ash_req_mm2"] == pytest.approx(0.35 * 500 * 150 / 420, abs=0.05) and ch["cumple"]
    assert ChequeoNSR10(**ch).nivel == "DMO"
    d = calcular_demanda_cortante_nudo(CARGAS_GRAVEDAD_DEFAULT, ZONA_SISMICA_ATLANTICO, altura_piso_mm=3000.0)
    r = resultados_nudo(d, ch, e, num_pisos=3)
    assert set(r) == {"aceleracion_espectral", "demanda_cortante", "refuerzo_transversal_nudo"}
    assert "C.11.10.2" in r["refuerzo_transversal_nudo"].referencia_normativa


def test_capacidad_no_valida():
    with pytest.raises(ValueError, match="DES"):
        verificar_nudo(CASO_A, nivel="DMI")


@pytest.mark.parametrize("nivel,dia,cumple", [("DES", "6", True), ("DES", "7", False), ("DMO", "6", False)])
def test_anclaje_del_gancho_en_nudo_exterior_516(nivel, dia, cumple):
    # f'c 21, columna de 400: disponibles 360 mm; DES #6 324, #7 377; DMO #6 0,24·420/√21·19,1 = 420
    e = EntradaNudo(fc=21, fy=420, fyt=420, hc=400, bc=400, bw=300, h_viga=500, confinamiento="otro",
                    as_neg_izq=852, as_pos_izq=568, dia_viga=dia)
    ch = verificar_nudo(e, nivel=nivel)
    assert ch["disponible_gancho_mm"] == 360.0 and ch["cumple_anclaje"] is cumple
    assert not ch["cumple"] if not cumple else True
    d = calcular_demanda_cortante_nudo(CARGAS_GRAVEDAD_DEFAULT, ZONA_SISMICA_ATLANTICO, altura_piso_mm=3000.0)
    a = resultados_nudo(d, ch, e, num_pisos=3)["anclaje_gancho_nudo"]
    assert a.valor["cumple"] is cumple
    assert ("C.21.7.5.1" if nivel == "DES" else "C.12.5") in a.referencia_normativa


def test_contrato_advierte_demanda_de_plantilla_y_firma():
    _, _, r = _nudo()
    assert any("C.21.7.2.1" in a for a in r["demanda_cortante"].advertencias)
    assert any("Atlántico" in a for a in r["demanda_cortante"].advertencias)
    adv = " ".join(r["verificacion_cortante_nudo"].advertencias)
    assert "3/4" in adv and "firma el ingeniero" in adv
    assert "firma el ingeniero" in " ".join(r["refuerzo_transversal_nudo"].advertencias)


def test_nudo_amortiguamiento_distinto_de_5_queda_como_supuesto():
    _, _, r = _nudo(xi_pct=15.0)
    assert any("ξ = 15 %" in s for s in r["aceleracion_espectral"].supuestos)
    assert any("estudio de aislamiento" in a for a in r["aceleracion_espectral"].advertencias)


def test_estribos_resume_las_separaciones():
    sensor = InfracortexVisionSensor(s_max_diseno_mm=75.0, escala_mm_por_px=1.0)
    _, seps = sensor.analizar(np.full((500, 600, 3), 45, dtype=np.uint8), [60, 130, 200, 280, 390, 460])
    c = resultados_estribos(seps, 75.0, 1.0)["separacion_estribos"]
    assert c.valor == {"separacion_max_mm": 110.0, "s_max_diseno_mm": 75.0, "pares_medidos": 5, "fallos": 2,
                       "cumple": False}
    assert c.en_borde_dominio is False
    assert any("límite normativo" in a for a in c.advertencias)


def test_estribos_en_borde_y_cumple():
    sensor = InfracortexVisionSensor(s_max_diseno_mm=75.0, escala_mm_por_px=1.0)
    _, seps = sensor.analizar(np.full((300, 300, 3), 45, dtype=np.uint8), [10, 80, 150])
    c = resultados_estribos(seps, 75.0, 1.0)["separacion_estribos"]
    assert c.valor["cumple"] is True and c.valor["separacion_max_mm"] == 70.0
    assert c.en_borde_dominio is True  # 70/75 = 0.93


def test_los_modelos_de_respuesta_aceptan_el_contrato_y_lo_dejan_opcional():
    _, _, r = _nudo()
    campos = AnalisisNudoResponse.model_fields
    assert "resultados" in campos and campos["resultados"].default is None
    assert InspeccionEstribosResponse.model_fields["resultados_contrato"].default is None
    from src.models import ResultadoMotor
    assert all(isinstance(x, ResultadoMotor) for x in r.values())



def test_zona_con_r_invalido_se_rechaza_681():
    import pytest

    from src.load_engine import CARGAS_GRAVEDAD_DEFAULT, ZONA_SISMICA_ATLANTICO, calcular_demanda_cortante_nudo
    cargas = {**CARGAS_GRAVEDAD_DEFAULT, "numero_pisos": 3}
    assert calcular_demanda_cortante_nudo(cargas, ZONA_SISMICA_ATLANTICO)["Vs_basal_N"] > 0
    for r in (0, -5, float("nan"), float("inf"), True):
        with pytest.raises(ValueError, match="'R'"):
            calcular_demanda_cortante_nudo(cargas, {**ZONA_SISMICA_ATLANTICO, "R": r})


def test_viga_excentrica_reduce_el_nudo_418():
    """bc = hc = 500, bw = 300: centrada bj = 500; con el eje a 100 mm del lado, bj = 200 y la resistencia baja en esa proporción."""
    from src.nudo_c217 import EntradaNudo, verificar_nudo
    kw = dict(fc=28, fy=420, fyt=420, hc=500, bc=500, bw=300, h_viga=500, as_neg_izq=600, as_pos_izq=600)
    c, x = verificar_nudo(EntradaNudo(**kw)), verificar_nudo(EntradaNudo(**kw, x_mm=100))
    assert (c["bj_mm"], x["bj_mm"]) == (500, 200)
    assert abs(x["phi_Vn_kN"] / c["phi_Vn_kN"] - 0.4) < 1e-3
