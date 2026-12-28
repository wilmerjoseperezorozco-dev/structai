"""#574 F1 (estribos, C.11.11.3) y F4 (integridad, C.13.3.8.5) en la placa plana, con valores literales a mano.

Numerales cotejados en el PDF oficial de la NSR-10: C.11.11.3 a C.11.11.3.4 (p. C-102), C.11.11.7.2 (b) y C-39
(pp. C-104 y C-105), C.11-15 (p. C-91) y C.13.3.8.5 (p. C-122).
"""
import math
import os
import random
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.losa_dos_direcciones import (SolicitudLosaDosDirecciones, esfuerzo_max_seccion, integridad_c13385,  # noqa: E402
                                      losa_dos_direcciones, seccion_critica)

BASE = dict(columna_c1_mm=400, columna_c2_mm=400, carga_muerta_adicional_kn_m2=1.5, carga_viva_kn_m2=1.8,
            fc_mpa=21, fy_mpa=420)


def _col(v, ex, ey):
    return next(x for x in v.punzonamiento if (x.eje_x, x.eje_y) == (ex, ey))


def test_f1_interior_3x3_valores_literales():
    """Columna interior (2, 2) de la placa F-01 (#559): 3×3 de 6 m, h = 190, f'c = 21, 400×400, estribos #3.
      Sin refuerzo: vu,máx = 1,2253 MPa > φvc = 1,1342 (prueba F-01). d = 159,70; bo = 2 238,8 mm.
      C.11.11.3: d = 159,7 ≥ 150 y ≥ 16·9,5 = 152 ⇒ se permiten estribos.
      Vc ≤ 0,17·√21 = 0,77904 MPa (C.11.11.3.1); tope φ·0,5·√21 = 1,71847 ≥ 1,2253 (C.11.11.3.2).
      vs requerido = 1,2253/0,75 − 0,77904 = 0,85469 MPa
      s0 = s = piso(159,7/2 a 10 mm) = 70 mm (C.11.11.3.3)
      Av requerida = vs·bo·s/fyt = 0,85469·2 238,8·70/420 = 318,9 mm² ⇒ 5 ramas #3 (70,88 mm² c/u)
      ramas a ≤ 2d = 319,4 mm en la primera línea: perímetro 4·(400 + 2·70) = 2 160 ⇒ techo(6,76) = 7 ramas (gobierna)
      Av = 7·70,882 = 496,18 mm²; vs = 496,18·420/(2 238,8·70) = 1,32975 MPa (C.11-15)
      φvn = 0,75·(0,77904 + 1,32975) = 1,58159 MPa ≥ 1,2253 (C.11-39)
      Sección exterior (C.11.11.7.2 b), solo gobierna 1,2D + 1,6L (Mx = My = 18,9665 kN·m, γv = 0,40):
        4 líneas: a = 70 + 3·70 + 79,85 = 359,85 mm; b = 1 119,7; bo = 4 478,8
          Vu = 10,04256·(36 − 1,1197²) = 348,942 kN; Vu/(bo·d) = 0,48785
          Jc = d·b³/6 + b·d³/6 + d·b³/2 = 1,50223·10¹¹ mm⁴; 2·0,40·18,9665·10⁶·559,85/Jc = 0,05655
          vu = 0,54440 ≤ φ·0,17·√21 = 0,58428 ⇒ cumple
        3 líneas: b = 979,7; vu = 0,56228 + 0,07375 = 0,63603 > 0,58428 ⇒ hace falta la cuarta línea
      Extensión = 70 + 3·70 = 280 mm desde la cara."""
    v = losa_dos_direcciones(SolicitudLosaDosDirecciones(luces_x_m=[6, 6, 6], luces_y_m=[6, 6, 6],
                                                         refuerzo_punzonamiento="estribos", **BASE)).valor
    c = _col(v, 2, 2)
    r = c.refuerzo
    assert c.cumple and r.cumple and r.motivo is None
    assert c.relacion_capacidad == pytest.approx(0.9256, abs=1e-4)   # sigue siendo la del concreto solo
    assert r.vc_mpa == pytest.approx(0.77904, abs=1e-5)
    assert r.phi_vn_max_mpa == pytest.approx(1.71847, abs=1e-5)
    assert (r.s0_mm, r.s_mm, r.ramas_por_linea) == (70, 70, 7)
    assert r.av_mm2 == pytest.approx(496.18, abs=0.01)
    assert r.vs_mpa == pytest.approx(1.32975, abs=1e-5)
    assert r.phi_vn_mpa == pytest.approx(1.58159, abs=1e-5)
    assert (r.n_lineas, r.extension_mm) == (4, 280)
    assert r.bo_exterior_mm == pytest.approx(4478.8, abs=0.05)
    assert r.vu_exterior_mpa == pytest.approx(0.54440, abs=1e-5)
    assert r.phi_v_exterior_mpa == pytest.approx(0.58428, abs=1e-5)
    assert v.factible


def test_f1_esquina_3x3_valores_literales():
    """Columna de esquina (1, 1) de la misma placa: sección crítica de dos lados (C.11.11.1.2).
      bo = 2·(400 + 79,85) = 959,7 mm; vu,máx = 1,6007 MPa (sin refuerzo, no cumple: φvc = 1,1342)
      1,6007 ≤ φ·0,5·√21 = 1,71847 ⇒ los estribos pueden resolverla (C.11.11.3.2)
      vs requerido = 1,6007/0,75 − 0,77904 = 1,3553 MPa; Av = 1,3553·959,7·70/420 = 216,8 mm² ⇒ 4 ramas #3
      primera línea abierta: 2·(400 + 70) = 940 mm ⇒ techo(940/319,4) + 1 = 4 ramas
      vs = 4·70,882·420/(959,7·70) = 1,77261 MPa; φ(Vc + Vs) = 1,91373 se limita a φ·0,5·√f'c = 1,71847
      Sección exterior con 7 líneas: a = 70 + 6·70 + 79,85 = 569,85; bo = 2·969,85 = 1 939,7 mm."""
    v = losa_dos_direcciones(SolicitudLosaDosDirecciones(luces_x_m=[6, 6, 6], luces_y_m=[6, 6, 6],
                                                         refuerzo_punzonamiento="estribos", **BASE)).valor
    c = _col(v, 1, 1)
    r = c.refuerzo
    assert c.tipo == "esquina" and c.vu_max_mpa == pytest.approx(1.6007, abs=1e-4) and c.cumple
    assert r.ramas_por_linea == 4 and r.vs_mpa == pytest.approx(1.77261, abs=1e-5)
    assert r.phi_vn_mpa == pytest.approx(1.71847, abs=1e-5)
    assert (r.n_lineas, r.extension_mm) == (7, 490)
    assert r.bo_exterior_mm == pytest.approx(1939.7, abs=0.05)
    assert r.vu_exterior_mpa <= r.phi_v_exterior_mpa


def test_f1_d_menor_150_no_permite_estribos():
    """h = 170 mm: d = 170 − 20 − 0,75·9,5 − 0,25·12,7 = 139,7 mm < 150 mm ⇒ C.11.11.3 no permite estribos;
    la columna sigue sin cumplir y el motivo lo dice."""
    v = losa_dos_direcciones(SolicitudLosaDosDirecciones(luces_x_m=[6, 6, 6], luces_y_m=[6, 6, 6], espesor_mm=170,
                                                         refuerzo_punzonamiento="estribos", **BASE)).valor
    c = _col(v, 2, 2)
    assert c.d_mm < 150 and not c.cumple and not c.refuerzo.cumple
    assert "150 mm" in c.refuerzo.motivo and not v.factible


def test_f1_tope_c111132():
    """Carga viva de 10 kN/m² en la placa de 6 m: si vu,máx > φ·0,5·√f'c = 1,71847 MPa los estribos no bastan
    (C.11.11.3.2) y el motivo remite al espesor, la columna o el ábaco."""
    v = losa_dos_direcciones(SolicitudLosaDosDirecciones(
        luces_x_m=[6, 6, 6], luces_y_m=[6, 6, 6], refuerzo_punzonamiento="estribos",
        **{**BASE, "carga_viva_kn_m2": 10.0})).valor
    excedidas = [c for c in v.punzonamiento if c.vu_max_mpa > 0.75 * 0.5 * math.sqrt(21)]
    assert excedidas
    for c in excedidas:
        assert not c.cumple and "C.11.11.3.2" in c.refuerzo.motivo


def test_f1_apagado_por_defecto_no_cambia_nada():
    s = dict(luces_x_m=[6, 6, 6], luces_y_m=[6, 6, 6], **BASE)
    a = losa_dos_direcciones(SolicitudLosaDosDirecciones(**s)).valor
    assert all(c.refuerzo is None and c.integridad is None for c in a.punzonamiento)
    assert not _col(a, 2, 2).cumple


def test_f4_integridad_valores_literales():
    """C.13.3.8.5: al menos 2 barras inferiores de la franja de columna pasan por la región de las barras
    longitudinales de la columna. Columna 400 mm, núcleo a 60 mm de cada cara ⇒ ancho 400 − 120 = 280 mm.
      s = 200 mm ⇒ piso(280/200) = 1 barra garantizada ⇒ 1 adicional
      s = 140 mm ⇒ piso(280/140) = 2 ⇒ cumple con la separación
      de dos franjas adyacentes (#3 a 180, #4 a 250) se toma la de mayor separación: piso(280/250) = 1."""
    a = integridad_c13385("X", 400, 60, [("3", 200.0)])
    assert (a.ancho_nucleo_mm, a.barras_garantizadas, a.barras_adicionales, a.cumple_con_separacion) == (280, 1, 1, False)
    b = integridad_c13385("Y", 400, 60, [("4", 140.0)])
    assert (b.barras_garantizadas, b.barras_adicionales, b.cumple_con_separacion) == (2, 0, True)
    c = integridad_c13385("X", 400, 60, [("3", 180.0), ("4", 250.0)])
    assert (c.barra, c.separacion_mm, c.barras_garantizadas) == ("4", 250.0, 1)
    d = integridad_c13385("X", 400, 60, [(None, None)])
    assert d.barras_garantizadas is None and d.ancho_nucleo_mm == 280


def test_f4_en_el_motor_columna_interior():
    """Columna (2, 2) de la placa F-01: franja de columna positiva #3 a 200 mm en X y en Y ⇒ 1 garantizada, 1 adicional."""
    v = losa_dos_direcciones(SolicitudLosaDosDirecciones(luces_x_m=[6, 6, 6], luces_y_m=[6, 6, 6],
                                                         verificar_integridad=True, **BASE)).valor
    ix, iy = _col(v, 2, 2).integridad
    assert (ix.direccion, ix.barra, ix.separacion_mm, ix.barras_adicionales) == ("X", "3", 200.0, 1)
    assert (iy.direccion, iy.barra, iy.separacion_mm, iy.barras_adicionales) == ("Y", "3", 200.0, 1)
    assert any("C.13.3.8.5" in x for x in losa_dos_direcciones(SolicitudLosaDosDirecciones(
        luces_x_m=[6, 6, 6], luces_y_m=[6, 6, 6], verificar_integridad=True, **BASE)).supuestos)


def _aleatoria(rnd):
    nx, ny = rnd.randint(3, 5), rnd.randint(3, 5)
    bx, by = rnd.uniform(4, 8), rnd.uniform(4, 8)
    if max(bx, by) / min(bx, by) > 1.8:
        by = bx * rnd.uniform(0.7, 1.3)
    return dict(luces_x_m=[round(bx * rnd.uniform(0.92, 1.08), 2) for _ in range(nx)],
                luces_y_m=[round(by * rnd.uniform(0.92, 1.08), 2) for _ in range(ny)],
                columna_c1_mm=rnd.choice([300, 400, 500, 600]), columna_c2_mm=rnd.choice([300, 400, 500, 600]),
                carga_muerta_adicional_kn_m2=rnd.uniform(1, 3), carga_viva_kn_m2=rnd.uniform(1.8, 5),
                fc_mpa=rnd.choice([21, 24.5, 28, 35]), fy_mpa=420, espesor_mm=rnd.choice([None, None, 200, 250]))


def test_monotonia_298_placas_semilla_4452():
    """Criterio preregistrado de #574 (F1–F3): con estribos habilitados, ninguna columna que cumple sin refuerzo deja de
    cumplir, sus valores no cambian, y el número de columnas que no cumplen solo puede bajar. Además, toda columna
    resuelta cumple C.11-39, C.11.11.3.2, C.11.11.3.3 y la sección exterior de C.11.11.7.2 (b)."""
    rnd = random.Random(4452)
    falla_sin = falla_con = 0
    for _ in range(300):
        datos = _aleatoria(rnd)
        gf = rnd.random() < 0.5
        a = losa_dos_direcciones(SolicitudLosaDosDirecciones(**datos, gamma_f_unitario_en_bordes=gf)).valor
        b = losa_dos_direcciones(SolicitudLosaDosDirecciones(**datos, gamma_f_unitario_en_bordes=gf,
                                                             refuerzo_punzonamiento="estribos")).valor
        if a.metodo == "no aplica":
            continue
        assert len(a.punzonamiento) == len(b.punzonamiento)
        for x, y in zip(a.punzonamiento, b.punzonamiento):
            assert x.vu_max_mpa == y.vu_max_mpa and x.phi_vc_mpa == y.phi_vc_mpa
            falla_sin += not x.cumple
            falla_con += not y.cumple
            if x.cumple:
                assert y.cumple and y.refuerzo is None
                continue
            r = y.refuerzo
            if r.cumple:
                raiz = math.sqrt(datos["fc_mpa"])
                assert r.phi_vn_mpa >= y.vu_max_mpa - 1e-9
                assert r.phi_vn_mpa <= 0.75 * 0.5 * raiz + 1e-9
                assert r.vc_mpa <= 0.17 * raiz + 1e-12
                assert r.s0_mm <= y.d_mm / 2 and r.s_mm <= y.d_mm / 2 and y.d_mm >= 150
                assert r.vu_exterior_mpa <= 0.75 * 0.17 * raiz + 1e-9
        if a.factible:
            assert b.factible
    print(f"no cumplen sin estribos {falla_sin}, con estribos {falla_con}")
    assert falla_con <= falla_sin
    assert falla_sin > 0 and falla_con < falla_sin


def test_esfuerzo_seccion_d2_reproduce_el_motor():
    """esfuerzo_max_seccion con la sección a d/2 y los mismos casos da el vu,máx del motor (columna interior F-01):
    1,2D + 1,6L con Mx = My = 18,9665 kN·m y 1,4D sin momento (luces iguales)."""
    d = 159.70
    seg, b1, b2 = seccion_critica(400, 400, d, False, False, False, False)
    casos = [(1.4 * (23.52 * 0.19 + 1.5), 0.0, 0.0, 0, 0, False, False),
             (10.04256, 18.9665, 18.9665, 0, 0, False, False)]
    assert esfuerzo_max_seccion(seg, b1, b2, d, 36.0, casos) == pytest.approx(1.2253, abs=1e-4)
