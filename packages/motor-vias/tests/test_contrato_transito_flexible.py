"""Suite contractual de tránsito acumulado y rango de catálogo.

Estos casos convierten la auditoría de cbbafb4 en pruebas ejecutables. La
unidad de ESAL es millón de ejes equivalentes de 8,2 t.
"""

import os
import sys

import pytest
from pydantic import ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src import PavimentosRequest, disenar_pavimento
from src.pavimentos import DisenadorPavimentos, ManualPavimentos, ParametrosPavimento
from src.pavimentos import TipoPavimento, TipoVia


BASE = dict(tipo_pavimento="asfaltico", tipo_via="secundaria", cbr_subrasante=8,
            tpd=1000, esals_millones=0, periodo_diseno_anios=20,
            tasa_crecimiento_anual=0.025)


@pytest.fixture
def motor():
    return DisenadorPavimentos(ManualPavimentos())


def parametros(**cambios):
    base = dict(tipo_pavimento=TipoPavimento.ASFALTICO, tipo_via=TipoVia.SECUNDARIA,
                tpd=1000, esals_millones=0, cbr_subrasante=8,
                periodo_diseno_anios=20, tasa_crecimiento_anual=0.025)
    base.update(cambios)
    return ParametrosPavimento(**base)


@pytest.mark.parametrize("cambios", [
    {"tpd": -1, "esals_millones": 2},
    {"esals_millones": -0.5},
    {"esals_millones": float("nan")},
    {"espesor_base": 0, "esals_millones": 2},
    {"modulo_base": -1, "esals_millones": 2},
])
def test_request_rechaza_entradas_invalidas(cambios):
    with pytest.raises(ValidationError):
        PavimentosRequest(**{**BASE, **cambios})


@pytest.mark.parametrize("cambios", [
    {"tpd": -1}, {"esals_millones": -0.5}, {"espesor_base": 0}, {"modulo_base": -1},
])
def test_motor_rechaza_entradas_invalidas(motor, cambios):
    with pytest.raises(ValueError, match="Entradas"):
        motor.disenar(parametros(**cambios))


def test_tpd_exige_proyeccion_explicita():
    with pytest.raises(ValidationError, match="ESAL=0"):
        PavimentosRequest(tipo_pavimento="asfaltico", tipo_via="secundaria",
                          tpd=1000, esals_millones=0, cbr_subrasante=8)


@pytest.mark.parametrize("anios,tasa,esperado", [
    (1, 0.025, 0.05475),
    (20, 0.0, 1.095),
    (20, 0.025, 1.3985700042359688),
])
def test_esal_acumulado_usa_n_y_r(motor, anios, tasa, esperado):
    entrada = parametros(periodo_diseno_anios=anios, tasa_crecimiento_anual=tasa)
    assert motor._calcular_esals_diseno(entrada) == pytest.approx(esperado, rel=1e-10)


def test_factor_de_proyeccion_es_alternativa_explicitamente(motor):
    entrada = parametros(factor_proyeccion=25.544657611615865,
                         periodo_diseno_anios=None, tasa_crecimiento_anual=None)
    assert motor._calcular_esals_diseno(entrada) == pytest.approx(1.3985700042359688)


def test_punto_de_entrada_transmite_n_y_r():
    salida = disenar_pavimento(PavimentosRequest(**BASE))
    restriccion = next(x for x in salida["restricciones"] if x["nombre"] == "ESALs de diseño")
    assert float(restriccion["valor"].split()[0]) == pytest.approx(1.40, abs=0.01)


def test_esal_explicito_positivo_no_se_recalcula(motor):
    entrada = parametros(esals_millones=2.0, periodo_diseno_anios=None,
                         tasa_crecimiento_anual=None)
    assert motor._calcular_esals_diseno(entrada) == 2.0


@pytest.mark.parametrize("esals", [0.1, 0.15, 50.0])
def test_dentro_de_la_tabla_sin_aviso_de_rango(motor, esals):
    salida = motor.disenar(parametros(esals_millones=esals, periodo_diseno_anios=None,
                                      tasa_crecimiento_anual=None))
    assert not any("fuera de rango" in s or "por debajo de la primera fila" in s for s in salida.sugerencias)


def test_bajo_la_tabla_usa_la_primera_fila_del_lado_seguro(motor):
    bajo = motor.disenar(parametros(esals_millones=0.05, periodo_diseno_anios=None, tasa_crecimiento_anual=None))
    fila = motor.disenar(parametros(esals_millones=0.1, periodo_diseno_anios=None, tasa_crecimiento_anual=None))
    assert any("por debajo de la primera fila" in s for s in bajo.sugerencias)
    assert not any("fuera de rango" in s for s in bajo.sugerencias)
    sn = lambda r: next(x["valor"] for x in r.restricciones if x["nombre"] == "Número Estructural Requerido (SN)")
    assert sn(bajo) == sn(fila)


def test_tpd_declara_que_el_factor_de_camiones_es_estimacion(motor):
    salida = motor.disenar(parametros())
    assert any("fracción de camiones" in s for s in salida.sugerencias)
    directo = motor.disenar(parametros(esals_millones=2.0, periodo_diseno_anios=None, tasa_crecimiento_anual=None))
    assert not any("fracción de camiones" in s for s in directo.sugerencias)


def test_caso_del_issue_829_tpd_1000_veinte_anios(motor):
    # 1000 × 365 × Σ(1,025)^i (i=0…19 ≈ 25,54) × 0,15 ≈ 1,40 millones; antes, con el factor fijo 1,5, daba 0,082.
    assert motor._calcular_esals_diseno(parametros()) == pytest.approx(1.3986, rel=1e-3)


@pytest.mark.parametrize("esals", [50.000001, 100.0])
def test_fuera_de_catalogo_emite_advertencia_y_no_cumple(motor, esals):
    salida = motor.disenar(parametros(esals_millones=esals, periodo_diseno_anios=None,
                                      tasa_crecimiento_anual=None))
    texto = " ".join([salida.mensaje, *salida.sugerencias])
    assert "fuera de rango del catálogo" in texto
    assert salida.cumple is False


# ── #1201: una sola fuente de proyección, y la respuesta dice cuál se usó ───────────────────────────────────────────
@pytest.mark.parametrize("extra", [dict(periodo_diseno_anios=20, tasa_crecimiento_anual=0.025), dict(periodo_diseno_anios=20),
                                   dict(tasa_crecimiento_anual=0.025)])
@pytest.mark.parametrize("esals", [0, 2.0])
def test_factor_junto_a_n_o_r_se_rechaza_en_contrato_y_motor(extra, esals):
    comun = {**BASE, "esals_millones": esals, "factor_proyeccion": 40.0, "periodo_diseno_anios": None, "tasa_crecimiento_anual": None, **extra}
    with pytest.raises(ValidationError, match="solo una"):
        PavimentosRequest(**comun)
    with pytest.raises(ValueError, match="solo una"):
        parametros(**{"esals_millones": esals, "factor_proyeccion": 40.0, "periodo_diseno_anios": None, "tasa_crecimiento_anual": None, **extra})


@pytest.mark.parametrize("cambios,modo,factor", [
    (dict(), "tpd_con_n_y_r", 25.544657611615865),
    (dict(periodo_diseno_anios=None, tasa_crecimiento_anual=None, factor_proyeccion=30.0), "tpd_y_factor_proyeccion", 30.0),
    (dict(esals_millones=2.0), "esal_declarado", None)])
def test_la_respuesta_identifica_la_fuente_del_transito(motor, cambios, modo, factor):
    r = motor.disenar(parametros(**cambios))
    assert r.transito["modo"] == modo and r.transito["factor_acumulado"] == (None if factor is None else pytest.approx(factor))
    if factor is not None:                                                  # TPD 1000: fracción de camiones 0,15
        assert r.transito["esals_millones"] == pytest.approx(1000 * 365 * factor * 0.15 / 1e6)
    assert any("no se usaron para calcularlo" in s for s in r.sugerencias) == (modo == "esal_declarado")
