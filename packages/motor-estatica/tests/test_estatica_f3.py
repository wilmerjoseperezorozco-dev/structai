"""F3 de motor-estatica (#1238): cables, secciones, cuerpo 3D y fricción, contra cálculo a mano."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import TypeAdapter, ValidationError

from src import (SolicitudCable, SolicitudCuerpo3D, SolicitudFriccion, SolicitudSeccion, cable_contrato,  # noqa: E402
                 cuerpo3d_contrato, friccion_contrato, seccion_contrato)

P = lambda x, y: dict(x=x, y=y)  # noqa: E731
V = lambda x, y, z: dict(x=x, y=y, z=z)  # noqa: E731
cable = lambda **d: cable_contrato(TypeAdapter(SolicitudCable).validate_python(d)).valor  # noqa: E731
friccion = lambda **d: friccion_contrato(TypeAdapter(SolicitudFriccion).validate_python(d)).valor  # noqa: E731


# ───────────── cables ─────────────
def test_cable_con_dos_cargas():
    """Luz 12, cargas de 10 en x = 4 y 8, y(4) = −2. Viga: RA = 10, M(4) = 40 → H = 40/2 = 20; M(8) = 40 → y(8) = −2.
    Pendientes −0,5, 0, 0,5: T extremos = 20·√1,25, T central = 20."""
    v = cable(modo="concentradas", apoyo_a=P(0, 0), apoyo_b=P(12, 0), punto_conocido=P(4, -2),
              cargas=[dict(x_m=4, p_kn=10), dict(x_m=8, p_kn=10)])
    assert v.tension_horizontal_kn == pytest.approx(20)
    assert [t.pendiente for t in v.tramos] == pytest.approx([-0.5, 0, 0.5])
    assert v.tension_max_kn == pytest.approx(20 * math.sqrt(1.25)) and v.tramos[1].tension_kn == pytest.approx(20)
    assert v.geometria[2].y == pytest.approx(-2)
    assert v.reaccion_a.rx_kn == pytest.approx(-20) and v.reaccion_a.ry_kn == pytest.approx(10)
    assert v.equilibrio.cierra


def test_cable_parabolico():
    """L = 100, w = 20, d = 10: H = wL²/8d = 2500, V = 1000, Tmáx = √(2500² + 1000²).
    Longitud exacta de la parábola: S = (L/2)√(1+16n²) + L/(8n)·asenh(4n) con n = d/L."""
    v = cable(modo="parabolico", apoyo_a=P(0, 0), apoyo_b=P(100, 0), w_kn_m=20, flecha_m=10)
    assert v.tension_horizontal_kn == pytest.approx(2500)
    assert v.tension_max_kn == pytest.approx(math.hypot(2500, 1000))
    n = 0.1
    assert v.longitud_m == pytest.approx(50 * math.sqrt(1 + 16 * n * n) + 100 / (8 * n) * math.asinh(4 * n), rel=1e-6)


def test_cable_parabolico_con_apoyos_desnivelados_tensa_mas_el_apoyo_alto():
    v = cable(modo="parabolico", apoyo_a=P(0, 0), apoyo_b=P(100, 20), w_kn_m=20, flecha_m=10)
    assert v.reaccion_b.tension_kn > v.reaccion_a.tension_kn
    assert v.reaccion_a.ry_kn + v.reaccion_b.ry_kn == pytest.approx(2000)


def test_catenaria():
    """Con c = 50 y L = 100: d = 50(cosh 1 − 1), S = 100·senh 1, H = 50·w0, Tmáx = w0(c + d)."""
    d = 50 * (math.cosh(1) - 1)
    v = cable(modo="catenaria", apoyo_a=P(0, 0), apoyo_b=P(100, 0), w0_kn_m=2, flecha_m=d)
    assert v.tension_horizontal_kn == pytest.approx(100, rel=1e-9)
    assert v.longitud_m == pytest.approx(100 * math.sinh(1), rel=1e-9)
    assert v.tension_max_kn == pytest.approx(2 * (50 + d), rel=1e-9)
    assert v.reaccion_a.tension_kn == pytest.approx(v.tension_max_kn, rel=1e-9)
    # parábola con la carga total w0·S repartida en la luz: H = w0·S·L/(8d) = 2·117,52·100/(8·27,154) = 108,2 (+8,2 %)
    assert v.parabola_equivalente_h_kn == pytest.approx(2 * 100 * math.sinh(1) * 100 / (8 * d), rel=1e-9)


def test_cable_entradas_invalidas():
    with pytest.raises(ValueError, match="longitud_m"):
        cable(modo="catenaria", apoyo_a=P(0, 0), apoyo_b=P(100, 5), w0_kn_m=2, flecha_m=10)
    with pytest.raises(ValueError, match="sobre la cuerda"):
        cable(modo="concentradas", apoyo_a=P(0, 0), apoyo_b=P(12, 0), punto_conocido=P(4, 1), cargas=[dict(x_m=4, p_kn=10)])
    with pytest.raises(ValidationError):
        cable(modo="parabolico", apoyo_a=P(0, 0), apoyo_b=P(10, 0), w_kn_m=-1, flecha_m=1)


# ───────────── secciones ─────────────
def seccion(*partes):
    return seccion_contrato(SolicitudSeccion(partes=list(partes))).valor


def test_rectangulo():
    v = seccion(dict(forma="rectangulo", centro=P(0, 0), b_m=0.3, h_m=0.5, hueco=False))
    assert v.ix_m4 == pytest.approx(0.3 * 0.5 ** 3 / 12) and v.iy_m4 == pytest.approx(0.5 * 0.3 ** 3 / 12)
    assert v.ixy_m4 == pytest.approx(0, abs=1e-15) and v.sx_superior_m3 == pytest.approx(0.3 * 0.5 ** 2 / 6)


def test_seccion_t_por_ejes_paralelos():
    v = seccion(dict(forma="rectangulo", centro=P(0, 0.175), b_m=0.2, h_m=0.05, hueco=False),
                dict(forma="rectangulo", centro=P(0, 0.075), b_m=0.05, h_m=0.15, hueco=False))
    a1, a2 = 0.2 * 0.05, 0.05 * 0.15
    yc = (a1 * 0.175 + a2 * 0.075) / (a1 + a2)
    ix = 0.2 * 0.05 ** 3 / 12 + a1 * (0.175 - yc) ** 2 + 0.05 * 0.15 ** 3 / 12 + a2 * (0.075 - yc) ** 2
    assert v.yc_m == pytest.approx(yc) and v.ix_m4 == pytest.approx(ix)
    assert v.sx_superior_m3 == pytest.approx(ix / (0.2 - yc)) and v.sx_inferior_m3 == pytest.approx(ix / yc)


def test_tubo_circular():
    v = seccion(dict(forma="circulo", centro=P(1, 1), radio_m=0.2, hueco=False),
                dict(forma="circulo", centro=P(1, 1), radio_m=0.15, hueco=True))
    assert v.area_m2 == pytest.approx(math.pi * (0.2 ** 2 - 0.15 ** 2))
    assert v.ix_m4 == pytest.approx(math.pi * (0.2 ** 4 - 0.15 ** 4) / 4)
    assert v.xc_m == pytest.approx(1) and len(v.partes) == 2


def test_triangulo_rectangulo_con_producto_de_inercia():
    """Catetos b = 0,3 (x) y h = 0,6 (y) en el origen: Ix = bh³/36, Iy = hb³/36, Ixy = −b²h²/72 (centroidales).
    El orden de los vértices (horario) no cambia el resultado."""
    b, h = 0.3, 0.6
    v = seccion(dict(forma="poligono", vertices=[P(0, 0), P(0, h), P(b, 0)], hueco=False))
    assert v.xc_m == pytest.approx(b / 3) and v.yc_m == pytest.approx(h / 3)
    assert v.ix_m4 == pytest.approx(b * h ** 3 / 36) and v.iy_m4 == pytest.approx(h * b ** 3 / 36)
    assert v.ixy_m4 == pytest.approx(-b * b * h * h / 72)
    assert v.i1_m4 + v.i2_m4 == pytest.approx(v.ix_m4 + v.iy_m4)                       # invariante
    assert v.i1_m4 * v.i2_m4 == pytest.approx(v.ix_m4 * v.iy_m4 - v.ixy_m4 ** 2)        # invariante


def test_hueco_mayor_que_la_seccion_es_error():
    with pytest.raises(ValueError, match="sale de la parte sólida"):
        seccion(dict(forma="rectangulo", centro=P(0, 0), b_m=0.1, h_m=0.1, hueco=False),
                dict(forma="circulo", centro=P(0, 0), radio_m=0.2, hueco=True))


# ───────────── cuerpo 3D ─────────────
def test_placa_sobre_rotula_y_bielas():
    """Placa en z = 0: rótula en A (0,0,0), bielas verticales en B (4,0,0) y C (0,3,0) y una biela en y en B;
    carga −12 en z en (1,1,0). ΣMx: 3·Cz = 12 → Cz = 4; ΣMy: 4·Bz = 12 → Bz = 3; Az = 5; el resto 0."""
    s = SolicitudCuerpo3D(apoyos=[dict(id="A", tipo="rotula", punto=V(0, 0, 0)),
                                  dict(id="Bz", tipo="biela", punto=V(4, 0, 0), direccion=V(0, 0, 1)),
                                  dict(id="By", tipo="biela", punto=V(4, 0, 0), direccion=V(0, 1, 0)),
                                  dict(id="Cz", tipo="biela", punto=V(0, 3, 0), direccion=V(0, 0, 1))],
                          fuerzas=[dict(punto=V(1, 1, 0), fuerza_kn=V(0, 0, -12))])
    r = {x.apoyo: x for x in cuerpo3d_contrato(s).valor.reacciones}
    assert r["A"].fuerza_kn == pytest.approx([0, 0, 5], abs=1e-9)
    assert r["Bz"].axial_kn == pytest.approx(3) and r["Cz"].axial_kn == pytest.approx(4)
    assert r["By"].axial_kn == pytest.approx(0, abs=1e-9)


def test_voladizo_espacial():
    """Empotrado en el origen, P = (0,0,−10) en (2,1,0): F = (0,0,10); M = −r × P = (10, −20, 0)."""
    s = SolicitudCuerpo3D(apoyos=[dict(id="E", tipo="empotramiento", punto=V(0, 0, 0))],
                          fuerzas=[dict(punto=V(2, 1, 0), fuerza_kn=V(0, 0, -10))])
    e = cuerpo3d_contrato(s).valor.reacciones[0]
    assert e.fuerza_kn == pytest.approx([0, 0, 10]) and e.momento_knm == pytest.approx([10, -20, 0])


def test_cuerpo_3d_inestable_e_hiperestatico():
    eje = SolicitudCuerpo3D(apoyos=[dict(id=f"R{k}", tipo="rotula", punto=V(k, 0, 0)) for k in range(2)])
    v = cuerpo3d_contrato(eje).valor                                # 6 incógnitas, pero el giro alrededor de x es libre
    assert v.determinacion.incognitas == 6 and v.determinacion.clasificacion == "inestable"
    dos = SolicitudCuerpo3D(apoyos=[dict(id="A", tipo="empotramiento", punto=V(0, 0, 0)),
                                    dict(id="B", tipo="empotramiento", punto=V(5, 0, 0))])
    v = cuerpo3d_contrato(dos).valor
    assert v.determinacion.grado_hiperestaticidad == 6 and v.abstencion.regla == "hiperestatica"


def test_puerta_con_bisagra_y_cojinete():
    """Puerta de peso 0,5 kN con el centro en (0,4; 0; 1): bisagra abajo y cojinete arriba, ambos con eje z. Aunque
    hay 7 incógnitas la puerta gira libre alrededor de z: inestable (rango 5). Con un tope (biela en y en x = 0,8)
    sí equilibra: ΣMy: 0,2 + 2·Cx = 0 → Cx = −0,1 (el borde de arriba tiende a salir hacia +x); Hx = +0,1."""
    s = SolicitudCuerpo3D(apoyos=[dict(id="H", tipo="bisagra", punto=V(0, 0, 0), direccion=V(0, 0, 1)),
                                  dict(id="C", tipo="cojinete", punto=V(0, 0, 2), direccion=V(0, 0, 1))],
                          fuerzas=[dict(punto=V(0.4, 0, 1), fuerza_kn=V(0, 0, -0.5))])
    v = cuerpo3d_contrato(s).valor
    assert v.determinacion.incognitas == 7 and v.determinacion.clasificacion == "inestable"
    assert v.determinacion.rango_matriz_equilibrio == 5
    s2 = SolicitudCuerpo3D(apoyos=[dict(id="H", tipo="rotula", punto=V(0, 0, 0)),
                                   dict(id="C", tipo="cojinete", punto=V(0, 0, 2), direccion=V(0, 0, 1)),
                                   dict(id="T", tipo="biela", punto=V(0.8, 0, 0), direccion=V(0, 1, 0))],
                           fuerzas=[dict(punto=V(0.4, 0, 1), fuerza_kn=V(0, 0, -0.5))])
    r = {x.apoyo: x for x in cuerpo3d_contrato(s2).valor.reacciones}
    assert r["H"].fuerza_kn[2] == pytest.approx(0.5)
    assert r["C"].fuerza_kn[0] == pytest.approx(-0.1) and r["H"].fuerza_kn[0] == pytest.approx(0.1)


# ───────────── fricción ─────────────
def test_bloque_en_piso_vuelca_antes_de_deslizar():
    """W = 10, b = 1, h = 2, a = 1,5, μ = 0,4: deslizar P = 4; volcar P = W·b/(2a) = 3,33 → vuelca."""
    v = friccion(modo="bloque", peso_kn=10, base_m=1, altura_m=2, altura_fuerza_m=1.5, mu_estatico=0.4,
                 angulo_plano_grados=0)
    assert v.p_deslizamiento_kn == pytest.approx(4) and v.p_vuelco_kn == pytest.approx(10 / 3)
    assert v.falla == "vuelca" and v.p_critica_kn == pytest.approx(10 / 3)


def test_bloque_en_pendiente():
    """θ = 30°, μ = 0,3, W = 10, b = h = 1, a = 0,5: deslizar 10(0,5 + 0,3·0,866) = 7,598; volcar
    10(0,866 + 0,5)/1 = 13,66 → desliza; sin P baja (tan 30° > 0,3) y hace falta P ≥ 10(0,5 − 0,26) = 2,402."""
    v = friccion(modo="bloque", peso_kn=10, base_m=1, altura_m=1, altura_fuerza_m=0.5, mu_estatico=0.3,
                 angulo_plano_grados=30)
    c, s = math.cos(math.radians(30)), 0.5
    assert v.p_deslizamiento_kn == pytest.approx(10 * (s + 0.3 * c)) and v.falla == "desliza"
    assert v.p_vuelco_kn == pytest.approx(10 * (c + s)) and v.se_desliza_sin_fuerza
    assert v.p_minima_para_sostener_kn == pytest.approx(10 * (s - 0.3 * c))


def test_banda_sobre_tambor():
    v = friccion(modo="banda", tension_floja_kn=1, mu_estatico=0.3, angulo_contacto_grados=180)
    assert v.razon_tensiones == pytest.approx(math.exp(0.3 * math.pi)) and v.tension_tensa_kn == pytest.approx(2.5663, rel=1e-4)


def test_friccion_entradas_invalidas():
    with pytest.raises(ValidationError):
        friccion(modo="bloque", peso_kn=10, base_m=1, altura_m=1, altura_fuerza_m=2, mu_estatico=0.3, angulo_plano_grados=0)
    with pytest.raises(ValidationError):
        friccion(modo="bloque", peso_kn=10, base_m=1, altura_m=1, altura_fuerza_m=0.5, angulo_plano_grados=0)
