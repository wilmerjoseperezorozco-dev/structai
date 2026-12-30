"""Sismo 3D: estabilidad, ejes desplazados, clasificación torsional y entradas inválidas (#682, #786, #1637–#1642 y #1644)."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import pytest

from src.modal3d import _con_cm_corrido, combinar_variantes_piso, espectral, masas_piso, modos
from src.portico3d import Caso3D, Diafragma, Elemento3D, Membrana, Nodo3D, Portico3D, k_membrana
from src.sismo3d import Piso, analizar_fhe, ejes_sin_revisar

NAN = float("nan")
CUADRADO = ((0.0, 0.0), (4.0, 0.0), (4.0, 4.0), (0.0, 4.0))


def _col(i, j, iz=0.0021333):
    return Elemento3D(i, j, 25e6, 10e6, 0.16, 0.0021333, iz, 0.0036)


def _edificio(n=1, corrido=0.0, pi=1000.0, planta=CUADRADO, iz=None, membranas=None, ps=None):
    """n pisos de 3 m con columnas de 40 × 40 cm en `planta`; el último piso va corrido en x."""
    m = len(planta)
    lx, ly = max(x for x, _ in planta), max(y for _, y in planta)
    nodos = [Nodo3D(x + (corrido if k == n else 0.0), y, 3.0 * k) for k in range(n + 1) for x, y in planta]
    els = [_col(k * m + i, (k + 1) * m + i, 0.0021333 * (iz or {}).get(i, 1.0)) for k in range(n) for i in range(m)]
    dia = [Diafragma(f"P{k}", tuple(range(k * m, (k + 1) * m)), lx / 2 + (corrido if k == n else 0.0), ly / 2) for k in range(1, n + 1)]
    return (Portico3D(nodos, els, {i: (True,) * 6 for i in range(m)}, dia, membranas),
            [Piso(f"P{k}", 3.0, lx, ly, pi, ps) for k in range(1, n + 1)])


@pytest.mark.parametrize("exento", [False, True])
def test_la_exencion_de_un_piso_no_tapa_la_inestabilidad_1637(exento):
    m, p = _edificio(pi=100000.0)
    r = analizar_fhe(m, p, [100.0], [100.0], "general", True, particiones_acomodan_deriva=exento)
    assert r["Qi_max"] > 0.30 and r["estado_p_delta"] == "inestable_no_verificado" and r["cumple_deriva"] is None
    m, p = _edificio(pi=1000.0)          # estable y con la deriva pasada: la exención sí vale
    r = analizar_fhe(m, p, [4000.0], [4000.0], "general", True, particiones_acomodan_deriva=exento)
    assert r["uso_max_limite"] > 1 and r["Qi_max"] < 0.30 and r["cumple_deriva"] is exento


def test_piso_corrido_se_revisa_en_su_mismo_eje_vertical_1638():
    """Con la planta de arriba corrida 1 m, dos ejes caen sobre la de abajo y se comparan ahí aunque no haya un nodo."""
    m, p = _edificio(2, corrido=1.0)
    assert ejes_sin_revisar(m, p) == ["P2"]
    r = analizar_fhe(m, p, [50.0, 100.0], [50.0, 100.0], "general", True)
    fila = next(f for f in r["derivas"] if f["caso"] == "Ex+e" and f["piso"] == "P2")
    assert fila["deriva_m"] > 0
    recto, pr = _edificio(2)
    assert ejes_sin_revisar(recto, pr) == []
    casi, pc = _edificio(2, corrido=1e-4)      # el resultado no salta al mover la planta una décima de milímetro
    a, b = (analizar_fhe(x, y, [50.0, 100.0], [50.0, 100.0], "general", True)["uso_max_limite"] for x, y in ((recto, pr), (casi, pc)))
    assert a == pytest.approx(b, rel=1e-3)


def test_piso_sin_ningun_eje_sobre_el_de_abajo_no_se_verifica_1638():
    m, p = _edificio(2, corrido=5.0)
    with pytest.raises(ValueError, match="mismo eje vertical"):
        analizar_fhe(m, p, [50.0, 100.0], [50.0, 100.0], "general", True)


@pytest.mark.parametrize("punta", [(0, 0, 3), (1e-4, 0, 3), (0, 1e-4, 3), (1e-4, -5e-5, -3), (2e-4, 0, 3), (1, 2, 2)])
def test_ejes_ortonormales_y_giro_rigido_sin_fuerzas_1639(punta):
    m = Portico3D([Nodo3D(0, 0, 0), Nodo3D(*punta)], [Elemento3D(0, 1, 25e6, 10e6, 0.16, 0.00213, 0.00413, 0.0036)], {0: (True,) * 6})
    e = m.elementos[0]
    R = m.rotacion(e)
    assert np.allclose(R @ R.T, np.eye(3), atol=1e-13) and np.linalg.det(R) == pytest.approx(1.0)
    r = np.array(punta, float)
    for eje in np.eye(3):
        u = np.concatenate([np.zeros(3), eje, np.cross(eje, r), eje])      # giro rígido unitario alrededor de i
        f = m._k(e) @ (m._T(e) @ u)
        assert np.abs(f).max() < 1e-8 * np.abs(m._k(e)).max()


def _voladizo(**cargas):
    m = Portico3D([Nodo3D(0, 0, 0), Nodo3D(3, 0, 0)], [_col(0, 1)], {0: (True,) * 6})
    return m.resolver(Caso3D("c", **cargas)).u[1, 2]


def test_indice_de_barra_fuera_de_rango_1640():
    assert _voladizo(uniformes={0: (0, 0, -10)}) < 0 and _voladizo(trapecios={0: [(-10, 1.5)]}) < 0
    for i in (-1, 1):
        with pytest.raises(ValueError, match="inexistente"):
            _voladizo(uniformes={i: (0, 0, -10)})
        with pytest.raises(ValueError, match="inexistente"):
            _voladizo(trapecios={i: [(-10, 1.5)]})


@pytest.mark.parametrize("malo", [NAN, math.inf, -math.inf])
def test_cargas_y_membranas_no_finitas_682(malo):
    with pytest.raises(ValueError, match="finitos"):
        _voladizo(nodales={1: (malo, 0, 0, 0, 0, 0)})
    with pytest.raises(ValueError, match="finitos"):
        _voladizo(uniformes={0: (0, 0, malo)})
    m, _p = _edificio()
    with pytest.raises(ValueError, match="finitos"):
        m.resolver(Caso3D("c", maestros={"P1": (malo, 0.0, 0.0)}))
    xy = np.array([[0, 0], [4, 0], [4, 3], [0, 3]], float)
    for E, nu, t in ((malo, 0.2, 0.1), (25e6, malo, 0.1), (25e6, 0.2, malo)):
        with pytest.raises(ValueError):
            k_membrana(xy, E, nu, t)
        with pytest.raises(ValueError):
            _edificio(membranas=[Membrana((4, 5, 6, 7), E, nu, t)])


def test_carga_nodal_con_menos_componentes_682():
    with pytest.raises(ValueError, match="6 números"):
        _voladizo(nodales={1: (1.0,)})          # antes se repetía en los seis grados de libertad


def test_correr_la_masa_conserva_la_losa_1641():
    """Losa semirrígida en un nivel intermedio sin diafragma: con corrimiento cero, los periodos son los del modelo original."""
    nodos = [Nodo3D(x, y, 3.0 * k) for k in range(3) for x, y in CUADRADO]
    els = [_col(4 * k + i, 4 * k + 4 + i, 0.0021333 * (3 if i == 0 and k == 0 else 1)) for k in range(2) for i in range(4)]
    m = Portico3D(nodos, els, {i: (True,) * 6 for i in range(4)}, [Diafragma("P1", (8, 9, 10, 11), 2.0, 2.0)],
                  [Membrana((4, 5, 6, 7), 25e6, 0.2, 0.1)])
    p = [Piso("P1", 6.0, 4.0, 4.0, 800.0, 800.0)]
    sin = Portico3D(nodos, els, m.apoyos, m.diafragmas)
    masas = masas_piso(p)
    t0 = modos(m, masas).periodos
    assert _con_cm_corrido(m, p, 0.05, 0.0).membranas == m.membranas
    assert np.allclose(modos(_con_cm_corrido(m, p, 0.0, 0.0), masas).periodos, t0, rtol=1e-12)
    assert not np.allclose(modos(sin, masas).periodos, t0, rtol=1e-3)      # la losa sí cuenta en este modelo


def _espectral(vs=(100.0, 100.0), sa=0.3):
    m, p = _edificio(pi=800.0, ps=800.0)
    return espectral(m, p, lambda T: sa, vs, "regular", "general", True)["direcciones"]["x"]


def test_espectral_exige_vs_y_sa_validos_1642():
    for vs in ((0.0, 100.0), (-100.0, 100.0), (NAN, 100.0), (100.0, math.inf), (100.0,)):
        with pytest.raises(ValueError, match="cortante estático"):
            _espectral(vs=vs)
    for sa in (-0.3, NAN, math.inf):
        with pytest.raises(ValueError, match="Sa finita"):
            _espectral(sa=sa)
    with pytest.raises(ValueError, match="cortante dinámico cero"):
        _espectral(sa=0.0)
    r = _espectral(vs=(1000.0, 1000.0))
    assert r["factor_ajuste"] * r["Vt_sin_ajuste_kn"] == pytest.approx(0.80 * 1000.0)      # A.5.4.5


def test_irregularidad_torsional_se_clasifica_con_ax_uno_1644():
    """Planta de 4 × 6 m con el eje y = 6 más rígido: la razón con Ax = 1 da 1aP; al amplificar pasaba de 1,4 y salía 1bP."""
    planta = ((0.0, 0.0), (2.0, 0.0), (4.0, 0.0), (0.0, 6.0), (2.0, 6.0), (4.0, 6.0))
    m, p = _edificio(planta=planta, iz={3: 2.8, 5: 2.8})
    r = analizar_fhe(m, p, [100.0], [100.0], "general", True)
    assert 1.2 < r["razon_torsional_max"] <= 1.4 and r["irregularidad_torsional"] == "1aP"
    assert max(r["Ax"]["x"]) > 1.0
    # la razón es la de Ax = 1: se rehace a mano con el caso sin amplificar
    ux, _uy, th = m.resolver(Caso3D("E", maestros={"P1": (100.0, 0.0, 0.05 * 6.0 * 100.0)})).maestros["P1"]
    ux2, _u, th2 = m.resolver(Caso3D("E", maestros={"P1": (100.0, 0.0, -0.05 * 6.0 * 100.0)})).maestros["P1"]
    razon = max(max(abs(u - y * t) for y in (-3, 3)) / (sum(abs(u - y * t) for y in (-3, 3)) / 2) for u, t in ((ux, th), (ux2, th2)))
    assert r["razon_torsional_max"] == pytest.approx(razon, rel=1e-9)


def test_cortante_cero_con_deriva_no_es_estable_786():
    m, p = _edificio(2)
    with pytest.raises(ValueError, match="cortante es cero"):
        analizar_fhe(m, p, [100.0, 0.0], [100.0, 0.0], "general", True)
    assert analizar_fhe(m, p, [50.0, 100.0], [0.0, 0.0], "general", True)["Qi_max"] > 0      # sin fuerza en Y no hay deriva en Y
    with pytest.raises(ValueError, match="cortante es cero"):
        combinar_variantes_piso(1e4, 3.0, [("c", 0.1, 0.0, 0.1)])
    assert combinar_variantes_piso(1e4, 3.0, [("c", 0.0, 0.0, 0.0)])["Qi"] == 0.0


@pytest.mark.parametrize("signo", [1, -1])
def test_pisos_que_se_mueven_en_sentidos_opuestos_suman_deriva_1643(signo, monkeypatch):
    """Traslación +0,01 m abajo y −0,01 m arriba: la deriva real es 0,02 m; restar magnitudes da 0."""
    from types import SimpleNamespace

    from src import sismo3d as s3
    m, p = _edificio(n=2)
    giro = 0.002 * signo                                    # el mismo giro en los dos pisos: activa la regla por ejes y no agrega deriva
    r = SimpleNamespace(maestros={"P1": (0.01 * signo, 0.0, giro), "P2": (-0.01 * signo, 0.0, giro)})
    k = 8
    a, b = s3._desplazamientos(m, r, p[1], k), s3._desplazamientos(m, r, p[0], k)
    fa, fb = s3._con_signo(m, r, p[1], k), s3._con_signo(m, r, p[0], k)
    assert a[0] - b[0] == pytest.approx(0) and math.hypot(fa[0] - fb[0], fa[1] - fb[1]) == pytest.approx(0.02)
    monkeypatch.setattr(Portico3D, "resolver", lambda self, caso: r)
    monkeypatch.setattr(s3, "_ejes", lambda modelo, pisos: [[4, 5, 6, 7], [8, 9, 10, 11]])
    monkeypatch.setattr(s3, "RAZON_1AP", 0.5)               # fuerza la regla por ejes con este campo sintético
    monkeypatch.setattr(s3, "AX_MAX", 1.0)
    monkeypatch.setattr(s3, "RAZON_1BP", 99.0)
    filas = analizar_fhe(m, p, [10.0, 10.0], [10.0, 10.0], "general", True)["derivas"]
    assert max(f["deriva_m"] for f in filas if f["piso"] == "P2") >= 0.02 - 1e-12
