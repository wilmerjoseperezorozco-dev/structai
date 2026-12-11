"""Lote G de la auditoría #933 (motor-pilotes): #745/#823 bloque no evaluado no certifica, #792 pilotes superpuestos."""
import pytest
from pydantic import ValidationError

from src.axial import Estrato, Pilote
from src.contrato_api import SolicitudAsentamientoPilotes, SolicitudPilotes, pilotes_contrato
from src.grupo import capacidad_grupo

ARCILLA = dict(espesor_m=30.0, gamma_kn_m3=18.0, gamma_sat_kn_m3=19.0, comportamiento="no_drenado", su_kpa=50.0)
ARENA = dict(espesor_m=30.0, gamma_kn_m3=18.0, gamma_sat_kn_m3=20.0, comportamiento="drenado", c_kpa=0.0, phi_deg=32.0,
             k_lateral=1.0, qp_ult_kpa=3000.0)


def _sol(estratos, **kw):
    base = dict(estratos=estratos, nivel_freatico_m=None, seccion="circular", ancho_m=0.5, longitud_m=15.0, tipo="excavado",
                filas=2, columnas=2, separacion_m=1.5, combinacion="cm_cv_normal", eficiencia_grupo="ninguna",
                reaccion_vertical_kn=100.0)
    base.update(kw)
    return pilotes_contrato(SolicitudPilotes(**base))


# ── #745 / #823 ─────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("estratos", [[ARENA], [{**ARCILLA, "espesor_m": 10.0}, ARENA]], ids=["drenado", "mixto"])
def test_grupo_con_bloque_sin_evaluar_no_cumple_ni_aprueba(estratos):
    r = _sol(estratos)
    v = r.valor
    assert v["cumple"] is None and v["estado_verificacion"] == "no_verificado"
    assert v["modos_no_evaluados"] == ["bloque"] and "bloque" not in v["modos_adm_kn"]
    assert r.en_borde_dominio and any("NO VERIFICADO" in a for a in r.advertencias)


def test_no_cumple_es_concluyente_aunque_falte_el_bloque():
    v = _sol([ARENA], reaccion_vertical_kn=1e6).valor
    assert v["cumple"] is False and v["estado_verificacion"] == "no_cumple"


def test_arcilla_no_drenada_evalua_el_bloque_y_certifica():
    v = _sol([ARCILLA]).valor
    assert "bloque" in v["modos_adm_kn"] and v["modos_no_evaluados"] == []
    assert v["cumple"] is True and v["estado_verificacion"] == "cumple"
    assert v["capacidad_grupo_kn"] == pytest.approx(min(v["modos_adm_kn"].values()))


def test_pilote_individual_en_arena_no_requiere_bloque():
    v = _sol([ARENA], filas=1, columnas=1, separacion_m=None).valor
    assert v["modos_no_evaluados"] == [] and v["cumple"] is True


# ── #792 ────────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("ef", ["ninguna", "converse_labarre"])
def test_separacion_menor_que_el_ancho_se_rechaza_en_el_contrato(ef):
    with pytest.raises(ValidationError, match="superponen"):
        _sol([ARCILLA], separacion_m=0.2, eficiencia_grupo=ef)


def test_separacion_menor_que_el_ancho_se_rechaza_en_asentamientos():
    from tests.test_asentamiento import SOL
    SolicitudAsentamientoPilotes(**SOL)                                  # control: s = 1,2 m, D = 0,4 m
    with pytest.raises(ValidationError, match="superponen"):
        SolicitudAsentamientoPilotes(**{**SOL, "separacion_m": 0.3})


def test_separacion_menor_que_el_ancho_se_rechaza_en_el_dominio():
    pil = Pilote(seccion="circular", ancho_m=0.5, longitud_m=15.0, tipo="excavado")
    with pytest.raises(ValueError, match="superponen"):
        capacidad_grupo([Estrato(**ARCILLA)], pil, filas=2, columnas=2, separacion_m=0.4, nivel_freatico_m=None,
                        combinacion="cm_cv_normal", eficiencia="ninguna")


def test_separacion_igual_al_ancho_se_admite_con_advertencia_y_la_usual_sin_ella():
    r = _sol([ARCILLA], separacion_m=0.5)
    assert r.en_borde_dominio and any("s/D = 1.00" in a for a in r.advertencias)
    r2 = _sol([ARCILLA], separacion_m=1.25)                      # s/D = 2,5
    assert not any("s/D" in a for a in r2.advertencias)
