"""Lote 18 (#547, #113): orden de los niveles, primera etapa vacía, sobrecarga ignorada e insumos sin indexar."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.contrato_contencion import SolicitudPantallaMultinivel, pantalla_multinivel_contrato  # noqa: E402

ARENA = dict(altura_m=6, envolvente=dict(tipo="arena"), estratos=[dict(c_kpa=0, espesor_m=20, gamma_kn_m3=18, phi_deg=30)], niveles_apoyo_m=[1.5, 4.0])
ARCILLA = dict(altura_m=8, estratos=[dict(c_kpa=20, espesor_m=20, gamma_kn_m3=17, phi_deg=0)], niveles_apoyo_m=[1, 4])
ETAPAS = dict(factor_longitud=1.0, factorizar="kp", fs_pasivo=1.0, sobreexcavacion_m=0.5)


def test_los_niveles_van_del_mas_alto_al_mas_profundo():
    assert SolicitudPantallaMultinivel(**ARENA)
    with pytest.raises(ValueError, match="del más alto al más profundo"):
        SolicitudPantallaMultinivel(**{**ARENA, "niveles_apoyo_m": [4.0, 1.5]})


def test_apoyo_en_la_superficie_sin_sobreexcavacion():
    base = {**ARENA, "niveles_apoyo_m": [0, 3.0]}
    with pytest.raises(ValueError, match="no excava nada"):
        SolicitudPantallaMultinivel(**base, etapas={**ETAPAS, "sobreexcavacion_m": 0})
    assert SolicitudPantallaMultinivel(**base, etapas=ETAPAS) and SolicitudPantallaMultinivel(**base)


@pytest.mark.parametrize("env", [dict(tipo="arcilla_firme", coef=0.3), dict(tipo="arcilla_blanda_gec4", su_base_kpa=20, d_falla_m=2)])
def test_la_sobrecarga_no_se_ignora_en_silencio(env):
    assert pantalla_multinivel_contrato(SolicitudPantallaMultinivel(**ARCILLA, envolvente=env)).valor
    with pytest.raises(ValueError, match="no incluye la sobrecarga"):
        pantalla_multinivel_contrato(SolicitudPantallaMultinivel(**ARCILLA, envolvente=env, sobrecarga_kpa=10))


def test_peck_si_la_incluye():
    f = [pantalla_multinivel_contrato(SolicitudPantallaMultinivel(**ARCILLA, envolvente=dict(tipo="arcilla_blanda", m=1.0), sobrecarga_kpa=q)).valor
         for q in (0, 10)]
    assert f[1].envolvente.p_max_kpa == pytest.approx(f[0].envolvente.p_max_kpa + 10)
