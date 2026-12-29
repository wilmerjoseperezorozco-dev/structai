import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.diseno_viga import DemandaViga, disenar
from src.viga import AREA_MM2, DIAMETRO_MM, Materiales

M = Materiales(21.0, 420.0, 420.0)
DEM = DemandaViga(luz_libre_m=5.6, M_neg_apoyo=180.0, M_pos_apoyo=90.0, M_pos_vano=100.0,
                  V_max=150.0, V_gravedad=100.0, w_grav=36.0, V_centro=90.0)


def mn(As, b, d, fy):
    a = As * fy / (0.85 * 21.0 * b)
    return As * fy * (d - a / 2) / 1e6


def test_hay_diseno_en_los_tres_niveles():
    for nivel in ("DMI", "DMO", "DES"):
        assert disenar(300, 600, DEM, nivel, M, columna_c1=400, columna_c2=400)


def test_diseno_dmi_300x600_a_mano_f01_559():
    """#559 F-01: antes se comprobaba `all(x.cumple)` sobre una lista que `disenar` ya había filtrado por `cumple`
    (tautología). Ahora, valores literales calculados a mano para el primer diseño (#5, estribo #3, recubrimiento 40):
      d = 600 − 40 − 9,5 − 15,9/2 = 542,55 mm;  Ab(#5) = π/4·15,9² = 198,557 mm²;  β1 = 0,85 (f'c = 21)
      Superior, Mu = 180 kN·m (C.10.2, φ = 0,90):
        4#5: As = 794,23, a = 794,23·420/(0,85·21·300) = 62,29 mm, φMn = 153,53 kN·m < 180  ⇒ no alcanza
        5#5: As = 992,78, a = 77,87 mm, φMn = 0,9·992,78·420·(542,55 − 38,93) = 188,99 kN·m ≥ 180
      Inferior, Mu = 100 kN·m: 3#5 = 595,67 mm², a = 46,72 mm, φMn = 116,90 kN·m; As,mín = (1,4/420)·300·542,55
        = 542,55 mm² (C.10.5.1), así que 2#5 (397,1 mm²) no basta ni por mínimo.
      Cortante (C.11.2.1.1, C.11.4.7.2): Vc = 0,17·√21·300·542,55 = 126,80 kN; Vs = 2·70,88·420·542,55/250
        = 129,22 kN; φ(Vc + Vs) = 0,75·256,02 = 192,01 kN ≥ 150; s,máx = d/2 = 271,27 mm (C.11.4.5.1)."""
    x = disenar(300, 600, DEM, "DMI", M)[0]
    assert (x.dia, x.estribo_dia, x.n_sup, x.n_inf, x.s_centro) == ("5", "3", 5, 3, 250.0)
    v = {y.nombre: y for y in x.verificaciones}
    assert v["Flexión superior φMn ≥ Mu"].capacidad == pytest.approx(188.99, abs=0.01)
    assert v["Flexión inferior φMn ≥ Mu"].capacidad == pytest.approx(116.90, abs=0.01)
    assert v["Cortante φ(Vc+Vs) ≥ Vu"].capacidad == pytest.approx(192.01, abs=0.01)
    assert v["Separación de estribos s ≤ s,máx"].capacidad == pytest.approx(271.27, abs=0.01)
    # minimalidad: con una barra menos arriba (153,53 kN·m < 180) el motor no debe proponer el diseño
    assert not any(y.dia == "5" and y.n_sup == 4 for y in disenar(300, 600, DEM, "DMI", M))


def _mn_doble_independiente(As, As2, b, d, dp, fc, fy):
    """#559 S-05, cálculo independiente del motor: equilibrio de fuerzas con brentq (scipy) y fs' por compatibilidad."""
    from scipy.optimize import brentq
    b1 = min(0.85, max(0.65, 0.85 - 0.05 * (fc - 28.0) / 7.0))

    def fs2(c):
        return max(-fy, min(fy, 600.0 * (c - dp) / c))

    def resid(c):
        a = b1 * c
        return 0.85 * fc * b * a + As2 * (fs2(c) - (0.85 * fc if a > dp else 0.0)) - As * fy

    c = brentq(resid, 1e-6, d, xtol=1e-12)
    a = b1 * c
    return (0.85 * fc * b * a * (d - a / 2) + As2 * (fs2(c) - (0.85 * fc if a > dp else 0.0)) * (d - dp)) / 1e6


def test_cortante_por_capacidad_des_coincide_con_calculo_independiente():
    x = disenar(300, 600, DEM, "DES", M)[0]
    d = 600 - 40 - DIAMETRO_MM[x.estribo_dia] - DIAMETRO_MM[x.dia] / 2
    a1 = AREA_MM2[x.dia]
    m_sup = _mn_doble_independiente(x.n_sup * a1, x.n_inf * a1, 300, d, 600 - d, M.fc, 525.0)   # dos capas (#559 S-05)
    m_inf = _mn_doble_independiente(x.n_inf * a1, x.n_sup * a1, 300, d, 600 - d, M.fc, 525.0)
    assert m_sup >= mn(x.n_sup * a1, 300, d, 525.0) - 1e-9          # la segunda capa no baja Mpr
    ve = (m_sup + m_inf) / 5.6 + 36.0 * 5.6 / 2
    v = next(v for v in x.verificaciones if v.nombre.startswith("Cortante por capacidad"))
    assert v.demanda == pytest.approx(max(ve, 150.0), rel=1e-9)
    # C.21.1.3 → C.9.3.4(a): φ = 0,75 solo vale si Vn ≥ el cortante que desarrolla Mn (si no, φ = 0,60). Con Ve por
    # capacidad (Mpr = 1,25·fy) y φ·Vn ≥ Ve, se cumple con margen; aquí se comprueba en todos los diseños y niveles. #473.
    for nivel in ("DES", "DMO"):
        for x in disenar(300, 600, DEM, nivel, M):
            d = 600 - 40 - DIAMETRO_MM[x.estribo_dia] - DIAMETRO_MM[x.dia] / 2
            v_mn = (mn(x.n_sup * AREA_MM2[x.dia], 300, d, 420.0) + mn(x.n_inf * AREA_MM2[x.dia], 300, d, 420.0)) / 5.6 + 36.0 * 5.6 / 2
            vc = next(v for v in x.verificaciones if v.nombre.startswith("Cortante por capacidad"))
            assert vc.capacidad / 0.75 >= v_mn


def test_dmo_usa_mn_y_des_usa_mpr_asi_que_des_pide_mas_cortante():
    des = next(v for v in disenar(300, 600, DEM, "DES", M)[0].verificaciones if v.nombre.startswith("Cortante por capacidad"))
    dmo = next(v for v in disenar(300, 600, DEM, "DMO", M)[0].verificaciones if v.nombre.startswith("Cortante por capacidad"))
    assert des.demanda > dmo.demanda


def test_dmi_no_exige_confinamiento_ni_cuantia_sismica():
    nombres = [v.nombre for v in disenar(300, 600, DEM, "DMI", M)[0].verificaciones]
    assert not any("confinamiento" in n for n in nombres)
    assert not any("0,025" in n for n in nombres)


def test_ancho_minimo_dmo_200():
    assert disenar(190, 600, DEM, "DMO", M) == []
    assert disenar(200, 600, DEM, "DMO", M) != []


def test_ancho_minimo_des_es_el_menor_entre_0_3h_y_250():
    """C.21.5.1.3."""
    # h=1200 -> min(360; 250) = 250: b=240 no cumple ; h=600 -> min(180; 250) = 180: b=190 pasa la geometria
    assert disenar(240, 1200, DEM, "DES", M) == []
    assert disenar(190, 600, DEM, "DES", M) != []


def test_ancho_maximo_por_la_columna_c_21_5_1_4():
    # c1 = 550, c2 = 625/3 -> bmax = c2 + 2·min(c2; 0,75·c1) = 625. Hasta #471 se usaba c1 = c2 = 250, pero esa columna
    # no admite ninguna barra de viga en DES por C.21.7.2.3 (20·db > 250 mm desde #4), así que se cambió c1.
    c2 = 625 / 3
    assert disenar(700, 600, DEM, "DES", M, columna_c1=550, columna_c2=c2) == []
    assert disenar(600, 600, DEM, "DES", M, columna_c1=550, columna_c2=c2) != []


def test_nudo_des_columna_20_db_c_21_7_2_3():
    """#471: en DES la columna paralela a la viga mide ≥ 20·db de la barra de viga. Con 450 mm: #7 (444) sí, #8 (508) no."""
    dias_450 = {x.dia for x in disenar(300, 600, DEM, "DES", M, columna_c1=450, columna_c2=450)}
    dias_600 = {x.dia for x in disenar(300, 600, DEM, "DES", M, columna_c1=600, columna_c2=600)}
    assert "8" in dias_600 and "8" not in dias_450 and "7" in dias_450
    v = next(x for d in disenar(300, 600, DEM, "DES", M, columna_c1=450, columna_c2=450) for x in d.verificaciones if x.norma == "C.21.7.2.3")
    assert v.cumple and v.capacidad == 450
    # DMO y DES sin columna: sin cambio (C.21.7 es exclusivo de DES)
    assert "8" in {x.dia for x in disenar(300, 600, DEM, "DMO", M, columna_c1=300, columna_c2=300)}
    assert all(x.norma != "C.21.7.2.3" for d in disenar(300, 600, DEM, "DES", M) for x in d.verificaciones)


def test_luz_libre_menor_de_4d_no_admite_diseno_sismico():
    """C.21.5.1.2: ln ≥ 4d solo en DES (#505). Como d < h, el alcance ℓn > 4h de C.10.7.1 ya lo implica; la verificación
    se reporta en DES y no en DMO ni DMI."""
    justa = DemandaViga(2.5, 180, 90, 100, 150, 100, 36, 90)         # 4h = 2,4 m < ℓn
    for nivel in ("DMI", "DMO", "DES"):
        ds = disenar(300, 600, justa, nivel, M)
        assert ds
        for x in ds:
            v = [v for v in x.verificaciones if v.norma == "C.21.5.1.2"]
            assert (len(v) == 1 and v[0].cumple) if nivel == "DES" else not v


def test_viga_de_gran_altura_fuera_de_alcance_c_10_7_1():
    """C.10.7.1(a): con ℓn ≤ 4h no hay diseño en ningún nivel (#505); con ℓn > 4h la verificación aparece y cumple."""
    for ln in (2.0, 2.4):                                              # 4h = 2,4 m: el borde también queda fuera
        corta = DemandaViga(ln, 180, 90, 100, 150, 100, 36, 90)
        for nivel in ("DMI", "DMO", "DES"):
            assert disenar(300, 600, corta, nivel, M) == []
    for nivel in ("DMI", "DMO", "DES"):
        for x in disenar(300, 600, DEM, nivel, M):
            v = next(v for v in x.verificaciones if v.norma == "C.10.7.1")
            assert v.cumple and v.capacidad == pytest.approx(5.6) and v.demanda == pytest.approx(2.4)


def test_demanda_imposible_devuelve_vacio_por_cuantia_o_espacio():
    enorme = DemandaViga(5.6, 5000, 2000, 2000, 150, 100, 36, 90)
    assert disenar(300, 600, enorme, "DES", M) == []


def test_relacion_momento_positivo_negativo_se_respeta_en_des_y_dmo():
    """C.21.5.2.2 (DES) y C.21.3.4.4 (DMO)."""
    for nivel, k in (("DES", 0.5), ("DMO", 1 / 3)):
        for x in disenar(300, 600, DEM, nivel, M):
            d = 600 - 40 - DIAMETRO_MM[x.estribo_dia] - DIAMETRO_MM[x.dia] / 2
            assert mn(x.n_inf * AREA_MM2[x.dia], 300, d, 420.0) >= k * mn(x.n_sup * AREA_MM2[x.dia], 300, d, 420.0) - 1e-9


def test_confinamiento_es_mas_cerrado_que_la_zona_central_en_sismico():
    x = disenar(300, 600, DEM, "DES", M)[0]
    assert x.s_conf <= x.s_centro


def test_nivel_invalido():
    with pytest.raises(ValueError):
        disenar(300, 600, DEM, "DXX", M)


def test_estribos_confinamiento_2h_primero_a_50_mm():
    """C.21.5.3.1 (2h desde la cara), C.21.5.3.2 (primero a 50 mm; s ≤ mín(d/4; 8db; 24dest; 300)) y C.21.5.3.4 (centro ≤ d/2).

    A mano: ln = 5000, h = 500, s_conf = 100, s_centro = 200 → zona de 1000 mm a cada lado con ⌈950/100⌉ + 1 = 11
    estribos, y ⌈3000/200⌉ − 1 = 14 en el centro: 36. #473."""
    from src.diseno_viga import _d, contar_estribos
    assert contar_estribos(5000, 500, 100, 200, True) == 2 * 11 + 14
    for x in disenar(300, 600, DEM, "DES", M, columna_c1=500, columna_c2=500):
        d = _d(600, x.dia, x.estribo_dia, 40.0)
        assert x.s_conf <= min(d / 4, 8 * DIAMETRO_MM[x.dia], 24 * DIAMETRO_MM[x.estribo_dia], 300) + 1e-9
        assert x.s_centro <= d / 2 + 1e-9


def test_lo_pedido_no_supera_lo_dispuesto_826():
    for nivel in ("DMI", "DMO", "DES"):
        for x in disenar(300, 600, DEM, nivel, M, columna_c1=500, columna_c2=500):
            for v in x.verificaciones:
                assert v.demanda <= v.capacidad * (1 + 1e-9), (nivel, v.nombre, v.demanda, v.capacidad)
