"""E3 (#642): la regla general de R_piso y el modelo irregular reproducen el caso regular."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validacion"))
import he5b_muros_607 as hm  # noqa: E402
import he5b2_muros_607 as h2  # noqa: E402
import teoria_e3_irregular as e3  # noqa: E402
import teoria_e_rigidez as te  # noqa: E402


@pytest.mark.parametrize("disp", ["extremos", "nucleo", "extremos_centro"])
@pytest.mark.parametrize("d", ["x", "y"])
@pytest.mark.parametrize("ny", [4, 5])
def test_regla_general_frente_a_la_congelada(disp, d, ny):
    # Coinciden salvo en los dos casos de la fe de erratas: núcleo con ny impar y extremos_centro con ny par (carga X).
    L = 6.0
    muros = hm.muros_de(disp, [L * i for i in range(4)], [L * j for j in range(ny + 1)])
    g = e3.r_piso_general(muros, d, 6, L, ny, 0.10, 0.5, 0.20)
    c = te.r_piso(disp, d, 6, L, ny, 0.10, 0.5)
    errata = d == "x" and ((disp == "nucleo" and ny % 2) or (disp == "extremos_centro" and ny % 2 == 0))
    assert (g != pytest.approx(c)) if errata else (g == pytest.approx(c))


def test_apoyos_del_nucleo_en_la_posicion_real():
    # ny = 5, L = 6: hm.muros_de pone los muros X del núcleo en y = 12 y 18 (vano central j = 2), luz 30 m.
    muros = hm.muros_de("nucleo", [6.0 * i for i in range(4)], [6.0 * j for j in range(6)])
    assert sorted({a[1] for d, a, b in muros if d == "x"}) == [12.0, 18.0]


@pytest.mark.parametrize("sistema", ["muros", "portico_muros"])
@pytest.mark.parametrize("disp", ["extremos", "nucleo"])
def test_modelo_irregular_rectangular_igual_a_he5b2(sistema, disp):
    gp = hm._geopot()
    a = e3.evaluar(gp, sistema, "rectangular", disp, False, 3, 5.0, 4, 0.08)
    b = h2.evaluar(gp, sistema, disp, 3, 5.0, 4, 0.08, 0.5)
    for k in ("error_V_x", "error_deriva_x", "error_V_y", "error_deriva_y", "razon_A3672a_x", "razon_A3672a_y"):
        assert a[k] == pytest.approx(b[k], rel=1e-6, abs=1e-9)


def test_planta_L_y_abertura():
    assert len(e3.vanos("L", 4)) == 3 * 4 - 2
    assert len(e3.vanos("L", 6)) == 3 * 6 - 3
    assert e3.vano_abierto("nucleo", 6) == (1, 2)          # hueco del ascensor dentro del núcleo
    m = e3.modelo_irr("muros", "L", "nucleo_excentrico", True, 3, 5.0, 4, 0.08, False)
    assert len(m[0].membranas) == 3 * (3 * 4 - 2 - 1)        # 3 pisos × (vanos de la L − hueco)
