"""#1588: la losa llega a las vigas con su forma real (triángulo, trapecio o una dirección) y no como uniforme."""
import dataclasses
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from src import diseno_edificio_3d as de

p3 = de._p3


def _proyecto(**kw):
    base = dict(luces_x_m=(6.0,) * 3, luces_y_m=(6.0,) * 2, alturas_piso_m=(3.0,) * 2, columnas_mm=(500,) * 2,
                vigas_mm=((350, 500),) * 2, carga_muerta_kpa=6.0, carga_viva_kpa=1.8, aa=0.10, av=0.10, perfil_suelo="C",
                capacidad="DMO")
    return de.ProyectoEdificio3D(**{**base, **kw})


def _viga_empotrada(L=6.0):
    return p3.Portico3D([p3.Nodo3D(0, 0, 0), p3.Nodo3D(L, 0, 0)], [p3.Elemento3D(0, 1, 2e7, 8e6, 0.1, 1e-3, 1e-3, 1e-3)],
                        {0: (True,) * 6, 1: (True,) * 6})


@pytest.mark.parametrize("a,esperado", [(3.0, 5 / 96), (0.0, 1 / 12)])
def test_empotramiento_de_tablas(a, esperado):
    """Triángulo: q·L²·5/96; uniforme: q·L²/12 (tablas de resistencia de materiales)."""
    r = _viga_empotrada().resolver(p3.Caso3D("q", trapecios={0: ((-10.0, a),)}))
    assert abs(r.f_extremos[0][5]) == pytest.approx(10.0 * 36 * esperado)
    assert r.reacciones[0][2] == pytest.approx(10.0 * (6 - a) / 2)


def test_empotramiento_trapecio_contra_integracion_numerica():
    """M_A = ∫ q(x)·x·(L−x)²/L² dx, sin usar la fórmula cerrada del motor."""
    L, a = 6.0, 1.7
    x = np.linspace(0, L, 200_001)
    q = np.minimum(np.minimum(x, L - x) / a, 1.0) * 10
    f = q * x * (L - x) ** 2 / L**2
    ref = float(np.sum((f[1:] + f[:-1]) * np.diff(x)) / 2)
    r = _viga_empotrada(L).resolver(p3.Caso3D("q", trapecios={0: ((-10.0, a),)}))
    assert abs(r.f_extremos[0][5]) == pytest.approx(ref, rel=1e-6)
    i1, i2 = p3.integrales_trapecio(np.array([L / 3, L]), L, a)
    corte = np.concatenate([[0.0], np.cumsum((q[1:] + q[:-1]) / 2 * np.diff(x))]) / 10
    assert np.allclose(i1, np.interp([L / 3, L], x, corte), rtol=1e-6)
    momento = np.concatenate([[0.0], np.cumsum((corte[1:] + corte[:-1]) / 2 * np.diff(x))])
    assert np.allclose(i2, np.interp([L / 3, L], x, momento), rtol=1e-6)


def test_trapecio_invalido_se_rechaza():
    m = _viga_empotrada()
    for mala in ((-1.0, 3.5), (-1.0, -0.1), (float("nan"), 1.0)):
        with pytest.raises(ValueError):
            m.resolver(p3.Caso3D("q", trapecios={0: (mala,)}))
    col = p3.Portico3D([p3.Nodo3D(0, 0, 0), p3.Nodo3D(0, 0, 3)], [p3.Elemento3D(0, 1, 2e7, 8e6, 0.1, 1e-3, 1e-3, 1e-3)],
                       {0: (True,) * 6})
    with pytest.raises(ValueError):
        col.resolver(p3.Caso3D("q", trapecios={0: ((-1.0, 1.0),)}))


def test_una_direccion_carga_solo_las_vigas_perpendiculares():
    m2, mx = de.construir_modelo(_proyecto()), de.construir_modelo(_proyecto(losa="una_x"))
    pp = de.GAMMA_CONCRETO * 0.35 * 0.5
    for k, t in enumerate(mx.meta):
        if t[0] == "vx":
            assert mx.w_viga[k] == pytest.approx((pp, 0.0))
        elif t[0] == "vy":
            ancho = 3.0 if t[2] in (0, 3) else 6.0                   # media luz de las viguetas a cada lado
            assert mx.w_viga[k] == pytest.approx((pp + 6.0 * ancho, 1.8 * ancho))
            assert mx.w_viga[k][1] == pytest.approx(2 * m2.w_viga[k][1])     # panel cuadrado: el doble que a 45°
    assert mx.pesos == pytest.approx(m2.pesos)                       # la masa no depende del reparto


def test_la_losa_en_una_direccion_exige_mas_viga_y_se_advierte_si_no_se_declara():
    nada, dos, una = (de.disenar_edificio(_proyecto(losa=x)) for x in (None, "dos_direcciones", "una_x"))
    assert de.ADVERTENCIA_LOSA in nada.advertencias
    assert de.ADVERTENCIA_LOSA not in dos.advertencias + una.advertencias
    assert nada.vigas[0]["demanda"] == dos.vigas[0]["demanda"]
    assert una.vigas[0]["demanda"]["M_neg_apoyo"] > 1.3 * dos.vigas[0]["demanda"]["M_neg_apoyo"]
    with pytest.raises(ValueError):
        _proyecto(losa="aligerada")


def test_la_carga_a_45_da_mas_momento_que_la_uniforme_de_igual_total():
    """Defecto corregido en #1588: con la uniforme equivalente el momento de la losa quedaba corto."""
    p = _proyecto()
    m = de.construir_modelo(p)
    uni = dataclasses.replace(m, losa_d={k: ((sum(w * (6.0 - a) for w, a in t) / 6.0, 0.0),) for k, t in m.losa_d.items()})
    k = next(i for i, t in enumerate(m.meta) if t == ("vx", 1, 1, 1))
    xs = np.array([3.0])

    def momentos(mod):
        r = mod.portico.resolver(mod.caso_d()).f_extremos[k]
        return r[5], -r[5] + r[1] * 3.0 + de._q_casos(mod, k, xs, 2, ())[1][0, 0]
    (n0, p0), (n1, p1) = momentos(uni), momentos(m)
    assert 1.15 < n1 / n0 < 1.25 and p1 / p0 > 1.2


def test_avisa_si_la_direccion_declarada_contradice_la_norma():
    """C.13.1.6: 3 × 8 m trabaja en una dirección; 6 × 6 m maciza, en dos (#1591)."""
    def avisos(losa, lx, ly):
        return " ".join(de.avisos_direccion_losa(_proyecto(losa=losa, luces_x_m=[lx] * 3, luces_y_m=[ly] * 3)))
    assert avisos("dos_direcciones", 6.0, 6.0) == ""
    assert "C.13.1.6.2" in avisos("dos_direcciones", 3.0, 8.0) and "C.13.1.6.2" in avisos(None, 3.0, 8.0)
    assert "C.13.1.6.3" in avisos("una_x", 6.0, 6.0) and "C.8.12.5" in avisos("una_x", 6.0, 6.0)
    assert "LARGA" not in avisos("una_x", 3.0, 8.0) and "LARGA" in avisos("una_y", 3.0, 8.0)
    assert "C.13.1.6.3" not in avisos("una_x", 3.0, 8.0)
