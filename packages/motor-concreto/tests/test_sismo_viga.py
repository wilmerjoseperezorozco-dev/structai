import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.sismo_viga import DemandaSismica, momento_probable, verificar_sismico
from src.viga import GAMMA_CONCRETO_REFORZADO_KN_M3, Cargas, Materiales, Seccion

M = Materiales(21.0, 420.0, 420.0)
CARGAS = Cargas(18.0, 10.0, 6.0)


def sec(**kw):
    base = dict(b=250, h=700, barras_n=3, barras_dia="6", estribo_dia="3", estribo_s=150, barras_sup_n=3)
    base.update(kw)
    return Seccion(**base)


def por_nombre(vs, prefijo):
    return next(v for v in vs if v.nombre.startswith(prefijo))


def _mpr_doble_a_mano(As, As2, b, d, dp, fc, fy):
    """Solución cerrada (cuadrática en c) con el acero a compresión elástico y dentro del bloque:
    0,85·f'c·b·β1·c + As'·(Es·0,003·(c − d')/c − 0,85·f'c) = As·fy  ⇒  A·c² + B·c + C = 0."""
    b1 = 0.85                                    # f'c = 21 MPa
    A = 0.85 * fc * b * b1
    B = As2 * (600.0 - 0.85 * fc) - As * fy
    C = -As2 * 600.0 * dp
    c = (-B + math.sqrt(B * B - 4 * A * C)) / (2 * A)
    fs2 = 600.0 * (c - dp) / c
    assert -fy < fs2 < fy and b1 * c > dp          # la rama supuesta es la correcta
    a = b1 * c
    return (0.85 * fc * b * a * (d - a / 2) + As2 * (fs2 - 0.85 * fc) * (d - dp)) / 1e6


def test_momento_probable_a_mano():
    """C.21.7.2.1: 1,25·fy; con la capa superior a compresión (#559 lote 2b, S-05)."""
    s = sec()
    As = 3 * math.pi / 4 * 19.1**2
    fy = 525.0
    a = As * fy / (0.85 * 21 * 250)
    una_capa = As * fy * (s.d - a / 2) / 1e6
    esperado = _mpr_doble_a_mano(As, As, 250, s.d, s.h - s.d, 21.0, fy)
    assert momento_probable(s, M) == pytest.approx(esperado, rel=1e-9)
    assert esperado > una_capa                      # la segunda capa sube Mpr y con él Ve (lado de la demanda)


def test_mpr_por_cara_con_armado_asimetrico_559():
    """#559 lote 2b, S-04: Mpr⁻ usa las barras superiores; antes ambos extremos usaban las inferiores."""
    s = sec(barras_n=3, barras_sup_n=6)
    A1 = math.pi / 4 * 19.1**2
    assert momento_probable(s, M, "inferior") == pytest.approx(_mpr_doble_a_mano(3 * A1, 6 * A1, 250, s.d, s.h - s.d, 21.0, 525.0), rel=1e-9)
    assert momento_probable(s, M, "superior") > 1.8 * momento_probable(s, M, "inferior")


def test_cortante_por_capacidad_a_mano():
    """C.21.5.4.1: Ve con Mpr."""
    vs = verificar_sismico(sec(), M, CARGAS, DemandaSismica(5.6))
    v = por_nombre(vs, "Cortante por capacidad")
    # Ve = (Mpr⁺ + Mpr⁻)/ln + wu_grav·ln/2, con Mpr de dos capas (S-05); armado simétrico ⇒ Mpr⁺ = Mpr⁻.
    s = sec()
    A1 = math.pi / 4 * 19.1**2
    mpr = _mpr_doble_a_mano(3 * A1, 3 * A1, 250, s.d, s.h - s.d, 21.0, 525.0)
    wu = 1.2 * (18.0 + GAMMA_CONCRETO_REFORZADO_KN_M3 * 0.25 * 0.70) + 10.0
    assert v.demanda == pytest.approx(2 * mpr / 5.6 + wu * 5.6 / 2, rel=1e-9)
    assert v.cumple


def test_vc_se_conserva_si_el_cortante_sismico_es_menos_de_la_mitad_de_ve():
    # 95,1 kN sismico < 0,5 * 197,7 = 98,9 kN -> C.21.5.4.2 no permite Vc = 0
    v = por_nombre(verificar_sismico(sec(), M, CARGAS, DemandaSismica(5.6)), "Cortante por capacidad")
    s = sec()
    vc = 0.17 * math.sqrt(21) * s.b * s.d / 1000
    vs_kn = s.Av * 420 * s.d / 150 / 1000
    assert v.capacidad == pytest.approx(0.75 * (vc + vs_kn), rel=1e-6)


def test_vc_se_anula_si_el_cortante_sismico_es_la_mitad_o_mas_de_ve():
    """C.21.5.4.2."""
    # sin cargas de servicio: 95,1 kN sismico >= 0,5 * Ve -> Vc = 0 (C.21.5.4.2)
    v = por_nombre(verificar_sismico(sec(), M, Cargas(0.0, 0.0, 6.0), DemandaSismica(5.6)), "Cortante por capacidad")
    s = sec()
    vs_kn = s.Av * 420 * s.d / 150 / 1000
    assert v.capacidad == pytest.approx(0.75 * vs_kn, rel=1e-6)


def test_ancho_menor_de_250_con_h_grande_falla():
    # mín(0,3h; 250) = 250 si h >= 833 ; con b=200 y h=700 -> 0,3h=210 > 200 falla
    v = por_nombre(verificar_sismico(sec(b=200), M, CARGAS, DemandaSismica(5.6)), "Ancho b")
    assert not v.cumple


def test_luz_libre_menor_de_4d_falla():
    v = por_nombre(verificar_sismico(sec(), M, CARGAS, DemandaSismica(2.0)), "Luz libre")
    assert not v.cumple


def test_estribos_muy_separados_fallan_confinamiento():
    v = por_nombre(verificar_sismico(sec(estribo_s=250), M, CARGAS, DemandaSismica(5.6)), "Separación de confinamiento")
    assert not v.cumple


def test_sin_barras_superiores_incumple_continuidad():
    """C.21.5.2.1: dos barras continuas arriba y abajo."""
    v = por_nombre(verificar_sismico(sec(barras_sup_n=0), M, CARGAS, DemandaSismica(5.6)), "≥ 2 barras")
    assert not v.cumple


def test_momento_de_apoyo_del_analisis_se_verifica_solo_si_se_entrega():
    sin = verificar_sismico(sec(), M, CARGAS, DemandaSismica(5.6))
    con = verificar_sismico(sec(), M, CARGAS, DemandaSismica(5.6, momento_apoyo_kn_m=400.0))
    assert not any(v.nombre.startswith("Flexión en el apoyo") for v in sin)
    assert not por_nombre(con, "Flexión en el apoyo").cumple


def test_s04_flexion_de_apoyo_usa_las_barras_superiores_559():
    """Caso de Codex: 5 inferiores y 2 superiores, envolvente de 130 kN·m en la cara. Antes se publicaba φMn de las
    inferiores (≈ 155 kN·m) y pasaba; con las 2 superiores φMn ≈ 65 kN·m y no cumple."""
    from dataclasses import replace
    from src.viga import momento_nominal
    s = Seccion(300, 500, 5, "5", "3", 100, barras_sup_n=2)
    m = Materiales(28.0)
    v = por_nombre(verificar_sismico(s, m, Cargas(2, 2, 5), DemandaSismica(5, 130)), "Flexión en el apoyo")
    assert v.capacidad == pytest.approx(momento_nominal(replace(s, barras_n=2), m)[0], rel=1e-12)
    assert v.capacidad < 70 and not v.cumple


@pytest.mark.parametrize("ln,m_apoyo", [(0.0, None), (-1.0, None), (math.nan, None), (5.0, -1000.0), (5.0, math.nan)])
def test_s06_luz_nula_o_envolvente_negativa_se_rechaza_559(ln, m_apoyo):
    """Antes: ln = 0 terminaba en ZeroDivisionError y −1000 kN·m pasaba frente a cualquier capacidad."""
    with pytest.raises(ValueError):
        DemandaSismica(ln, m_apoyo)
