"""NaN, infinitos y booleanos en las funciones de B.6 (#725, #1001): cp_muros(NaN) devolvía −0,2, un valor creíble."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import b6  # noqa: E402

MALOS = [float("nan"), float("inf"), float("-inf"), True]
BASE = {
    b6.kz: dict(z_m=10.0, exposicion="B"), b6.qz: dict(v_m_s=30.0, kz_=0.9), b6.gcpf: dict(zona="1", theta_deg=10.0),
    b6.gcp_cubierta: dict(zona="1", area_m2=2.0, theta_deg=10.0), b6.gcp_muro: dict(zona="4", area_m2=2.0, theta_deg=20.0),
    b6.cp_muros: dict(L_sobre_B=1.5), b6.presiones_netas: dict(q=500.0, gcp=-0.8, gcpi=0.18),
    b6.importancia: dict(grupo="II", v_m_s=30.0, propensa_huracanes=False),
    b6.levantamiento_cubierta: dict(q_h=500.0, theta_deg=15.0, luz_m=6.0, alero_m=0.5, carga_muerta_pa=300.0),
    b6.factor_rafaga: dict(h=40.0, B=20.0, L=20.0, exposicion="B", v_m_s=30.0, n1_hz=0.5, amortiguamiento=0.02),
    b6.cp_cubierta_general: dict(dist_m=3.0, h=10.0, L=20.0),
}
CASOS = [(f, k) for f, kw in BASE.items() for k, v in kw.items() if isinstance(v, float)]


@pytest.mark.parametrize("f, campo", CASOS, ids=lambda x: getattr(x, "__name__", x))
@pytest.mark.parametrize("malo", MALOS)
def test_cada_magnitud_exige_un_numero_finito(f, campo, malo):
    f(**BASE[f])
    with pytest.raises(ValueError, match="finito"):
        f(**{**BASE[f], campo: malo})


@pytest.mark.parametrize("alturas", [[], [3.0, 0.0], [3.0, float("nan")], [True, 3.0], [-3.0, 9.0]])
def test_fuerzas_por_nivel_revisa_cada_piso(alturas):
    with pytest.raises(ValueError):
        b6.fuerzas_por_nivel(30.0, "B", alturas, 20.0, 20.0)


def test_una_frecuencia_no_positiva_no_es_una_estructura_flexible():
    with pytest.raises(ValueError, match="n1"):
        b6.factor_rafaga(40.0, 20.0, 20.0, "B", 30.0, n1_hz=0.0)
