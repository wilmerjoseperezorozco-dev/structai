"""motor-resistencia (#1239) contra cálculo a mano."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import (SolicitudAxial, SolicitudEsfuerzos, SolicitudFlexionSeccion, SolicitudMaterial, SolicitudRecipiente,  # noqa: E402
                 SolicitudTorsion, axial_contrato, esfuerzos_contrato, flexion_contrato, material_contrato,
                 recipiente_contrato, torsion_contrato)


def ax(**d):
    return axial_contrato(SolicitudAxial(**d)).valor


# ───────────── axial ─────────────
def test_barra_escalonada_en_voladizo():
    """Tramo 1: L = 2 m, A = 1000 mm², E = 200000; tramo 2: L = 1, A = 500. P = 50 kN al final y −20 en el nudo 1.
    N1 = 30, N2 = 50 kN; δ = 30e3·2000/(2e5·1000) + 50e3·1000/(2e5·500) = 0,3 + 0,5 = 0,8 mm."""
    v = ax(tramos=[dict(longitud_m=2, area_mm2=1000, e_mpa=2e5), dict(longitud_m=1, area_mm2=500, e_mpa=2e5)],
           cargas=[dict(nudo=2, p_kn=50), dict(nudo=1, p_kn=-20)], apoyos="empotrado_libre")
    assert [t.normal_kn for t in v.tramos] == pytest.approx([30, 50])
    assert [t.esfuerzo_mpa for t in v.tramos] == pytest.approx([30, 100])
    assert v.desplazamientos_nudos_mm[-1] == pytest.approx(0.8)
    assert v.reaccion_izquierda_kn == pytest.approx(-30)


def test_barra_empotrada_con_carga_intermedia():
    """Barra homogénea entre muros, P en el tercio: los tramos toman 2P/3 en tracción y P/3 en compresión."""
    t = dict(area_mm2=1000, e_mpa=2e5)
    v = ax(tramos=[dict(longitud_m=1, **t), dict(longitud_m=2, **t)], cargas=[dict(nudo=1, p_kn=30)],
           apoyos="empotrado_empotrado")
    assert [x.normal_kn for x in v.tramos] == pytest.approx([20, -10])
    assert v.desplazamientos_nudos_mm[-1] == pytest.approx(0, abs=1e-12)
    assert v.residuo_equilibrio_kn == pytest.approx(0, abs=1e-12)


def test_temperatura_entre_muros_y_holgura():
    """Acero α = 12e-6, ΔT = 50 °C, L = 2 m, E = 2e5: σ = −EαΔT = −120 MPa. Con holgura 0,5 mm (libre 1,2 mm):
    cierra 0,7 mm → σ = −E·0,7/2000 = −70 MPa. Con holgura 2 mm no toca."""
    tr = [dict(longitud_m=2, area_mm2=100, e_mpa=2e5, alfa_por_c=12e-6, delta_t_c=50)]
    assert ax(tramos=tr, apoyos="empotrado_empotrado").tramos[0].esfuerzo_mpa == pytest.approx(-120)
    v = ax(tramos=tr, apoyos="empotrado_empotrado", holgura_mm=0.5)
    assert v.contacto_muro_derecho and v.tramos[0].esfuerzo_mpa == pytest.approx(-70)
    v = ax(tramos=tr, apoyos="empotrado_empotrado", holgura_mm=2)
    assert v.contacto_muro_derecho is False and v.tramos[0].esfuerzo_mpa == 0


def test_axial_abstiene_sobre_fluencia():
    tr = [dict(longitud_m=2, area_mm2=100, e_mpa=2e5, alfa_por_c=12e-6, delta_t_c=200, fy_mpa=250)]
    v = ax(tramos=tr, apoyos="empotrado_empotrado")
    assert v.abstencion.regla == "fuera_rango_elastico" and v.tramos is None


def test_axial_entradas_invalidas():
    with pytest.raises(ValueError, match="no existen"):
        ax(tramos=[dict(longitud_m=1, area_mm2=1, e_mpa=1)], cargas=[dict(nudo=2, p_kn=1)], apoyos="empotrado_libre")
    with pytest.raises(ValidationError):
        ax(tramos=[dict(longitud_m=1, area_mm2=1, e_mpa=1, alfa_por_c=1e-5)], apoyos="empotrado_libre")


# ───────────── torsión ─────────────
def tor(sec, **d):
    return torsion_contrato(SolicitudTorsion(seccion=sec, **d)).valor


def test_eje_macizo_y_hueco():
    """d = 50 mm, T = 1 kN·m: J = π·50⁴/32 = 613 592 mm⁴, τ = 16T/(πd³) = 40,74 MPa; φ con G = 80 GPa, L = 1 m."""
    v = tor(dict(tipo="circular_maciza", d_mm=50), t_knm=1, g_mpa=8e4, longitud_m=1)
    assert v.tau_max_mpa == pytest.approx(16e6 / (math.pi * 50 ** 3))
    assert v.angulo_giro_rad == pytest.approx(1e6 * 1000 / (8e4 * math.pi * 50 ** 4 / 32))
    h = tor(dict(tipo="circular_hueca", d_ext_mm=60, d_int_mm=40), t_knm=1, g_mpa=8e4, longitud_m=1)
    assert h.j_mm4 == pytest.approx(math.pi * (60 ** 4 - 40 ** 4) / 32)
    assert h.tau_max_mpa == pytest.approx(1e6 * 30 / h.j_mm4)


def test_bredt_tubo_rectangular():
    """Cajón 400 × 200 (línea media), t = 10 y 5: Am = 80000, q = T/(2Am) = 6,25 N/mm con T = 1 kN·m;
    τ = 0,625 y 1,25 MPa; J = 4Am²/(2·400/10 + 2·200/5) = 2,56e10/160 = 1,6e8 mm⁴.
    El mismo cajón a la mitad de tamaño (t/r equivalente 0,15) ya no es pared delgada y se abstiene."""
    v = tor(dict(tipo="cerrada_pared_delgada", area_encerrada_mm2=80000,
                 tramos=[dict(longitud_mm=400, espesor_mm=10), dict(longitud_mm=200, espesor_mm=5)] * 2),
            t_knm=1, g_mpa=8e4, longitud_m=2)
    assert v.flujo_cortante_n_mm == pytest.approx(6.25) and v.tau_max_mpa == pytest.approx(1.25)
    assert v.j_mm4 == pytest.approx(1.6e8)
    chico = tor(dict(tipo="cerrada_pared_delgada", area_encerrada_mm2=20000,
                     tramos=[dict(longitud_mm=200, espesor_mm=10), dict(longitud_mm=100, espesor_mm=5)] * 2),
                t_knm=1, g_mpa=8e4, longitud_m=2)
    assert chico.abstencion.regla == "no_es_pared_delgada"


def test_seccion_abierta_y_abstencion_de_pared_gruesa():
    """Tubo de 100 mm de radio medio, t = 5, cortado: J = 2πr·t³/3 = 26 180; mucho menor que cerrado (2πr³t)."""
    v = tor(dict(tipo="abierta_pared_delgada", tramos=[dict(longitud_mm=2 * math.pi * 100, espesor_mm=5)]),
            t_knm=0.01, g_mpa=8e4, longitud_m=1)
    assert v.j_mm4 == pytest.approx(2 * math.pi * 100 * 125 / 3)
    c = tor(dict(tipo="cerrada_pared_delgada", area_encerrada_mm2=math.pi * 100 ** 2,
                 tramos=[dict(longitud_mm=2 * math.pi * 100, espesor_mm=5)]), t_knm=0.01, g_mpa=8e4, longitud_m=1)
    assert c.j_mm4 == pytest.approx(2 * math.pi * 100 ** 3 * 5) and c.j_mm4 / v.j_mm4 > 1000
    g = tor(dict(tipo="cerrada_pared_delgada", area_encerrada_mm2=math.pi * 100 ** 2,
                 tramos=[dict(longitud_mm=2 * math.pi * 100, espesor_mm=20)]), t_knm=1, g_mpa=8e4, longitud_m=1)
    assert g.abstencion.regla == "no_es_pared_delgada"


# ───────────── flexión ─────────────
def flex(rects, **d):
    base = dict(mx_knm=0, my_knm=0, n_kn=0, vy_kn=0)
    return flexion_contrato(SolicitudFlexionSeccion(rectangulos=rects, **{**base, **d})).valor


R = lambda b, h, x, y, hueco=False, **k: dict(b_mm=b, h_mm=h, x_mm=x, y_mm=y, hueco=hueco, **k)  # noqa: E731


def test_viga_rectangular_flexion_y_cortante():
    """200 × 400, M = 50 kN·m: σ = M/S = 50e6/(200·400²/6) = 9,375 MPa (arriba compresión);
    V = 100 kN: τmáx = 1,5·V/A = 1,875 MPa en el eje neutro."""
    v = flex([R(200, 400, 0, 0)], mx_knm=50, vy_kn=100)
    assert v.sigma_min_mpa == pytest.approx(-9.375) and v.sigma_max_mpa == pytest.approx(9.375)
    top = [e for e in v.esfuerzos_esquinas if e.y_mm == 200]
    assert all(e.sigma_mpa == pytest.approx(-9.375) for e in top)
    assert v.tau_max_mpa == pytest.approx(1.875) and v.y_tau_max_mm == pytest.approx(0)
    assert v.residuo_relativo < 1e-12


def test_flexion_biaxial_mas_axial():
    """σ = N/A − Mx·y/Ix − My·x/Iy en la esquina (100, 200): con N = 100, Mx = 20, My = 10."""
    v = flex([R(200, 400, 0, 0)], mx_knm=20, my_knm=10, n_kn=100)
    A, ix, iy = 8e4, 200 * 400 ** 3 / 12, 400 * 200 ** 3 / 12
    esq = next(e for e in v.esfuerzos_esquinas if e.x_mm == 100 and e.y_mm == 200)
    assert esq.sigma_mpa == pytest.approx(1e5 / A - 20e6 * 200 / ix - 10e6 * 100 / iy)


def test_seccion_t_flujo_en_la_union_del_ala():
    """Ala 200 × 50 sobre alma 50 × 150: flujo en la unión q = V·Q_ala/I (conectores o soldadura)."""
    rs = [R(200, 50, 0, 175), R(50, 150, 0, 75)]
    v = flex(rs, vy_kn=40, cortes_y_mm=[150])
    a1, a2 = 1e4, 7500
    yc = (a1 * 175 + a2 * 75) / (a1 + a2)
    ix = 200 * 50 ** 3 / 12 + a1 * (175 - yc) ** 2 + 50 * 150 ** 3 / 12 + a2 * (75 - yc) ** 2
    q = a1 * (175 - yc)
    assert v.flujos[0].flujo_n_mm == pytest.approx(40e3 * q / ix)
    # en la unión el ancho cae de 200 a 50: τ se toma con el alma (el menor)
    union = next(c for c in v.cortante if c.y_mm == 150)
    assert union.ancho_mm == 50 and union.tau_mpa == pytest.approx(40e3 * q / (ix * 50))


def test_seccion_transformada_acero_madera():
    """Viga de madera 100 × 200 (E = 10 GPa) con platina de acero 100 × 10 abajo (E = 200 GPa, n = 20)."""
    rs = [R(100, 200, 0, 110, e_mpa=1e4), R(100, 10, 0, 5, e_mpa=2e5)]
    v = flex(rs, mx_knm=10)
    at = 100 * 200 + 20 * 100 * 10
    yc = (100 * 200 * 110 + 20 * 1000 * 5) / at
    assert v.yc_mm == pytest.approx(yc) and v.area_mm2 == pytest.approx(at)
    ix = 100 * 200 ** 3 / 12 + 2e4 * (110 - yc) ** 2 + 20 * (100 * 10 ** 3 / 12 + 1000 * (5 - yc) ** 2)
    acero = next(e for e in v.esfuerzos_esquinas if e.rectangulo == 1 and e.y_mm == 0)
    assert acero.sigma_mpa == pytest.approx(20 * 10e6 * yc / ix)


def test_seccion_l_asimetrica_no_entrega_cortante():
    v = flex([R(100, 10, 50, 5), R(10, 90, 5, 55)], mx_knm=1, vy_kn=5)
    assert v.ixy_mm4 != pytest.approx(0) and v.cortante is None
    assert v.eje_neutro_angulo_grados != pytest.approx(0)            # el eje neutro gira en flexión asimétrica


# ───────────── estados de esfuerzo ─────────────
def esf(**d):
    return esfuerzos_contrato(SolicitudEsfuerzos(**d)).valor


def test_mohr_plano():
    """σx = 80, σy = −40, τ = 25: C = 20, R = 65 → σ1 = 85, σ2 = −45, θp = ½·atan(50/120) = 11,31°."""
    v = esf(sigma_x_mpa=80, sigma_y_mpa=-40, tau_xy_mpa=25, angulos_grados=[30, 11.3099324740202])
    assert (v.sigma_1_plano_mpa, v.sigma_2_plano_mpa) == pytest.approx((85, -45))
    assert v.angulo_principal_grados == pytest.approx(math.degrees(0.5 * math.atan2(50, 120)))
    r = v.rotados[0]
    assert r.sigma_x_mpa + r.sigma_y_mpa == pytest.approx(40)                       # invariante
    assert v.rotados[1].tau_xy_mpa == pytest.approx(0, abs=1e-9) and v.rotados[1].sigma_x_mpa == pytest.approx(85)


def test_cortante_maximo_absoluto_fuera_del_plano():
    v = esf(sigma_x_mpa=100, sigma_y_mpa=60, tau_xy_mpa=0)
    assert v.tau_max_plano_mpa == pytest.approx(20) and v.tau_max_absoluto_mpa == pytest.approx(50)


def test_criterios_ductil_cortante_puro():
    """Cortante puro τ: Tresca 2τ, von Mises √3·τ."""
    v = esf(sigma_x_mpa=0, sigma_y_mpa=0, tau_xy_mpa=100, material=dict(tipo="ductil", fy_mpa=250))
    c = {x.criterio: x for x in v.criterios}
    assert c["tresca"].esfuerzo_equivalente_mpa == pytest.approx(200)
    assert c["von_mises"].esfuerzo_equivalente_mpa == pytest.approx(100 * math.sqrt(3))
    assert c["tresca"].factor_seguridad == pytest.approx(1.25)


def test_criterios_fragil():
    """σ1 = 10, σ3 = −50 con ft = 20, fc = 100: Rankine FS = 2; Coulomb-Mohr 1/(0,5 + 0,5) = 1."""
    v = esf(sigma_x_mpa=10, sigma_y_mpa=-50, tau_xy_mpa=0, material=dict(tipo="fragil", ft_mpa=20, fc_mpa=100))
    c = {x.criterio: x for x in v.criterios}
    assert c["rankine"].factor_seguridad == pytest.approx(2) and c["coulomb_mohr"].factor_seguridad == pytest.approx(1)


def test_estado_triaxial():
    v = esf(sigma_x_mpa=50, sigma_y_mpa=0, tau_xy_mpa=0, sigma_z_mpa=-30, tau_xz_mpa=0, tau_yz_mpa=0)
    assert v.principales_mpa == pytest.approx([50, 0, -30]) and v.tau_max_absoluto_mpa == pytest.approx(40)


# ───────────── recipientes y material ─────────────
def test_recipientes():
    """p = 2 MPa, r = 500, t = 10: cilindro σθ = 100, σL = 50; esfera 50."""
    c = recipiente_contrato(SolicitudRecipiente(forma="cilindrico", presion_mpa=2, radio_interior_mm=500,
                                                espesor_mm=10, fy_mpa=250)).valor
    assert (c.sigma_circunferencial_mpa, c.sigma_longitudinal_mpa) == pytest.approx((100, 50))
    assert c.sigma_von_mises_mpa == pytest.approx(math.sqrt(100 ** 2 - 100 * 50 + 50 ** 2))
    e = recipiente_contrato(SolicitudRecipiente(forma="esferico", presion_mpa=2, radio_interior_mm=500,
                                                espesor_mm=10)).valor
    assert e.sigma_circunferencial_mpa == pytest.approx(50)
    g = recipiente_contrato(SolicitudRecipiente(forma="cilindrico", presion_mpa=2, radio_interior_mm=50,
                                                espesor_mm=10)).valor
    assert g.abstencion.regla == "pared_gruesa" and g.sigma_circunferencial_mpa is None


def test_curva_elastoplastica():
    """E = 200 GPa, fy = 250 (εy = 0,00125), meseta hasta 0,02, endurece a 400 en 0,15 y rompe en 0,2."""
    pts = [(0, 0), (0.00125, 250), (0.02, 250), (0.15, 400), (0.2, 380)]
    v = material_contrato(SolicitudMaterial(puntos=[dict(deformacion=e, esfuerzo_mpa=s) for e, s in pts])).valor
    assert v.e_mpa == pytest.approx(2e5) and v.fy_mpa == pytest.approx(250) and v.fu_mpa == 400
    assert v.ductilidad == pytest.approx(0.2 / 0.00125) and v.clasificacion == "ductil"
    assert v.modulo_resiliencia_mpa == pytest.approx(250 ** 2 / 4e5)
    tenac = 0.00125 * 125 + 0.01875 * 250 + 0.13 * 325 + 0.05 * 390
    assert v.tenacidad_mpa == pytest.approx(tenac)


def test_curva_fragil_sin_fluencia():
    pts = [(0, 0), (0.0001, 3), (0.0002, 5.5), (0.0003, 7)]
    v = material_contrato(SolicitudMaterial(puntos=[dict(deformacion=e, esfuerzo_mpa=s) for e, s in pts])).valor
    assert v.fy_mpa is None and v.ductilidad is None and v.clasificacion == "fragil"
