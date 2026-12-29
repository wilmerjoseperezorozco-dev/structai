"""Consolidación unidimensional (#447 F3). Criterios preregistrados en el issue antes de implementar.

1. Cc exacto sobre puntos en una recta virgen conocida.
2. Pacheco Silva exacto en curva bilineal con Cr = 0, y el valor cerrado (a mano) con Cr > 0.
3. 200 curvas suaves sintéticas: Casagrande y Pacheco Silva dentro de ±25 % del σ'p de las asíntotas. NO PASA
   (Casagrande 122/200, Pacheco Silva 198/200); se publica y la prueba fija la medición.
4. Cv: lecturas de la solución exacta de Terzaghi; Taylor y Casagrande dentro de ±10 %.
Pendiente declarado: prueba ciega de σ'p contra lecturas a mano de Wilmer (≥ 5 curvas reales).
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src import schemas_salida as sal
from src.consolidacion import SolicitudConsolidacion, consolidacion

L = math.log10
TIEMPOS = [0, 0.1, 0.25, 0.5, 1, 2, 4, 8, 15, 30, 60, 120, 240, 480, 1440]


def _sol(pares, e0, **kw):
    return SolicitudConsolidacion(e0=e0, puntos=[dict(sigma_v_kpa=s, e=e) for s, e in pares], **kw)


def _u_terzaghi(tv):
    if tv <= 0:
        return 0.0
    return 1 - sum(2 / m ** 2 * math.exp(-m * m * tv) for m in (math.pi * (2 * k + 1) / 2 for k in range(50)))


def _escalon(cv_m2_dia, h_mm=10.0, d_final=1.2, sigma=400):
    lect = [dict(t_min=t, deformacion_mm=d_final * _u_terzaghi(cv_m2_dia * t / 1440 / (h_mm / 1000) ** 2))
            for t in TIEMPOS]
    return dict(sigma_v_kpa=sigma, altura_drenaje_mm=h_mm, lecturas=lect)


# ── 1 y 2. Bilineales ───────────────────────────────────────────────────────

def test_bilineal_cr_cero_cc_y_pacheco_exactos():
    e0, sp, cc = 1.10, 150.0, 0.45
    sig = [25, 50, 100, 150, 200, 400, 800, 1600]
    pares = [(s, e0 if s <= sp else e0 - cc * L(s / sp)) for s in sig]
    r = consolidacion(_sol(pares, e0))
    c = r.valor.compresibilidad
    assert abs(c.cc - cc) < 1e-9
    assert abs(c.sigma_p_pacheco_silva_kpa - sp) < 1e-6


def test_bilineal_cr_positivo_pacheco_valor_cerrado():
    e1, sp, cc, cr = 1.00, 150.0, 0.40, 0.04
    sig = [25, 50, 100, 150, 300, 600, 1200, 2400]
    ep = e1 - cr * L(sp / 25)
    pares = [(s, e1 - cr * L(s / 25) if s <= sp else ep - cc * L(s / sp)) for s in sig]
    # A mano: σA donde la recta virgen vale e0; e_B en la recompresión; σ'p = donde la virgen vale e_B
    s_a = sp * 10 ** ((ep - e1) / cc)
    e_b = e1 - cr * L(s_a / 25)
    esperado = sp * 10 ** ((ep - e_b) / cc)
    r = consolidacion(_sol(pares, e1))
    assert abs(r.valor.compresibilidad.sigma_p_pacheco_silva_kpa - esperado) < 1e-6
    assert esperado < sp  # Pacheco Silva queda por debajo del quiebre cuando hay recompresión


# ── 3. Curvas suaves ────────────────────────────────────────────────────────

def _curva_suave(rnd):
    sp, cc, cr, w = rnd.uniform(50, 400), rnd.uniform(0.2, 0.8), rnd.uniform(0.01, 0.05), rnd.uniform(0.05, 0.15)
    e1 = 0.3 + cc * L(3200 / sp) + cr * L(sp / 12.5) + rnd.uniform(0, 0.5)  # e final ≥ 0,3: curva física
    xp = L(sp)

    def e(s):
        z = (L(s) - xp) / w
        return e1 - cr * (L(s) - L(12.5)) - (cc - cr) * w * (math.log1p(math.exp(-abs(z))) + max(z, 0))
    return sp, cc, cr, w, e


def test_criterio_3_medido_200_curvas_suaves():
    """Criterio 3 preregistrado: ambos métodos dentro de ±25 % del σ'p de las asíntotas. **NO PASA** y se publica:

    - Pacheco Silva: 198/200 dentro (máximo +26 %).
    - Casagrande: 122/200 dentro, mediana +21 %. No es un error de código (la prueba siguiente verifica la
      construcción con código independiente): en una curva
      redondeada el punto de máxima curvatura cae en el quiebre y la bisectriz corta la recta virgen a la derecha,
      ≈ 10^(0,9·w) por encima de la intersección de asíntotas. Por eso a los motores pasa el menor de los dos.
    Esta prueba fija la medición publicada: si el motor cambia, la cifra cambia y hay que volver a publicarla.
    """
    rnd = random.Random(4473)
    sig = [12.5 * 2 ** i for i in range(9)]
    dentro = {"casagrande": 0, "pacheco": 0}
    for _ in range(200):
        sp, _, _, _, e = _curva_suave(rnd)
        c = consolidacion(_sol([(s, e(s)) for s in sig], e(12.5) + 1e-9)).valor.compresibilidad
        dentro["casagrande"] += abs(c.sigma_p_casagrande_kpa / sp - 1) <= 0.25
        dentro["pacheco"] += abs(c.sigma_p_pacheco_silva_kpa / sp - 1) <= 0.25
    assert dentro == {"casagrande": 122, "pacheco": 198}


def _construccion_independiente(xs, es, cc_recta_a, cc, x_virgen):
    """Casagrande sobre la misma curva PCHIP preregistrada, pero con derivadas por diferencias finitas, otra malla y
    la geometría escrita aparte (ángulos en vez de pendientes): verifica la construcción, no la curva."""
    from scipy.interpolate import PchipInterpolator
    f = PchipInterpolator(xs, es)
    n = 7919
    g = [xs[0] + (x_virgen - xs[0]) * (i + 0.5) / n for i in range(n)]
    h = 1e-5

    def kappa(x):
        d1 = (f(x + h) - f(x - h)) / (2 * h)
        d2 = (f(x + h) - 2 * f(x) + f(x - h)) / h ** 2
        return abs(d2) / (1 + d1 * d1) ** 1.5
    xm = max(g, key=kappa)
    ang_tangente = math.atan((f(xm + h) - f(xm - h)) / (2 * h))
    ang_bis = ang_tangente / 2
    # bisectriz: (xm, f(xm)) + λ·(cos, sen); recta virgen: e = a − cc·x
    lam = (cc_recta_a - cc * xm - float(f(xm))) / (math.sin(ang_bis) + cc * math.cos(ang_bis))
    return 10 ** (xm + lam * math.cos(ang_bis))


def test_casagrande_construccion_verificada_con_codigo_independiente():
    from src.resistencia_corte import recta
    rnd = random.Random(4475)
    sig = [12.5 * 2 ** i for i in range(9)]
    for _ in range(50):
        _, _, _, _, e = _curva_suave(rnd)
        xs, es = [L(s) for s in sig], [e(s) for s in sig]
        r = recta(xs[-3:], es[-3:])
        res = consolidacion(_sol(list(zip(sig, es)), es[0] + 1e-9))
        motor = res.valor.compresibilidad.sigma_p_casagrande_kpa
        indep = _construccion_independiente(xs, es, r.a, -r.b, xs[-3])
        # Medido: 49/50 coinciden ≤ 1 %; el otro es un empate de curvatura (0,996) entre dos lecturas, y se avisa.
        assert motor == pytest.approx(indep, rel=0.01) or any("misma curvatura" in a for a in res.advertencias)


# ── 4. Cv con Terzaghi ──────────────────────────────────────────────────────

def test_cv_terzaghi_taylor_y_casagrande_10_por_ciento():
    rnd = random.Random(4474)
    malos = []
    for _ in range(50):
        cv = rnd.uniform(0.002, 0.03)
        pares = [(s, 1.0 - 0.4 * max(0, L(s / 100))) for s in [25, 50, 100, 200, 400, 800]]
        r = consolidacion(_sol(pares, 1.0, escalones_tiempo=[_escalon(cv)]))
        esc = r.valor.cv_por_escalon[0]
        for nombre, v in (("taylor", esc.cv_taylor_m2_dia), ("casagrande", esc.cv_casagrande_m2_dia)):
            if v is None or abs(v / cv - 1) > 0.10:
                malos.append((nombre, cv, v))
    assert not malos, malos[:10]


@pytest.mark.parametrize("cv", [3e-5, 7e-5, 1e-4, 1.7e-4, 3e-4, 4.5e-4, 6e-4, 8e-4, 1e-3, 3e-3, 3e-2])
@pytest.mark.parametrize("secundaria", [0.0, 0.15, 0.3])
def test_casagrande_se_abstiene_si_la_primaria_no_ha_terminado(cv, secundaria):
    """Curva exacta de Terzaghi con secundaria opcional: el Cv por log t se acepta con error < 10 % o no se entrega.
    Antes, con cv = 1e-4 m²/día y lecturas hasta 24 h, salía 3,7 veces el real."""
    esc = _escalon(cv)
    fin = 1e-4 / (cv / 1440)                         # Tv = 1
    for x in esc["lecturas"]:
        if x["t_min"] > fin:
            x["deformacion_mm"] += 1.2 * secundaria * L(x["t_min"] / fin)
    pares = [(s, 1.0 - 0.4 * max(0, L(s / 100))) for s in [25, 50, 100, 200, 400, 800]]
    r = consolidacion(_sol(pares, 1.0, escalones_tiempo=[esc]))
    v = r.valor.cv_por_escalon[0]
    if v.cv_casagrande_m2_dia is None:
        assert cv < 1.5e-3                           # solo se abstiene en suelos lentos
    else:
        assert v.cv_casagrande_m2_dia == pytest.approx(cv, rel=0.10)
    if v.cv_taylor_m2_dia is not None:
        assert v.cv_taylor_m2_dia == pytest.approx(cv, rel=0.10)


# ── F4 y salida ─────────────────────────────────────────────────────────────

def test_para_motores_regla_conservadora():
    e1 = 1.0
    sig = [25, 50, 100, 150, 300, 600, 1200, 2400]
    ep = e1 - 0.04 * L(150 / 25)
    pares = [(s, e1 - 0.04 * L(s / 25) if s <= 150 else ep - 0.4 * L(s / 150)) for s in sig]
    pares += [(600, ep - 0.4 * L(2400 / 150) + 0.03), (150, ep - 0.4 * L(2400 / 150) + 0.06)]
    s = SolicitudConsolidacion(e0=e1, sigma_v0_kpa=75,
                               puntos=[dict(sigma_v_kpa=a, e=b, rama="carga" if i < 8 else "descarga")
                                       for i, (a, b) in enumerate(pares)],
                               escalones_tiempo=[_escalon(0.01, sigma=100), _escalon(0.005, sigma=600)])
    r = consolidacion(s)
    c, pm = r.valor.compresibilidad, r.valor.para_motores
    assert pm.sigma_p_kpa == min(x for x in (c.sigma_p_casagrande_kpa, c.sigma_p_pacheco_silva_kpa) if x)
    assert c.cr == pytest.approx(0.03 / L(4), rel=1e-6) and c.origen_cr == "rama de descarga"
    assert c.ocr == pytest.approx(pm.sigma_p_kpa / 75)
    cvs_virgen = [v for e in r.valor.cv_por_escalon if e.sigma_v_kpa >= pm.sigma_p_kpa
                  for v in (e.cv_taylor_m2_dia, e.cv_casagrande_m2_dia)]
    assert pm.cv_m2_dia == min(cvs_virgen)
    assert "/geotecnia/asentamiento" in pm.motores_que_lo_aceptan


def test_sin_descarga_cr_de_recompresion_declarado():
    e1 = 1.0
    sig = [25, 50, 100, 150, 300, 600, 1200, 2400]
    ep = e1 - 0.04 * L(6)
    r = consolidacion(_sol([(s, e1 - 0.04 * L(s / 25) if s <= 150 else ep - 0.4 * L(s / 150)) for s in sig], e1))
    assert "recompresión" in r.valor.compresibilidad.origen_cr
    assert any("recompresión" in a for a in r.advertencias)


@pytest.mark.parametrize("hacer", [
    lambda: _sol([(25, 1.0), (50, 0.99), (100, 0.9)], 1.0),
    lambda: _sol([(25, 1.0), (50, 0.99), (40, 0.9), (200, 0.8), (400, 0.7)], 1.0),
    lambda: _sol([(25, 1.0), (50, 1.05), (100, 0.9), (200, 0.8), (400, 0.7)], 1.1),
    lambda: _sol([(25, 1.2), (50, 1.0), (100, 0.9), (200, 0.8), (400, 0.7)], 1.1),
    lambda: SolicitudConsolidacion(e0=1.0, puntos=[dict(sigma_v_kpa=s, e=1 - 0.1 * i) for i, s in
                                                   enumerate([25, 50, 100, 200, 400])], campo_nuevo=1),
    lambda: SolicitudConsolidacion(e0=1.0, puntos=[dict(sigma_v_kpa=s, e=1 - 0.1 * i) for i, s in
                                                   enumerate([25, 50, 100, 200, 400])],
                                   escalones_tiempo=[dict(sigma_v_kpa=100, altura_drenaje_mm=10,
                                                          lecturas=[dict(t_min=t, deformacion_mm=0.1)
                                                                    for t in [0, 1, 1, 2, 3, 4]])]),
])
def test_rechazos(hacer):
    with pytest.raises(ValidationError):
        hacer()


def test_salida_tipada_rechaza_claves_no_declaradas():
    sig = [25, 50, 100, 150, 200, 400, 800, 1600]
    d = consolidacion(_sol([(s, 1.1 if s <= 150 else 1.1 - 0.45 * L(s / 150)) for s in sig], 1.1)).model_dump()
    d["valor"]["compresibilidad"]["campo_nuevo"] = 1
    with pytest.raises(ValidationError):
        sal.ResultadoConsolidacion.model_validate(d)
