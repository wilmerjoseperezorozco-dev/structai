"""Auditoría #933: nivel freático no finito (#698) y booleanos como magnitudes (#1021) en los tres puntos de entrada
del núcleo axial (NSR-10, SPT y mixto) y en el contrato HTTP. Referencia independiente del caso válido: σ'v a mano."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "contrato-motor"))

import pytest
from pydantic import ValidationError

from src.arena_spt import EstratoSPT, capacidad_spt
from src.axial import Estrato, Pilote, capacidad_individual
from src.contrato_api import SolicitudPilotes
from src.mixto import capacidad_mixta

NAN, INF = math.nan, math.inf
ARENA = dict(espesor_m=15.0, gamma_kn_m3=18.0, gamma_sat_kn_m3=20.0, comportamiento="drenado", c_kpa=0.0,
             phi_deg=32.0, k_lateral=1.0, qp_ult_kpa=3000.0)
SPT = dict(espesor_m=15.0, gamma_kn_m3=18.0, gamma_sat_kn_m3=20.0, n60=20.0, suelo="arena")
P = Pilote(seccion="circular", ancho_m=0.5, longitud_m=10.0, tipo="excavado")
PH = Pilote(seccion="circular", ancho_m=0.5, longitud_m=10.0, tipo="hincado")


def _nsr(nf, estrato=None, pilote=P):
    return capacidad_individual([estrato or Estrato(**ARENA)], pilote, nivel_freatico_m=nf, combinacion="cm_cv_normal")


def _qs_a_mano(nf):
    """Fuste H.4.7-2 con c' = 0: qs = p·⅔·K·tanφ'·∫σ'v dz, con σ'v lineal por tramos (γ' = γsat − 9.81)."""
    L, g, gp = 10.0, 18.0, 20.0 - 9.81
    if nf is None or nf >= L:
        integral = g * L ** 2 / 2
    else:
        s_nf = g * nf
        integral = g * nf ** 2 / 2 + s_nf * (L - nf) + gp * (L - nf) ** 2 / 2
    return math.pi * 0.5 * (2 / 3) * 1.0 * math.tan(math.radians(32.0)) * integral


@pytest.mark.parametrize("nf", [None, 0.0, 2.0, 15.0])
def test_nivel_freatico_valido_coincide_con_calculo_a_mano(nf):
    assert _nsr(nf)["qs_ult_kn"] == pytest.approx(_qs_a_mano(nf), rel=2e-3)


def test_nivel_freatico_cambia_el_resultado():
    """Control: si el agua no entrara al cálculo, los tres valores serían iguales."""
    seco, medio, sat = (_nsr(nf)["qs_ult_kn"] for nf in (None, 2.0, 0.0))
    assert sat < medio < seco


@pytest.mark.parametrize("nf", [NAN, INF, -INF, True, -1.0])
@pytest.mark.parametrize("entrada", ["nsr", "spt", "mixto"])
def test_nivel_freatico_invalido_se_rechaza_en_los_tres_nucleos(nf, entrada):
    with pytest.raises(ValueError, match="nivel freático"):
        if entrada == "nsr":
            _nsr(nf)
        elif entrada == "spt":
            capacidad_spt([EstratoSPT(**SPT)], PH, nivel_freatico_m=nf, combinacion="cm_cv_normal")
        else:
            capacidad_mixta([Estrato(**ARENA)], P, nivel_freatico_m=nf, combinacion="cm_cv_normal")


@pytest.mark.parametrize("campo", ["espesor_m", "gamma_kn_m3", "gamma_sat_kn_m3", "c_kpa", "phi_deg", "k_lateral",
                                   "qp_ult_kpa"])
@pytest.mark.parametrize("valor", [True, False])
def test_booleanos_en_estrato_nsr(campo, valor):
    with pytest.raises(ValueError):
        _nsr(None, Estrato(**{**ARENA, campo: valor}))


@pytest.mark.parametrize("valor", [True, False])
def test_booleano_en_su(valor):
    arcilla = dict(espesor_m=15.0, gamma_kn_m3=18.0, comportamiento="no_drenado", su_kpa=valor)
    with pytest.raises(ValueError):
        _nsr(None, Estrato(**arcilla))


@pytest.mark.parametrize("campo", ["espesor_m", "gamma_kn_m3", "gamma_sat_kn_m3", "n60"])
@pytest.mark.parametrize("valor", [True, False])
def test_booleanos_en_estrato_spt(campo, valor):
    with pytest.raises(ValueError):
        capacidad_spt([EstratoSPT(**{**SPT, campo: valor})], PH, nivel_freatico_m=None, combinacion="cm_cv_normal")


@pytest.mark.parametrize("campo", ["ancho_m", "longitud_m"])
@pytest.mark.parametrize("valor", [True, False, NAN, INF])
@pytest.mark.parametrize("entrada", ["nsr", "spt", "mixto"])
def test_dimensiones_del_pilote_invalidas(campo, valor, entrada):
    kw = dict(seccion="circular", ancho_m=0.5, longitud_m=10.0, tipo="hincado")
    pil = Pilote(**{**kw, campo: valor})
    with pytest.raises(ValueError):
        if entrada == "nsr":
            _nsr(None, pilote=pil)
        elif entrada == "spt":
            capacidad_spt([EstratoSPT(**SPT)], pil, nivel_freatico_m=None, combinacion="cm_cv_normal")
        else:
            capacidad_mixta([Estrato(**ARENA)], pil, nivel_freatico_m=None, combinacion="cm_cv_normal")


def _solicitud(**cambios):
    base = {"estratos": [{**ARENA}], "nivel_freatico_m": 2.0, "seccion": "circular", "ancho_m": 0.5,
            "longitud_m": 10.0, "tipo": "excavado", "filas": 1, "columnas": 1, "separacion_m": None,
            "combinacion": "cm_cv_normal", "eficiencia_grupo": "converse_labarre", "reaccion_vertical_kn": 300.0}
    base.update(cambios)
    return base


def test_contrato_valido_sigue_pasando():
    campos = set(SolicitudPilotes.model_fields)
    SolicitudPilotes.model_validate({k: v for k, v in _solicitud().items() if k in campos})


@pytest.mark.parametrize("cambio", [{"nivel_freatico_m": INF}, {"nivel_freatico_m": NAN}, {"nivel_freatico_m": True},
                                    {"ancho_m": True}, {"longitud_m": INF}, {"filas": True},
                                    {"reaccion_vertical_kn": INF}])
def test_contrato_rechaza_no_finitos_y_booleanos(cambio):
    campos = set(SolicitudPilotes.model_fields)
    with pytest.raises(ValidationError):
        SolicitudPilotes.model_validate({k: v for k, v in _solicitud(**cambio).items() if k in campos})


@pytest.mark.parametrize("campo", ["gamma_kn_m3", "phi_deg", "espesor_m"])
def test_contrato_rechaza_booleano_en_estrato(campo):
    campos = set(SolicitudPilotes.model_fields)
    s = _solicitud(estratos=[{**ARENA, campo: True}])
    with pytest.raises(ValidationError):
        SolicitudPilotes.model_validate({k: v for k, v in s.items() if k in campos})
