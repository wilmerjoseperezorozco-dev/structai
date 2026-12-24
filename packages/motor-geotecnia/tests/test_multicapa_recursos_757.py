"""#757: la malla multicapa tiene un tope total de celdas (límite de recursos) y reporta su error espacial medido."""
import math

import pytest
from pydantic import ValidationError

from src.contrato_api import SolicitudMulticapa, multicapa_contrato
from src.multicapa import MAX_CELDAS_TOTALES, consolidacion_multicapa

CAPA = dict(espesor_m=4.0, cv_m2_dia=0.02, mv_kpa_inv=4e-4, delta_sigma_kpa=80.0)


def _terzaghi(tv, terminos=200):
    """Grado medio de consolidación, serie de Terzaghi (1943)."""
    return 1 - sum(2 / (M := math.pi * (2 * m + 1) / 2) ** 2 * math.exp(-M * M * tv) for m in range(terminos))


@pytest.mark.parametrize("nodos, tol", [(10, 2.5e-2), (40, 1.5e-3), (160, 2e-4)])   # medido: 0,022 · 0,0011 · 0,0001
def test_converge_a_terzaghi_en_capa_homogenea(nodos, tol):
    # Doble drenaje: Hdr = H/2 = 2 m; Tv = cv·t/Hdr²
    tiempos = [5.0, 20.0, 50.0, 100.0, 200.0, 400.0]
    r = consolidacion_multicapa([CAPA], tiempos_dias=tiempos, drenaje_superior=True, drenaje_inferior=True,
                                nodos_por_capa=nodos)
    err = max(abs(u - _terzaghi(0.02 * t / 4.0)) for u, t in zip(r["grado"], tiempos))
    assert err < tol
    assert r["celdas_totales"] == nodos


def test_error_decrece_al_refinar():
    tiempos = [5.0, 50.0, 200.0]
    errs = []
    for nodos in (10, 40, 160):
        r = consolidacion_multicapa([CAPA], tiempos_dias=tiempos, drenaje_superior=True, drenaje_inferior=True,
                                    nodos_por_capa=nodos)
        errs.append(max(abs(u - _terzaghi(0.02 * t / 4.0)) for u, t in zip(r["grado"], tiempos)))
    assert errs[0] > errs[1] > errs[2]


def test_maximo_de_celdas_se_rechaza_en_el_esquema():
    with pytest.raises(ValidationError, match="límite de recursos"):
        SolicitudMulticapa(capas=[CAPA] * 20, tiempos_dias=[10.0], drenaje_superior=True, drenaje_inferior=False,
                           nodos_por_capa=400)          # 8000 celdas: antes válido, ~491 MiB


def test_tope_exacto_se_acepta_y_uno_mas_no():
    ok = SolicitudMulticapa(capas=[CAPA] * 20, tiempos_dias=[10.0], drenaje_superior=True, drenaje_inferior=True,
                            nodos_por_capa=MAX_CELDAS_TOTALES // 20)
    assert len(ok.capas) * ok.nodos_por_capa == MAX_CELDAS_TOTALES
    with pytest.raises(ValidationError):
        SolicitudMulticapa(capas=[CAPA] * 20, tiempos_dias=[10.0], drenaje_superior=True, drenaje_inferior=True,
                           nodos_por_capa=MAX_CELDAS_TOTALES // 20 + 1)


def test_el_nucleo_tambien_rechaza_sin_pasar_por_el_esquema():
    with pytest.raises(ValueError, match="límite de recursos"):
        consolidacion_multicapa([CAPA] * 20, tiempos_dias=[1.0], drenaje_superior=True, drenaje_inferior=True,
                                nodos_por_capa=400)


def test_contrato_reporta_malla_y_error_espacial():
    s = SolicitudMulticapa(capas=[CAPA, {**CAPA, "cv_m2_dia": 0.002}], tiempos_dias=[10.0, 100.0, 1000.0],
                           drenaje_superior=True, drenaje_inferior=False, nodos_por_capa=40)
    r = multicapa_contrato(s)
    assert r.valor["celdas_totales"] == 80
    d = r.valor["diferencia_grado_malla_mitad"]
    assert d is not None and 0 <= d < 0.01 and not r.en_borde_dominio
    assert any("80 celdas" in x and "20 por capa" in x for x in r.supuestos)


def test_contrato_sin_estimacion_con_pocas_celdas():
    s = SolicitudMulticapa(capas=[CAPA], tiempos_dias=[10.0], drenaje_superior=True, drenaje_inferior=True,
                           nodos_por_capa=4)
    r = multicapa_contrato(s)
    assert r.valor["diferencia_grado_malla_mitad"] is None
    assert any("no se estima el error espacial" in x for x in r.supuestos)
