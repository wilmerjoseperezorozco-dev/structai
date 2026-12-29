"""Lote 9 de la auditoría (#827, #912, #906): contradicciones del propio informe de laboratorio y búsqueda en el glosario."""
import os
import sys

import pytest
from pydantic import ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import src as v  # noqa: E402


def _cemento(final=300.0, res=None):
    return v.NTC121Request(nombre="C", tipo="UG", resistencia_compresion_mpa=res or {3: 13, 7: 20, 28: 29},
                           tiempo_fraguado_inicial_min=120, tiempo_fraguado_final_min=final, expansion_autoclave_porcentaje=0.3,
                           finura_blaine_m2_kg=350, densidad_g_cm3=3.1)


def test_fraguado_final_antes_del_inicial():
    assert v.verificar_ntc121(_cemento())["veredicto"].startswith("CUMPLE")
    _cemento(final=120)
    with pytest.raises(ValidationError, match="fraguado final"):
        _cemento(final=1)
    for res in ({-3: 13}, {0: 13}, {3: -1}):
        with pytest.raises(ValidationError, match="edad"):
            _cemento(res=res)


def _ceniza(si, al, fe):
    return v.NTC3493Request(nombre="F", clase="F", analisis=dict(
        sio2_porcentaje=si, al2o3_porcentaje=al, fe2o3_porcentaje=fe, perdida_ignicion_porcentaje=2, retencion_malla_325_porcentaje=10))


def test_suma_de_oxidos_mayor_que_la_muestra():
    assert v.verificar_ntc3493(_ceniza(50, 15, 10))["veredicto"].startswith("CUMPLE")
    _ceniza(62, 25, 15)                                  # 102: dentro de la holgura analítica
    with pytest.raises(ValidationError, match="105"):
        _ceniza(75, 20, 10)


def test_solidos_disueltos_mayores_que_los_totales():
    def agua(totales, disueltos):
        return v.NTC3459Request(nombre="A", fuente="potable", analisis=dict(
            sulfatos_mg_l=10, cloruros_mg_l=10, solidos_totales_mg_l=totales, solidos_disueltos_mg_l=disueltos, ph=7))
    assert v.verificar_ntc3459(agua(1000, 10))["veredicto"].startswith("CUMPLE")
    agua(1000, 1050)
    with pytest.raises(ValidationError, match="totales"):
        agua(10, 1000)


def test_glosario_6008():
    for vacio in ("", "   "):
        with pytest.raises(ValidationError, match="vacía"):
            v.NTC6008Request(termino_busqueda=vacio)
    r = v.buscar_termino_ntc6008(v.NTC6008Request(termino_busqueda="adoquín"))
    assert r["encontrado"] and "También coinciden" in r["mensaje"]
    r = v.buscar_termino_ntc6008(v.NTC6008Request(termino_busqueda=r["termino"]))
    assert r["encontrado"]
    assert not v.buscar_termino_ntc6008(v.NTC6008Request(termino_busqueda="zzz"))["encontrado"]
