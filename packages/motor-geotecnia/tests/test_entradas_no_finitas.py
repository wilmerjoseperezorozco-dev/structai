"""Auditoría #933: q aplicada no finita (#1020), cv no finito y t90 (#694), booleanos en multicapa (#697).
Referencia independiente del caso finito: Tv(U = 90 %) = 0,848 (Terzaghi; tabla de Das, Principios de ingeniería de
cimentaciones), así que t90 = 0,848·Hdr²/cv."""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "contrato-motor"))

import pytest
from pydantic import ValidationError

from src.consolidacion import asentamiento_primario, factor_tiempo, grado_consolidacion, tiempo_para_grado
from src.contrato_api import EstratoArcilla, SolicitudMulticapa, SolicitudPortante
from src.multicapa import consolidacion_multicapa

NAN, INF = math.nan, math.inf
PORTANTE = dict(c_kpa=10.0, phi_deg=28.0, gamma_kn_m3=18.0, B_m=2.0, L_m=2.0, Df_m=1.5, nivel_freatico_m=None,
                factor_seguridad=3.0, q_aplicada_kpa=150.0)
ARCILLA = dict(espesor_m=4.0, z_medio_m=3.0, sigma0_kpa=60.0, sigma_p_kpa=60.0, cc=0.3, cr=0.05, e0=0.9,
               cv_m2_dia=0.01, hdr_m=2.0)
CAPA = dict(espesor_m=4.0, cv_m2_dia=0.01, mv_kpa_inv=5e-4, delta_sigma_kpa=50.0)


# ---------------------------------------------------------------- #1020
def test_portante_valida():
    SolicitudPortante(**PORTANTE)


@pytest.mark.parametrize("q", [INF, NAN, True, -1.0, 0.0])
def test_q_aplicada_invalida_se_rechaza_en_la_entrada(q):
    with pytest.raises(ValidationError):
        SolicitudPortante(**{**PORTANTE, "q_aplicada_kpa": q})


@pytest.mark.parametrize("campo", ["c_kpa", "phi_deg", "gamma_kn_m3", "B_m", "Df_m", "factor_seguridad"])
@pytest.mark.parametrize("valor", [True, INF])
def test_portante_rechaza_booleanos_e_infinitos(campo, valor):
    with pytest.raises(ValidationError):
        SolicitudPortante(**{**PORTANTE, campo: valor})


def test_portante_json_rechaza_infinity():
    import json
    cuerpo = json.dumps({**PORTANTE, "q_aplicada_kpa": "§"}).replace('"§"', "Infinity")
    with pytest.raises(ValidationError):
        SolicitudPortante.model_validate_json(cuerpo)


# ---------------------------------------------------------------- #694
def test_t90_finito_coincide_con_tv_publicado():
    assert tiempo_para_grado(0.90, cv_m2_dia=0.01, hdr_m=2.0) == pytest.approx(0.848 * 2.0 ** 2 / 0.01, rel=2e-3)


@pytest.mark.parametrize("cv", [INF, NAN, True, -INF])
def test_cv_no_finito_no_da_t90(cv):
    with pytest.raises(ValueError):
        tiempo_para_grado(0.90, cv_m2_dia=cv, hdr_m=2.0)


@pytest.mark.parametrize("kw", [dict(hdr_m=INF), dict(hdr_m=NAN), dict(hdr_m=True)])
def test_hdr_no_finito_no_da_t90(kw):
    with pytest.raises(ValueError):
        tiempo_para_grado(0.90, **{"cv_m2_dia": 0.01, "hdr_m": 2.0, **kw})


@pytest.mark.parametrize("grado", [NAN, True, 0.0, 1.0])
def test_grado_invalido(grado):
    with pytest.raises(ValueError):
        tiempo_para_grado(grado, cv_m2_dia=0.01, hdr_m=2.0)


@pytest.mark.parametrize("args", [(INF, 0.0, 2.0), (0.01, INF, 2.0), (0.01, 10.0, INF), (NAN, 1.0, 2.0),
                                  (True, 1.0, 2.0), (0.01, True, 2.0)])
def test_factor_tiempo_no_finito(args):
    with pytest.raises(ValueError):
        factor_tiempo(*args)


@pytest.mark.parametrize("tv", [INF, NAN, True])
def test_grado_consolidacion_no_finito(tv):
    with pytest.raises(ValueError):
        grado_consolidacion(tv)


@pytest.mark.parametrize("campo", ["cc", "cr", "e0", "espesor_m", "sigma0_kpa", "delta_kpa", "sigma_p_kpa"])
def test_asentamiento_primario_rechaza_booleanos(campo):
    kw = dict(cc=0.3, cr=0.05, e0=0.9, espesor_m=4.0, sigma0_kpa=60.0, delta_kpa=40.0, sigma_p_kpa=60.0)
    with pytest.raises(ValueError):
        asentamiento_primario(**{**kw, campo: True})


@pytest.mark.parametrize("cv", [INF, NAN, True])
def test_contrato_cv_no_finito(cv):
    with pytest.raises(ValidationError):
        EstratoArcilla(**{**ARCILLA, "cv_m2_dia": cv})


# ---------------------------------------------------------------- #697
def _multicapa(capas=None, tiempos=(10.0, 100.0), nodos=8):
    return consolidacion_multicapa(capas or [CAPA], tiempos_dias=list(tiempos), drenaje_superior=True,
                                   drenaje_inferior=True, nodos_por_capa=nodos)


def test_multicapa_valida():
    r = _multicapa()
    assert r is not None


@pytest.mark.parametrize("campo", ["espesor_m", "cv_m2_dia", "mv_kpa_inv", "delta_sigma_kpa"])
@pytest.mark.parametrize("valor", [True, False])
def test_multicapa_rechaza_booleanos_en_capas(campo, valor):
    with pytest.raises(ValueError):
        _multicapa(capas=[{**CAPA, campo: valor}])


@pytest.mark.parametrize("tiempos", [[True], [False, 10.0], [1.0, INF], [NAN]])
def test_multicapa_rechaza_tiempos_booleanos_o_no_finitos(tiempos):
    with pytest.raises(ValueError):
        _multicapa(tiempos=tiempos)


def test_multicapa_rechaza_nodos_booleano():
    with pytest.raises(ValueError):
        _multicapa(nodos=True)


def test_multicapa_banderas_de_drenaje_siguen_siendo_booleanas():
    consolidacion_multicapa([CAPA], tiempos_dias=[10.0], drenaje_superior=True, drenaje_inferior=False,
                            nodos_por_capa=8)


def test_contrato_multicapa_valido():
    SolicitudMulticapa.model_validate({"capas": [CAPA], "tiempos_dias": [10.0], "drenaje_superior": True,
                                       "drenaje_inferior": True})


@pytest.mark.parametrize("cambio", [{"tiempos_dias": [True]}, {"nodos_por_capa": True},
                                    {"capas": [{**CAPA, "cv_m2_dia": True}]}])
def test_contrato_multicapa_rechaza_booleanos(cambio):
    base = {"capas": [CAPA], "tiempos_dias": [10.0], "drenaje_superior": True, "drenaje_inferior": True}
    campos = set(SolicitudMulticapa.model_fields)
    with pytest.raises(ValidationError):
        SolicitudMulticapa.model_validate({k: v for k, v in {**base, **cambio}.items() if k in campos})


def test_factores_de_capacidad_rechazan_booleano_821():
    """#821: True entraba como φ = 1° en la llamada directa."""
    from src.portante import factores_capacidad
    for b in (True, False):
        with pytest.raises(ValueError):
            factores_capacidad(b)
    assert factores_capacidad(1)[1] > 1
