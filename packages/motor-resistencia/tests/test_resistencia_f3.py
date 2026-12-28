"""F3 de motor-resistencia (#1239): carga combinada, pandeo y ejes hiperestáticos, contra cálculo a mano."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import (SolicitudCombinada, SolicitudEje, SolicitudPandeo, combinada_contrato, eje_contrato,  # noqa: E402
                 pandeo_contrato)

CERO = dict(n_kn=0, mx_knm=0, my_knm=0, t_knm=0, vx_kn=0, vy_kn=0)


def comb(sec, x, y, **d):
    return combinada_contrato(SolicitudCombinada(seccion=sec, x_mm=x, y_mm=y, **{**CERO, **d})).valor


def test_eje_con_flexion_y_torsion_en_la_fibra_superior():
    """d = 60, M = 1 kN·m, T = 1,5 kN·m en (0, 30): σ = −32M/(πd³), τ = 16T/(πd³) (dirección −x).
    von Mises √(σ² + 3τ²); Tresca 2√((σ/2)² + τ²)."""
    d = 60
    v = comb(dict(tipo="circular_maciza", d_mm=d), 0, 30, mx_knm=1, t_knm=1.5,
             material=dict(tipo="ductil", fy_mpa=250))
    s, t = -32e6 / (math.pi * d ** 3), 16 * 1.5e6 / (math.pi * d ** 3)
    assert v.sigma_z_mpa == pytest.approx(s) and v.tau_zx_mpa == pytest.approx(-t) and v.tau_zy_mpa == pytest.approx(0)
    c = {x.criterio: x for x in v.estado.criterios}
    assert c["von_mises"].esfuerzo_equivalente_mpa == pytest.approx(math.sqrt(s * s + 3 * t * t))
    assert c["tresca"].esfuerzo_equivalente_mpa == pytest.approx(2 * math.hypot(s / 2, t))


def test_cortante_en_el_eje_neutro():
    """Rectángulo 100 × 200, Vy = 30 kN en el centro: τ = 1,5V/A = 2,25 MPa. Círculo d = 100: τ = 4V/(3A)."""
    v = comb(dict(tipo="rectangular_maciza", b_mm=100, h_mm=200), 0, 0, vy_kn=30)
    assert v.tau_zy_mpa == pytest.approx(2.25)
    c = comb(dict(tipo="circular_maciza", d_mm=100), 0, 0, vy_kn=30)
    assert c.tau_zy_mpa == pytest.approx(4 * 30e3 / (3 * math.pi * 50 ** 2))


def test_axial_y_flexion_biaxial_en_esquina():
    v = comb(dict(tipo="rectangular_maciza", b_mm=100, h_mm=200), 50, -100, n_kn=-50, mx_knm=2, my_knm=1)
    A, ix, iy = 2e4, 100 * 200 ** 3 / 12, 200 * 100 ** 3 / 12
    assert v.sigma_z_mpa == pytest.approx(-50e3 / A + 2e6 * 100 / ix - 1e6 * 50 / iy)


def test_combinada_entradas_invalidas():
    with pytest.raises(ValueError, match="fuera de la sección"):
        comb(dict(tipo="circular_hueca", d_ext_mm=100, d_int_mm=80), 0, 10)
    with pytest.raises(ValidationError):
        comb(dict(tipo="rectangular_maciza", b_mm=100, h_mm=200), 0, 0, n_kn=2e6)          # cota de dominio


# ───────────── pandeo ─────────────
def pan(**d):
    base = dict(e_mpa=2e5, fy_mpa=250, area_mm2=2000, inercia_mm4=2e6)
    return pandeo_contrato(SolicitudPandeo(**{**base, **d})).valor


def test_euler_articulada():
    """I = 2e6, A = 2000 → r = 31,62; L = 4 m: KL/r = 126,5 > λc = π√(2E/fy) = 125,7 → Euler, Pcr = π²EI/L²."""
    v = pan(longitud_m=4, apoyos="articulado_articulado")
    assert v.regimen == "euler" and v.carga_critica_kn == pytest.approx(math.pi ** 2 * 2e5 * 2e6 / 4000 ** 2 / 1e3)
    assert v.esbeltez_transicion == pytest.approx(math.pi * math.sqrt(2 * 2e5 / 250))


def test_johnson_corta_y_k_por_apoyos():
    v = pan(longitud_m=2, apoyos="articulado_articulado")
    lam = 2000 / math.sqrt(1000)
    assert v.regimen == "johnson"
    assert v.esfuerzo_critico_mpa == pytest.approx(250 * (1 - 250 * lam ** 2 / (4 * math.pi ** 2 * 2e5)))
    ks = {a: pan(longitud_m=2, apoyos=a).k for a in
          ("empotrado_libre", "articulado_articulado", "empotrado_articulado", "empotrado_empotrado")}
    assert list(ks.values()) == sorted(ks.values(), reverse=True) and ks["empotrado_libre"] == 2


def test_pandeo_abstiene_y_amplifica():
    v = pan(longitud_m=4, apoyos="articulado_articulado", p_kn=300)
    assert v.abstencion.regla == "pandeo"
    v = pan(longitud_m=4, apoyos="articulado_articulado", p_kn=100, momento_knm=2, modulo_s_mm3=5e4)
    pcr = v.carga_critica_kn
    assert v.factor_amplificacion == pytest.approx(1 / (1 - 100 / pcr))
    assert v.sigma_viga_columna_mpa == pytest.approx(1e5 / 2000 + 2e6 * v.factor_amplificacion / 5e4)


def test_esbeltez_mayor_a_200_advierte():
    r = pandeo_contrato(SolicitudPandeo(e_mpa=2e5, fy_mpa=250, area_mm2=2000, inercia_mm4=2e6, longitud_m=4,
                                        apoyos="empotrado_libre"))
    assert r.valor.excede_esbeltez_200 and any("F.2.5.2" in a for a in r.advertencias)
    with pytest.raises(ValidationError):
        SolicitudPandeo(e_mpa=2e5, fy_mpa=250, area_mm2=2000, inercia_mm4=2e6, longitud_m=4,
                        apoyos="articulado_articulado", momento_knm=1)


# ───────────── eje hiperestático ─────────────
def eje(**d):
    return eje_contrato(SolicitudEje(**d)).valor


def test_eje_empotrado_en_ambos_extremos_reparte_por_rigidez():
    """Eje homogéneo con T en a = L/3: el tramo corto toma T·b/L = 2T/3 y el largo −T/3."""
    t = dict(seccion=dict(tipo="circular_maciza", d_mm=50), g_mpa=8e4)
    v = eje(tramos=[dict(longitud_m=1, **t), dict(longitud_m=2, **t)], pares=[dict(nudo=1, t_knm=3)],
            apoyos="empotrado_empotrado")
    assert [x.torsor_knm for x in v.tramos] == pytest.approx([2, -1])
    assert v.giros_nudos_rad[-1] == pytest.approx(0, abs=1e-15)
    assert v.tramos[0].tau_max_mpa == pytest.approx(16 * 2e6 / (math.pi * 50 ** 3))


def test_eje_escalonado_en_voladizo():
    v = eje(tramos=[dict(seccion=dict(tipo="circular_maciza", d_mm=60), longitud_m=1, g_mpa=8e4),
                    dict(seccion=dict(tipo="circular_hueca", d_ext_mm=60, d_int_mm=40), longitud_m=1, g_mpa=8e4)],
            pares=[dict(nudo=2, t_knm=1), dict(nudo=1, t_knm=-3)], apoyos="empotrado_libre")
    assert [x.torsor_knm for x in v.tramos] == pytest.approx([-2, 1]) and v.reaccion_izquierda_knm == pytest.approx(2)


def test_eje_abstiene_sobre_fluencia():
    v = eje(tramos=[dict(seccion=dict(tipo="circular_maciza", d_mm=20), longitud_m=1, g_mpa=8e4, tau_fluencia_mpa=145)],
            pares=[dict(nudo=1, t_knm=1)], apoyos="empotrado_libre")
    assert v.abstencion.regla == "fuera_rango_elastico"
