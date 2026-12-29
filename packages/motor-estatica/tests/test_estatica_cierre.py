"""Cierre de #1238: método de las secciones, barras nulas por inspección, armadura espacial, cuñas y catenaria
desnivelada, contra soluciones a mano."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import TypeAdapter, ValidationError

from src import (SolicitudArmadura, SolicitudArmadura3D, SolicitudCable, SolicitudFriccion,  # noqa: E402
                 armadura3d_contrato, armadura_contrato, cable_contrato, friccion_contrato)

P = lambda x, y: dict(x=x, y=y)  # noqa: E731
V = lambda x, y, z: dict(x=x, y=y, z=z)  # noqa: E731
NUDOS = [P(0, 0), P(3, 0), P(6, 0), P(3, 4)]
BARRAS = [dict(i=0, j=1), dict(i=1, j=2), dict(i=0, j=3), dict(i=3, j=2), dict(i=1, j=3)]
APOYOS = [dict(nudo=0, tipo="articulacion"), dict(nudo=2, tipo="rodillo", angulo_grados=90)]


def armadura(**kw):
    return armadura_contrato(SolicitudArmadura(**kw)).valor


def test_metodo_de_las_secciones_igual_al_de_los_nudos():
    """P = 10 abajo en el nudo 1: R0 = R2 = 5. Nudo 0: 5 + 0,8·F03 = 0 → F03 = −6,25; F01 = −0,6·F03 = 3,75.
    Nudo 1: F13 = 10. Se aíslan los nudos {0, 1}: cruzan 0–3, 1–2 y 1–3."""
    v = armadura(nudos=NUDOS, barras=BARRAS, apoyos=APOYOS, cargas=[dict(nudo=1, fx_kn=0, fy_kn=-10)],
                 corte=dict(barras=[2, 1, 4], nudos_lado=[0, 1]))
    f = {c.barra: c.fuerza_kn for c in v.seccion.barras}
    assert f == pytest.approx({2: -6.25, 1: 3.75, 4: 10.0})
    assert v.seccion.diferencia_max_con_nudos_kn < 1e-9


def test_corte_mal_planteado_se_rechaza():
    with pytest.raises(ValueError, match="exactamente las barras"):
        armadura(nudos=NUDOS, barras=BARRAS, apoyos=APOYOS, cargas=[dict(nudo=1, fx_kn=0, fy_kn=-10)],
                 corte=dict(barras=[2, 1], nudos_lado=[0, 1]))


def test_barras_nulas_por_inspeccion():
    """Carga en el nudo 3: el nudo 1 (sin carga) tiene 0–1 y 1–2 colineales → 1–3 es nula. Se agrega el nudo 4 con dos
    barras no colineales y sin carga → las dos son nulas."""
    nudos = NUDOS + [P(6, 4)]
    barras = BARRAS + [dict(i=3, j=4), dict(i=4, j=2)]
    v = armadura(nudos=nudos, barras=barras, apoyos=APOYOS, cargas=[dict(nudo=3, fx_kn=0, fy_kn=-10)])
    insp = {(i.barra, i.regla) for i in v.fuerza_nula_por_inspeccion}
    assert insp == {(4, "tres_barras_dos_colineales"), (5, "dos_barras_no_colineales"), (6, "dos_barras_no_colineales")}
    assert set(v.barras_fuerza_nula) == {4, 5, 6}


def tripode(**extra):
    R = 3.0
    base = [V(R * math.cos(a), R * math.sin(a), 0) for a in (0, 2 * math.pi / 3, 4 * math.pi / 3)]
    d = dict(nudos=base + [V(0, 0, 4)], barras=[dict(i=k, j=3) for k in range(3)],
             apoyos=[dict(nudo=k, tipo="rotula") for k in range(3)], cargas=[dict(nudo=3, fx_kn=0, fy_kn=0, fz_kn=-12)])
    d.update(extra)
    return armadura3d_contrato(SolicitudArmadura3D(**d)).valor


def test_tripode_a_mano():
    """Patas de 5 m (3 en planta, 4 de altura): 3·F·(4/5) = 12 → F = −5 kN. La pata comprimida empuja su base hacia
    afuera; el apoyo responde Rz = 4 y 3 hacia el centro (en la base de x = 3: Rx = −3)."""
    v = tripode()
    assert v.determinacion.clasificacion == "isostatica"
    assert [b.fuerza_kn for b in v.barras] == pytest.approx([-5, -5, -5])
    assert all(r.rz_kn == pytest.approx(4) for r in v.reacciones)
    assert v.reacciones[0].rx_kn == pytest.approx(-3) and v.reacciones[0].ry_kn == pytest.approx(0, abs=1e-12)


def test_armadura_espacial_hiperestatica_e_inestable():
    assert tripode(barras=[dict(i=k, j=3) for k in range(3)] + [dict(i=0, j=1)]).determinacion.clasificacion == "hiperestatica"
    plano = tripode(nudos=[V(0, 0, 0), V(4, 0, 0), V(0, 4, 0), V(1, 1, 0)])
    assert plano.determinacion.clasificacion == "inestable" and plano.abstencion.regla == "mecanismo"
    with pytest.raises(ValidationError, match="rótula no lleva"):
        SolicitudArmadura3D(nudos=[V(0, 0, 0), V(1, 0, 0)], barras=[dict(i=0, j=1)],
                            apoyos=[dict(nudo=0, tipo="rotula", direccion=V(0, 0, 1))])


def cuna(**kw):
    base = dict(modo="cuna", peso_bloque_kn=10, peso_cuna_kn=0, angulo_cuna_grados=10, mu_pared=0.3,
                mu_cuna_bloque=0.3, mu_piso=0.3)
    return friccion_contrato(TypeAdapter(SolicitudFriccion).validate_python({**base, **kw})).valor


def test_cuna_sin_friccion_es_w_tan_alfa():
    v = cuna(mu_pared=0, mu_cuna_bloque=0, mu_piso=0)
    assert v.p_subir_kn == pytest.approx(10 * math.tan(math.radians(10)))
    assert v.p_bajar_kn == pytest.approx(v.p_subir_kn) and not v.autobloqueante


def test_cuna_con_friccion_a_mano_y_autobloqueo():
    a, mu, W, Wc = math.radians(10), 0.3, 10.0, 2.0
    sx, cy = math.sin(a) + mu * math.cos(a), math.cos(a) - mu * math.sin(a)
    n2 = W / (cy - mu * sx)
    p = n2 * sx + mu * (n2 * cy + Wc)
    v = cuna(peso_cuna_kn=Wc)
    assert v.normales_subir.cuna_bloque_kn == pytest.approx(n2) and v.normales_subir.pared_kn == pytest.approx(n2 * sx)
    assert v.p_subir_kn == pytest.approx(p)
    assert v.p_bajar_kn < 0 and v.autobloqueante          # tan 10° = 0,18 < μ: hay que tirar de la cuña
    assert v.residuo_equilibrio < 1e-12


def test_cuna_que_se_traba_se_abstiene():
    with pytest.raises(ValueError, match="Abstención"):
        cuna(angulo_cuna_grados=50, mu_pared=0.6, mu_cuna_bloque=0.6, mu_piso=0.6)


def cable(**d):
    return cable_contrato(TypeAdapter(SolicitudCable).validate_python(d)).valor


def test_catenaria_por_longitud_coincide_con_la_de_flecha():
    v1 = cable(modo="catenaria", apoyo_a=P(0, 0), apoyo_b=P(100, 0), w0_kn_m=2, flecha_m=10)
    v2 = cable(modo="catenaria", apoyo_a=P(0, 0), apoyo_b=P(100, 0), w0_kn_m=2, longitud_m=v1.longitud_m)
    assert v2.tension_horizontal_kn == pytest.approx(v1.tension_horizontal_kn, rel=1e-9)
    assert v2.flecha_max_bajo_cuerda_m == pytest.approx(10, rel=1e-9)


def test_catenaria_desnivelada():
    """Propiedad de la catenaria: T = w0·(y − k), así que TB − TA = w0·(yB − yA); además RyA + RyB = w0·S."""
    w0, S = 1.5, 130.0
    v = cable(modo="catenaria", apoyo_a=P(0, 0), apoyo_b=P(100, 30), w0_kn_m=w0, longitud_m=S)
    assert v.reaccion_b.tension_kn - v.reaccion_a.tension_kn == pytest.approx(w0 * 30, rel=1e-9)
    assert v.reaccion_a.ry_kn + v.reaccion_b.ry_kn == pytest.approx(w0 * S, rel=1e-9)
    assert v.geometria[0].y == pytest.approx(0, abs=1e-9) and v.geometria[-1].y == pytest.approx(30, abs=1e-9)
    assert v.tension_max_kn == pytest.approx(v.reaccion_b.tension_kn)


def test_catenaria_desnivelada_exige_longitud_y_cable_suelto():
    with pytest.raises(ValueError, match="longitud_m"):
        cable(modo="catenaria", apoyo_a=P(0, 0), apoyo_b=P(100, 30), w0_kn_m=2, flecha_m=10)
    with pytest.raises(ValueError, match="superar la cuerda"):
        cable(modo="catenaria", apoyo_a=P(0, 0), apoyo_b=P(100, 30), w0_kn_m=2, longitud_m=104)
