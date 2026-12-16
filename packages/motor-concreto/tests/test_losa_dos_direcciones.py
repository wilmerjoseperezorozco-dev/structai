"""Losa maciza en dos direcciones, placa plana por diseño directo (#445 F3b). Criterios preregistrados en el issue
antes de implementar (comentario 7380481125).

1. Dos placas a mano (3×3 de 6×6 m; 3×4 de 5×6,5 m): Mo, franjas, As, separación, bo, Vc y vu ≤ 0,5 %.
2. Jc por segmentos = fórmulas cerradas del comentario ACI (interior y borde) en 200 geometrías.
3. 300 placas aleatorias: equilibrio de franjas, positivo + promedio de negativos ≥ Mo, φMn ≥ Mu, separaciones,
   As mínima, `cumple` ⇔ vu ≤ φvn y subir h no baja φvn/vu.
4. Fuera del dominio no se calcula y se cita el numeral.
Pendiente declarado: ≥ 2 ejemplos resueltos de textos públicos.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import schemas_salida as sal
from src.losa_dos_direcciones import (SolicitudLosaDosDirecciones, jc_segmentos, losa_dos_direcciones,
                                      seccion_critica)

BASE = dict(columna_c1_mm=400, columna_c2_mm=400, carga_muerta_adicional_kn_m2=1.5, carga_viva_kn_m2=1.8,
            fc_mpa=21, fy_mpa=420)


def _as_req(mu_knm, d, fc=21, fy=420):
    k = fy / (2 * 0.85 * fc * 1000)
    a2, a1, a0 = 0.9 * fy * k, -0.9 * fy * d, mu_knm * 1e6
    return (-a1 - math.sqrt(a1 * a1 - 4 * a2 * a0)) / (2 * a2)


def _cargas(h, dad=1.5, l=1.8):
    d = 23.52 * h / 1000 + dad
    if 1.4 * d >= 1.2 * d + 1.6 * l:
        return 1.4 * d, 0.0
    return 1.2 * d, 1.6 * l


def _jc_interior(b1, b2, d):
    return d * b1 ** 3 / 6 + b1 * d ** 3 / 6 + d * b2 * b1 ** 2 / 2


def _jc_borde_perpendicular(b1, b2, d):
    """Columna de borde, momento perpendicular al borde: dos lados de largo b1 y uno de b2 (comentario ACI)."""
    c_ab = b1 ** 2 / (2 * b1 + b2)
    return 2 * (b1 * d ** 3 / 12 + d * b1 ** 3 / 12 + b1 * d * (b1 / 2 - c_ab) ** 2) + b2 * d * c_ab ** 2


def _db_capa(v, capa):
    """Mayor diámetro colocado en la capa (#559 lote 2b, L-01 y L-02)."""
    return max({"3": 9.5, "4": 12.7, "5": 15.9, "6": 19.1}[x.barra] for p in v.porticos if p.capa == capa for x in p.secciones if x.barra)


def _gv(b1, b2):
    return 1 - 1 / (1 + 2 / 3 * math.sqrt(b1 / b2))


def test_placa_3x3_a_mano():
    r = losa_dos_direcciones(SolicitudLosaDosDirecciones(luces_x_m=[6, 6, 6], luces_y_m=[6, 6, 6], **BASE))
    v = r.valor
    # Espesor: ℓn = 5,6 m, panel exterior sin viga de borde: ℓn/30 = 186,7 → 190 mm
    assert v.espesor_minimo_tabla_mm == pytest.approx(5600 / 30) and v.espesor_mm == 190
    q_du, q_lu = _cargas(190)
    wu = q_du + q_lu
    assert v.wu_kn_m2 == pytest.approx(wu)
    # Pórtico interior X2: ℓ2 = 6, ℓn = 5,6
    p = next(x for x in v.porticos if x.direccion == "X" and x.eje == 2)
    mo = wu * 6 * 5.6 ** 2 / 8
    assert p.tipo == "interior" and p.l2_m == pytest.approx(6)
    assert all(x.mo_kn_m == pytest.approx(mo, rel=0.005) for x in p.vanos)
    sec = {(x.ubicacion, x.franja): x for x in p.secciones}
    esperados = {  # (coeficiente, fracción de columna)
        "apoyo 1 (exterior), negativo": (0.26, 1.0), "vano 1, positivo": (0.52, 0.6),
        "apoyo 2 (interior), negativo": (0.70, 0.75), "vano 2, positivo": (0.35, 0.6),
        "apoyo 3 (interior), negativo": (0.70, 0.75), "apoyo 4 (exterior), negativo": (0.26, 1.0),
        "vano 3, positivo": (0.52, 0.6)}
    ancho_col, ancho_cen = 2 * 0.25 * 6, 6 - 3.0
    h = 190
    as_min = 0.0018 * 1000 * h
    for ubic, (coef, fc) in esperados.items():
        for franja, f, ancho in (("columna", fc, ancho_col), ("central", 1 - fc, ancho_cen)):
            x = sec[(ubic, franja)]
            mu = f * coef * mo / ancho
            assert x.mu_kn_m_por_m == pytest.approx(mu, rel=0.005), (ubic, franja)
            db = {"3": 9.5, "4": 12.7, "5": 15.9, "6": 19.1}[x.barra]
            d = h - 20 - db / 2 if v.direccion_capa_exterior == "X" else h - 20 - _db_capa(v, "exterior") - db / 2
            assert x.d_mm == pytest.approx(d)
            assert x.as_requerida_mm2_m == pytest.approx(_as_req(mu, d), rel=0.005)
            a_b = math.pi / 4 * db ** 2
            assert x.separacion_mm == min(math.floor(a_b * 1000 / max(x.as_requerida_mm2_m, as_min) / 10) * 10, 2 * h)
    # Punzonamiento, columna interior (2, 2): d promedio con la mayor barra colocada en cada capa (#559 L-01)
    d = 190 - 20 - 0.75 * _db_capa(v, "exterior") - 0.25 * _db_capa(v, "interior")
    c = next(x for x in v.punzonamiento if (x.eje_x, x.eje_y) == (2, 2))
    b = 400 + d
    assert c.tipo == "interior" and c.bo_mm == pytest.approx(4 * b)
    vu = wu * (36 - (b / 1000) ** 2)
    assert c.vu_kn == pytest.approx(vu, rel=0.005)
    m = 0.07 * ((q_du + 0.5 * q_lu) * 6 * 5.6 ** 2 - q_du * 6 * 5.6 ** 2)
    # #559 P-02: Mx y My (iguales en la placa cuadrada) actúan a la vez en el vértice de bo
    vmax = vu * 1000 / (4 * b * d) + 2 * _gv(b, b) * m * 1e6 * (b / 2) / _jc_interior(b, b, d)
    assert c.vu_max_mpa == pytest.approx(vmax, rel=0.005)
    vc = min(0.17 * 3, 0.083 * (40 * d / (4 * b) + 2), 0.33) * math.sqrt(21)
    assert c.phi_vc_mpa == pytest.approx(0.75 * vc, rel=0.005)
    assert c.cumple == (vmax <= 0.75 * vc)
    # Columna de borde (1, 2): tres lados, momento 0,3·Mo del vano final del pórtico X2
    e = next(x for x in v.punzonamiento if (x.eje_x, x.eje_y) == (1, 2))
    b1, b2 = 400 + d / 2, 400 + d
    assert e.tipo == "borde" and e.bo_mm == pytest.approx(2 * b1 + b2)
    vu_e = wu * ((0.2 + 3) * 6 - b1 * b2 / 1e6)
    assert e.vu_kn == pytest.approx(vu_e, rel=0.005)
    c_ab = b1 ** 2 / (2 * b1 + b2)
    m_e = 0.3 * mo
    # el negativo exterior aumenta el esfuerzo en la cara interior (a c_AB del centroide), como en el comentario ACI;
    # C.13.5.3.3 (a): γf = 1 (γv = 0) si Vu ≤ 0,75·φVc
    bo_e = 2 * b1 + b2
    phi_vc_e = 0.75 * min(0.17 * 3, 0.083 * (30 * d / bo_e + 2), 0.33) * math.sqrt(21)
    assert e.phi_vc_mpa == pytest.approx(phi_vc_e, rel=0.005)
    gv_perp = 0.0 if vu_e <= 0.75 * phi_vc_e * bo_e * d / 1000 else _gv(b1, b2)
    assert e.gamma_f_aumentado == (gv_perp == 0.0)
    t_perp = gv_perp * m_e * 1e6 * c_ab / _jc_borde_perpendicular(b1, b2, d)
    # C.13-7 a lo largo del borde, con |c| = b2/2, a la vez que el 0,3·Mo (#559 P-02): vértice de la cara interior
    cx = b1 * (b1 + b2) / (2 * b1 + b2)   # centroide medido desde el borde
    jy = 2 * b1 * d * (b2 / 2) ** 2 + b2 * d ** 3 / 12 + d * b2 ** 3 / 12
    m_par = 0.07 * ((q_du + 0.5 * q_lu) * 3.2 * 5.6 ** 2 - q_du * 3.2 * 5.6 ** 2)
    t_par = _gv(b2, b1) * m_par * 1e6 * (b2 / 2) / jy
    assert e.vu_max_mpa == pytest.approx(vu_e * 1000 / (bo_e * d) + t_perp + t_par, rel=0.005)
    assert e.mu_x_kn_m == pytest.approx(m_e, rel=0.005) and e.mu_y_kn_m == pytest.approx(m_par, rel=0.005)
    # variante conservadora (γf de C.13-1 siempre), la preregistrada
    r2 = losa_dos_direcciones(SolicitudLosaDosDirecciones(luces_x_m=[6, 6, 6], luces_y_m=[6, 6, 6],
                                                          gamma_f_unitario_en_bordes=False, **BASE))
    e2 = next(x for x in r2.valor.punzonamiento if (x.eje_x, x.eje_y) == (1, 2))
    v2 = vu_e * 1000 / (bo_e * d) + _gv(b1, b2) * m_e * 1e6 * c_ab / _jc_borde_perpendicular(b1, b2, d) + t_par
    assert not e2.gamma_f_aumentado and e2.vu_max_mpa == pytest.approx(v2, rel=0.005)


def test_placa_3x4_rectangular_a_mano():
    r = losa_dos_direcciones(SolicitudLosaDosDirecciones(luces_x_m=[5, 5, 5], luces_y_m=[6.5] * 4, **BASE))
    v = r.valor
    # ℓn largo = 6,1 m → 6100/30 = 203,3 → 210 mm; capa exterior en Y (luces mayores)
    assert v.espesor_mm == 210 and v.direccion_capa_exterior == "Y"
    q_du, q_lu = _cargas(210)
    wu = q_du + q_lu
    # Pórtico de borde Y1 (x = 0): ℓ2 = 5/2 + 0,2 = 2,7 m
    p = next(x for x in v.porticos if x.direccion == "Y" and x.eje == 1)
    assert p.tipo == "borde" and p.l2_m == pytest.approx(2.7)
    mo = wu * 2.7 * 6.1 ** 2 / 8
    assert p.vanos[0].mo_kn_m == pytest.approx(mo, rel=0.005)
    ancho_col = 0.2 + 0.25 * 5
    ancho_cen = 2.7 - ancho_col
    x = next(s for s in p.secciones if s.ubicacion == "apoyo 2 (interior), negativo" and s.franja == "columna")
    assert x.ancho_franja_m == pytest.approx(ancho_col)
    assert x.mu_kn_m_por_m == pytest.approx(0.75 * 0.70 * mo / ancho_col, rel=0.005)
    y = next(s for s in p.secciones if s.ubicacion == "vano 2, positivo" and s.franja == "central")
    assert y.mu_kn_m_por_m == pytest.approx(0.4 * 0.35 * mo / ancho_cen, rel=0.005)
    # Pórtico interior X3 (ℓ2 = 6,5): franja de columna 2·0,25·mín(5; 6,5) = 2,5 m
    q = next(x for x in v.porticos if x.direccion == "X" and x.eje == 3)
    z = next(s for s in q.secciones if s.ubicacion == "vano 1, positivo" and s.franja == "columna")
    mo_x = wu * 6.5 * 4.6 ** 2 / 8
    assert z.ancho_franja_m == pytest.approx(2.5) and z.mu_kn_m_por_m == pytest.approx(0.6 * 0.52 * mo_x / 2.5, rel=0.005)
    db = {"3": 9.5, "4": 12.7, "5": 15.9, "6": 19.1}[z.barra]
    assert z.d_mm == pytest.approx(210 - 20 - _db_capa(v, "exterior") - db / 2)  # X va en la capa interior (#559 L-02)
    # Esquina (1, 1): dos lados, Vu aferente hasta la mitad de los paneles
    d = 210 - 20 - 0.75 * _db_capa(v, "exterior") - 0.25 * _db_capa(v, "interior")
    c = next(x for x in v.punzonamiento if (x.eje_x, x.eje_y) == (1, 1))
    b1 = b2 = 400 + d / 2
    assert c.tipo == "esquina" and c.bo_mm == pytest.approx(b1 + b2)
    assert c.vu_kn == pytest.approx(wu * ((0.2 + 2.5) * (0.2 + 3.25) - b1 * b2 / 1e6), rel=0.005)
    vc = min(0.17 * 3, 0.083 * (20 * d / (b1 + b2) + 2), 0.33) * math.sqrt(21)
    assert c.phi_vc_mpa == pytest.approx(0.75 * vc, rel=0.005)


@pytest.mark.parametrize("semilla", range(4))
def test_jc_por_segmentos_igual_a_formulas_cerradas(semilla):
    rnd = random.Random(445_000 + semilla)
    for _ in range(50):
        c1, c2, d = rnd.uniform(200, 1200), rnd.uniform(200, 1200), rnd.uniform(80, 400)
        seg, b1, b2 = seccion_critica(c1, c2, d, False, False, False, False)
        assert jc_segmentos(seg, d, "x") == pytest.approx(_jc_interior(b1, b2, d), rel=1e-9)
        assert jc_segmentos(seg, d, "y") == pytest.approx(_jc_interior(b2, b1, d), rel=1e-9)
        seg, b1, b2 = seccion_critica(c1, c2, d, True, False, False, False)  # borde a la izquierda
        assert jc_segmentos(seg, d, "x") == pytest.approx(_jc_borde_perpendicular(b1, b2, d), rel=1e-9)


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


def test_propiedades_300_placas():
    rnd = random.Random(4452)
    calculadas = factibles = 0
    for _ in range(300):
        s = SolicitudLosaDosDirecciones(**_aleatoria(rnd), gamma_f_unitario_en_bordes=rnd.random() < 0.5)
        v = losa_dos_direcciones(s).valor
        if v.metodo == "no aplica":
            continue
        calculadas += 1
        h = v.espesor_mm
        for p in v.porticos:
            mo = {x.vano: x.mo_kn_m for x in p.vanos}
            por_ubic = {}
            for x in p.secciones:
                por_ubic.setdefault(x.ubicacion, []).append(x)
                if x.phi_mn_kn_m_por_m is not None:
                    assert x.phi_mn_kn_m_por_m >= x.mu_kn_m_por_m - 1e-9
                    assert 50 <= x.separacion_mm <= min(2 * h, 450)
                    assert x.as_provista_mm2_m >= x.as_minima_mm2_m - 1e-9
            for ubic, par in por_ubic.items():
                assert len(par) == 2
                # cada franja con la cara que la gobierna (#559 L-04): Mu/m · ancho = fracción · M total de esa cara
                for x in par:
                    assert x.mu_kn_m_por_m * x.ancho_franja_m == pytest.approx(x.fraccion_franja * x.mu_total_kn_m)
                if "interior" not in ubic:
                    assert sum(x.ancho_franja_m for x in par) == pytest.approx(p.l2_m)
            n = len(p.vanos)
            neg = {k: max(x.mu_total_kn_m for x in por_ubic[f"apoyo {k} ({'exterior' if k in (1, n + 1) else 'interior'}), negativo"])
                   for k in range(1, n + 2)}
            for i in range(1, n + 1):
                pos = por_ubic[f"vano {i}, positivo"][0].mu_total_kn_m
                assert pos + (neg[i] + neg[i + 1]) / 2 >= mo[i] * (1 - 1e-9)   # C.13.6.2.2
        # #559 F-01: antes `cumple` se comparaba con los esfuerzos que publica el mismo cálculo (tautología). Ahora φvc
        # sale de C.11.11.2.1 con las dimensiones de la solicitud y vu,máx se acota por abajo con el cortante directo.
        beta = max(s.columna_c1_mm, s.columna_c2_mm) / min(s.columna_c1_mm, s.columna_c2_mm)
        for c in v.punzonamiento:
            alfa_s = {"interior": 40, "borde": 30, "esquina": 20}[c.tipo]
            phi_vc = 0.75 * min(0.17 * (1 + 2 / beta), 0.083 * (alfa_s * c.d_mm / c.bo_mm + 2), 0.33) * math.sqrt(s.fc_mpa)
            assert c.phi_vc_mpa == pytest.approx(phi_vc, rel=1e-9)
            assert c.vu_max_mpa >= c.vu_kn * 1000 / (c.bo_mm * c.d_mm) * (1 - 1e-9)
            assert c.cumple == (c.vu_max_mpa <= phi_vc * (1 + 1e-12))
        factibles += v.factible
        # subir h no baja φvn/vu
        mas = losa_dos_direcciones(s.model_copy(update={"espesor_mm": h + 20})).valor
        rel = {(c.eje_x, c.eje_y): c.relacion_capacidad for c in v.punzonamiento}
        for c in mas.punzonamiento:
            assert c.relacion_capacidad >= rel[(c.eje_x, c.eje_y)] - 1e-9
    assert calculadas > 200 and factibles > 30


@pytest.mark.parametrize("cambio,texto", [
    (dict(luces_x_m=[6, 6], luces_y_m=[6, 6, 6]), "C.13.6.1.1"),
    (dict(luces_x_m=[9, 9, 9], luces_y_m=[4, 4, 4]), "C.13.6.1.2"),
    (dict(luces_x_m=[6, 3.5, 6], luces_y_m=[6, 6, 6]), "C.13.6.1.3"),
    (dict(luces_x_m=[6, 6, 6], luces_y_m=[6, 6, 6], carga_viva_kn_m2=20), "C.13.6.1.5"),
])
def test_fuera_del_dominio_no_calcula(cambio, texto):
    v = losa_dos_direcciones(SolicitudLosaDosDirecciones(**{**BASE, **cambio})).valor
    assert not v.factible and v.metodo == "no aplica" and v.porticos == [] and v.punzonamiento == []
    assert texto in v.motivo_no_factible


def test_espesor_menor_que_tabla_avisa_y_punzonamiento_falla_explica():
    r = losa_dos_direcciones(SolicitudLosaDosDirecciones(luces_x_m=[7, 7, 7], luces_y_m=[7, 7, 7], espesor_mm=150,
                                                         **{**BASE, "carga_viva_kn_m2": 5}))
    assert any("C.9.5(c)" in a for a in r.advertencias) and r.en_borde_dominio
    assert not r.valor.factible and "aumente el espesor" in r.valor.motivo_no_factible
    assert any(not c.cumple for c in r.valor.punzonamiento)


@pytest.mark.parametrize("cambio", [
    dict(luces_x_m=[1.0, 6, 6]), dict(luces_x_m=[]), dict(fc_mpa=10), dict(fy_mpa=600), dict(barra="9"),
    dict(columna_c1_mm=100), dict(campo_nuevo=1),
])
def test_rechazos(cambio):
    with pytest.raises(ValidationError):
        SolicitudLosaDosDirecciones(**{**BASE, "luces_x_m": [6, 6, 6], "luces_y_m": [6, 6, 6], **cambio})


def test_salida_tipada_rechaza_claves_no_declaradas():
    d = losa_dos_direcciones(SolicitudLosaDosDirecciones(luces_x_m=[6, 6, 6], luces_y_m=[6, 6, 6], **BASE)).model_dump()
    d["valor"]["punzonamiento"][0]["campo_nuevo"] = 1
    with pytest.raises(ValidationError):
        sal.ResultadoLosaDosDirecciones.model_validate(d)


# ───────────────────────────── #559 lote 2b (auditoría de Codex con GPT-6.2-Astra, verificada por Claude): L-01..L-07
_DB = {"3": 9.5, "4": 12.7, "5": 15.9, "6": 19.1}


def test_l03_punzonamiento_evalua_las_dos_combinaciones_a_mano():
    """Con D grande y L pequeña gobierna 1,4D en wu, pero con 1,4D la carga viva no balanceada es 0 y C.13-7 da Mu = 0.
    El punzonamiento debe tomar la peor de las dos combinaciones (antes solo 1,4D)."""
    s = SolicitudLosaDosDirecciones(luces_x_m=[6, 6, 6], luces_y_m=[6, 6, 6], espesor_mm=200,
                                    **{**BASE, "carga_muerta_adicional_kn_m2": 6.0, "carga_viva_kn_m2": 1.0})
    v = losa_dos_direcciones(s).valor
    dk = 23.52 * 0.2 + 6.0
    assert 1.4 * dk > 1.2 * dk + 1.6                       # 1,4D gobierna wu
    c = next(x for x in v.punzonamiento if (x.eje_x, x.eje_y) == (2, 2))
    d, b = c.d_mm, 400 + c.d_mm
    area = 36 - (b / 1000) ** 2
    J = _jc_interior(b, b, d)
    v14 = 1.4 * dk * area * 1000 / (4 * b * d)                                   # sin momento transferido
    m = 0.07 * ((1.2 * dk + 0.5 * 1.6) * 6 * 5.6 ** 2 - 1.2 * dk * 6 * 5.6 ** 2)
    v12 = (1.2 * dk + 1.6) * area * 1000 / (4 * b * d) + 2 * _gv(b, b) * m * 1e6 * (b / 2) / J   # Mx y My a la vez
    assert c.vu_max_mpa == pytest.approx(max(v14, v12), rel=1e-6)
    assert ("1,2D" in c.caso_momento) == (v12 > v14)


def test_l01_l02_l04_propiedades_en_placas_aleatorias():
    """Para placas aleatorias calculadas:
    L-02: el d de la capa interior descuenta la mayor barra de la capa exterior;
    L-01: el d de punzonamiento usa las barras colocadas en ambas capas;
    L-04: en cada apoyo interior, Mu/m publicado ≥ el de cada cara con su propio ancho de franja, y φMn ≥ Mu/m."""
    rnd = random.Random(55906)
    vistas = 0
    for _ in range(150):
        a = rnd.uniform(4, 8)
        s = SolicitudLosaDosDirecciones(
            luces_x_m=[a, a * rnd.uniform(0.95, 1.08), a * rnd.uniform(0.95, 1.05)], luces_y_m=[rnd.uniform(4, 8)] * 3,
            columna_c1_mm=rnd.choice([400, 500, 600]), columna_c2_mm=rnd.choice([400, 500, 600]),
            espesor_mm=rnd.randrange(180, 340, 5), carga_muerta_adicional_kn_m2=2, carga_viva_kn_m2=3, fc_mpa=28, fy_mpa=420)
        v = losa_dos_direcciones(s).valor
        if v.metodo == "no aplica":
            continue
        vistas += 1
        h = v.espesor_mm
        dbe, dbi = _db_capa(v, "exterior"), _db_capa(v, "interior")
        for p in v.porticos:
            for x in p.secciones:
                if x.barra and p.capa == "interior":
                    assert x.d_mm == pytest.approx(h - 20 - dbe - _DB[x.barra] / 2)
            for x in p.secciones:
                if "(interior), negativo" not in x.ubicacion or x.franja != "columna":
                    continue
                if x.phi_mn_kn_m_por_m is not None:
                    assert x.phi_mn_kn_m_por_m >= x.mu_kn_m_por_m - 1e-9
        for c in v.punzonamiento:
            assert c.d_mm == pytest.approx(h - 20 - 0.75 * dbe - 0.25 * dbi)
    assert vistas > 50


def test_l04_cara_que_gobierna_por_metro_de_franja():
    """Caso con vanos distintos: la cara de mayor momento TOTAL no es la de mayor momento por metro. Se recalcula a mano
    cada cara con su propio ancho de franja y el publicado debe ser el mayor."""
    lx, ly = [6.0, 6.4, 6.0], [4.4, 4.4, 4.4]
    s = SolicitudLosaDosDirecciones(luces_x_m=lx, luces_y_m=ly, espesor_mm=250,
                                    **{**BASE, "fc_mpa": 28, "carga_muerta_adicional_kn_m2": 2, "carga_viva_kn_m2": 3})
    v = losa_dos_direcciones(s).valor
    p = next(x for x in v.porticos if x.direccion == "X" and x.eje == 2)
    x = next(z for z in p.secciones if z.ubicacion == "apoyo 2 (interior), negativo" and z.franja == "central")
    l2 = 4.4
    caras = []
    for i, coef in ((0, 0.70), (1, 0.65)):                 # vano final: 0,70; vano interior: 0,65 (C.13.6.3)
        ln = max(lx[i] - 0.4, 0.65 * lx[i])
        mo = v.wu_kn_m2 * l2 * ln ** 2 / 8
        ancho_col = 2 * 0.25 * min(lx[i], l2)
        caras.append(0.25 * coef * mo / (l2 - ancho_col))
    assert x.mu_kn_m_por_m == pytest.approx(max(caras), rel=1e-6)


def test_l06_luces_iguales_a_la_columna_no_dan_vu_negativo():
    """Caso de Codex: luces de 1,5 m con columnas de 1500 mm. Antes: factible=True con Vu = −6,9 kN."""
    v = losa_dos_direcciones(SolicitudLosaDosDirecciones(
        luces_x_m=[1.5] * 3, luces_y_m=[1.5] * 3, columna_c1_mm=1500, columna_c2_mm=1500, espesor_mm=250,
        carga_muerta_adicional_kn_m2=2, carga_viva_kn_m2=2, fc_mpa=28, fy_mpa=420)).valor
    assert not v.factible
    assert all(c.vu_kn > 0 and c.relacion_capacidad > 0 for c in v.punzonamiento)
    assert "sección crítica" in v.motivo_no_factible or v.metodo == "no aplica"


def test_f01_punzonamiento_interior_3x3_valores_literales():
    """#559 F-01: columna interior (2, 2) de la placa 3×3 de 6×6 m, f'c = 21, columnas 400×400, h = 190 mm, valores a mano:
      wu = 1,2·(23,52·0,19 + 1,5) + 1,6·1,8 = 7,16256 + 2,88 = 10,04256 kN/m² (B.2.4-2)
      capas: exterior #3, interior #4 ⇒ d = 190 − 20 − 0,75·9,5 − 0,25·12,7 = 159,70 mm (L-01)
      b = 400 + 159,7 = 559,7 mm; bo = 4·559,7 = 2 238,8 mm (C.11.11.1.2)
      Vu = 10,04256·(36 − 0,5597²) = 358,386 kN
      M (C.13-7) = 0,07·[(7,16256 + 0,5·2,88)·6·5,6² − 7,16256·6·5,6²] = 18,9665 kN·m; γv = 0,40 (C.13-1, C.11-37)
      Jc = d·b³/6 + b·d³/6 + d·b·b²/2 = 1,90472·10¹⁰ mm⁴
      vu,máx con Mx y My a la vez en el vértice (#559 P-02; Mx = My en la placa cuadrada):
        358 386/(2 238,8·159,7) + 2·0,40·18,9665·10⁶·279,85/1,90472·10¹⁰ = 1,00237 + 2·0,11147 = 1,2253 MPa
      φvc = 0,75·mín(0,17·3; 0,083·(40·159,7/2 238,8 + 2) = 0,4028; 0,33)·√21 = 0,75·0,33·4,5826 = 1,1342 MPa (C.11.11.2.1)
      1,2253 > 1,1342 ⇒ NO cumple, relación 0,9256 (con los momentos por separado daba 1,1138 y cumplía)."""
    v = losa_dos_direcciones(SolicitudLosaDosDirecciones(luces_x_m=[6, 6, 6], luces_y_m=[6, 6, 6], **BASE)).valor
    c = next(x for x in v.punzonamiento if (x.eje_x, x.eje_y) == (2, 2))
    assert v.wu_kn_m2 == pytest.approx(10.04256, abs=1e-5)
    assert c.d_mm == pytest.approx(159.70, abs=0.005) and c.bo_mm == pytest.approx(2238.8, abs=0.05)
    assert c.vu_kn == pytest.approx(358.386, abs=0.001)
    assert c.vu_max_mpa == pytest.approx(1.2253, abs=1e-4)
    assert c.phi_vc_mpa == pytest.approx(1.1342, abs=1e-4)
    assert not c.cumple and c.relacion_capacidad == pytest.approx(0.9256, abs=1e-4)


def test_espesor_bajo_tabla_c95c_no_da_factible_global_713():
    """#713 (mismo patrón en dos direcciones): resistencia suficiente con espesor bajo la tabla C.9.5(c) → deflexión
    pendiente (C.9.5.3.4) y factible = False."""
    base = SolicitudLosaDosDirecciones(luces_x_m=[5, 5, 5], luces_y_m=[5, 5, 5], **BASE)
    h_tabla = losa_dos_direcciones(base).valor.espesor_minimo_tabla_mm
    v = losa_dos_direcciones(base.model_copy(update={"espesor_mm": h_tabla - 10})).valor
    assert v.estado_deflexion == "pendiente" and not v.factible
    assert "Deflexión pendiente" in v.motivo_no_factible
    ok = losa_dos_direcciones(base).valor
    assert ok.estado_deflexion == "cumple_por_espesor_minimo" and ok.factible == ok.factible_resistencia
