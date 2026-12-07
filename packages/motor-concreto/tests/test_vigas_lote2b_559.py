"""#559 lote 2b (auditoría de Codex con GPT-6.2-Astra, verificada por Claude): vigas V-01, V-02, V-03, D-01..D-04.

Cada caso es el que reprodujo Codex; la expectativa se calcula a mano en el propio test (solución cerrada), no con el motor.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import diseno_viga as dv
from src import viga as v
from src.contrato_elementos import SolicitudVigaConcreto

M28 = v.Materiales(28.0)
SEC = v.Seccion(300, 500, 3, "5", "3", 100, barras_sup_n=3)


def test_v01_con_viva_pequena_gobierna_1_4d():
    """B.2.4-1: viga de 5 m, D adicional 20 kN/m, L = 1 kN/m. Antes cumple=True con Mu = 1,2D + 1,6L."""
    c = v.Cargas(20.0, 1.0, 5.0)
    d_tot = 20.0 + v.peso_propio_kn_m(300, 500)
    mu_14d = 1.4 * d_tot * 5.0**2 / 8                     # a mano: 102,94 kN·m
    assert mu_14d == pytest.approx(102.935, abs=0.01)
    r = v.verificar(SEC, M28, c)
    assert r.Mu == pytest.approx(mu_14d, rel=1e-12)
    phi_mn = v.momento_nominal(SEC, M28)[0]               # 95,70 kN·m < 102,94
    assert phi_mn < mu_14d and not r.cumple


def test_v01_con_viva_grande_sigue_1_2d_1_6l():
    c = v.Cargas(10.0, 15.0, 5.0)
    d_tot = 10.0 + v.peso_propio_kn_m(300, 500)
    assert v.combinacion_ultima(c, 300, 500)[0] == pytest.approx(1.2 * d_tot + 1.6 * 15.0, rel=1e-12)


def test_v02_altura_minima_con_fy_distinto_de_420():
    """Tabla C.9.5(a), nota: × (0,4 + fy/700). fy = 550, L = 6,2 m: 6200/16 × 1,1857 = 459,46 mm > 400 mm."""
    r = v.verificar(v.Seccion(300, 400, 3, "5", "3", 100), v.Materiales(28.0, 550.0), v.Cargas(1.0, 0.5, 6.2))
    h_min = next(x for x in r.verificaciones if x.nombre.startswith("Altura"))
    assert h_min.demanda == pytest.approx(6200 / 16 * (0.4 + 550 / 700), rel=1e-12)
    assert h_min.demanda == pytest.approx(459.46, abs=0.01) and not h_min.cumple
    assert v.factor_fy_altura_minima(420.0) == pytest.approx(1.0, abs=1e-15)     # sin cambio con fy = 420


@pytest.mark.parametrize("construir", [
    lambda: v.Cargas(20.0, 1.0, 0.0), lambda: v.Cargas(20.0, 1.0, -1.0), lambda: v.Cargas(math.nan, 1.0, 5.0),
    lambda: v.Cargas(20.0, math.inf, 5.0), lambda: v.Materiales(math.nan), lambda: v.Materiales(28.0, 0.0),
    lambda: v.Seccion(300, 0, 3, "5", "3", 100), lambda: v.Seccion(300, 500, 3, "5", "3", math.nan),
    lambda: v.Seccion(300, 50, 3, "5", "3", 100),       # d = 50 − 40 − 9,5 − 7,95 < 0
    lambda: v.beta1(math.nan),
])
def test_v03_entradas_imposibles_se_rechazan(construir):
    """Antes: L = 0 daba cumple=True con Vu negativo; beta1(NaN) = 0,65."""
    with pytest.raises(ValueError):
        construir()


def _caso_d01():
    """DMI 250×200, V = 69 kN (caso de Codex): Vs requerido supera 0,33√f'c·b·d ⇒ s ≤ d/4 ≈ 34 mm < S_MIN = 50 mm."""
    return dv.DemandaViga(4, 5, 5, 5, 69, 5, 2, 5)


def test_d01_ningun_armado_publica_estribos_mas_separados_que_lo_exigido():
    ds = dv.disenar(250, 200, _caso_d01(), "DMI", M28)
    for x in ds:
        d = 200 - 40 - v.DIAMETRO_MM[x.estribo_dia] - v.DIAMETRO_MM[x.dia] / 2
        base = math.sqrt(28.0) * 250 * d / 1000
        vs_req = max(0.0, 69 / 0.75 - 0.17 * base)
        s_max = d / 4 if vs_req > 0.33 * base else d / 2           # C.11.4.5.1/.3 a mano
        assert x.s_centro <= s_max + 1e-9, (x.dia, x.estribo_dia, x.s_centro, s_max)
        assert any(c.nombre.startswith("Separación de estribos") for c in x.verificaciones)


def test_d01_redondeo_ya_no_impone_el_piso():
    assert dv._s_redondeo(34.4) == 25.0 and dv._s_redondeo(99.0) == 75.0


def test_d02_capacidad_publicada_no_acredita_vs_sobre_0_66():
    """C.11.4.7.9: en cualquier armado publicado, φVn ≤ φ(Vc + 0,66√f'c·b·d)."""
    dem = dv.DemandaViga(6, 120, 40, 90, 160, 80, 30, 120)
    for nivel in ("DMI", "DMO", "DES"):
        for x in dv.disenar(300, 500, dem, nivel, M28, columna_c1=500, columna_c2=500):
            d = 500 - 40 - v.DIAMETRO_MM[x.estribo_dia] - v.DIAMETRO_MM[x.dia] / 2
            tope = 0.75 * (0.17 + 0.66) * math.sqrt(28.0) * 300 * d / 1000
            for c in x.verificaciones:
                if c.nombre.startswith("Cortante"):
                    assert c.capacidad <= tope + 1e-9, (nivel, c.nombre, c.capacidad, tope)


@pytest.mark.parametrize("campo", ["luz_libre_m", "M_neg_apoyo", "M_pos_apoyo", "V_max", "V_gravedad", "w_grav", "V_centro"])
@pytest.mark.parametrize("valor", [math.nan, math.inf, -1.0])
def test_d03_demanda_no_finita_o_negativa_se_rechaza(campo, valor):
    base = dict(luz_libre_m=5, M_neg_apoyo=40, M_pos_apoyo=10, M_pos_vano=30, V_max=170, V_gravedad=25, w_grav=10, V_centro=40)
    base[campo] = valor
    with pytest.raises(ValueError):
        dv.DemandaViga(**base)


def test_d03_dimensiones_no_finitas_se_rechazan():
    dem = dv.DemandaViga(5, 40, 10, 30, 170, 25, 10, 40)
    for b, h in ((math.nan, 500), (300, math.inf), (0, 500)):
        with pytest.raises(ValueError):
            dv.disenar(b, h, dem, "DMI", M28)


def test_d04_contrato_des_exige_columnas():
    cuerpo = dict(b_mm=300, h_mm=500, nivel="DES", materiales=dict(fc_mpa=28, fy_mpa=420, fyt_mpa=420), recubrimiento_mm=40,
                  demanda=dict(luz_libre_m=5, m_neg_apoyo_kn_m=40, m_pos_apoyo_kn_m=10, m_pos_vano_kn_m=30, v_max_kn=170,
                               v_gravedad_kn=25, w_gravedad_kn_m=10, v_centro_kn=40))
    with pytest.raises(ValueError, match="DES"):
        SolicitudVigaConcreto(**cuerpo)
    SolicitudVigaConcreto(**cuerpo, columna_c1_mm=500, columna_c2_mm=500)
