"""Pruebas de motor-estatica (#1238) con la solución a mano escrita en cada caso. Unidades kN, m."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import SolicitudArmadura, SolicitudCuerpos, armadura_contrato, cuerpos_contrato  # noqa: E402

P = lambda x, y: dict(x=x, y=y)  # noqa: E731
ABAJO = -90.0


def viga(L=6.0, **kw):
    base = dict(cuerpos=[dict(id="AB", puntos=[P(0, 0), P(L, 0)])],
                apoyos=[dict(id="A", cuerpo="AB", tipo="articulacion", punto=P(0, 0)),
                        dict(id="B", cuerpo="AB", tipo="rodillo", punto=P(L, 0), angulo_grados=90.0)])
    base.update(kw)
    return SolicitudCuerpos(**base)


def reac(r, id_):
    return next(x for x in r.valor.reacciones if x.apoyo == id_)


def m_en(diag, s):
    return min(diag.puntos, key=lambda p: abs(p.s_m - s)).m_knm


# ───────────── vigas isostáticas ─────────────
def test_viga_simple_carga_uniforme():
    """w = 10 kN/m en L = 6: R = wL/2 = 30; M máx = wL²/8 = 45 en el centro; V(0+) = 30."""
    r = cuerpos_contrato(viga(distribuidas=[dict(cuerpo="AB", desde=P(0, 0), hasta=P(6, 0), q_inicio_kn_m=10,
                                                 q_fin_kn_m=10, angulo_grados=ABAJO)]))
    v = r.valor
    assert v.determinacion.clasificacion == "isostatica" and v.abstencion is None
    assert reac(r, "A").ry_kn == pytest.approx(30) and reac(r, "B").ry_kn == pytest.approx(30)
    assert reac(r, "A").rx_kn == pytest.approx(0, abs=1e-9)
    d = v.diagramas[0]
    assert d.m_max_kn_m == pytest.approx(45) and d.s_m_max_m == pytest.approx(3)
    assert d.puntos[1].v_kn == pytest.approx(30 - 10 * d.puntos[1].s_m)
    assert v.equilibrio.cierra and v.residuo_por_cuerpo_max < 1e-9


def test_voladizo_con_carga_en_la_punta():
    """Empotrado en 0, P = 5 hacia abajo en x = 2: Ry = 5, M = +10 (antihorario); M(0+) = −10 (negativo)."""
    s = SolicitudCuerpos(cuerpos=[dict(id="V", puntos=[P(0, 0), P(2, 0)])],
                         apoyos=[dict(id="E", cuerpo="V", tipo="empotramiento", punto=P(0, 0))],
                         cargas_puntuales=[dict(cuerpo="V", punto=P(2, 0), fx_kn=0, fy_kn=-5)])
    r = cuerpos_contrato(s)
    e = reac(r, "E")
    assert e.ry_kn == pytest.approx(5) and e.m_knm == pytest.approx(10)
    d = r.valor.diagramas[0]
    assert d.m_min_kn_m == pytest.approx(-10) and m_en(d, 1.0) == pytest.approx(-5)


def test_carga_triangular():
    """q de 0 a q0 = 12 en L = 6: RA = q0L/6 = 12, RB = q0L/3 = 24; M máx = q0L²/(9√3) en x = L/√3."""
    r = cuerpos_contrato(viga(puntos_por_tramo=5, distribuidas=[dict(
        cuerpo="AB", desde=P(0, 0), hasta=P(6, 0), q_inicio_kn_m=0, q_fin_kn_m=12, angulo_grados=ABAJO)]))
    assert reac(r, "A").ry_kn == pytest.approx(12) and reac(r, "B").ry_kn == pytest.approx(24)
    d = r.valor.diagramas[0]
    assert d.m_max_kn_m == pytest.approx(12 * 36 / (9 * math.sqrt(3)), rel=1e-9)   # exacto aun con 5 puntos
    assert d.s_m_max_m == pytest.approx(6 / math.sqrt(3), rel=1e-9)


def test_carga_horizontal_la_toma_la_articulacion():
    r = cuerpos_contrato(viga(cargas_puntuales=[dict(cuerpo="AB", punto=P(3, 0), fx_kn=8, fy_kn=0)]))
    assert reac(r, "A").rx_kn == pytest.approx(-8) and reac(r, "B").ry_kn == pytest.approx(0, abs=1e-9)
    d = r.valor.diagramas[0]
    assert d.puntos[1].n_kn == pytest.approx(8)          # tramo 0–3 en tracción: la articulación tira hacia −x


def test_momento_aplicado_da_par_de_reacciones():
    """Par M0 = 12 antihorario en el centro de L = 6. ΣM_A = 6·RB + 12 = 0 → RB = −2, RA = +2 (forman el par
    opuesto, horario). M salta de −6 a +6 en el punto del par."""
    r = cuerpos_contrato(viga(momentos=[dict(cuerpo="AB", punto=P(3, 0), m_knm=12)]))
    assert reac(r, "A").ry_kn == pytest.approx(2) and reac(r, "B").ry_kn == pytest.approx(-2)
    d = r.valor.diagramas[0]
    assert d.m_max_kn_m == pytest.approx(6) and d.m_min_kn_m == pytest.approx(-6)


def test_homogeneidad_duplicar_las_cargas_duplica_las_reacciones():
    def ry(q):
        return reac(cuerpos_contrato(viga(distribuidas=[dict(cuerpo="AB", desde=P(1, 0), hasta=P(4, 0),
                                                             q_inicio_kn_m=q, q_fin_kn_m=2 * q, angulo_grados=ABAJO)])),
                    "B").ry_kn
    assert ry(10) == pytest.approx(2 * ry(5))


# ───────────── varios cuerpos ─────────────
def test_viga_gerber():
    """Cuerpo 1: 0–6 con articulación en 0 y rodillo en 4; rótula en 6; cuerpo 2: 6–10 con rodillo en 10. w = 10.
    Cuerpo 2: H = R10 = 20. Cuerpo 1: ΣM0: 4·R4 = 60·3 + 20·6 → R4 = 75; R0 = 60 + 20 − 75 = 5. M(6) = 0."""
    s = SolicitudCuerpos(
        cuerpos=[dict(id="C1", puntos=[P(0, 0), P(6, 0)]), dict(id="C2", puntos=[P(6, 0), P(10, 0)])],
        apoyos=[dict(id="A", cuerpo="C1", tipo="articulacion", punto=P(0, 0)),
                dict(id="B", cuerpo="C1", tipo="rodillo", punto=P(4, 0), angulo_grados=90.0),
                dict(id="C", cuerpo="C2", tipo="rodillo", punto=P(10, 0), angulo_grados=90.0)],
        articulaciones_internas=[dict(id="H", cuerpos=["C1", "C2"], punto=P(6, 0))],
        distribuidas=[dict(cuerpo="C1", desde=P(0, 0), hasta=P(6, 0), q_inicio_kn_m=10, q_fin_kn_m=10, angulo_grados=ABAJO),
                      dict(cuerpo="C2", desde=P(6, 0), hasta=P(10, 0), q_inicio_kn_m=10, q_fin_kn_m=10, angulo_grados=ABAJO)])
    r = cuerpos_contrato(s)
    assert r.valor.determinacion.incognitas == 6 and r.valor.determinacion.ecuaciones == 6
    assert reac(r, "C").ry_kn == pytest.approx(20) and reac(r, "B").ry_kn == pytest.approx(75)
    assert reac(r, "A").ry_kn == pytest.approx(5)
    d1 = r.valor.diagramas[0]
    assert d1.puntos[-1].m_knm == pytest.approx(0, abs=1e-9)                    # la rótula no transmite momento
    assert m_en(d1, 4.0) == pytest.approx(5 * 4 - 10 * 16 / 2)                   # −60 sobre el apoyo interior


def test_arco_triarticulado():
    """Barras (0,0)–(5,5) y (5,5)–(10,0), articulaciones en las bases y rótula en la clave, P = 100 en la clave.
    Simetría: Ay = By = 50; empuje H = PL/(4h) = 100·10/20 = 50."""
    s = SolicitudCuerpos(
        cuerpos=[dict(id="I", puntos=[P(0, 0), P(5, 5)]), dict(id="D", puntos=[P(5, 5), P(10, 0)])],
        apoyos=[dict(id="A", cuerpo="I", tipo="articulacion", punto=P(0, 0)),
                dict(id="B", cuerpo="D", tipo="articulacion", punto=P(10, 0))],
        articulaciones_internas=[dict(id="K", cuerpos=["I", "D"], punto=P(5, 5))],
        cargas_puntuales=[dict(cuerpo="I", punto=P(5, 5), fx_kn=0, fy_kn=-100)])
    r = cuerpos_contrato(s)
    a, b = reac(r, "A"), reac(r, "B")
    assert a.ry_kn == pytest.approx(50) and b.ry_kn == pytest.approx(50)
    assert a.rx_kn == pytest.approx(50) and b.rx_kn == pytest.approx(-50)
    assert r.valor.diagramas[1].n_max_abs_kn == pytest.approx(50 * math.sqrt(2))   # barras biarticuladas en compresión
    assert r.valor.diagramas[1].puntos[2].n_kn == pytest.approx(-50 * math.sqrt(2))


def test_marco_en_l():
    """Columna (0,0)–(0,3) y viga (0,3)–(4,3) como un solo cuerpo, empotrado en la base, P = 10 hacia abajo en (4,3):
    Ry = 10, M = r × F → reacción +40; la columna trabaja a compresión N = −10 y M constante."""
    s = SolicitudCuerpos(cuerpos=[dict(id="L", puntos=[P(0, 0), P(0, 3), P(4, 3)])],
                         apoyos=[dict(id="E", cuerpo="L", tipo="empotramiento", punto=P(0, 0))],
                         cargas_puntuales=[dict(cuerpo="L", punto=P(4, 3), fx_kn=0, fy_kn=-10)])
    r = cuerpos_contrato(s)
    e = reac(r, "E")
    assert e.ry_kn == pytest.approx(10) and e.m_knm == pytest.approx(40) and e.rx_kn == pytest.approx(0, abs=1e-9)
    d = r.valor.diagramas[0]
    col = [p for p in d.puntos if 0 < p.s_m < 3]
    assert all(p.n_kn == pytest.approx(-10) for p in col)
    assert all(abs(p.m_knm) == pytest.approx(40) for p in col)
    assert d.puntos[-1].m_knm == pytest.approx(0, abs=1e-9)


def test_rodillo_inclinado():
    """Rodillo sobre un plano a 30°: la reacción es normal al plano (dirección 120°). Carga vertical 10 en el centro
    de L = 4 con articulación en 0: ΣM0 → R·sin120°·4 = 10·2 → R = 5/sin120°."""
    s = viga(L=4.0, apoyos=[dict(id="A", cuerpo="AB", tipo="articulacion", punto=P(0, 0)),
                            dict(id="B", cuerpo="AB", tipo="rodillo", punto=P(4, 0), angulo_grados=120.0)],
             cargas_puntuales=[dict(cuerpo="AB", punto=P(2, 0), fx_kn=0, fy_kn=-10)])
    b = reac(cuerpos_contrato(s), "B")
    R = 5 / math.sin(math.radians(120))
    assert b.ry_kn == pytest.approx(5) and b.rx_kn == pytest.approx(R * math.cos(math.radians(120)))


# ───────────── determinación y abstenciones ─────────────
def test_un_solo_apoyo_articulado_es_mecanismo():
    s = viga(apoyos=[dict(id="A", cuerpo="AB", tipo="articulacion", punto=P(0, 0))],
             cargas_puntuales=[dict(cuerpo="AB", punto=P(3, 0), fx_kn=0, fy_kn=-1)])
    r = cuerpos_contrato(s)
    assert r.valor.determinacion.clasificacion == "inestable" and r.valor.abstencion.regla == "mecanismo"
    assert r.valor.reacciones is None and r.valor.diagramas is None


def test_tres_rodillos_paralelos_son_inestables_aunque_sobren_incognitas():
    s = viga(apoyos=[dict(id=f"R{k}", cuerpo="AB", tipo="rodillo", punto=P(x, 0), angulo_grados=90.0)
                     for k, x in enumerate((0, 3, 6))])
    v = cuerpos_contrato(s).valor
    assert v.determinacion.incognitas == 3 and v.determinacion.rango_matriz_equilibrio == 2
    assert v.determinacion.clasificacion == "inestable"


def test_reacciones_concurrentes_son_inestables():
    """Tres bielas que pasan por el mismo punto (0,0): no restringen el giro alrededor de él."""
    s = SolicitudCuerpos(cuerpos=[dict(id="AB", puntos=[P(0, 0), P(6, 0)])],
                         apoyos=[dict(id="A", cuerpo="AB", tipo="articulacion", punto=P(0, 0)),
                                 dict(id="B", cuerpo="AB", tipo="rodillo", punto=P(6, 0), angulo_grados=180.0)])
    assert cuerpos_contrato(s).valor.determinacion.clasificacion == "inestable"


def test_biempotrada_es_hiperestatica_de_grado_3():
    s = viga(apoyos=[dict(id="A", cuerpo="AB", tipo="empotramiento", punto=P(0, 0)),
                     dict(id="B", cuerpo="AB", tipo="empotramiento", punto=P(6, 0))])
    r = cuerpos_contrato(s)
    det = r.valor.determinacion
    assert det.clasificacion == "hiperestatica" and det.grado_hiperestaticidad == 3
    assert r.valor.abstencion.regla == "hiperestatica" and "/analisis/portico" in r.valor.abstencion.que_hacer
    assert r.valor.reacciones is None


def test_cable_en_compresion_se_abstiene():
    """Viga articulada en 0 y colgada de un cable en 6 que sube a 90°; una carga hacia ARRIBA pondría el cable en
    compresión."""
    s = viga(apoyos=[dict(id="A", cuerpo="AB", tipo="articulacion", punto=P(0, 0)),
                     dict(id="T", cuerpo="AB", tipo="cable", punto=P(6, 0), angulo_grados=90.0)],
             cargas_puntuales=[dict(cuerpo="AB", punto=P(3, 0), fx_kn=0, fy_kn=10)])
    v = cuerpos_contrato(s).valor
    assert v.abstencion.regla == "cable_en_compresion" and v.reacciones is None


def test_cable_en_traccion_da_su_fuerza():
    s = viga(apoyos=[dict(id="A", cuerpo="AB", tipo="articulacion", punto=P(0, 0)),
                     dict(id="T", cuerpo="AB", tipo="cable", punto=P(6, 0), angulo_grados=135.0)],
             cargas_puntuales=[dict(cuerpo="AB", punto=P(6, 0), fx_kn=0, fy_kn=-10)])
    t = reac(cuerpos_contrato(s), "T")
    assert t.axial_kn == pytest.approx(10 / math.sin(math.radians(135)))


def test_rodillo_que_tira_advierte():
    r = cuerpos_contrato(viga(momentos=[dict(cuerpo="AB", punto=P(3, 0), m_knm=12)]))
    assert any("tendría que tirar" in a for a in r.advertencias)


def test_entradas_invalidas():
    with pytest.raises(ValidationError):
        SolicitudCuerpos(cuerpos=[dict(id="A", puntos=[P(0, 0), P(1, 0)])],
                         apoyos=[dict(id="R", cuerpo="A", tipo="rodillo", punto=P(0, 0))])     # rodillo sin dirección
    with pytest.raises(ValidationError):
        viga(cargas_puntuales=[dict(cuerpo="AB", punto=P(1, 0), fx_kn=float("nan"), fy_kn=0)])
    with pytest.raises(ValueError, match="no está sobre el eje"):
        cuerpos_contrato(viga(cargas_puntuales=[dict(cuerpo="AB", punto=P(3, 1), fx_kn=0, fy_kn=-1)]))
    with pytest.raises(ValueError, match="mismo tramo"):
        cuerpos_contrato(SolicitudCuerpos(
            cuerpos=[dict(id="L", puntos=[P(0, 0), P(0, 3), P(4, 3)])],
            apoyos=[dict(id="E", cuerpo="L", tipo="empotramiento", punto=P(0, 0))],
            distribuidas=[dict(cuerpo="L", desde=P(0, 1), hasta=P(2, 3), q_inicio_kn_m=1, q_fin_kn_m=1, angulo_grados=0)]))


def test_sabotaje_solucion_alterada_se_abstiene(monkeypatch):
    """Si el solver devolviera una solución alterada, el chequeo independiente lo detecta y no hay resultado."""
    import numpy as np
    import src.cuerpos as c
    original = np.linalg.solve
    monkeypatch.setattr(c.np.linalg, "solve", lambda A, b: original(A, b) * 1.01)
    with pytest.raises(ValueError, match="equilibrio no cierra"):
        cuerpos_contrato(viga(cargas_puntuales=[dict(cuerpo="AB", punto=P(2, 0), fx_kn=0, fy_kn=-10)]))


# ───────────── armaduras ─────────────
def triangulo(**kw):
    base = dict(nudos=[P(0, 0), P(4, 0), P(2, 2)], barras=[dict(i=0, j=1), dict(i=0, j=2), dict(i=1, j=2)],
                apoyos=[dict(nudo=0, tipo="articulacion"), dict(nudo=1, tipo="rodillo", angulo_grados=90.0)],
                cargas=[dict(nudo=2, fx_kn=0, fy_kn=-10)])
    base.update(kw)
    return SolicitudArmadura(**base)


def test_armadura_triangular():
    """Reacciones 5 y 5; diagonales a 45°: F = −5/sin45° = −7,071 (compresión); cordón inferior +5 (tracción)."""
    v = armadura_contrato(triangulo()).valor
    f = {b.barra: b for b in v.barras}
    assert f[0].fuerza_kn == pytest.approx(5) and f[0].estado == "traccion"
    assert f[1].fuerza_kn == pytest.approx(-5 * math.sqrt(2)) and f[2].estado == "compresion"
    assert [r.ry_kn for r in v.reacciones] == pytest.approx([5, 5]) and v.equilibrio.cierra


def test_barra_de_fuerza_nula():
    """Nudo 3 en (2,0) sobre el cordón inferior sin carga: la vertical 3–2 es de fuerza nula (nudo con dos barras
    colineales y una tercera)."""
    s = SolicitudArmadura(nudos=[P(0, 0), P(4, 0), P(2, 2), P(2, 0)],
                          barras=[dict(i=0, j=3), dict(i=3, j=1), dict(i=0, j=2), dict(i=1, j=2), dict(i=3, j=2)],
                          apoyos=[dict(nudo=0, tipo="articulacion"), dict(nudo=1, tipo="rodillo", angulo_grados=90.0)],
                          cargas=[dict(nudo=2, fx_kn=0, fy_kn=-10)])
    r = armadura_contrato(s)
    assert r.valor.barras_fuerza_nula == [4]
    assert any("fuerza nula" in a for a in r.advertencias)


def test_cuadro_sin_diagonal_es_mecanismo_y_con_dos_es_hiperestatico():
    nudos = [P(0, 0), P(3, 0), P(3, 3), P(0, 3)]
    marco = [dict(i=0, j=1), dict(i=1, j=2), dict(i=2, j=3), dict(i=3, j=0)]
    ap = [dict(nudo=0, tipo="articulacion"), dict(nudo=1, tipo="rodillo", angulo_grados=90.0)]
    v = armadura_contrato(SolicitudArmadura(nudos=nudos, barras=marco, apoyos=ap)).valor
    assert v.determinacion.clasificacion == "inestable" and v.abstencion.regla == "mecanismo"
    v = armadura_contrato(SolicitudArmadura(nudos=nudos, barras=marco + [dict(i=0, j=2), dict(i=1, j=3)], apoyos=ap)).valor
    assert v.determinacion.clasificacion == "hiperestatica" and v.determinacion.grado_hiperestaticidad == 1
    v = armadura_contrato(SolicitudArmadura(nudos=nudos, barras=marco + [dict(i=0, j=2)], apoyos=ap)).valor
    assert v.determinacion.clasificacion == "isostatica"


def test_armadura_entradas_invalidas():
    with pytest.raises(ValueError, match="repetida"):
        armadura_contrato(triangulo(barras=[dict(i=0, j=1), dict(i=1, j=0), dict(i=1, j=2)]))
    with pytest.raises(ValueError, match="inexistente"):
        armadura_contrato(triangulo(cargas=[dict(nudo=9, fx_kn=0, fy_kn=-1)]))
