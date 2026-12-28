"""Losa con aberturas y columnas (C.13.4). Referencias ajenas al módulo (R21):

- Timoshenko y Woinowsky-Krieger: placas con cuatro, tres y dos bordes apoyados y placa sobre columnas.
- Placa con un hueco central: el mismo problema con otro elemento, el triángulo de Morley, programado aquí y sin nada en común.
- Estática: reacciones, momento estático del paño y equilibrio de columnas.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest
from pydantic import ValidationError
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

from src import losa_placa as lp
from src import placa_mef as pm
from src.losa_dos_direcciones import seccion_critica
from src.losa_maciza import SolicitudLosaUnaDireccion, losa_una_direccion
from src.losa_nervada import SolicitudLosaNervada, losa_nervada

CUATRO = [(0, 0, 1, 0), (0, 1, 1, 1), (0, 0, 0, 1), (1, 0, 1, 1)]


def _centro(r):
    return float(np.interp(r.ys[-1] / 2, r.ys, r.w[int(np.argmin(abs(r.xs - r.xs[-1] / 2)))]))


def test_placas_de_timoshenko():
    """ν = 0,3, en qa⁴/D: 0,00406 (cuatro bordes), 0,01286 (borde libre de tres) y 0,01309 (dos bordes, centro)."""
    r = pm.resolver(1, 1, 1, .3, 1, CUATRO, [], 0, [], .05)
    assert _centro(r) == pytest.approx(.00406, rel=.005) and np.nanmax(r.m[0]) == pytest.approx(.0479, rel=.01)
    r = pm.resolver(1, 1, 1, .3, 1, [CUATRO[0], CUATRO[2], CUATRO[3]], [], 0, [], .05)
    assert np.nanmax(r.w[:, -1]) == pytest.approx(.01286, rel=.005) and np.nanmax(r.m[0][:, -1]) == pytest.approx(.112, rel=.025)
    r = pm.resolver(1, 1, 1, .3, 1, CUATRO[2:], [], 0, [], .05)
    assert _centro(r) == pytest.approx(.01309, rel=.005)


def test_placa_sobre_columnas_de_timoshenko():
    """Paño interior de una placa sobre muchas columnas puntuales, ν = 0,2: w = 0,00581·qa⁴/D en el centro."""
    n, c = 7, .02
    cols = [(i - c / 2, j - c / 2, i + c / 2, j + c / 2) for i in range(1, n) for j in range(1, n)]
    r = pm.resolver(n, n, 1, .2, 1, [(0, 0, n, 0), (0, n, n, n), (0, 0, 0, n), (n, 0, n, n)], cols, 1e9, [], .125)
    m = int(np.argmin(abs(r.xs - n / 2)))
    assert r.w[m, m] == pytest.approx(.00581, rel=.03) and r.residuo < 1e-6


def _morley(n, hueco):
    """Placa 1 × 1 apoyada, q = D = 1, ν = 0,3, con hueco central: triángulos de curvatura constante."""
    nu, h = .3, 1 / n
    Dm = np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    vid, eid = {}, {}
    F, C, V, f = [], [], [], {}
    borde = {}
    for i in range(n):
        for j in range(n):
            if hueco and hueco[0] < (i + .5) * h < hueco[1] and hueco[0] < (j + .5) * h < hueco[1]:
                continue
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])) if (i + j) % 2 else ((q[0], q[1], q[3]), (q[1], q[2], q[3])):
                P = np.array(tri) * h
                A = np.zeros((6, 6))
                mon = lambda x, y: [1, x, y, x * x, x * y, y * y]                                     # noqa: E731
                g = []
                for k in range(3):
                    A[k] = mon(*P[k])
                    g.append(("v", tri[k]))
                for k in range(3):
                    a, b = sorted((tri[k], tri[(k + 1) % 3]))
                    t = (np.array(b) - a) / math.dist(a, b)
                    nx, ny = t[1], -t[0]
                    x, y = (np.array(a) + b) * h / 2
                    A[3 + k] = [0, nx, ny, 2 * x * nx, y * nx + x * ny, 2 * y * ny]
                    g.append(("e", (a, b)))
                Ai = np.linalg.inv(A)
                B = np.array([2 * Ai[3], 2 * Ai[5], 2 * Ai[4]])
                area = h * h / 2
                K = area * B.T @ Dm @ B
                ids = [vid.setdefault(z, len(vid)) for z in g]
                mid = [(P[k] + P[(k + 1) % 3]) / 2 for k in range(3)]                                 # cuadratura exacta de grado 2
                fe = area / 3 * sum(np.array(mon(*m)) for m in mid) @ Ai
                for r in range(6):
                    f[ids[r]] = f.get(ids[r], 0) + fe[r]
                    F += [ids[r]] * 6
                    C += ids
                    V += list(K[r])
                for z in g:
                    if z[0] == "v" and (z[1][0] in (0, n) or z[1][1] in (0, n)):
                        borde[vid[z]] = 1
    N = len(vid)
    K = coo_matrix((V, (F, C)), shape=(N, N)).tocsr()
    lib = np.array([i for i in range(N) if i not in borde])
    u = np.zeros(N)
    u[lib] = spsolve(K[lib][:, lib].tocsc(), np.array([f[i] for i in lib]))
    return max(u[i] for z, i in vid.items() if z[0] == "v")


def test_hueco_contra_otro_elemento_finito():
    s1, s2 = _morley(10, None), _morley(20, None)
    assert s2 + (s2 - s1) / 3 == pytest.approx(.00406, rel=.01)
    for a in (.2, .4):
        lim = (.5 - a / 2, .5 + a / 2)
        aqui = float(np.nanmax(pm.resolver(1, 1, 1, .3, 1, CUATRO, [], 0, [(lim[0], lim[0], lim[1], lim[1])], .025).w))
        m1, m2 = _morley(20, lim), _morley(40, lim)
        assert aqui == pytest.approx(m2 + (m2 - m1) / 3, rel=.02)


def _s(**c):
    base = dict(largo_x_m=5, largo_y_m=6, espesor_mm=150, apoyos=[dict(x0_m=0, y0_m=0, x1_m=5, y1_m=0), dict(x0_m=0, y0_m=6, x1_m=5, y1_m=6),
                                                                  dict(x0_m=0, y0_m=0, x1_m=0, y1_m=6), dict(x0_m=5, y0_m=0, x1_m=5, y1_m=6)],
                columnas=[], altura_columnas_m=3, aberturas=[], carga_muerta_kn_m2=6, carga_viva_kn_m2=2, fraccion_viva_permanente=.25,
                elementos_apoyados="fragiles", luz_para_flecha_m=5, fc_mpa=21, fy_mpa=420, recubrimiento_a_centro_barra_mm=26)
    return lp.SolicitudLosaPlaca(**{**base, **c})


def _placa_columnas(**c):
    cols = [dict(x_m=.2 + 5.6 * i, y_m=.2 + 5.6 * j, lado_x_mm=400, lado_y_mm=400) for i in range(3) for j in range(3)]
    return _s(**{**dict(largo_x_m=11.6, largo_y_m=11.6, espesor_mm=220, apoyos=[], columnas=cols, carga_muerta_kn_m2=7, luz_para_flecha_m=5.6), **c})


def test_reacciones_iguales_a_la_carga():
    r = lp.losa_placa(_placa_columnas(aberturas=[dict(x0_m=2, y0_m=2, ancho_x_m=1.5, ancho_y_m=2)])).valor
    s = _placa_columnas()
    qu = 1.2 * 7 + 1.6 * 2
    m = pm.resolver(11.6, 11.6, 1e4, .2, qu, [], lp._rect_columnas(s), 1e7, [(2, 2, 3.5, 4)], .25)
    assert sum(c[0] for c in m.columnas) == pytest.approx(qu * (11.6 ** 2 - 3))
    assert sum(p.reaccion_kn for p in r.punzonamiento) == pytest.approx(qu * (11.6 ** 2 - 3))


def test_momento_estatico_del_pano():
    """En todo el ancho, el momento de la losa equilibra el de la carga y las reacciones, corte por corte."""
    m = pm.resolver(11.6, 11.6, 1e4, .2, 1.0, [], lp._rect_columnas(_placa_columnas()), 1e7, [], .2)
    i = int(np.argmin(abs((m.xs[1:] + m.xs[:-1]) / 2 - 3)))
    x = (m.xs[i] + m.xs[i + 1]) / 2
    col = [(.2 + 5.6 * (k // 3), c[0]) for k, c in enumerate(m.columnas)]
    par = [c[1] for k, c in enumerate(m.columnas) if k // 3 == 0]
    estatico = sum(n * (x - xc) for xc, n in col if xc < x) - sum(par) - 11.6 * x ** 2 / 2
    assert float((m.m[0][i] * np.diff(m.ys)).sum()) == pytest.approx(estatico, rel=.02)


def test_la_abertura_suma_momento_y_acero():
    sin, con = lp.losa_placa(_s()).valor, lp.losa_placa(_s(aberturas=[dict(x0_m=2, y0_m=2, ancho_x_m=1, ancho_y_m=2)])).valor
    assert sin.aumento_por_aberturas == 1 and con.aumento_por_aberturas > 1.05
    b = con.bordes[0]
    ax = next(z.as_mm2_m for z in con.refuerzo if (z.cara, z.barras_paralelas_a) == ("abajo", "x"))
    assert b.as_interrumpida_x_mm2 == pytest.approx(ax * 2) and b.a_cada_lado_x_mm2 == pytest.approx(ax)
    assert con.flecha_sin_fisurar_mm > sin.flecha_sin_fisurar_mm and con.cambio_al_refinar_porcentaje < 3


def test_perimetro_tapado_a_mano():
    """Abertura centrada en la cara derecha, de 90° vista desde el centro: quita justo un lado de los cuatro."""
    seg, _, _ = seccion_critica(400, 400, 200, False, False, False, False)
    queda = lp.quitar_sombra(seg, [(500, -500, 900, 500)])
    assert sum(math.dist(*t) for t in queda) == pytest.approx(3 * 600, rel=.002)
    assert sum(math.dist(*t) for t in lp.quitar_sombra(seg, [(-900, -500, -500, 500)])) == pytest.approx(3 * 600, rel=.002)   # cruza ±180°


def test_punzonamiento_centrado_a_mano():
    bo, be, vu, phi = lp.punzonar(400, 400, 200, 28, 500, 0, 0, 0, (5000,) * 4, [])
    assert bo == be == pytest.approx(2400) and vu == pytest.approx(500e3 / 2400 / 200)
    assert phi == pytest.approx(.75 * .33 * math.sqrt(28))
    con = lp.punzonar(400, 400, 200, 28, 500, 0, 0, 0, (5000,) * 4, [(300, -200, 700, 200)])
    assert con[1] < be and con[2] > vu
    lado = lp.punzonar(400, 400, 200, 28, 500, 40, 0, 0, (5000,) * 4, [])
    assert lado[2] == pytest.approx(lp.punzonar(400, 400, 200, 28, 500, -40, 0, 0, (5000,) * 4, [])[2]) and lado[2] > vu
    assert lp.punzonar(400, 400, 200, 28, 500, 0, 0, 0, (200, 5000, 5000, 5000), [])[0] == pytest.approx(2 * 500 + 600)


def test_abertura_junto_a_columna_castiga_el_punzonamiento():
    lejos = lp.losa_placa(_placa_columnas()).valor.punzonamiento[4]
    cerca = lp.losa_placa(_placa_columnas(aberturas=[dict(x0_m=6.1, y0_m=5.5, ancho_x_m=.6, ancho_y_m=.6)])).valor.punzonamiento[4]
    assert cerca.perimetro_efectivo_mm < lejos.perimetro_efectivo_mm and cerca.vu_mpa / cerca.phi_vc_mpa > 1.1 * lejos.vu_mpa / lejos.phi_vc_mpa


@pytest.mark.parametrize("c", [dict(apoyos=[]), dict(aberturas=[dict(x0_m=4.5, y0_m=1, ancho_x_m=1, ancho_y_m=1)]),
                               dict(aberturas=[dict(x0_m=0.5, y0_m=0.5, ancho_x_m=4, ancho_y_m=5)]), dict(carga_muerta_kn_m2=2),
                               dict(columnas=[dict(x_m=2.5, y_m=3, lado_x_mm=300, lado_y_mm=300)], aberturas=[dict(x0_m=2, y0_m=2, ancho_x_m=1, ancho_y_m=2)])])
def test_entradas_incoherentes(c):
    with pytest.raises(ValidationError):
        _s(**c)


def test_losa_que_se_cae():
    with pytest.raises(ValueError, match="apoyada"):
        lp.losa_placa(_s(apoyos=[dict(x0_m=0, y0_m=2, x1_m=5, y1_m=2)]))


def _rapida(x, y, ax, ay, sistema="sin_vigas"):
    return lp.abertura_rapida(lp.SolicitudAberturaRapida(sistema=sistema, luz_x_m=6, luz_y_m=8, as_x_mm2_m=500, as_y_mm2_m=400,
                                                         abertura=dict(x0_m=x, y0_m=y, ancho_x_m=ax, ancho_y_m=ay))).valor


def test_regla_rapida():
    """Paño 6 × 8: media franja de columna 1,5 m; franja 3 m; límite junto a la columna 3/8 = 0,375 m; cruce, 0,75 m."""
    centro = _rapida(2, 2, 2, 4)
    assert centro.permitida_sin_analisis and centro.zonas[0].zona == "dos_franjas_centrales"
    assert centro.agregar_a_cada_lado_x_mm2 == 1000 and centro.agregar_a_cada_lado_y_mm2 == 400
    assert _rapida(.5, .5, .37, .37).permitida_sin_analisis and not _rapida(.5, .5, .38, .2).permitida_sin_analisis
    assert _rapida(.5, 3, .74, 1.2).permitida_sin_analisis and not _rapida(.5, 3, .76, 1).permitida_sin_analisis
    assert not _rapida(.5, 3, .5, 1.3).permitida_sin_analisis                     # la central en y mide 5 m: 1/4 = 1,25 m
    assert not _rapida(2, 2, 1, 1, "con_vigas").permitida_sin_analisis


def _aligerada(e, H, L, **c):
    return losa_nervada(SolicitudLosaNervada(**{**dict(
        luces_libres_m=[L, L, L], apoyo_extremo="viga_borde", altura_total_mm=e, loseta_superior_mm=e - H, ancho_nervio_mm=100, separacion_nervios_mm=400,
        aligeramiento="arcilla_o_concreto", aligerante_kn_m2=.8, carga_muerta_adicional_kn_m2=1.5, carga_viva_kn_m2=1.8, fc_mpa=21, fy_mpa=420), **c})).valor


@pytest.mark.parametrize("e,H,vc", [(170, 120, .08), (200, 150, .0875), (250, 200, .1), (300, 250, .1125)])
def test_volumen_de_la_aligerada_de_ladrillo(e, H, vc):
    """Tabla de obra con ladrillo de 30 × 30 cm, nervio de 10 cm y loseta de 5 cm."""
    v = _aligerada(e, H, 3)
    assert v.concreto_m3_m2 == pytest.approx(vc) and v.concreto_m3_m2 + v.aligerante_m3_m2 == pytest.approx(e / 1000)


def test_el_diseno_calcula_la_flecha_si_la_tabla_no_basta():
    sin, con = _aligerada(170, 120, 4), _aligerada(170, 120, 4, fraccion_viva_permanente=.25)
    assert sin.estado_deflexion == "pendiente" and sin.flecha is None and not sin.factible
    assert con.estado_deflexion.endswith("_calculada") and len(con.flecha.vanos) == 3
    assert (con.estado_deflexion == "cumple_calculada") == con.flecha.cumple
    base = dict(luces_libres_m=[4, 4], apoyo_extremo="simple", espesor_mm=140, carga_muerta_adicional_kn_m2=1.5, carga_viva_kn_m2=1.8, fc_mpa=21, fy_mpa=420)
    v = losa_una_direccion(SolicitudLosaUnaDireccion(**base, fraccion_viva_permanente=.25)).valor
    assert v.estado_deflexion.endswith("_calculada") and v.factible == (v.factible_resistencia and v.flecha.cumple)


def test_flecha_entre_dos_cotas():
    """Mcr = 0,62·√21·h²/6. Si ningún punto lo pasa, las dos cotas son la misma; la fisurada contiene al resultado."""
    fina, gruesa = (lp.losa_placa(_s(espesor_mm=h, carga_muerta_kn_m2=6)).valor for h in (130, 200))
    assert gruesa.flecha_despues_de_tabiques_min_mm == pytest.approx(gruesa.flecha_despues_de_tabiques_max_mm) and gruesa.estado_flecha == "cumple"
    assert fina.flecha_despues_de_tabiques_max_mm > 1.2 * fina.flecha_despues_de_tabiques_min_mm
    mcr = .62 * math.sqrt(21) * 130 ** 2 / 6 / 1000
    assert max(z.mu_kn_m_m for z in fina.refuerzo) / (1.2 * 6 + 1.6 * 2) * 8 > mcr
