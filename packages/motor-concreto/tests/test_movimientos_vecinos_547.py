"""#547 F4a: envolventes de asentamiento de la FHWA GEC 4 (Fig. 59). Criterios Z1 y Z3 de la enmienda F4 de #547."""
import numpy as np
import pytest

from src.movimientos_vecinos import AVISO, asentamiento, efecto_vecino

H = 8.0


@pytest.mark.parametrize("clase,puntos", [
    # (x/H, s/H) a mano desde la figura: I 0,3 % → 0 en 2H; II 0,3 % → 0 en 3H; III 1 % hasta 0,75H → 0 en 2H
    ("arena", [(0.0, 0.003), (1.0, 0.0015), (1.5, 0.00075), (2.0, 0.0), (2.5, 0.0)]),
    ("arcilla_firme", [(0.0, 0.003), (1.0, 0.002), (1.5, 0.0015), (3.0, 0.0), (4.0, 0.0)]),
    ("arcilla_blanda", [(0.0, 0.010), (0.5, 0.010), (0.75, 0.010), (1.375, 0.005), (1.75, 0.002), (2.0, 0.0)]),
])
def test_z1_perfil_a_mano(clase, puntos):
    for xr, sr in puntos:
        assert asentamiento(xr * H, H, clase) == pytest.approx(sr * H, rel=1e-9, abs=1e-15)


@pytest.mark.parametrize("clase,quiebres", [("arena", [2.0]), ("arcilla_firme", [3.0]), ("arcilla_blanda", [0.75, 2.0])])
def test_z1_continuidad_y_monotonia(clase, quiebres):
    for q in quiebres:
        e = 1e-9
        assert asentamiento((q - e) * H, H, clase) == pytest.approx(asentamiento((q + e) * H, H, clase), abs=1e-9)
    xs = np.linspace(0.0, 5.0 * H, 2001)
    s = asentamiento(xs, H, clase)
    assert np.all(np.diff(s) <= 1e-15) and s[-1] == 0.0


def test_escala_con_asentamiento_dado_conserva_la_forma():
    xs = np.linspace(0.0, 3.0 * H, 50)
    a = asentamiento(xs, H, "arcilla_firme")
    b = asentamiento(xs, H, "arcilla_firme", asentamiento_pared_m=0.012)
    assert np.allclose(b, a * 0.012 / (0.003 * H), rtol=1e-12)


@pytest.mark.parametrize("clase,d1,d2", [("arena", 2.0, 10.0), ("arcilla_firme", 0.0, 30.0), ("arcilla_blanda", 3.0, 12.0)])
def test_z3_pendiente_media_a_mano(clase, d1, d2):
    r = efecto_vecino(H, clase, d1, d2)
    s1, s2 = asentamiento(d1, H, clase), asentamiento(d2, H, clase)
    assert r.asentamiento_diferencial_m == pytest.approx(s1 - s2, rel=1e-9)
    assert r.pendiente_media == pytest.approx((s1 - s2) / (d2 - d1), rel=1e-9)
    assert r.asentamiento_maximo_m == pytest.approx(s1, rel=1e-12)


def test_fuera_de_zona_y_referencias():
    r = efecto_vecino(H, "arena", 20.0, 30.0)
    assert not r.en_zona and r.asentamiento_maximo_m == 0.0 and r.alcance_m == pytest.approx(16.0)
    assert r.referencia_lateral_m == pytest.approx((0.016, 0.04)) and r.referencia_asentamiento_m == pytest.approx((0.012, 0.04))
    b = efecto_vecino(H, "arcilla_blanda", 1.0, 5.0)
    assert b.referencia_lateral_m is None and any("fondo" in a for a in b.advertencias)


def test_advertencias_de_fondo_y_de_valor_dado():
    r = efecto_vecino(H, "arcilla_firme", 1.0, 6.0, fs_fondo=1.2, fs_fondo_requerido=1.4, asentamiento_pared_m=0.05)
    assert len(r.advertencias) == 2
    assert efecto_vecino(H, "arcilla_firme", 1.0, 6.0, fs_fondo=1.6, fs_fondo_requerido=1.4).advertencias == ()


def test_aviso_orienta_y_no_garantiza():
    r = efecto_vecino(H, "arena", 1.0, 4.0)
    assert r.aviso == AVISO and "monitoreo" in AVISO and "segur" not in AVISO.lower()


@pytest.mark.parametrize("args", [(0.0, "arena", 1.0, 2.0), (H, "roca", 1.0, 2.0), (H, "arena", 3.0, 2.0), (H, "arena", -1.0, 2.0)])
def test_entradas_invalidas(args):
    with pytest.raises(ValueError):
        efecto_vecino(*args)
