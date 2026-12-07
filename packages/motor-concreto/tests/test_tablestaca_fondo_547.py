"""#547 F2: falla de fondo (Ec. H.5.1-2) y sifonamiento. Criterios W1–W3 preregistrados en el comentario F2 de #547."""
import math

import numpy as np
import pytest

from src.tablestaca import GAMMA_AGUA
from src.tablestaca_fondo import (cabeza, cabeza_media_prisma, falla_fondo, gradiente_salida, hincado_requerido,
                                  nc_skempton, sifonamiento)


@pytest.mark.parametrize("d,dh", [(1.0, 0.5), (3.0, 2.0), (6.0, 4.5)])
def test_w1_bordes_y_punta(d, dh):
    assert cabeza(1e-9, -d, d, dh) == pytest.approx(dh / 2, abs=1e-4 * dh)
    xs = np.array([0.1, 1.0, 5.0, 50.0]) * d
    assert np.all(np.abs(cabeza(xs, -1e-12, d, dh)) < 1e-4 * dh)               # aguas abajo: 0
    assert np.all(np.abs(cabeza(-xs, -1e-12, d, dh) - dh) < 1e-4 * dh)         # aguas arriba: Δh


@pytest.mark.parametrize("d,dh", [(1.0, 0.5), (3.0, 2.0), (6.0, 4.5)])
def test_w1_gradiente_de_salida_numerico_contra_cerrado(d, dh):
    eps = 1e-5 * d
    num = (cabeza(1e-7 * d, -eps, d, dh) - cabeza(1e-7 * d, 0.0, d, dh)) / eps
    assert float(num) == pytest.approx(gradiente_salida(d, dh), rel=0.01)


def test_w1_cara_de_la_pantalla_sin_flujo_normal():
    # en la cara aguas abajo (x = 0+, −D < y < 0) ∂h/∂x = 0 (la pantalla es impermeable)
    d, dh = 3.0, 2.0
    for y in (-0.5, -1.5, -2.5):
        e = 1e-6
        dhdx = (cabeza(2 * e, y, d, dh) - cabeza(e, y, d, dh)) / e
        assert abs(float(dhdx)) < 1e-3 * dh / d


@pytest.mark.parametrize("criterio", ["prisma", "gradiente"])
def test_w2_hincado_requerido_alcanza_el_objetivo(criterio):
    dh, gs, fs = 3.0, 19.5, 2.0
    d = hincado_requerido(dh, gs, fs, criterio)
    s = sifonamiento(d, dh, gs)
    assert (s.fs_prisma if criterio == "prisma" else s.fs_gradiente) == pytest.approx(fs, abs=1e-6)


def test_w2_fs_crece_con_el_hincado():
    fs = [sifonamiento(d, 3.0, 19.5) for d in np.linspace(0.5, 10.0, 40)]
    assert all(b.fs_prisma > a.fs_prisma and b.fs_gradiente > a.fs_gradiente for a, b in zip(fs, fs[1:]))


@pytest.mark.parametrize("pv,su,nc,q,estado", [
    (18.0 * 6.0, 40.0, nc_skempton(6.0, 10.0), 0.0, "construccion"),           # franja
    (17.0 * 4.0, 30.0, nc_skempton(4.0, 8.0, 8.0), 10.0, "construccion"),      # cuadrada con sobrecarga
    (19.0 * 8.0, 60.0, 6.5, 15.0, "diseno"),                                    # Nc del usuario
])
def test_w3_ecuacion_h_5_1_2_a_mano(pv, su, nc, q, estado):
    r = falla_fondo(pv, su, nc, q, estado)
    assert r.fs == pytest.approx(su * nc / (pv + q), rel=1e-9)
    assert r.fs_requerido == (1.40 if estado == "construccion" else 1.80)
    assert r.cumple == (r.fs >= r.fs_requerido)


def test_nc_skempton_limites():
    assert nc_skempton(0.0, 5.0) == pytest.approx(5.0)
    assert nc_skempton(100.0, 5.0) == pytest.approx(7.5)                         # D/B tope 2,5
    assert nc_skempton(100.0, 5.0, 5.0) == pytest.approx(9.0)                    # cuadrada


def test_impermeable_corta_o_advierte():
    assert sifonamiento(3.0, 2.0, 19.5, prof_impermeable_bajo_fondo_m=3.0).flujo_cortado
    s = sifonamiento(3.0, 2.0, 19.5, prof_impermeable_bajo_fondo_m=6.0)
    assert not s.flujo_cortado and any("subestima" in a for a in s.advertencias)
    assert not sifonamiento(3.0, 2.0, 19.5, prof_impermeable_bajo_fondo_m=20.0).advertencias


def test_prisma_y_gradiente_coherentes():
    s = sifonamiento(3.0, 2.0, 19.5, recorrido_retenido_m=7.0)
    assert s.gradiente_critico == pytest.approx((19.5 - GAMMA_AGUA) / GAMMA_AGUA)
    assert 0.0 < s.cabeza_media_prisma_m < s.dh_m / 2                            # menor que la cabeza en la punta
    assert s.gradiente_medio_recorrido == pytest.approx(2.0 / 10.0)


def test_revisar_sifonamiento_desde_la_pantalla_de_f1():
    from src.tablestaca import CasoPantalla, Estrato, dimensionar_un_apoyo
    from src.tablestaca_fondo import revisar_sifonamiento
    caso = CasoPantalla((Estrato(30.0, 18.0, 0.0, 32.0, 20.0),), 5.0, 10.0, 1.0, 5.0)
    r = dimensionar_un_apoyo(caso, 1.0, 1.5, factorizar="kp", factor_longitud=1.2)
    s = revisar_sifonamiento(caso, r)
    assert s.dh_m == pytest.approx(4.0) and s.hincado_m == pytest.approx(r.empotramiento_m)
    assert s.fs_prisma == pytest.approx(sifonamiento(r.empotramiento_m, 4.0, 20.0).fs_prisma)
    assert revisar_sifonamiento(CasoPantalla(caso.estratos, 5.0), r) is None
