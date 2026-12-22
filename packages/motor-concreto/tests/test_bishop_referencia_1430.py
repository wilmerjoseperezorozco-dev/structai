"""El FS de Bishop contra los números de estabilidad de Taylor y contra una implementación independiente (#1430, regla R21)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from referencia_bishop import fs_minimo  # noqa: E402
from src.excavacion_estabilidad import SueloExc, factor_seguridad_talud, perfil_talud  # noqa: E402

H = 10.0


@pytest.mark.parametrize("angulo, m", [(90, 0.261), (75, 0.219), (60, 0.191)])
def test_arcilla_no_drenada_reproduce_el_numero_de_taylor(angulo, m):
    """φ = 0, círculo por el pie: con c = m·γ·H el FS es 1 (m con tres decimales: ±0,3 %)."""
    fs = factor_seguridad_talud(perfil_talud(H, angulo), SueloExc(gamma=18.0, c_kpa=m * 18 * H, phi_deg=0.0), grieta_traccion=False).fs
    assert fs == pytest.approx(1.0, abs=0.005)


@pytest.mark.parametrize("angulo, phi, m", [(90, 10, 0.218), (90, 25, 0.166), (75, 15, 0.152), (75, 25, 0.117), (60, 10, 0.138), (60, 25, 0.079),
                                            (45, 5, 0.136), (45, 25, 0.044)])
def test_con_friccion_no_supera_a_taylor(angulo, phi, m):
    """Taylor usa el círculo de fricción; Bishop queda igual o por debajo (hasta 9 % en el corte vertical), nunca por encima."""
    fs = factor_seguridad_talud(perfil_talud(H, angulo), SueloExc(gamma=18.0, c_kpa=m * 18 * H, phi_deg=phi), grieta_traccion=False).fs
    assert 0.90 <= fs <= 1.005


@pytest.mark.parametrize("h, angulo, c, phi, agua, q, kh, berma", [
    (20, 45, 7.2, 40, 0.8, 0, 0.0, False),        # cuña mojada al pie: arco con sus dos puntos en la cara
    (12, 30, 4.32, 30, 0.3, 20, 0.1, False),
    (12, 90, 64.8, 30, None, 0, 0.2, False),      # sale por el pie con el centro delante del corte
    (6, 90, 10.8, 10, None, 0, 0.0, True),
    (20, 60, 36.0, 30, 0.8, 0, 0.2, True),
    (3, 90, 16.2, 0, 0.8, 20, 0.1, False),
])
def test_contra_la_implementacion_independiente(h, angulo, c, phi, agua, q, kh, berma):
    suelo = SueloExc(gamma=18.0, c_kpa=c, phi_deg=phi, gamma_sat=20.0)
    p = perfil_talud(h, angulo, ((h / 2, 0.3 * h),) if berma else ())
    fs = factor_seguridad_talud(p, suelo, prof_freatico=None if agua is None else agua * h, sobrecarga_kpa=q, kh=kh, grieta_traccion=False).fs
    franja = (p.x_cresta, p.x_cresta + 5 * h) if q else (0.0, 0.0)
    ref = fs_minimo(p, suelo, h, None if agua is None else h - agua * h, q, franja, kh)
    assert 0.98 <= fs / ref <= 1.003           # puede ser algo menor (busca arcos más cortos), no mayor


def test_un_estrato_mas_profundo_que_gobernaria_se_senala():
    """φ = 0 con sismo a 86°: gobierna el pie, pero un círculo bajo la cota supuesta de 1,2·H da menos. Declarar el estrato firme lo resuelve."""
    suelo, p = SueloExc(gamma=18.0, c_kpa=30.0, phi_deg=0.0), perfil_talud(6.0, 85.6)
    supuesto = factor_seguridad_talud(p, suelo, kh=0.12, grieta_traccion=False)
    profundo = factor_seguridad_talud(p, suelo, kh=0.12, grieta_traccion=False, prof_estrato_firme=18.0)
    assert supuesto.en_borde_dominio and profundo.fs < supuesto.fs
    assert not factor_seguridad_talud(p, suelo, kh=0.12, grieta_traccion=False, prof_estrato_firme=7.2).en_borde_dominio
