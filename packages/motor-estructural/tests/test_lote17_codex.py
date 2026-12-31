"""Lote 17 (#418, #726): nudo sin acero declarado y separaciones con el ID de su marca."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.nudo_c217 import EntradaNudo, verificar_nudo  # noqa: E402
from src.vision_engine import InfracortexVisionSensor  # noqa: E402

KW = dict(fc=28, fy=420, fyt=420, hc=500, bc=500, bw=300, h_viga=500, as_neg_izq=600, as_pos_izq=600)


@pytest.mark.parametrize("k", [dict(as_neg_izq=0), dict(as_neg_izq=0, as_pos_izq=0), dict(as_neg_der=600), dict(as_pos_der=600)])
def test_nudo_sin_el_acero_de_una_viga(k):
    with pytest.raises(ValueError, match="as_"):
        verificar_nudo(EntradaNudo(**{**KW, **k}))


def test_nudo_exterior_e_interior_siguen_valiendo():
    ext, inte = verificar_nudo(EntradaNudo(**KW)), verificar_nudo(EntradaNudo(**KW, as_neg_der=600, as_pos_der=600))
    assert inte["Vu_nudo_kN"] > ext["Vu_nudo_kN"] > 0


def test_las_separaciones_llevan_el_id_de_la_marca():
    s = InfracortexVisionSensor(s_max_diseno_mm=75.0, escala_mm_por_px=1.0)
    r = s.calcular_separaciones(s.detecciones_manuales([150, 10, 80], 300) if hasattr(s, "detecciones_manuales") else
                                s.analizar(__import__("numpy").zeros((300, 300, 3), dtype="uint8"), [150, 10, 80])[0])
    assert [x.par for x in r] == ["E1–E2", "E2–E0"]
