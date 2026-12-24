"""#1240 F3: pendiente-deflexión, Cross y líneas de influencia contra soluciones cerradas."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src.contrato_clasicos import (SolicitudCross, SolicitudInfluencia, cross_contrato,  # noqa: E402
                                   influencia_contrato)

E, A, I = 2e8, 1e-2, 1e-4
EL = lambda i, j, **k: dict(i=i, j=j, E=E, A=A, I=I, **k)  # noqa: E731
FIJO, ART, ROD = (True, True, True), (True, True, False), (False, True, False)


def cross(**kw):
    return cross_contrato(SolicitudCross(**kw)).valor


def il(**kw):
    return influencia_contrato(SolicitudInfluencia(**kw)).valor


def test_viga_continua_dos_vanos_wl2_8():
    v = cross(nodos=[(0, 0), (6, 0), (12, 0)], elementos=[EL(0, 1), EL(1, 2)], apoyos={0: ART, 1: ROD, 2: ROD},
              caso=dict(nombre="w", uniformes={0: 10, 1: 10}))
    m = v.momentos
    assert abs(m[0].cross_knm[1]) == pytest.approx(10 * 36 / 8, rel=1e-9)
    assert m[0].cross_knm[1] == pytest.approx(-m[1].cross_knm[0], rel=1e-9)
    assert m[0].pendiente_deflexion_knm == pytest.approx(m[0].cross_knm, abs=1e-9)
    assert m[0].empotramiento_knm[0] == pytest.approx(10 * 36 / 12)


def test_portico_en_l_sin_ladeo_a_mano():
    """Columna empotrada de 4 m (k = EI) y viga de 6 m articulada lejos (k = 3EI/6 = 0,5EI); MEP modificado wL²/8 = 45.
    Factores 2/3 y 1/3: |M| = 30 en el nudo y 15 en la base (transporte ½)."""
    v = cross(nodos=[(0, 0), (0, 4), (6, 4)], elementos=[EL(0, 1), EL(1, 2, rotula_j=True)], apoyos={0: FIJO, 2: ART},
              caso=dict(nombre="w", uniformes={1: 10}))
    col, viga = v.momentos
    assert abs(col.cross_knm[1]) == pytest.approx(30, rel=1e-6) and abs(col.cross_knm[0]) == pytest.approx(15, rel=1e-6)
    assert abs(viga.cross_knm[0]) == pytest.approx(30, rel=1e-6) and viga.cross_knm[1] == pytest.approx(0, abs=1e-9)
    f = {(x.nudo, x.elemento): x.factor for x in v.factores}
    assert f[(1, 0)] == pytest.approx(2 / 3) and f[(1, 1)] == pytest.approx(1 / 3)


def test_portico_con_ladeo_se_abstiene():
    with pytest.raises(ValueError, match="ladearse"):
        cross(nodos=[(0, 0), (0, 4), (6, 4), (6, 0)], elementos=[EL(0, 1), EL(1, 2), EL(3, 2)],
              apoyos={0: FIJO, 3: FIJO}, caso=dict(nombre="w", uniformes={1: 10}))


def test_lineas_de_influencia_viga_simple_y_carga_movil():
    """L = 10: RA = 1 − x/L; M(5) máximo L/4 = 2,5; V(2,5) salta de −0,25 a 0,75. Dos ejes de 10 kN a 2 m:
    M(5) máx = 10·2,5 + 10·1,5 = 40; RA máx = 10 + 8 = 18."""
    v = il(nodos=[(0, 0), (5, 0), (10, 0)], elementos=[EL(0, 1), EL(1, 2)], apoyos={0: ART, 2: ROD},
           respuestas=[dict(tipo="reaccion", nudo=0, gdl="uy"), dict(tipo="momento", x_m=5),
                       dict(tipo="cortante", x_m=2.5)],
           carga_movil=[dict(carga_kn=10, distancia_m=0), dict(carga_kn=10, distancia_m=2)])
    ra, m5, v25 = v.lineas
    assert ra.ordenada == pytest.approx([1 - x / 10 for x in ra.x_m], abs=1e-12)
    assert ra.verificacion == "equilibrio_global"
    assert m5.maximo == pytest.approx(2.5) and m5.x_maximo_m == pytest.approx(5)
    assert m5.area_positiva == pytest.approx(12.5)
    assert v25.minimo == pytest.approx(-0.25, abs=1e-8) and v25.maximo == pytest.approx(0.75)
    assert m5.carga_movil.maximo == pytest.approx(40) and ra.carga_movil.maximo == pytest.approx(18)


def test_reaccion_central_viga_continua_por_muller_breslau():
    """Dos vanos de 5 m, carga a 2,5 m: R_B = a(3ℓ² − 4a²)/ℓ³ con ℓ = 10 → 0,6875."""
    v = il(nodos=[(0, 0), (5, 0), (10, 0)], elementos=[EL(0, 1), EL(1, 2)], apoyos={0: ART, 1: ROD, 2: ROD},
           respuestas=[dict(tipo="reaccion", nudo=1, gdl="uy")])
    rb = v.lineas[0]
    assert rb.verificacion == "muller_breslau" and rb.residuo < 1e-8
    assert rb.ordenada[rb.x_m.index(2.5)] == pytest.approx(0.6875)
    assert rb.maximo == pytest.approx(1.0) and rb.x_maximo_m == pytest.approx(5)


def test_influencia_rechaza_lo_que_no_es_viga():
    with pytest.raises(ValueError, match="vigas continuas"):
        il(nodos=[(0, 0), (0, 4), (6, 4)], elementos=[EL(0, 1), EL(1, 2)], apoyos={0: FIJO, 2: ART},
           respuestas=[dict(tipo="momento", x_m=1)])
    with pytest.raises(ValueError, match="no está definido"):
        il(nodos=[(0, 0), (5, 0), (10, 0)], elementos=[EL(0, 1), EL(1, 2)], apoyos={0: ART, 2: ROD},
           respuestas=[dict(tipo="cortante", x_m=5)])


def test_influencia_limita_elementos():
    n = 61
    with pytest.raises(ValueError, match="hasta 60"):
        SolicitudInfluencia(nodos=[(k, 0) for k in range(n + 1)], elementos=[EL(k, k + 1) for k in range(n)],
                            apoyos={0: ART, n: ROD}, respuestas=[dict(tipo="momento", x_m=1.5)])


def test_cross_con_momento_aplicado_y_voladizo_sin_ladeo():
    """Nudo central de dos vigas empotradas en los extremos con M0 = 12: cada una toma 6 (k iguales) y transmite 3."""
    v = cross(nodos=[(0, 0), (4, 0), (8, 0)], elementos=[EL(0, 1), EL(1, 2)], apoyos={0: FIJO, 1: ROD, 2: FIJO},
              caso=dict(nombre="M", nodales={1: (0, 0, 12)}))
    a, b = v.momentos
    assert a.cross_knm[1] == pytest.approx(6) and b.cross_knm[0] == pytest.approx(6)
    assert a.cross_knm[0] == pytest.approx(3) and b.cross_knm[1] == pytest.approx(3)
