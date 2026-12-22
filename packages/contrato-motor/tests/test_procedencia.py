"""#1356: lo que el usuario declara y no entra en la cuenta vuelve en la respuesta, no se calla."""
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel

from contrato_motor import ResultadoMotor
from contrato_motor.procedencia import con_procedencia, declara_no_evaluados, procedencias


class _Capa(BaseModel):
    fuente_datos: str


class _Color(Enum):
    ROJO = "rojo"


class _Sol(BaseModel):
    fuente: str = "ensayo 1"
    capas: List[_Capa] = []
    color: _Color = _Color.ROJO
    ph: Optional[float] = None
    x: float = 1.0


def test_procedencias_recorre_listas_y_agrupa_la_misma_fuente():
    s = _Sol(capas=[_Capa(fuente_datos="lab A"), _Capa(fuente_datos="lab A"), _Capa(fuente_datos="lab B")])
    assert procedencias(s) == ["Procedencia declarada en fuente: ensayo 1",
                               "Procedencia declarada en capas[0].fuente_datos, capas[1].fuente_datos: lab A",
                               "Procedencia declarada en capas[2].fuente_datos: lab B"]


def test_con_procedencia_agrega_a_los_supuestos_sin_tocar_el_valor():
    @con_procedencia
    def f(s):
        return ResultadoMotor(valor=s.x, unidad_si="m", ecuacion="x", referencia_normativa="n", supuestos=["a"], en_borde_dominio=False)
    r = f(_Sol())
    assert r.valor == 1.0 and r.supuestos == ["a", "Procedencia declarada en fuente: ensayo 1"]


def test_declara_no_evaluados_omite_lo_que_no_se_envio():
    @declara_no_evaluados("color", "ph")
    def f(req):
        return {"veredicto": "CUMPLE"}
    assert f(_Sol()) == {"veredicto": "CUMPLE", "datos_no_evaluados": {"color": "rojo"}}
    assert f(_Sol(ph=0.0))["datos_no_evaluados"] == {"color": "rojo", "ph": 0.0}      # 0 es un dato, no un vacío
