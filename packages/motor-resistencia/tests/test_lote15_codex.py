"""Lote 15 (#1239): módulo elástico, holgura del ensayo, cortante de recipientes y signo de la torsión."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.contrato_api import combinada_contrato, material_contrato, recipiente_contrato  # noqa: E402
from src.schemas import SolicitudMaterial, SolicitudRecipiente  # noqa: E402
from src.schemas_f3 import SolicitudCombinada  # noqa: E402

BASE = [(0, 0), (0.0005, 100), (0.001, 200), (0.002, 250), (0.01, 250)]


def _mat(p):
    return material_contrato(SolicitudMaterial(puntos=[dict(deformacion=e, esfuerzo_mpa=s) for e, s in p])).valor


@pytest.mark.parametrize("fu", [260, 300, 500, 900])
def test_la_cola_de_la_curva_no_cambia_el_modulo(fu):
    v = _mat(BASE + [(0.05, fu)])
    assert v.e_mpa == pytest.approx(200000, rel=0.01) and v.fy_mpa == pytest.approx(250, rel=0.01)


def test_un_comienzo_sin_carga_se_abstiene():
    with pytest.raises(ValueError, match="holgura"):
        _mat([(0, 0), (0.001, 0), (0.01, 100), (0.02, 90)])


@pytest.mark.parametrize("forma,lame", [("cilindrico", 2 * 550 ** 2 / (550 ** 2 - 500 ** 2)), ("esferico", 1.5 * 550 ** 3 / (550 ** 3 - 500 ** 3))])
def test_el_mayor_cortante_esta_en_la_cara_interior(forma, lame):
    v = recipiente_contrato(SolicitudRecipiente(forma=forma, presion_mpa=2, radio_interior_mm=500, espesor_mm=50)).valor
    assert v.tau_max_cara_interior_mpa == pytest.approx(lame) and v.tau_max_cara_interior_mpa > v.tau_max_absoluto_mpa


def _comb(t):
    return combinada_contrato(SolicitudCombinada(seccion=dict(tipo="circular_maciza", d_mm=100), x_mm=25, y_mm=0, n_kn=0, mx_knm=0, my_knm=0,
                                                 t_knm=t, vx_kn=0, vy_kn=0)).valor


def test_la_magnitud_de_torsion_no_lleva_signo():
    a, b = _comb(10), _comb(-10)
    assert a.tau_torsion_mpa == b.tau_torsion_mpa == pytest.approx(25.46479, rel=1e-5) and a.tau_zy_mpa == -b.tau_zy_mpa != 0
