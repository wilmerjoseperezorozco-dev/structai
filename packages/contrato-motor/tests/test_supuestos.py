"""#1508: lo que un motor supone o deja sin revisar se dice, y no se dice lo que no aplica."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from contrato_motor import supuestos as sp  # noqa: E402
from contrato_motor.expediente import CampoMotor, Dato, Expediente, Herramienta, preparar  # noqa: E402

NULO = {"anyOf": [{"type": "number"}, {"type": "null"}]}
ESQUEMA = {"type": "object", "additionalProperties": False, "required": ["H"], "properties": {
    "H": {"type": "number"}, "mu_base": NULO, "nf_activo_m": NULO, "fs": {"type": "number", "default": 1.5},
    "estratos": {"type": "array", "items": {"type": "object", "properties": {"gamma_sat_kn_m3": NULO}}}}}
MURO, PANTALLA = "/concreto/muro-contencion", "/concreto/pantalla-multinivel"


def ver(ruta, cuerpo):
    return {(a.campo, a.tipo) for a in sp.supuestos_de(ruta, ESQUEMA, cuerpo)}


@pytest.mark.parametrize("extra,sale", [({}, True), ({"mu_base": None}, True), ({"mu_base": 0.4}, False)])
def test_un_nulo_que_el_motor_reemplaza_se_dice_solo_si_falta(extra, sale):
    assert (("mu_base", "supone") in ver(MURO, {"H": 3, **extra})) is sale


def test_los_valores_por_defecto_del_contrato_tambien():
    assert ver("/otra", {"H": 3}) == {("fs", "por_defecto")}


def test_cuando_limita_a_los_casos_en_que_importa():
    seco, con_agua = {"H": 3, "estratos": [{}, {}]}, {"H": 3, "estratos": [{}, {"gamma_sat_kn_m3": 20}], "nf_activo_m": 1.0}
    assert not any("gamma_sat" in c for c, _ in ver(PANTALLA, seco))
    assert ("estratos[0].gamma_sat_kn_m3", "supone") in ver(PANTALLA, con_agua)
    assert not any(c.startswith("estratos[1]") for c, _ in ver(PANTALLA, con_agua))


def test_la_cabecera_es_ascii_agrupa_listas_y_dice_lo_que_no_cupo():
    c = sp.cabecera(sp.supuestos_de(PANTALLA, ESQUEMA, {"H": 3, "estratos": [{}] * 30, "nf_activo_m": 1.0}))
    d = json.loads(c)
    assert c.isascii() and [x["campo"] for x in d["lista"]] == ["estratos[].gamma_sat_kn_m3", "fs"] and d["omitidos"] == 0
    muchos = [sp.Asumido(campo=f"campo_{i}", valor="ñ" * 40) for i in range(200)]
    d = json.loads(c := sp.cabecera(muchos))
    assert len(c) <= sp.MAXIMO_CABECERA and d["omitidos"] > 0 and d["omitidos"] + len(d["lista"]) == 200


def test_el_expediente_no_deja_calcular_hasta_que_se_acepta_por_nombre():
    h = Herramienta(nombre="m", ruta=MURO, para_que="x", campos=(CampoMotor(campo="H", magnitud="h", unidad="m"),))
    exp = Expediente(datos=(Dato(magnitud="h", valor=3, unidad="m", origen="usuario", prueba="escribió 3", confirmado=True),))
    p = preparar(h, exp, ESQUEMA)
    assert p.estado == "POR_CONFIRMAR" and {a.campo for a in p.asumidos} == {"mu_base", "fs"}
    assert next(a for a in p.asumidos if a.campo == "mu_base").texto
    assert preparar(h, exp, ESQUEMA, acepta_asumidos=frozenset({"mu_base", "fs"})).estado == "LISTA"
