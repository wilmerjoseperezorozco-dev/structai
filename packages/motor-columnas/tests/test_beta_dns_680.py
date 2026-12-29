"""#680 (βdns de la combinación que gobierna) y #768 (materiales inadmisibles no son «ninguna sección resiste»)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from src import optimo as op
from src.concreto import concreto


def test_carga_solo_permanente_tiene_solucion():
    o = op.optimo("concreto", "rectangular", 3.0, 1.0, 800.0, 0.0, op.Materiales())     # βdns = 1 exacto: antes daba None
    assert o is not None and o.demanda_kN == pytest.approx(1.4 * 800.0)


@pytest.mark.parametrize("d, l", [(900.0, 0.0), (900.0, 60.0), (900.0, 130.0), (500.0, 500.0)])
def test_la_seccion_elegida_resiste_las_dos_combinaciones(d, l):
    m = op.Materiales()
    o = op.optimo("concreto", "rectangular", 6.0, 1.0, d, l, m)
    lado = float(o.seccion.split()[1].split("×")[0])
    n, dia = o.seccion.split(", ")[1].split("#")
    pu = 1.2 * d + 1.6 * l
    for p, b in ((1.4 * d, 1.0), (pu, 1.2 * d / pu)):
        r = concreto(lado, int(n) // 4 + 1, dia, m.fc, m.fy_barras, 1.0, 6000.0, b)
        assert r.capacidad_kN >= p - 1e-6


def test_material_inadmisible_se_dice():
    with pytest.raises(ValueError, match="admisible"):
        op.optimo("cfst", "tubo_circular", 3.0, 1.0, 500.0, 200.0, op.Materiales(fc=10.0))
