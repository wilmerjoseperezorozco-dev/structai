"""#1053: el núcleo de estabilidad de excavaciones rechaza NaN, ±inf y booleanos antes de buscar la superficie de falla.

Sin esta guarda, `sobrecarga_kpa=nan` o `kh=nan` pasaban las comparaciones `< 0` (falsas con NaN) y luego `_fs_circulo` los
omitía por `q > 0`/`kh > 0`, devolviendo un FS como si la acción no existiera.
"""
import math

import pytest

from src.excavacion_estabilidad import (SueloExc, altura_critica_bishop, angulo_maximo_con_fs, decidir_talud_o_contencion,
                                        factor_seguridad_talud, kh_construccion, perfil_talud, reducir_cohesion)

NAN, INF = float("nan"), float("inf")
NO_FINITOS = [NAN, INF, -INF, True, False]
SUELO = SueloExc(gamma=18.0, c_kpa=15.0, phi_deg=25.0)
PERFIL = perfil_talud(4.0, 60.0)


@pytest.mark.parametrize("v", NO_FINITOS)
@pytest.mark.parametrize("campo", ["gamma", "c_kpa", "phi_deg", "gamma_sat"])
def test_suelo_rechaza_no_finitos(campo, v):
    kw = dict(gamma=18.0, c_kpa=15.0, phi_deg=25.0, gamma_sat=20.0)
    kw[campo] = v
    with pytest.raises(ValueError, match=campo):
        SueloExc(**kw)


@pytest.mark.parametrize("v", NO_FINITOS)
def test_perfil_rechaza_no_finitos(v):
    with pytest.raises(ValueError, match="altura"):
        perfil_talud(v, 60.0)
    with pytest.raises(ValueError, match="angulo_deg"):
        perfil_talud(4.0, v)
    with pytest.raises(ValueError, match="bermas"):
        perfil_talud(4.0, 60.0, ((v, 1.0),))
    with pytest.raises(ValueError, match="bermas"):
        perfil_talud(4.0, 60.0, ((2.0, v),))


@pytest.mark.parametrize("v", NO_FINITOS)
@pytest.mark.parametrize("campo", ["sobrecarga_kpa", "kh", "prof_freatico", "prof_estrato_firme"])
def test_fs_talud_rechaza_no_finitos_antes_de_buscar(campo, v):
    with pytest.raises(ValueError, match=campo):
        factor_seguridad_talud(PERFIL, SUELO, **{campo: v})


def test_nan_en_sobrecarga_o_kh_no_se_toma_como_cero():
    base = factor_seguridad_talud(PERFIL, SUELO).fs
    assert math.isfinite(base)
    for campo in ("sobrecarga_kpa", "kh"):
        with pytest.raises(ValueError, match="finito"):
            factor_seguridad_talud(PERFIL, SUELO, **{campo: NAN})


@pytest.mark.parametrize("franja", [(NAN, 5.0), (0.0, INF), (5.0, 1.0)])
def test_franja_de_sobrecarga_invalida(franja):
    with pytest.raises(ValueError, match="sobrecarga_x"):
        factor_seguridad_talud(PERFIL, SUELO, sobrecarga_kpa=10.0, sobrecarga_x=franja)


@pytest.mark.parametrize("v", NO_FINITOS)
def test_funciones_derivadas_rechazan_no_finitos(v):
    with pytest.raises(ValueError):
        reducir_cohesion(SUELO, v)
    with pytest.raises(ValueError):
        kh_construccion(v)
    with pytest.raises(ValueError):
        altura_critica_bishop(SUELO, h_max=v)
    with pytest.raises(ValueError):
        angulo_maximo_con_fs(4.0, SUELO, v)
    with pytest.raises(ValueError):
        angulo_maximo_con_fs(v, SUELO, 1.25)
    with pytest.raises(ValueError):
        decidir_talud_o_contencion(4.0, SUELO, v)


def test_kh_nan_en_selector_no_pasa_como_estatico():
    # Antes: con sismo=False, `nan > 0` es falso y el selector seguía como análisis estático.
    with pytest.raises(ValueError, match="kh"):
        decidir_talud_o_contencion(4.0, SUELO, 10.0, kh=NAN)


def test_fronteras_finitas_siguen_validas():
    assert factor_seguridad_talud(PERFIL, SUELO, sobrecarga_kpa=0.0, kh=0.0, prof_freatico=0.0).fs > 0
    assert kh_construccion(0.0) == 0.0
    assert reducir_cohesion(SUELO, 0.0).c_kpa == SUELO.c_kpa
    with pytest.raises(ValueError):
        kh_construccion(-0.1)
