"""motor-geometria G0 y G1: casos de libro, dos caminos, abstención e intervalos."""
import math
import os
import random
import sys
from fractions import Fraction

import pytest
from pydantic import ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import (SolicitudAngulo, SolicitudComponentes, SolicitudSemejanza, SolicitudTriangulo, angulo_contrato,  # noqa: E402
                 componentes_contrato, semejanza_contrato, triangulo_contrato)
from src import nucleo as nu  # noqa: E402
from src import triangulos as tr  # noqa: E402


def tri(caso, **k):
    return triangulo_contrato(SolicitudTriangulo(datos=dict(caso=caso, **k)))


def ang(ref="ninguna", **k):
    return angulo_contrato(SolicitudAngulo(angulo=k, referencia=ref)).valor


def comp(m, direccion, **plano):
    return componentes_contrato(SolicitudComponentes(magnitud=m, direccion=direccion, plano=plano)).valor


# ── cotejo con D. Ortiz Soto, «Análisis de Estructuras: Problemas Resueltos» (2014) ──────────────────
def test_ortiz_1_1_reaccion_de_un_rodillo_sobre_plano_5_en_12():
    """Ejercicio 1.1, págs. 3-4: θ = 22,6198°, componentes 0,38461 y 0,9231; con R = 5,5385 son 2,13 y 5,112."""
    v = comp(5.5385, "normal_al_plano", modo="pendiente", horizontal=12, vertical=5)
    assert v.inclinacion_grados == pytest.approx(22.6198, abs=5e-4)     # el libro trunca: 22,61986
    assert (v.horizontal, v.vertical) == (pytest.approx(2.13, abs=5e-3), pytest.approx(5.112, abs=1e-3))
    assert (v.horizontal / 5.5385, v.vertical / 5.5385) == (pytest.approx(5 / 13), pytest.approx(12 / 13))
    assert v.longitud_inclinada_por_metro_horizontal * 24 == pytest.approx(26)      # longitud de la viga, pág. 5


@pytest.mark.parametrize("lado,esperado", [(3, 2.1213), (4, 2.8284)])
def test_ortiz_2_6_coordenadas_giradas_45_grados(lado, esperado):
    """Ejercicio 2.6, pág. 127: 3·cos 45° = 2,1213 y 4·cos 45° = 2,8284."""
    v = comp(lado, "horizontal", modo="angulo", grados=45)
    assert v.normal_al_plano == pytest.approx(esperado, abs=5e-5) and v.paralela_al_plano == pytest.approx(esperado, abs=5e-5)


# ── triángulos a mano ────────────────────────────────────────────────────────────────────────────
def test_3_4_5():
    r = tri("LLL", a_m=3, b_m=4, c_m=5)
    t = r.valor.soluciones[0]
    assert t.C_grados == pytest.approx(90) and t.tipo == "rectangulo" and t.area_m2 == pytest.approx(6)
    assert t.A_grados == pytest.approx(math.degrees(math.atan(3 / 4))) and t.verificacion.coincide
    assert r.valor.pasos and r.aviso_responsabilidad_profesional and not r.en_borde_dominio


def test_lla_30_grados_recorre_los_cuatro_desenlaces():
    """b = 10, A = 30°: la altura es 5. a = 4 no llega; 5 es tangente; 6 da dos; 12 da uno."""
    assert tri("LLA", a_m=4, b_m=10, A_grados=30).valor.n_soluciones == 0
    tan = tri("LLA", a_m=5, b_m=10, A_grados=30)
    assert tan.valor.n_soluciones == 1 and tan.valor.soluciones[0].B_grados == pytest.approx(90)
    assert tan.valor.numero_condicion is None and tan.en_borde_dominio and any("tangente" in a for a in tan.advertencias)
    dos = tri("LLA", a_m=6, b_m=10, A_grados=30)
    raiz = math.sqrt(36 - 25)
    assert [t.c_m for t in dos.valor.soluciones] == pytest.approx([10 * math.cos(math.pi / 6) + raiz, 10 * math.cos(math.pi / 6) - raiz])
    assert any("DOS" in a for a in dos.advertencias)
    assert tri("LLA", a_m=12, b_m=10, A_grados=30).valor.n_soluciones == 1


def test_casi_tangente_se_avisa_aunque_no_cierre():
    for a, n in ((5 * (1 - 1e-8), 0), (5 * (1 + 1e-8), 2)):
        r = tri("LLA", a_m=a, b_m=10, A_grados=30)
        assert r.valor.n_soluciones == n and r.en_borde_dominio and any("amplifica" in x for x in r.advertencias)


@pytest.mark.parametrize("a,b,A,n", [(10, 10, 30, 1), (10, 10, 100, 0), (12, 10, 100, 1), (8, 10, 100, 0), (12, 10, 90, 1)])
def test_lla_bordes(a, b, A, n):
    assert tri("LLA", a_m=a, b_m=b, A_grados=A).valor.n_soluciones == n


def test_mil_triangulos_al_azar_por_los_cinco_casos():
    """Se fabrica el triángulo desde tres puntos y cada caso debe recuperarlo; ninguno se abstiene sin motivo."""
    rng = random.Random(1284)
    hechos = 0
    while hechos < 1000:
        P = [(rng.uniform(-50, 50), rng.uniform(-50, 50)) for _ in range(3)]
        a, b, c = math.dist(P[1], P[2]), math.dist(P[0], P[2]), math.dist(P[0], P[1])
        doble = abs((P[1][0] - P[0][0]) * (P[2][1] - P[0][1]) - (P[2][0] - P[0][0]) * (P[1][1] - P[0][1]))
        if doble / max(a, b, c) ** 2 < 0.01:
            continue
        hechos += 1

        def interior(i, j, k):
            u, v = [(P[m][0] - P[i][0], P[m][1] - P[i][1]) for m in (j, k)]
            return math.degrees(math.atan2(abs(u[0] * v[1] - u[1] * v[0]), u[0] * v[0] + u[1] * v[1]))
        A, B, C = interior(0, 1, 2), interior(1, 0, 2), interior(2, 0, 1)
        for caso, datos in (("LLL", dict(a_m=a, b_m=b, c_m=c)), ("LAL", dict(a_m=a, b_m=b, C_grados=C)), ("ALA", dict(A_grados=A, B_grados=B, c_m=c)),
                            ("AAL", dict(A_grados=A, B_grados=B, a_m=a)), ("LLA", dict(a_m=a, b_m=b, A_grados=A))):
            v = tri(caso, **datos).valor
            if caso == "LLA" and v.abstencion:
                assert abs(math.cos(math.radians(B))) < 1e-5
                continue
            assert v.abstencion is None, (caso, datos, v.abstencion)
            assert any([t.a_m, t.b_m, t.c_m, t.A_grados, t.B_grados, t.C_grados, t.area_m2] == pytest.approx([a, b, c, A, B, C, doble / 2], rel=1e-6)
                       for t in v.soluciones), (caso, datos)


def test_el_segundo_camino_detecta_un_error(monkeypatch):
    """Si un camino se equivoca, no sale ningún número."""
    monkeypatch.setattr(tr, "lll_2", lambda a, b, c: [(a, b, c, 1.0, 1.0, math.pi - 2)])
    v = tri("LLL", a_m=3, b_m=4, c_m=5).valor
    assert v.abstencion.regla == "caminos_no_coinciden" and v.soluciones == [] and v.n_soluciones is None


@pytest.mark.parametrize("caso,datos", [
    ("LLL", dict(a_m=1, b_m=1, c_m=2 - 1e-14)), ("ALA", dict(A_grados=90, B_grados=89.9999999, c_m=1)),
    ("LAL", dict(a_m=1, b_m=1, C_grados=1e-8)), ("LLA", dict(a_m=5, b_m=10, A_grados=1e-6)),
    ("LLA", dict(a_m=10, b_m=10, A_grados=90)), ("AAL", dict(A_grados=1e-9, B_grados=20, a_m=1))])
def test_casi_degenerado_se_abstiene(caso, datos):
    r = tri(caso, **datos)
    assert r.valor.abstencion.regla == "mal_condicionado" and r.valor.soluciones == [] and r.en_borde_dominio


def test_angosto_pero_bien_condicionado_no_se_abstiene():
    """Con a = 1, b = 0,5 y C = 1e-6° el triángulo casi se cierra, pero c = 0,5 queda bien definido."""
    v = tri("LAL", a_m=1, b_m=0.5, C_grados=1e-6).valor
    assert v.abstencion is None and v.soluciones[0].c_m == pytest.approx(0.5) and v.soluciones[0].verificacion.residuo_relativo < 1e-14


def test_sensible_advierte_sin_abstenerse():
    r = tri("ALA", A_grados=90, B_grados=89.9, c_m=1)
    assert r.valor.n_soluciones == 1 and r.valor.numero_condicion == pytest.approx(573, rel=1e-3)
    assert any("amplifica" in a for a in r.advertencias)


@pytest.mark.parametrize("caso,datos", [("LLL", dict(a_m=1, b_m=2, c_m=3)), ("LLL", dict(a_m=1, b_m=2, c_m=9)),
                                        ("ALA", dict(A_grados=100, B_grados=80, c_m=1))])
def test_lo_que_no_cierra_es_error_de_datos(caso, datos):
    with pytest.raises(ValueError, match="triángulo|180"):
        tri(caso, **datos)


def test_intervalos_de_la_medida():
    """ALA con c = 100 ± 0,1 m y ángulos de 60° ± 0,01°: a = c·sen A/sen C, máximo con A y B mayores."""
    t = tri("ALA", A_grados=60, B_grados=60, c_m=100, incertidumbre_lado_m=0.1, incertidumbre_angulo_grados=0.01).valor.soluciones[0]
    g = math.radians
    assert t.intervalos.a_m.maximo == pytest.approx(100.1 * math.sin(g(60.01)) / math.sin(g(59.98)))
    assert t.intervalos.a_m.minimo == pytest.approx(99.9 * math.sin(g(59.99)) / math.sin(g(60.02)))
    assert t.intervalos.C_grados.minimo == pytest.approx(59.98) and t.intervalos.a_m.minimo < t.a_m < t.intervalos.a_m.maximo


def test_intervalo_lal_incluye_el_minimo_interior_1630():
    """a = 1,5 ± 0,5; b = 2 ± 0,5; C = 30°: c baja hasta b·sen C = 0,75 m cuando a = b·cos C, dentro del rango."""
    i = tri("LAL", a_m=1.5, b_m=2, C_grados=30, incertidumbre_lado_m=0.5).valor.soluciones[0].intervalos
    assert i.c_m.minimo == pytest.approx(0.75)


@pytest.mark.parametrize("caso", ["LLL", "LAL", "ALA", "AAL", "LLA"])
def test_ninguna_medida_posible_se_sale_del_intervalo_1630(caso):
    """Muestreo al azar dentro de la incertidumbre, sin usar los puntos críticos: ninguna salida cae fuera y el intervalo no sobra."""
    rnd = random.Random(1630)
    campos = {"LLL": ("a_m", "b_m", "c_m"), "LAL": ("a_m", "b_m", "C_grados"), "ALA": ("A_grados", "B_grados", "c_m"),
              "AAL": ("A_grados", "B_grados", "a_m"), "LLA": ("a_m", "b_m", "A_grados")}[caso]
    usados = 0
    while usados < 60:
        dato = {c: rnd.uniform(15, 120) if c.endswith("grados") else rnd.uniform(1.5, 3) for c in campos}
        ul, ua = rnd.uniform(0.05, 0.5), rnd.uniform(1, 12)
        inc = dict(incertidumbre_lado_m=ul) | ({} if caso == "LLL" else dict(incertidumbre_angulo_grados=ua))
        try:
            sols = tri(caso, **dato, **inc).valor.soluciones
        except (ValueError, ValidationError):
            continue
        if not sols or sols[0].intervalos is None:
            continue
        usados += 1
        ext = [{} for _ in sols]
        for _ in range(250):
            m = {}
            for c, v in dato.items():
                u = ua if c.endswith("grados") else ul
                m[c] = v + rnd.choice((-u, u, rnd.uniform(-u, u)))
            otros = tri(caso, **m).valor.soluciones
            assert len(otros) in (0, len(sols))                  # 0: el motor se abstuvo por condicionamiento
            for e, t in zip(ext, otros):
                for k in ("a_m", "b_m", "c_m", "A_grados", "B_grados", "C_grados", "area_m2"):
                    e.setdefault(k, []).append(getattr(t, k))
        for e, s in zip(ext, sols):
            for k, vs in e.items():
                r = getattr(s.intervalos, k)
                ancho = r.maximo - r.minimo
                assert r.minimo - 1e-9 <= min(vs) and max(vs) <= r.maximo + 1e-9, (caso, dato, k)
                assert max(vs) - min(vs) >= 0.8 * ancho - 1e-9, (caso, dato, k)


def test_cerca_de_la_tangencia_no_inventa_un_angulo_recto_1284():
    """b = 2, A = 30°: con a = 1 − 5e-13 no hay triángulo y con 1 + 5e-13 hay dos. Más cerca, el motor se abstiene."""
    for a, n in ((1 - 6e-13, 0), (1 + 6e-13, 2), (1 - 1e-13, None), (1 + 1e-13, None)):
        r = tri("LLA", a_m=a, b_m=2, A_grados=30)
        assert r.valor.n_soluciones == n and r.en_borde_dominio and not any("tangente:" in x for x in r.advertencias)
        assert n is not None or r.valor.abstencion.regla == "mal_condicionado"


def test_si_la_medida_no_asegura_el_triangulo_no_hay_intervalo():
    r = tri("LLA", a_m=5.05, b_m=10, A_grados=30, incertidumbre_lado_m=0.1)
    assert r.valor.n_soluciones == 2 and r.valor.soluciones[0].intervalos is None
    assert any("número de triángulos" in a for a in r.advertencias)
    with pytest.raises(ValidationError):
        tri("LLL", a_m=3, b_m=4, c_m=5, incertidumbre_angulo_grados=0.1)


# ── ángulos ──────────────────────────────────────────────────────────────────────────────────────
def test_todas_las_formas_del_mismo_angulo():
    for k in (dict(forma="decimal", grados=45.5), dict(forma="gms", grados=45, minutos=30, segundos=0), dict(forma="radianes", radianes=math.radians(45.5)),
              dict(forma="centesimal", gon=45.5 / 0.9)):
        v = ang(**k)
        assert v.grados_decimales == pytest.approx(45.5) and v.gms.texto == "45°30'00.00\"" and v.verificacion.coincide and v.direccion is None


@pytest.mark.parametrize("grados,texto", [(10.35, "10°21'00.00\""), (59.9999999999, "60°00'00.00\""), (-0.5, "-0°30'00.00\""), (-1e-12, "0°00'00.00\"")])
def test_los_segundos_nunca_llegan_a_60(grados, texto):
    """Con 10,35° la cuenta en coma flotante da 10°20'60.00\"."""
    assert ang(forma="decimal", grados=grados).gms.texto == texto


@pytest.mark.parametrize("az,rumbo", [(0, "N 0°00'00.00\" E"), (45, "N 45°00'00.00\" E"), (135, "S 45°00'00.00\" E"), (225, "S 45°00'00.00\" W"),
                                      (300, "N 60°00'00.00\" W"), (180, "S 0°00'00.00\" E"), (-60, "N 60°00'00.00\" W")])
def test_azimut_a_rumbo(az, rumbo):
    d = ang("azimut", forma="decimal", grados=az).direccion
    assert d.rumbo == rumbo and d.azimut_grados == az % 360
    assert (d.proyeccion_este, d.proyeccion_norte) == pytest.approx((math.sin(math.radians(az)), math.cos(math.radians(az))), abs=1e-12)


def test_rumbo_ida_y_vuelta_exacta():
    for desde, hacia, az in (("N", "E", Fraction(3037, 100)), ("S", "E", 180 - Fraction(3037, 100)), ("S", "W", 180 + Fraction(3037, 100)), ("N", "W", 360 - Fraction(3037, 100))):
        d = ang(forma="rumbo", desde=desde, grados=30, minutos=22, segundos=12, hacia=hacia).direccion
        assert d.azimut_grados == float(az) and d.rumbo == f"{desde} 30°22'12.00\" {hacia}"


def test_eje_x_antihorario():
    d = ang("x_antihorario", forma="decimal", grados=120).direccion
    assert d.azimut_grados == 330 and d.angulo_x_grados == 120 and d.rumbo == "N 30°00'00.00\" W"


def test_tangente_de_90_no_existe_y_muchas_vueltas_no_pierden_cifras():
    assert ang(forma="decimal", grados=90).tangente is None and ang(forma="centesimal", gon=300).tangente is None
    assert ang(forma="decimal", grados=36000 - 330).seno == pytest.approx(0.5, abs=1e-15)


def test_angulos_imposibles():
    for k in (dict(forma="gms", grados=1, minutos=60, segundos=0), dict(forma="gms", grados=1, minutos=True, segundos=0),
              dict(forma="rumbo", desde="N", grados=90, minutos=1, segundos=0, hacia="E")):
        with pytest.raises(ValidationError):
            ang(**k)
    with pytest.raises(ValueError, match="rumbo"):
        ang("x_antihorario", forma="rumbo", desde="N", grados=10, minutos=0, segundos=0, hacia="E")


# ── semejanza y componentes ──────────────────────────────────────────────────────────────────────
def test_semejanza_exacta():
    v = semejanza_contrato(SolicitudSemejanza(a_m=3, b_m=4, c_m=5, lado_conocido="b", valor_conocido_m=0.1)).valor
    assert (v.a_m, v.b_m, v.c_m) == (0.075, 0.1, 0.125) and v.razon == 0.025 and v.razon_areas == 0.000625 and v.verificacion.coincide


def test_semejanza_degenerada():
    r = semejanza_contrato(SolicitudSemejanza(a_m=1, b_m=1, c_m=2 - 1e-14, lado_conocido="a", valor_conocido_m=2))
    assert r.valor.abstencion.regla == "mal_condicionado" and r.valor.a_m is None and r.en_borde_dominio
    with pytest.raises(ValueError, match="no forman"):
        semejanza_contrato(SolicitudSemejanza(a_m=1, b_m=1, c_m=3, lado_conocido="a", valor_conocido_m=2))


@pytest.mark.parametrize("direccion", ["vertical", "horizontal", "normal_al_plano", "paralela_al_plano"])
def test_las_dos_descomposiciones_conservan_la_magnitud(direccion):
    v = comp(10, direccion, modo="pendiente", horizontal=3, vertical=1)
    assert math.hypot(v.horizontal, v.vertical) == pytest.approx(10) and math.hypot(v.normal_al_plano, v.paralela_al_plano) == pytest.approx(10)
    assert v.verificacion.coincide


def test_peso_sobre_plano_inclinado():
    v = comp(100, "vertical", modo="angulo", grados=30)
    assert (v.normal_al_plano, v.paralela_al_plano) == pytest.approx((86.60254, 50))
    assert (v.horizontal, v.vertical) == (0, 100)


def test_la_tolerancia_crece_con_la_condicion():
    assert nu.tolerancia(1) == 1e-10 and nu.tolerancia(1e6) == pytest.approx(1e-6)
