"""#559 C-02 (lote 2b, Codex/Astra): pandeo torsional del perfil I de simetría doble, F.2.5.4 de la NSR-10.

Perfil I 300×200, tf = 15, tw = 10 mm, Fy = 350 MPa, E = 200 000 MPa, G = 77 200 MPa (F.2.5.4, pág. F-49).
Valores a mano (placas delgadas, sin filetes):
  A  = 2·200·15 + 270·10                    = 8 700 mm²
  Ix = (200·300³ − 190·270³)/12             = 138 352 500 mm⁴
  Iy = 2·15·200³/12 + 270·10³/12            = 20 022 500 mm⁴
  J  = (2·200·15³ + 270·10³)/3              = 540 000 mm⁴
  Cw = Iy·h0²/4, h0 = 300 − 15 = 285        = 406 581 890 625 mm⁶
Con Kz·Lz = 6 000 mm (F.2.5.4-4, pág. F-48):
  Fe = (π²·200 000·Cw/6 000² + 77 200·J)/(Ix + Iy) = 403,99 MPa ≥ 0,44·Fy ⇒ Fcr = 0,658^(350/403,99)·350 = 243,55 MPa
  Pn = 243,55·8 700 = 2 118,87 kN; φPn = 0,9·Pn = 1 906,98 kN.
Por flexión con K·L = 2 000 mm: r = √(Iy/A) = 47,97 mm, Fe = 1 135,7 MPa, Pn = 2 676,5 kN ⇒ gobierna la torsión.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import familias as f
from src import secciones as s

ESB = {"aleta": 200 / 30, "alma": 270 / 10}


def test_propiedades_torsionales_a_mano():
    p = s.perfil_i(300, 200, 15, 10)
    assert p.area == 8_700
    assert p.i_max == pytest.approx(138_352_500)
    assert p.i_min == pytest.approx(20_022_500)
    assert p.j == pytest.approx(540_000)
    assert p.cw == pytest.approx(406_581_890_625)


def test_torsion_gobierna_cuando_lz_supera_la_longitud_de_flexion():
    r = f.acero_laminado(s.perfil_i(300, 200, 15, 10), "perfil_i", ESB, 350, 1.0, 2000, kz_lz_mm=6000)
    assert r.nominal_kN == pytest.approx(2_118.87, abs=0.01)
    assert r.capacidad_kN == pytest.approx(1_906.98, abs=0.01)
    assert "F.2.5.4" in r.numerales
    assert any("Gobierna torsión" in x for x in r.supuestos)


def test_flexion_gobierna_con_lz_igual_a_l():
    """K·L = Kz·Lz = 4 000 mm: Fe flexión = 283,93 MPa < Fe torsión = 579,94 MPa ⇒ gobierna la flexión (Pn sin cambio)."""
    r = f.acero_laminado(s.perfil_i(300, 200, 15, 10), "perfil_i", ESB, 350, 1.0, 4000, kz_lz_mm=4000)
    fcr = 0.658 ** (350 / 283.92838) * 350
    assert r.nominal_kN == pytest.approx(fcr * 8_700 / 1e3, rel=1e-6)
    assert any("Gobierna flexión" in x for x in r.supuestos)


def test_perfil_i_sin_lz_se_rechaza():
    with pytest.raises(ValueError, match="Kz·Lz"):
        f.acero_laminado(s.perfil_i(300, 200, 15, 10), "perfil_i", ESB, 350, 1.0, 4000)


@pytest.mark.parametrize("lz", [0.0, -1.0, float("nan"), float("inf")])
def test_lz_no_valido_se_rechaza(lz):
    with pytest.raises(ValueError):
        f.acero_laminado(s.perfil_i(300, 200, 15, 10), "perfil_i", ESB, 350, 1.0, 4000, kz_lz_mm=lz)


def test_tubos_no_piden_lz():
    """Tabla F.2.5.1-1 (pág. F-46): los tubos solo tienen pandeo por flexión."""
    r = f.acero_laminado(s.tubo_circular(300, 8), "tubo_circular", {"D/t": 300 / 8}, 350, 1.0, 4000)
    assert "F.2.5.4" not in r.numerales
