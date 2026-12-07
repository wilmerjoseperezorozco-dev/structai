"""Matriz de cobertura de la viga DMO (#473, docs/cobertura/numerales_viga_dmo.json): un test por numeral de C.21.3.4 implementado.

Cada test cita el numeral que comprueba; las cuentas de referencia se hacen a mano o con fórmulas independientes del motor."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.diseno_viga import BARRAS, DemandaViga, _d, contar_estribos, disenar
from src.viga import AREA_MM2, DIAMETRO_MM, Materiales

M = Materiales(21.0, 420.0, 420.0)
DEM = DemandaViga(luz_libre_m=5.6, M_neg_apoyo=180.0, M_pos_apoyo=90.0, M_pos_vano=100.0,
                  V_max=150.0, V_gravedad=100.0, w_grav=36.0, V_centro=90.0)


def _mn(As, b, d, fy=420.0, fc=21.0):
    a = As * fy / (0.85 * fc * b)
    return As * fy * (d - a / 2) / 1e6


def _dmo(b=300, h=600, dem=DEM):
    ds = disenar(b, h, dem, "DMO", M)
    assert ds
    return ds


def test_ancho_minimo_dmo_c_21_3_4_1():
    """C.21.3.4.1: bw ≥ 200 mm."""
    assert disenar(199, 600, DEM, "DMO", M) == []
    for x in _dmo(200):
        v = next(v for v in x.verificaciones if v.norma == "C.21.3.4.1")
        assert v.cumple and v.capacidad == 200


def test_cuantia_y_dos_barras_continuas_no_menores_de_4_c_21_3_4_3():
    """C.21.3.4.3: As ≥ As,mín de C.10.5.1 (ec. C.10-3), ρ ≤ 0,025 y al menos dos barras continuas #4 o mayores arriba y abajo."""
    assert min(int(b) for b in BARRAS) >= 4
    for x in _dmo():
        d = _d(600, x.dia, x.estribo_dia, 40.0)
        as_min = max(0.25 * math.sqrt(21.0) / 420.0, 1.4 / 420.0) * 300 * d
        for n in (x.n_sup, x.n_inf):
            assert n >= 2
            assert n * AREA_MM2[x.dia] >= as_min - 1e-9
            assert n * AREA_MM2[x.dia] / (300 * d) <= 0.025 + 1e-12


def test_momento_positivo_en_la_cara_y_en_toda_la_luz_c_21_3_4_4():
    """C.21.3.4.4: Mn⁺ ≥ Mn⁻/3 en la cara del nudo y, en cualquier sección, Mn ≥ 1/5 del máximo en las caras."""
    for x in _dmo():
        d = _d(600, x.dia, x.estribo_dia, 40.0)
        ms, mi = (_mn(n * AREA_MM2[x.dia], 300, d) for n in (x.n_sup, x.n_inf))
        assert mi >= ms / 3 - 1e-9
        assert min(ms, mi) >= max(ms, mi) / 5 - 1e-9


def test_estribos_de_confinamiento_dmo_c_21_3_4_6():
    """C.21.3.4.6: estribos de confinamiento #3 o mayores en 2h desde cada cara, el primero a ≤ 50 mm, y
    s ≤ mín(d/4; 8db; 24dest; 300).

    A mano: ln = 5000, h = 500, s = 100 → zona de 1000 mm por lado, primero a 50 mm: ⌈950/100⌉ + 1 = 11 por lado."""
    from src.diseno_viga import contar_estribos_confinamiento
    assert contar_estribos_confinamiento(5000, 500, 100) == 2 * 11
    for x in _dmo():
        assert int(x.estribo_dia) >= 3
        d = _d(600, x.dia, x.estribo_dia, 40.0)
        assert x.s_conf <= min(d / 4, 8 * DIAMETRO_MM[x.dia], 24 * DIAMETRO_MM[x.estribo_dia], 300) + 1e-9
        assert contar_estribos(5600, 600, x.s_conf, x.s_centro, True) == x.n_estribos


def test_estribos_en_toda_la_luz_a_d_medios_c_21_3_4_8():
    """C.21.3.4.8: fuera de la zona confinada, estribos con gancho sísmico a s ≤ d/2 en toda la longitud."""
    for x in _dmo():
        d = _d(600, x.dia, x.estribo_dia, 40.0)
        assert x.s_centro <= d / 2 + 1e-9
        v = next(v for v in x.verificaciones if v.nombre.startswith("s zona central"))
        assert v.cumple and "C.21.3.4.8" in v.norma


def _mn_doble_independiente(As, As2, b, d, dp, fc, fy):
    """#559 S-05, cálculo independiente del motor: equilibrio de fuerzas con brentq (scipy) y fs' por compatibilidad."""
    from scipy.optimize import brentq
    b1 = min(0.85, max(0.65, 0.85 - 0.05 * (fc - 28.0) / 7.0))

    def fs2(c):
        return max(-fy, min(fy, 600.0 * (c - dp) / c))

    def resid(c):
        a = b1 * c
        return 0.85 * fc * b * a + As2 * (fs2(c) - (0.85 * fc if a > dp else 0.0)) - As * fy

    c = brentq(resid, 1e-6, d, xtol=1e-12)
    a = b1 * c
    return (0.85 * fc * b * a * (d - a / 2) + As2 * (fs2(c) - (0.85 * fc if a > dp else 0.0)) * (d - dp)) / 1e6


def test_cortante_dmo_con_mn_y_gravedad_c_21_3_3():
    """C.21.3.3: φVn ≥ el menor entre (a) el cortante de los Mn en los extremos más la gravedad y (b) el de sismo ×2.
    El motor exige (a), que es ≥ mín(a, b): conservador. A mano con Mn (fy, no 1,25fy) y la carga wu·ln/2."""
    for x in _dmo():
        d = _d(600, x.dia, x.estribo_dia, 40.0)
        a1 = AREA_MM2[x.dia]                                # Mn con las dos capas (#559 S-05)
        ve_a = (_mn_doble_independiente(x.n_sup * a1, x.n_inf * a1, 300, d, 600 - d, M.fc, M.fy)
                + _mn_doble_independiente(x.n_inf * a1, x.n_sup * a1, 300, d, 600 - d, M.fc, M.fy)) / 5.6 + 36.0 * 5.6 / 2
        v = next(v for v in x.verificaciones if v.norma == "C.21.3.3")
        assert v.demanda == pytest.approx(max(ve_a, DEM.V_max), rel=1e-9)
        assert v.cumple and v.capacidad >= v.demanda
