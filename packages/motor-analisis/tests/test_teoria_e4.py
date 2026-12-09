"""E4 (#642): todas las disposiciones de E4 tienen al menos dos líneas de muros por dirección y la malla es nueva."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "validacion"))
import teoria_e3_irregular as e3  # noqa: E402
import teoria_e4_dos_lineas as e4  # noqa: E402


@pytest.mark.parametrize("disp", e4.DISPOSICIONES)
@pytest.mark.parametrize("ny", e4.MALLA["NY"])
@pytest.mark.parametrize("d", ["x", "y"])
def test_dos_lineas_por_direccion(disp, ny, d):
    assert e4.lineas(e4.muros_e4(disp, 6.0, ny), d) >= 2


def test_asimetrico_de_e3_tiene_una_sola_linea():
    assert e4.lineas(e4._muros_e3("asimetrico", 6.0, 5), "x") == 1


def test_malla_nueva_sin_repetir_e3():
    for k in ("N", "L", "NY", "t"):
        assert not set(e4.MALLA[k]) & set(e3.MALLA[k])


def test_extremos_desplazados_en_planta_L():
    # Los muros quedan sobre bordes con losa: el modelo semirrígido se construye sin error.
    m = e3.modelo_irr("muros", "L", "extremos_desplazados", True, 3, 6.0, 5, 0.08, False)
    assert len(m[0].membranas) == 3 * (3 * 5 - 2 - 1)
