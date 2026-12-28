"""#1240 F2: trabajo virtual, Castigliano y método de las fuerzas contra soluciones cerradas."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src.contrato_energia import (SolicitudMetodoFuerzas, SolicitudTrabajoVirtual, metodo_fuerzas_contrato,  # noqa: E402
                                  trabajo_virtual_contrato)

E, A, I = 2e8, 1e-2, 1e-4            # EI = 2·10⁴ kN·m², EA = 2·10⁶ kN
EL = lambda i, j, **k: dict(i=i, j=j, E=E, A=A, I=I, **k)  # noqa: E731
FIJO, ART, ROD = (True, True, True), (True, True, False), (False, True, False)


def tv(**kw):
    return trabajo_virtual_contrato(SolicitudTrabajoVirtual(**kw)).valor


def mf(**kw):
    return metodo_fuerzas_contrato(SolicitudMetodoFuerzas(**kw)).valor


def test_voladizo_flecha_y_giro():
    """P = 10 en la punta, L = 4: v = −PL³/3EI = −0,010667 m; θ = −PL²/2EI = −0,004 rad."""
    base = dict(nodos=[(0, 0), (4, 0)], elementos=[EL(0, 1)], apoyos={0: FIJO},
                caso=dict(nombre="P", nodales={1: (0, -10, 0)}))
    v = tv(**base, objetivo=dict(nudo=1, gdl="uy"))
    assert v.desplazamiento == pytest.approx(-10 * 64 / (3 * 2e4))
    assert v.castigliano == pytest.approx(v.desplazamiento, rel=1e-6)
    assert tv(**base, objetivo=dict(nudo=1, gdl="rz")).desplazamiento == pytest.approx(-10 * 16 / (2 * 2e4))


def test_viga_simple_uniforme_5wl4_384ei():
    v = tv(nodos=[(0, 0), (3, 0), (6, 0)], elementos=[EL(0, 1), EL(1, 2)], apoyos={0: ART, 2: ROD},
           caso=dict(nombre="w", uniformes={0: 10, 1: 10}), objetivo=dict(nudo=1, gdl="uy"))
    assert v.desplazamiento == pytest.approx(-5 * 10 * 6 ** 4 / (384 * 2e4))
    assert v.grado_hiperestaticidad == 0


def test_armadura_en_v():
    """Barras de 5 m (3 en planta, 4 de altura), P = 10 en el vértice: N = −6,25 kN; Δ = Σ n·N·L/EA = 2·0,625·6,25·5/EA."""
    v = tv(nodos=[(0, 0), (6, 0), (3, 4)],
           elementos=[EL(0, 2, rotula_i=True, rotula_j=True), EL(1, 2, rotula_i=True, rotula_j=True)],
           apoyos={0: ART, 1: ART}, caso=dict(nombre="P", nodales={2: (0, -10, 0)}), objetivo=dict(nudo=2, gdl="uy"))
    assert v.desplazamiento == pytest.approx(-2 * 0.625 * 6.25 * 5 / (E * A))
    assert all(a.flexion == pytest.approx(0, abs=1e-15) for a in v.aportes)


def test_temperatura_y_fabricacion_en_viga_simple():
    """Gradiente: κ = αΔT/h = 4·10⁻⁴, centro v = −κL²/8 = −1,8 mm. Uniforme: el rodillo se mueve α·ΔT·L.
    Error de fabricación e en una barra de la viga: el rodillo se mueve e."""
    base = dict(nodos=[(0, 0), (3, 0), (6, 0)], elementos=[EL(0, 1), EL(1, 2)], apoyos={0: ART, 2: ROD},
                caso=dict(nombre="T"))
    grad = [dict(elemento=k, alfa_por_c=1e-5, delta_t_gradiente_c=20, peralte_m=0.5) for k in (0, 1)]
    v = tv(**base, deformaciones=grad, objetivo=dict(nudo=1, gdl="uy"))
    assert v.desplazamiento == pytest.approx(-4e-4 * 36 / 8) and v.castigliano is None
    uni = [dict(elemento=k, alfa_por_c=1e-5, delta_t_uniforme_c=30) for k in (0, 1)]
    assert tv(**base, deformaciones=uni, objetivo=dict(nudo=2, gdl="ux")).desplazamiento == pytest.approx(1e-5 * 30 * 6)
    fab = [dict(elemento=1, error_fabricacion_m=0.004)]
    assert tv(**base, deformaciones=fab, objetivo=dict(nudo=2, gdl="ux")).desplazamiento == pytest.approx(0.004)


def test_desplazamiento_restringido_o_giro_de_rotula():
    with pytest.raises(ValueError, match="restringido"):
        tv(nodos=[(0, 0), (4, 0)], elementos=[EL(0, 1)], apoyos={0: FIJO}, caso=dict(nombre="P"),
           objetivo=dict(nudo=0, gdl="uy"))
    with pytest.raises(ValidationError, match="alfa_por_c"):
        SolicitudTrabajoVirtual(nodos=[(0, 0), (4, 0)], elementos=[EL(0, 1)], apoyos={0: FIJO}, caso=dict(nombre="T"),
                                objetivo=dict(nudo=1, gdl="uy"), deformaciones=[dict(elemento=0, delta_t_uniforme_c=10)])


def test_fuerzas_viga_apoyada_empotrada_3wl_8():
    v = mf(nodos=[(0, 0), (6, 0)], elementos=[EL(0, 1)], apoyos={0: FIJO, 1: ROD},
           caso=dict(nombre="w", uniformes={0: 10}), redundantes=[dict(nudo=1, gdl="uy")])
    assert v.grado_hiperestaticidad == 1
    assert v.redundantes[0].metodo_fuerzas == pytest.approx(3 * 10 * 6 / 8)
    assert v.momentos_extremo_knm[0][0] == pytest.approx(10 * 36 / 8)     # wL²/8 en el empotramiento (antihorario)


def test_fuerzas_viga_continua_dos_vanos_5wl_4():
    v = mf(nodos=[(0, 0), (5, 0), (10, 0)], elementos=[EL(0, 1), EL(1, 2)], apoyos={0: ART, 1: ROD, 2: ROD},
           caso=dict(nombre="w", uniformes={0: 8, 1: 8}), redundantes=[dict(nudo=1, gdl="uy")])
    assert v.redundantes[0].metodo_fuerzas == pytest.approx(1.25 * 8 * 5)
    assert v.flexibilidad[0][0] == pytest.approx(10 ** 3 / (48 * 2e4))      # L³/48EI de la viga primaria


def test_fuerzas_temperatura_en_biempotrada():
    """ΔT uniforme: N = −EA·α·ΔT; gradiente: M = EI·κ constante, sin reacciones verticales."""
    v = mf(nodos=[(0, 0), (4, 0)], elementos=[EL(0, 1)], apoyos={0: FIJO, 1: FIJO}, caso=dict(nombre="T"),
           deformaciones=[dict(elemento=0, alfa_por_c=1e-5, delta_t_uniforme_c=20, delta_t_gradiente_c=10, peralte_m=0.4)],
           redundantes=[dict(nudo=1, gdl="ux"), dict(nudo=1, gdl="uy"), dict(nudo=1, gdl="rz")])
    x = {r.gdl: r.metodo_fuerzas for r in v.redundantes}
    assert x["ux"] == pytest.approx(-E * A * 1e-5 * 20)
    assert x["uy"] == pytest.approx(0, abs=1e-9) and abs(x["rz"]) == pytest.approx(2e4 * 1e-5 * 10 / 0.4)


def test_fuerzas_abstenciones():
    base = dict(nodos=[(0, 0), (6, 0)], elementos=[EL(0, 1)], apoyos={0: FIJO, 1: ROD}, caso=dict(nombre="w", uniformes={0: 10}))
    with pytest.raises(ValueError, match="exactamente 1"):
        mf(**base, redundantes=[dict(nudo=1, gdl="uy"), dict(nudo=0, gdl="rz")])
    with pytest.raises(ValueError, match="no es una reacción"):
        mf(**base, redundantes=[dict(nudo=1, gdl="ux")])
    with pytest.raises(ValueError, match="inestable"):
        mf(**base, redundantes=[dict(nudo=0, gdl="ux")])
    with pytest.raises(ValueError, match="isostática"):
        mf(**{**base, "apoyos": {0: ART, 1: ROD}}, redundantes=[dict(nudo=1, gdl="uy")])
    largos = dict(nodos=[(k, 0) for k in range(5)], elementos=[EL(k, k + 1) for k in range(4)],
                  apoyos={k: FIJO for k in range(5)}, caso=dict(nombre="w", uniformes={0: 1}))
    with pytest.raises(ValueError, match="rigidez directa"):
        mf(**largos, redundantes=[dict(nudo=1, gdl="uy")])


def test_abstiene_si_el_trabajo_virtual_no_coincide_con_la_rigidez(monkeypatch):
    from src import energia
    original = energia._producto
    monkeypatch.setattr(energia, "_producto", lambda *a, **k: (original(*a, **k)[0] * 1.01, original(*a, **k)[1]))
    with pytest.raises(ValueError, match="Abstención"):
        tv(nodos=[(0, 0), (4, 0)], elementos=[EL(0, 1)], apoyos={0: FIJO},
           caso=dict(nombre="P", nodales={1: (0, -10, 0)}), objetivo=dict(nudo=1, gdl="uy"))
