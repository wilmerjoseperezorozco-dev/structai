"""Lote 18 (#1241: pico entre puntos de salida, carga entre pasos y espectro con TC mayor que TL)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import math  # noqa: E402

from pydantic import ValidationError  # noqa: E402

from src.schemas_f2 import EspectroNSR10  # noqa: E402
from tests import test_dinamica_f1 as f1  # noqa: E402
from tests.test_dinamica_f2 import TN, integ  # noqa: E402


def test_el_espectro_exige_tc_antes_de_tl():
    with pytest.raises(ValidationError, match="después de TL"):
        EspectroNSR10(aa=0.05, av=0.40, fa=1.0, fv=2.4, coef_importancia=1.0)
    assert EspectroNSR10(aa=0.10, av=0.50, fa=1.0, fv=2.0, coef_importancia=1.0)          # Av = 5·Aa·Fa: TC = TL


def _pulso(dt):
    carga = [dict(t_s=0, p_n=0), dict(t_s=0.04, p_n=0), dict(t_s=0.05, p_n=1000), dict(t_s=0.06, p_n=0), dict(t_s=1, p_n=0)]
    return integ(metodo="newmark_promedio", paso_s=dt, duracion_s=0.6, excitacion="fuerza", carga_tabulada=carga)


def test_un_pulso_entre_dos_pasos_no_desaparece():
    with pytest.raises(ValueError, match="resolución de la carga"):
        _pulso(0.1)
    assert _pulso(0.01).desplazamiento_max_abs_m > 0
    assert TN > 0


def _impulso(puntos):
    return f1.gen(0, tipo="impulso", impulso_n_s=100, duracion_s=TN, puntos=puntos)


def test_el_maximo_no_depende_de_los_puntos_pedidos():
    pocos, muchos = _impulso(2), _impulso(401)
    assert pocos.desplazamiento_max_abs_m == pytest.approx(muchos.desplazamiento_max_abs_m, rel=2e-3)
    assert math.isfinite(pocos.tiempo_desplazamiento_max_s) and 0 < pocos.tiempo_desplazamiento_max_s
