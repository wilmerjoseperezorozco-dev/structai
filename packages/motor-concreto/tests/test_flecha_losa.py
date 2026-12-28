"""Flecha de losas en una dirección (C.9.5.2). Referencias ajenas al módulo (R21):

- Ejemplo publicado de StructurePoint, «Simply Supported Reinforced Concrete Beam Analysis and Design (ACI 318-14)», sección 6.
- Flecha elástica de dos vanos iguales (wL⁴/185EI) y doble integración numérica de M/EI.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest
from pydantic import ValidationError

from src import flecha_losa as fl

IN, FTK, KFT = 25.4, 1.3558179, 14.593903
BASE = dict(seccion={"tipo": "maciza", "espesor_mm": 150}, luces_m=[4, 4, 4], acero_inferior_mm2=[450, 350, 450], acero_superior_mm2=[500, 500],
            recubrimiento_a_centro_barra_mm=26, carga_muerta_kn_m2=5.1, carga_viva_kn_m2=1.8, fraccion_viva_permanente=0.25, uso="entrepiso",
            elementos_apoyados="fragiles", meses_hasta_colocarlos=0, fc_mpa=21)


def _f(**c):
    return fl.flecha_losa(fl.SolicitudFlechaLosa(**{**BASE, **c}))


def test_ejemplo_publicado_structurepoint():
    """Viga 12 × 20 in, 3 #9, L = 25 ft: Icr 3759 in⁴, Mcr 32,98 kip·ft, Ie 4337 y 3812 in⁴, flechas 0,416 y 1,050 in."""
    fc = 4.35 * 6.894757
    ec = 3998.48 * 6.894757          # el del ejemplo: fórmula con densidad; la API usa 4700·√f'c, 7 % menor (más flecha)
    b, h, d, As = 12 * IN, 20 * IN, 17.56 * IN, 3 * IN ** 2
    ig = b * h ** 3 / 12
    icr = fl.inercia_fisurada(As, d, b, h, b, 200000 / ec)
    assert icr / IN ** 4 == pytest.approx(3759, rel=0.005)
    mcr = 0.62 * math.sqrt(fc) * ig / (h / 2) / 1e6
    assert mcr / FTK == pytest.approx(32.98, rel=0.005)
    L, obtenido = 25 * 0.3048, []
    for w, ie_pub, flecha_pub in ((0.82, 4337, 0.416), (1.82, 3812, 1.050)):
        wm = w * KFT
        ie = fl.inercia_efectiva(wm * L ** 2 / 8, mcr, ig, icr)
        assert ie / IN ** 4 == pytest.approx(ie_pub, rel=0.005)
        obtenido.append(1000 * fl.flecha_maxima(L, wm, 0, 0, ec * ie * 1e-9) / IN)
        assert obtenido[-1] == pytest.approx(flecha_pub, rel=0.015)
    assert obtenido[1] - obtenido[0] == pytest.approx(0.634, rel=0.015)


def test_momentos_y_flecha_de_vigas_conocidas():
    X = fl.momentos_apoyo([5, 5], [10, 10])
    assert X[1] == pytest.approx(10 * 25 / 8)
    assert fl.flecha_maxima(5, 10, 0, X[1], 1000) == pytest.approx(10 * 5 ** 4 / 185 / 1000, rel=0.003)
    assert fl.momentos_apoyo([5, 5, 5], [10] * 3)[1] == pytest.approx(10 * 25 / 10)


def test_flecha_contra_doble_integracion():
    rnd = random.Random(3)
    for _ in range(20):
        L, w, xa, xb = rnd.uniform(2, 9), rnd.uniform(3, 20), rnd.uniform(0, 15), rnd.uniform(0, 15)
        x = np.linspace(0, L, 4001)
        m = w * x * (L - x) / 2 - xa * (1 - x / L) - xb * x / L
        dx = x[1]
        g = np.r_[0, np.cumsum((m[1:] + m[:-1]) / 2 * dx)]
        y = np.r_[0, np.cumsum((g[1:] + g[:-1]) / 2 * dx)]
        y = y[-1] * x / L - y
        assert fl.flecha_maxima(L, w, xa, xb, 5000) == pytest.approx(max(0, y.max()) / 5000, rel=1e-4, abs=1e-6)


def test_icr_en_t_equilibra_los_momentos_estaticos():
    for As, hf in ((400, 50), (4000, 50), (3000, 40)):
        bf, bw, d, n = 800, 120, 370, 9.0
        i = fl.inercia_fisurada(As, d, bf, hf, bw, n)
        c = np.linspace(1, d, 400001)                              # eje neutro por barrido, no por la fórmula
        arriba = np.where(c <= hf, bf * c ** 2 / 2, bf * hf * (c - hf / 2) + bw * (c - hf) ** 2 / 2)
        kd = c[np.argmin(np.abs(arriba - n * As * (d - c)))]
        y = (np.arange(200000) + 0.5) * kd / 200000
        ancho = np.where(kd - y < hf, bf, bw)
        assert i == pytest.approx(float((ancho * y ** 2).sum() * kd / 200000) + n * As * (d - kd) ** 2, rel=1e-3)


def test_sentidos_que_deben_cumplirse():
    base = _f().valor.vanos[0]
    assert _f(seccion={"tipo": "maciza", "espesor_mm": 200}).valor.vanos[0].total_mm < base.total_mm
    assert _f(acero_inferior_mm2=[900, 350, 450]).valor.vanos[0].total_mm <= base.total_mm
    assert _f(fraccion_viva_permanente=1).valor.vanos[0].diferida_mm > base.diferida_mm
    c0, c12 = (_f(meses_hasta_colocarlos=m).valor.vanos[0].comprobaciones[1].valor for m in (0, 12))
    assert c12 < c0
    v = _f().valor.vanos
    assert v[0].total_mm == pytest.approx(v[2].total_mm)          # simetría


def test_una_losa_esbelta_no_cumple_y_una_de_tabla_si():
    """4 m simple con 200 mm (L/20, el mínimo de C.9.5(a)) y sin tabiques cumple; con 110 mm y tabiques frágiles, no."""
    uno = dict(luces_m=[4], acero_superior_mm2=[], acero_inferior_mm2=[600])
    assert _f(**uno, seccion={"tipo": "maciza", "espesor_mm": 200}, carga_muerta_kn_m2=6.2, elementos_apoyados="ninguno").valor.cumple
    assert not _f(**uno, seccion={"tipo": "maciza", "espesor_mm": 110}).valor.cumple


def test_nervada_y_entradas_incoherentes():
    s = {"tipo": "nervada", "altura_total_mm": 400, "loseta_superior_mm": 50, "ancho_nervio_mm": 120, "separacion_nervios_mm": 800}
    r = _f(seccion=s, luces_m=[6, 6], acero_inferior_mm2=[400, 400], acero_superior_mm2=[500], carga_muerta_kn_m2=5.5)
    assert r.valor.franja == "un_nervio" and r.valor.vanos[0].inercia_efectiva_mm4 <= r.valor.vanos[0].inercia_bruta_mm4
    for malo in (dict(acero_superior_mm2=[]), dict(carga_muerta_kn_m2=1.0), dict(meses_hasta_colocarlos=5)):
        with pytest.raises(ValidationError):
            _f(**malo)
