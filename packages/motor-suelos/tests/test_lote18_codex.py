"""Lote 18 (#1243: c′ = 0 declarado contra ensayos que lo contradicen)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from motor_suelos.contrato_api import envolvente_contrato  # noqa: E402
from motor_suelos.trayectorias import EnsayoFalla, SolicitudEnvolvente  # noqa: E402


def _r(c, phi=30, declarada=True):
    import math
    k = math.tan(math.radians(45 + phi / 2)) ** 2
    return envolvente_contrato(SolicitudEnvolvente(cohesion_nula_declarada=declarada, fuente_datos="caso", ensayos=tuple(
        EnsayoFalla(sigma3_efectivo_kn_m2=s, sigma1_efectivo_kn_m2=s * k + 2 * c * math.sqrt(k), identificador=f"T{s}") for s in (50, 100, 200))))


def test_avisa_con_el_ajuste_libre_al_lado():
    a = [x for x in _r(40).advertencias if "no encajan" in x]
    assert len(a) == 1 and "c′ = 40 kPa" in a[0] and "30.0°" in a[0]


@pytest.mark.parametrize("c,declarada", [(0, True), (1, True), (40, False)])
def test_sin_contradiccion_no_avisa(c, declarada):
    assert not any("no encajan" in x for x in _r(c, declarada=declarada).advertencias)
