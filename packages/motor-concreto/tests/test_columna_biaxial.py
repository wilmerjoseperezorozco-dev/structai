"""Columna biaxial (#445 F2b). Criterios preregistrados en el issue antes de implementar (comentario 7381087072).

1. Límite uniaxial = columna.curva (otro código) con error ≤ 1 % en 50 secciones × 10 niveles de Pu. Resultado:
   Medido primero: NO se cumplía en 1 de 500 (1,05 %), por la interpolación de columna.curva. Tras corregir la curva
   en #455 (otro PR, otro código; este motor no cambió): 0 de 500 pasan de 1 %, máximo 0,40 %, ninguno por encima.
2. Punto a mano a 45° (bloque triangular) ≤ 0,1 %.
3. Simetría en sección cuadrada: α, 90° − α y −α (≤ 0,1 %).
4. 300 secciones: φPn = Pu (≤ 0,1 % Po), dirección (≤ 0,1°), escala lineal de la relación, `cumple` coherente.
5. Bresler: solo medición (la hipótesis se reporta en el issue; aquí solo se exige que se calcule).
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from src.viga import DIAMETRO_MM
from pydantic import ValidationError

from src import schemas_salida as sal
from src.columna import curva, phi_mn_a
from src.columna_biaxial import (CombinacionBiaxial, Seccion, SolicitudColumnaBiaxial, capacidad_en_direccion,
                                 columna_biaxial)

DB = {"3": 9.5, "4": 12.7, "5": 15.9, "6": 19.1, "7": 22.2, "8": 25.4}


def _sol(**kw):
    base = dict(b_mm=500, h_mm=500, barras_cara_b=3, barras_cara_h=3, barra="7", estribo="3", recubrimiento_mm=40,
                fc_mpa=28, fy_mpa=420, combinaciones=[dict(pu_kn=1000, mux_kn_m=100, muy_kn_m=100)])
    base.update(kw)
    return SolicitudColumnaBiaxial(**base)


def test_limite_uniaxial_contra_columna_curva_resultado_medido():
    """Criterio 1 preregistrado (≤ 1 %). Primera medición: 1 de 500 pasaba de 1 % (1,05 %), por la interpolación de
    columna.curva. Corregida la curva en #455, se cumple: 0 de 500, máximo 0,40 %, y la curva ya nunca queda por
    encima del exacto. El resto es la malla de c de la curva por debajo (lado conservador).
    """
    errores = []
    for semilla in range(5):
        rnd = random.Random(44_500 + semilla)
        for _ in range(10):
            n = rnd.randint(2, 5)
            b, h = rnd.choice([300, 400, 500, 600]), rnd.choice([300, 400, 500, 600, 800])
            dia, fc = rnd.choice(["5", "6", "7", "8"]), rnd.choice([21, 28, 35])
            sec = Seccion(_sol(b_mm=b, h_mm=h, barras_cara_b=n, barras_cara_h=n, barra=dia, fc_mpa=fc))
            cv = curva(float(h), float(b), n, dia, "3", 40.0, float(fc), 420.0)
            for f in [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.95]:
                pu = f * cv.p_max_phi
                _, _, mx, my, _, _, _ = capacidad_en_direccion(sec, pu, math.pi / 2)   # flexión a lo largo de h
                assert abs(my) <= 1e-6 * abs(mx)
                errores.append((phi_mn_a(cv, pu) - mx) / mx)
    assert len(errores) == 500
    assert sum(abs(e) > 0.01 for e in errores) == 0
    assert max(abs(e) for e in errores) < 0.0041
    assert sum(e > 1e-6 for e in errores) == 0      # la curva interpolada ya no queda por encima del exacto (#455)


@pytest.mark.parametrize("semilla", range(3))
def test_uniaxial_identico_a_la_formula_por_filas_en_el_mismo_c(semilla):
    """Misma física que columna.curva (filas de barras, bloque a = mín(β1c, h)) sin interpolar: ≤ 1e-9."""
    rnd = random.Random(7_000 + semilla)
    for _ in range(20):
        n = rnd.randint(2, 5)
        b, h, dia, fc = rnd.choice([300, 500, 700]), rnd.choice([300, 450, 800]), rnd.choice(["5", "8"]), rnd.choice([21, 35])
        sec = Seccion(_sol(b_mm=b, h_mm=h, barras_cara_b=n, barras_cara_h=n, barra=dia, fc_mpa=fc))
        d_b = 40 + 9.5 + DB[dia] / 2
        a1 = math.pi / 4 * DB[dia] ** 2
        filas = [d_b + k * (h - 2 * d_b) / (n - 1) for k in range(n)]
        b1 = min(0.85, max(0.65, 0.85 - 0.05 * (fc - 28) / 7))
        for c in [0.05 * h, 0.2 * h, 0.5 * h, h, 3 * h]:
            a = min(b1 * c, h)
            p = 0.85 * fc * b * a
            m = p * (h / 2 - a / 2)
            for k, y in enumerate(filas):
                area = (n if k in (0, n - 1) else 2) * a1
                fs = max(-420, min(420, 200_000 * 0.003 * (c - y) / c)) - (0.85 * fc if y < a else 0)
                p += area * fs
                m += area * fs * (h / 2 - y)
            pn, mx, my, _, _ = sec.resultante(math.pi / 2, c)
            assert pn == pytest.approx(p / 1e3, rel=1e-9, abs=1e-9) and mx == pytest.approx(m / 1e6, rel=1e-9, abs=1e-9)


def test_punto_a_mano_45_grados():
    s = _sol()
    sec = Seccion(s)
    c = 250.0
    a = 0.85 * c
    r2 = math.sqrt(2)
    s_max = 500 / r2
    # bloque triangular en la esquina (250, 250): catetos L = a·√2, área a², centroide a L/3 de la esquina
    lado = a * r2
    cc = 0.85 * 28 * a * a
    xc = yc = 250 - lado / 3
    d_b = 40 + 9.5 + 22.2 / 2
    u = 250 - d_b
    barras = [(-u, -u), (0, -u), (u, -u), (-u, u), (0, u), (u, u), (-u, 0), (u, 0)]
    a1 = math.pi / 4 * 22.2 ** 2
    p = cc
    mx = cc * yc
    my = cc * xc
    for x, y in barras:
        delta = s_max - (x + y) / r2
        fs = max(-420, min(420, 200_000 * 0.003 * (c - delta) / c)) - (0.85 * 28 if delta <= a else 0)
        p += a1 * fs
        mx += a1 * fs * y
        my += a1 * fs * x
    pn, mxn, myn, _, _ = sec.resultante(math.pi / 4, c)
    assert pn == pytest.approx(p / 1e3, rel=1e-3)
    assert mxn == pytest.approx(mx / 1e6, rel=1e-3) and myn == pytest.approx(my / 1e6, rel=1e-3)


@pytest.mark.parametrize("alfa", [10, 25, 40, 60, 80])
def test_simetria_seccion_cuadrada(alfa):
    sec = Seccion(_sol(barras_cara_b=4, barras_cara_h=4))
    caps = []
    for ang in (alfa, 90 - alfa, -alfa):
        _, _, mx, my, _, _, _ = capacidad_en_direccion(sec, 1500.0, math.radians(ang))
        caps.append(math.hypot(mx, my))
    assert caps[1] == pytest.approx(caps[0], rel=1e-3) and caps[2] == pytest.approx(caps[0], rel=1e-3)


def test_propiedades_300_secciones():
    rnd = random.Random(4453)
    for _ in range(300):
        s = _sol(b_mm=rnd.choice([250, 300, 400, 500, 700, 1000]), h_mm=rnd.choice([250, 300, 400, 600, 800, 1000]),
                 barras_cara_b=rnd.randint(2, 6), barras_cara_h=rnd.randint(2, 6), barra=rnd.choice(["5", "6", "7", "8"]),
                 fc_mpa=rnd.choice([21, 28, 35, 42]), recubrimiento_mm=rnd.choice([25, 40]))
        sec = Seccion(s)
        pmax = 0.75 * 0.65 * sec.po
        ptr = -0.9 * 420 * sec.ast / 1e3
        pu = rnd.uniform(0.98 * ptr, 0.98 * pmax)
        psi = rnd.uniform(-math.pi, math.pi)
        sep = min((s.b_mm - 2 * sec.d_borde) / (s.barras_cara_b - 1), (s.h_mm - 2 * sec.d_borde) / (s.barras_cara_h - 1))
        if sep < DIAMETRO_MM[s.barra]:      # barras superpuestas: geometría imposible, el motor la rechaza (#559 B-02)
            continue
        theta, c, mx, my, eps_t, phi, phi_pn = capacidad_en_direccion(sec, pu, psi)
        assert abs(phi_pn - pu) <= 1e-3 * sec.po
        dif = (math.atan2(mx, my) - psi + math.pi) % (2 * math.pi) - math.pi
        assert abs(math.degrees(dif)) <= 0.1
        cap = math.hypot(mx, my)
        mu = rnd.uniform(0.2, 1.6) * cap
        k = rnd.uniform(0.5, 2.0)
        cmbs = [dict(pu_kn=pu, mux_kn_m=mu * math.sin(psi), muy_kn_m=mu * math.cos(psi)),
                dict(pu_kn=pu, mux_kn_m=k * mu * math.sin(psi), muy_kn_m=k * mu * math.cos(psi))]
        v = columna_biaxial(s.model_copy(update={"combinaciones": [CombinacionBiaxial(**x) for x in cmbs]})).valor
        r1, r2 = v.combinaciones
        assert r2.relacion == pytest.approx(k * r1.relacion, rel=1e-6)
        for r in v.combinaciones:
            assert r.cumple == (r.relacion <= 1 + 1e-9)


def test_carga_axial_fuera_de_rango_no_cumple_y_explica():
    s = _sol()
    sec = Seccion(s)
    v = columna_biaxial(s.model_copy(update={"combinaciones": [
        CombinacionBiaxial(pu_kn=0.76 * 0.65 * sec.po, mux_kn_m=0, muy_kn_m=0),
        CombinacionBiaxial(pu_kn=-0.91 * 420 * sec.ast / 1e3, mux_kn_m=0, muy_kn_m=0)]})).valor
    assert all(not r.cumple and r.relacion is None for r in v.combinaciones)
    assert "C.10-2" in v.combinaciones[0].motivo and not v.cumple


def test_bresler_se_reporta_solo_como_comparacion():
    v = columna_biaxial(_sol(comparar_bresler=True)).valor
    r = v.combinaciones[0]
    assert r.bresler_phi_pn_kn is not None and r.exacto_phi_pn_kn is not None
    sin = columna_biaxial(_sol()).valor.combinaciones[0]
    assert sin.bresler_phi_pn_kn is None and sin.cumple == r.cumple and sin.relacion == pytest.approx(r.relacion)


def test_cuantia_fuera_de_rango_avisa():
    r = columna_biaxial(_sol(b_mm=1000, h_mm=1000, barras_cara_b=2, barras_cara_h=2, barra="5"))
    assert not r.valor.cuantia_cumple and not r.valor.cumple and any("C.10.9.1" in a for a in r.advertencias)


@pytest.mark.parametrize("cambio", [dict(b_mm=100), dict(barras_cara_b=1), dict(barra="12"), dict(barra="11"),
                                    dict(fc_mpa=10), dict(combinaciones=[]), dict(campo_nuevo=1)])
def test_rechazos(cambio):
    with pytest.raises(ValidationError):
        _sol(**cambio)


def test_salida_tipada_rechaza_claves_no_declaradas():
    d = columna_biaxial(_sol()).model_dump()
    d["valor"]["combinaciones"][0]["campo_nuevo"] = 1
    with pytest.raises(ValidationError):
        sal.ResultadoColumnaBiaxial.model_validate(d)


# ── #718: separación libre por debajo de C.7.6.3 no cumple ──────────────────────────────────────────────────────
def _caso_718(**kw):
    base = dict(b_mm=800, h_mm=200, barras_cara_b=15, barras_cara_h=2, barra="5", estribo="3", recubrimiento_mm=40,
                fc_mpa=28, fy_mpa=420, combinaciones=[CombinacionBiaxial(pu_kn=1000, mux_kn_m=0, muy_kn_m=0)])
    base.update(kw)
    return columna_biaxial(SolicitudColumnaBiaxial(**base))


def test_separacion_insuficiente_no_cumple_718():
    r = _caso_718()
    assert r.valor.separacion_libre_mm < 40 and r.valor.separacion_cumple is False
    assert r.valor.cumple is False and r.en_borde_dominio is True
    assert any("C.7.6.3" in a and "NO cumple" in a for a in r.advertencias)


def test_separacion_suficiente_cumple_718():
    r = _caso_718(barras_cara_b=8)
    assert r.valor.separacion_libre_mm >= 40 and r.valor.separacion_cumple is True
