"""FZ3: la compuerta decide con el esquema, antes de llamar al motor, y no completa nada."""
import math
import os
import sys
from typing import Literal, Optional, Union

import pytest
from pydantic import BaseModel, Field

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from contrato_motor.compuerta import revisar_invocacion  # noqa: E402


class Capa(BaseModel):
    espesor_m: float
    tipo: Literal["arena", "arcilla"]


class Solicitud(BaseModel):
    carga_kn: float
    capas: list[Capa]
    fs: float = 3.0
    nf_m: Optional[float] = None
    n: Union[int, str] = 1


ESQUEMA = Solicitud.model_json_schema()
BIEN = {"carga_kn": 100, "capas": [{"espesor_m": 2.0, "tipo": "arena"}]}


def test_completa_pasa_y_declara_lo_que_se_asumiria():
    r = revisar_invocacion(ESQUEMA, BIEN)
    assert r.estado == "LISTA"
    assert {a.campo: a.valor for a in r.asumidos} == {"fs": 3.0, "n": 1}  # nf_m=None no es un supuesto numérico


def test_dice_cual_dato_falta_aunque_este_anidado():
    r = revisar_invocacion(ESQUEMA, {"capas": [{"tipo": "arena"}]})
    assert r.estado == "FALTAN_DATOS" and r.faltantes == ["carga_kn", "capas[0].espesor_m"]


def test_un_nombre_mal_escrito_se_rechaza():
    r = revisar_invocacion(ESQUEMA, {**BIEN, "FS": 1.5})
    assert r.estado == "RECHAZADA" and r.desconocidos == ["FS"]


@pytest.mark.parametrize("malo", [True, "100", None, math.nan, math.inf, [1]])
def test_un_numero_es_un_numero(malo):
    r = revisar_invocacion(ESQUEMA, {**BIEN, "carga_kn": malo})
    assert r.estado == "RECHAZADA" and r.tipo_invalido == ["carga_kn"]


def test_opcional_nulo_y_union():
    assert revisar_invocacion(ESQUEMA, {**BIEN, "nf_m": None, "n": "dos"}).estado == "LISTA"
    assert revisar_invocacion(ESQUEMA, {**BIEN, "n": True}).estado == "RECHAZADA"


@pytest.mark.parametrize("cuerpo", [None, [], "x", 3])
def test_el_cuerpo_tiene_que_ser_un_objeto(cuerpo):
    assert revisar_invocacion(ESQUEMA, cuerpo).estado == "RECHAZADA"
