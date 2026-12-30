"""#1669: la columna se revisaba solo alrededor del eje x, aunque se pandeara antes por el otro lado."""
import math
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.engine import MotorDeformacion  # noqa: E402
from src.geometry import seccion_rectangular  # noqa: E402
from src.models import CargaAplicada, CondicionApoyo, ElementoEstructural, Material, TipoCarga, TipoElemento  # noqa: E402

E, FY = 200e9, 250e6


def _columna(b=0.1, h=0.4, L=10.0, **k):
    return ElementoEstructural(id="C", tipo_elemento=TipoElemento.COLUMNA, material=Material("Acero", E=E, fy=FY), seccion=seccion_rectangular(b, h), longitud=L,
                               condicion_apoyo=CondicionApoyo.SIMPLE, **k)


def _pcr(e, p=1000.0, m=0.0, mc=False):
    return MotorDeformacion().analizar_columna(e, CargaAplicada(tipo=TipoCarga.PUNTUAL, magnitud=p * 1e3), m, run_montecarlo=mc)


def test_el_caso_del_issue_ya_no_cumple():
    r = _pcr(_columna())
    assert r.carga_critica_pandeo == pytest.approx(math.pi ** 2 * E * (0.4 * 0.1 ** 3 / 12) / 100, rel=1e-9)      # 658 kN
    assert r.factor_seguridad < 1 and r.cumple_esfuerzo is False and any("eje y" in n for n in r.notas)


def test_girar_la_seccion_no_cambia_la_carga_critica():
    assert _pcr(_columna(0.1, 0.4)).carga_critica_pandeo == pytest.approx(_pcr(_columna(0.4, 0.1)).carga_critica_pandeo)


def test_cuadrada_queda_igual_y_sin_nota_de_ejes():
    r = _pcr(_columna(0.2, 0.2, 3.0))
    assert not any("Gobierna" in n for n in r.notas)


def test_con_apoyo_lateral_declarado_vuelve_a_mandar_el_eje_fuerte():
    r = _pcr(_columna(longitud_pandeo_y=2.0))
    assert r.carga_critica_pandeo > 7e6 and r.cumple_esfuerzo is True and any("eje x" in n for n in r.notas)


def test_carga_entre_las_dos_criticas_es_inestable_y_el_momento_se_amplifica_con_su_eje():
    assert _pcr(_columna(), p=700).cumple_esfuerzo is False and _pcr(_columna(), p=600).cumple_esfuerzo is True
    r = _pcr(_columna(), p=600, m=10e3)
    pcr_x = _pcr(_columna(longitud_pandeo_y=0.5)).carga_critica_pandeo
    assert r.esfuerzo_flexion_max == pytest.approx(600e3 / 0.04 + 10e3 / (1 - 600e3 / pcr_x) / (0.1 * 0.4 ** 2 / 6), rel=1e-6)


def test_seccion_sin_simetria_usa_la_inercia_principal_menor():
    e = _columna()
    s = replace(e.seccion, Ix=2e-5, Iy=2e-5, Ixy=1e-5)
    assert _pcr(replace(e, seccion=s), p=10).carga_critica_pandeo == pytest.approx(math.pi ** 2 * E * 1e-5 / 100, rel=1e-9)


@pytest.mark.parametrize("k", [{"longitud_pandeo_y": 0.0}, {"k_pandeo_y": -1.0}, {"longitud_pandeo_y": math.nan}])
def test_apoyo_lateral_invalido_se_rechaza(k):
    with pytest.raises(ValueError):
        _pcr(_columna(**k))


def test_la_incertidumbre_usa_el_eje_que_gobierna():
    r = _pcr(_columna(), p=100, mc=True)
    assert r.deflexion_mean == pytest.approx(r.carga_critica_pandeo, rel=0.05)
