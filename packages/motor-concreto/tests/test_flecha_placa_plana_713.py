"""#713: flecha de la placa plana (NSR-10 C.9.5.3.4) contra un ejemplo publicado y contra elementos finitos.

A. "Two-Way Flat Plate Concrete Floor System Analysis and Design (ACI 318-14)", StructurePoint, Tablas 9 y 10: pórtico de 3 vanos de 18 ft,
   ancho 14 ft, h = 7 in. Solo se usan sus números.
B. `placa_mef.py` (elemento ACM), que no usa franjas ni pórtico equivalente.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from src import placa_mef as pm
from src.flecha_placa_plana import Portico, flecha_franjas, resolver_portico, rigidez_columna_equivalente
from src.losa_dos_direcciones import SolicitudLosaDosDirecciones, losa_dos_direcciones

IN, FT, PSI, FTK = 25.4, 0.3048, 0.006894757, 1.3558179
KIP_PIE = 4.4482216 / FT / 1000                                  # lb/ft → kN/m
ECS, ECC, I4 = 3834e3 * PSI, 4696e3 * PSI, IN ** 4
IG = 4802 * I4


def _kec():
    return rigidez_columna_equivalente(ECS, ECC, 7 * IN, 16 * IN, 16 * IN, [14 * FT] * 2, 9 * FT, 2, k=4.74)


def _portico():
    return Portico((18 * FT,) * 3, 14 * FT, (7 * FT,) * 3, (0.7375, 0.675, 0.7375), (466 * I4,) * 3,
                   tuple(v * I4 for v in (499, 629, 629, 499)), (_kec(),) * 4)


def test_a_columna_equivalente():
    assert _kec() / (4.4482216 * IN / 1000) * 1000 == pytest.approx(554.07e6, rel=1e-3)


@pytest.mark.parametrize("w, ext, izq_int, cara_int", [(1505, 25.99, 46.74, 42.45), (2065, 35.65, 64.13, 58.24)])
def test_a_momentos_de_servicio(w, ext, izq_int, cara_int):
    _, i, d = resolver_portico([18 * FT] * 3, [w * KIP_PIE] * 3, ECS * IG * 1e-9, [_kec()] * 4)
    assert [i[0] / FTK, d[0] / FTK, i[1] / FTK] == pytest.approx([ext, izq_int, cara_int], rel=0.02)     # viga prismática frente a nudo rígido


def test_a_flecha_sin_fisurar():
    f = flecha_franjas(_portico(), [1505 * KIP_PIE] * 3, ECS, IG, 54.23 * FTK, peso_apoyo=0.15, contar_alivio=True)
    assert [f[0][0] / IN, f[0][1] / IN] == pytest.approx([0.0747, 0.0380], rel=0.01)
    assert [f[1][0] / IN, f[1][1] / IN] == pytest.approx([0.0471, 0.0201], rel=0.01)
    assert f[0][2] == f[1][2] == 1.0


def test_a_flecha_fisurada_queda_encima_del_ejemplo():
    """El ejemplo pasa de pórtico a franja con Ie arriba e Ig abajo, y la fisuración se cancela. Aquí se conserva: da algo más."""
    f = flecha_franjas(_portico(), [2065 * KIP_PIE] * 3, ECS, IG, 54.23 * FTK, peso_apoyo=0.15, contar_alivio=True)
    for (col, cen, _), (c, m) in zip(f[:2], ((0.1042, 0.0539), (0.0633, 0.0262))):
        assert 1.0 <= col / IN / c <= 1.18 and 1.0 <= cen / IN / m <= 1.18
    assert f[0][2] * 4802 == pytest.approx(4555, rel=0.01)
    norma = flecha_franjas(_portico(), [2065 * KIP_PIE] * 3, ECS, IG, 54.23 * FTK)
    assert all(n[0] >= x[0] and n[1] >= x[1] for n, x in zip(norma, f))          # promedio de C.9.5.2.4: más flecha que 0,85/0,15


def _losa(lx, ly, c1, c2, h, H=3.0, **kw):
    datos = dict(fraccion_viva_permanente=0.25, altura_entrepiso_m=H, columnas_siguen_arriba=True, uso="entrepiso", elementos_apoyados="fragiles",
                 meses_hasta_colocarlos=0)
    base = dict(luces_x_m=lx, luces_y_m=ly, columna_c1_mm=c1, columna_c2_mm=c2, espesor_mm=h, carga_muerta_adicional_kn_m2=1.0,
                carga_viva_kn_m2=2.0, fc_mpa=28, fy_mpa=420)
    datos.update(kw.pop("datos", {}))
    return losa_dos_direcciones(SolicitudLosaDosDirecciones(**{**base, "deflexiones": datos, **kw}))


@pytest.mark.parametrize("lx, ly, c1, c2, h", [
    ([6.0] * 3, [6.0] * 3, 400, 400, 190), ([7.0] * 4, [5.0] * 4, 500, 300, 220), ([5.0, 6.5, 5.0], [5.0, 6.5, 5.0], 400, 400, 200),
    ([4.0, 5.9, 4.0], [4.0, 5.9, 4.0], 600, 600, 200), ([6.0, 5.0, 6.0], [4.0] * 3, 400, 400, 190), ([8.0] * 3, [4.2] * 3, 400, 400, 240)])
def test_b_contra_elementos_finitos(lx, ly, c1, c2, h):
    v = _losa(lx, ly, c1, c2, h).valor
    X, Y = [c1 / 2000 + sum(lx[:i]) for i in range(len(lx) + 1)], [c2 / 2000 + sum(ly[:i]) for i in range(len(ly) + 1)]
    ec = 4700 * math.sqrt(28)
    cols = [(x - c1 / 2000, y - c2 / 2000, x + c1 / 2000, y + c2 / 2000) for x in X for y in Y]
    r = pm.resolver(X[-1] + c1 / 2000, Y[-1] + c2 / 2000, ec * 1000 * (h / 1000) ** 3 / 12 / 0.96, 0.2, v.carga_muerta_kn_m2, [], cols,
                    2 * 4 * ec * 1000 / 3.0, [], 0.25)
    for p in v.deflexiones.paneles:
        xm, ym = (X[p.panel_x - 1] + X[p.panel_x]) / 2, (Y[p.panel_y - 1] + Y[p.panel_y]) / 2
        w = 1000 * np.interp(ym, r.ys, [np.interp(xm, r.xs, r.w[:, k]) for k in range(len(r.ys))])
        assert 0.95 <= p.inmediata_muerta_mm / w <= 1.60, (p.panel_x, p.panel_y, p.inmediata_muerta_mm, w)


def test_simetria_y_giro_de_ejes():
    a, b = _losa([7.0] * 4, [5.0] * 4, 500, 300, 220).valor.deflexiones, _losa([5.0] * 4, [7.0] * 4, 300, 500, 220).valor.deflexiones
    fa = {(p.panel_x, p.panel_y): p.total_mm for p in a.paneles}
    assert fa == pytest.approx({(p.panel_y, p.panel_x): p.total_mm for p in b.paneles})
    assert fa[1, 1] == pytest.approx(fa[4, 4]) and fa[1, 2] == pytest.approx(fa[4, 3])


def test_mas_espesor_columna_o_menos_altura_dan_menos_flecha():
    def total(**k):
        a = dict(lx=[6.0] * 3, ly=[6.0] * 3, c1=400, c2=400, h=190)
        a.update(k)
        return max(p.total_mm for p in _losa(**a).valor.deflexiones.paneles)
    base = total()
    assert total(h=210) < base and total(c1=500, c2=500) < base and total(H=2.5) < base < total(H=5.0)
    assert total(datos=dict(columnas_siguen_arriba=False)) > base
    assert total(datos=dict(fraccion_viva_permanente=1.0)) > base


def test_estado_segun_datos_y_espesor():
    fina = dict(lx=[6.0] * 3, ly=[6.0] * 3, c1=600, c2=600, h=170)
    sin = _losa(**fina, deflexiones=None).valor
    assert sin.estado_deflexion == "pendiente" and not sin.factible and sin.deflexiones is None
    assert "deflexiones" in sin.motivo_no_factible
    no = _losa(**fina).valor
    assert no.estado_deflexion == "no_cumple_calculada" and not no.factible and "C.9.5(b)" in no.motivo_no_factible
    si = _losa(**{**fina}, datos=dict(elementos_apoyados="no_fragiles")).valor
    assert si.estado_deflexion == "cumple_calculada" and si.factible == si.factible_resistencia


def test_con_espesor_de_tabla_la_flecha_informa_pero_no_cambia_el_estado():
    r = _losa([6.0] * 3, [6.0] * 3, 400, 400, 190)
    assert r.valor.estado_deflexion == "cumple_por_espesor_minimo" and not r.valor.deflexiones.cumple
    assert any("basta para la norma" in a for a in r.advertencias)


def test_avisa_si_solo_cumple_sin_fisuracion_temprana():
    r = next(x for x in (_losa([6.0] * 3, [6.0] * 3, 600, 600, h, datos=dict(elementos_apoyados="no_fragiles", fraccion_viva_permanente=f))
                         for h in range(125, 175, 5) for f in (0.0, 0.25, 0.5, 1.0))
             if x.valor.deflexiones and x.valor.deflexiones.cumple and not x.valor.deflexiones.cumple_con_fisuracion_temprana)
    assert any("2/3 del momento de fisuración" in a for a in r.advertencias)
