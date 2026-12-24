"""#1162: aceptación de ensayos (C.5.6.3.3) separada del mínimo normativo de f'c (C.5.1.1 / C.21.1.4.2), y #710: f'c
cero o negativo se rechaza en la dosificación."""
import math
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pydantic import ValidationError

from src.lab_agregados import DisenoMezclaACI
from src.lab_concreto import AnalisisConcreto, CilindroConcreto, estado_minimo_nsr10, fc_minimo_nsr10
from src.schemas import ConcretoRequest, MezclaACIRequest


def _lote(fc, cap, muros=False, valores=((19, 19), (19.5, 19.5), (20, 20))):
    a = AnalisisConcreto(fc_diseno_MPa=fc, zona_sismica="BAJA", capacidad_disipacion=cap,
                         muros_carga_hasta_3_pisos=muros)
    area = math.pi * 75.0 ** 2
    for k, cils in enumerate(valores):
        colada = date(2026, 6, 1) + timedelta(days=k)
        for j, f in enumerate(cils):
            a.agregar_cilindro(CilindroConcreto(f"M{k}-{j}", 28, 150.0, f * area / 1000.0, colada,
                                                colada + timedelta(days=28), muestra=f"M{k}"))
    return a.verificar_conformidad()


def test_capacidad_omitida_en_zona_baja_no_es_conforme_1162():
    """Criterio 1: f'c = 17,5 MPa, ensayos buenos, capacidad omitida → ensayos conformes, mínimo no evaluable."""
    r = _lote(17.5, None)
    assert r["aceptacion_ensayos_c5633"] == "cumple"
    assert r["estado_minimo_nsr10"] == "no_evaluable"
    assert not r["veredicto"].startswith("CONFORME") and "NO EVALUABLE" in r["veredicto"]
    assert r["criterio_fc_min"]["depende_de_capacidad"] is True
    assert any("NO EVALUABLE" in n for n in r["notas"])


@pytest.mark.parametrize("cap", ["DMO", "DES"])
def test_dmo_des_explicito_exige_21_1162(cap):
    """Criterio 2: con DMO/DES el caso de 17,5 MPa no puede declararse conforme con el mínimo."""
    r = _lote(17.5, cap)
    assert r["estado_minimo_nsr10"] == "no_cumple" and r["veredicto"].startswith("NO CONFORME")
    assert r["aceptacion_ensayos_c5633"] == "cumple"            # los ensayos en sí cumplen C.5.6.3.3


def test_dmi_explicito_aplica_17_1162():
    """Criterio 3: DMI declarado → regla general de 17 MPa, trazada."""
    r = _lote(17.5, "DMI")
    assert r["estado_minimo_nsr10"] == "cumple" and r["veredicto"].startswith("CONFORME")
    assert r["criterio_fc_min"]["numeral"] == "C.5.1.1" and r["criterio_fc_min"]["depende_de_capacidad"] is False


def test_resultado_independiente_de_la_capacidad_1162():
    assert estado_minimo_nsr10(21.0, fc_minimo_nsr10("BAJA")) == "cumple"      # cumple con cualquier sistema
    assert estado_minimo_nsr10(16.0, fc_minimo_nsr10("BAJA")) == "no_cumple"   # no cumple con ninguno
    assert estado_minimo_nsr10(17.0, fc_minimo_nsr10("BAJA")) == "no_evaluable"


def test_excepcion_de_muros_queda_como_declaracion_1162():
    r = _lote(17.5, "DMO", muros=True)
    assert r["estado_minimo_nsr10"] == "cumple"
    assert r["criterio_fc_min"]["excepcion_muros_declarada_por_usuario"] is True


def test_mezcla_distingue_calculo_de_conformidad_1162():
    """Criterio 4."""
    m = DisenoMezclaACI(fc_MPa=17.5, zona_sismica="BAJA").calcular()
    assert m["estado_minimo_nsr10"] == "no_evaluable" and "no una conformidad estructural" in m["nota_nsr10"]
    assert DisenoMezclaACI(fc_MPa=17.5, zona_sismica="BAJA", capacidad_disipacion="DMI").calcular()[
        "estado_minimo_nsr10"] == "cumple"
    assert DisenoMezclaACI(fc_MPa=17.5, zona_sismica="BAJA", capacidad_disipacion="DMO").calcular()[
        "estado_minimo_nsr10"] == "cumple"                       # se elevó a 21 MPa


@pytest.mark.parametrize("fc", [-5.0, 0.0, float("nan"), float("inf")])
def test_fc_invalido_se_rechaza_710(fc):
    with pytest.raises(ValueError, match="finito y > 0"):
        DisenoMezclaACI(fc_MPa=fc, zona_sismica="BAJA")
    with pytest.raises(ValueError, match="finito y > 0"):
        AnalisisConcreto(fc_diseno_MPa=fc, zona_sismica="BAJA")
    with pytest.raises(ValidationError):
        MezclaACIRequest(fc_MPa=fc, zona_sismica="BAJA")
    with pytest.raises(ValidationError):
        ConcretoRequest(fc_diseno_MPa=fc, zona_sismica="BAJA")


def test_fc_positivo_bajo_y_sobre_el_minimo_710():
    bajo = DisenoMezclaACI(fc_MPa=14.0, zona_sismica="BAJA", capacidad_disipacion="DMI").calcular()
    assert bajo["fc_diseno_MPa"] == 17.0 and "aumentado" in bajo["nota_nsr10"]      # corrección normativa explícita
    sobre = DisenoMezclaACI(fc_MPa=28.0, zona_sismica="BAJA", capacidad_disipacion="DMI").calcular()
    assert sobre["fc_diseno_MPa"] == 28.0 and "cumple" in sobre["nota_nsr10"]
