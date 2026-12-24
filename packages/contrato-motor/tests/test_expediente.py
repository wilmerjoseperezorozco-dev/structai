"""#1515: un motor solo recibe datos con origen, y nada propuesto o supuesto pasa sin que el ingeniero lo acepte."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pydantic import ValidationError  # noqa: E402

from contrato_motor.expediente import CampoMotor, Dato, Expediente, Herramienta, catalogo_chat, ejecutar, preparar  # noqa: E402

ESQUEMA = {"type": "object", "additionalProperties": False, "required": ["P", "q_adm_kpa"],
           "properties": {"P": {"type": "number"}, "q_adm_kpa": {"type": "number"}, "M": {"type": "number", "default": 0.0}}}
H = Herramienta(nombre="z", ruta="/z", para_que="prueba", campos=(
    CampoMotor(campo="P", magnitud="carga_kn", unidad="kN"), CampoMotor(campo="q_adm_kpa", magnitud="q_adm_kpa", unidad="kPa"),
    CampoMotor(campo="M", magnitud="momento_knm", unidad="kN*m")))


def dato(magnitud, valor, unidad, /, **k):
    return Dato(**{"magnitud": magnitud, "valor": valor, "unidad": unidad, "origen": "usuario", "prueba": f"escribió {valor}", "confirmado": True} | k)


P, Q, M = dato("carga_kn", 800, "kN"), dato("q_adm_kpa", 150, "kPa"), dato("momento_knm", 0, "kN*m")


def correr(exp, **k):
    llamadas = []
    p = preparar(H, exp, ESQUEMA, **k)
    e = ejecutar(p, H, lambda ruta, args: llamadas.append((ruta, args)) or "ok")
    return p, e, llamadas


def test_completo_y_confirmado_llama_al_motor_una_vez():
    p, e, llamadas = correr(Expediente(datos=(P, Q, M)))
    assert (p.estado, e.resultado) == ("LISTA", "ok") and llamadas == [("/z", {"P": 800, "q_adm_kpa": 150, "M": 0})]


@pytest.mark.parametrize("datos,estado", [
    ((P, M), "FALTAN_DATOS"),
    ((P, M, dato("q_adm_kpa", 150, "kPa", confirmado=False)), "POR_CONFIRMAR"),
    ((P, Q), "POR_CONFIRMAR"),                                          # M = 0 lo supondría el motor
    ((P, M, dato("q_adm_kpa", 1.5, "kg/cm2")), "RECHAZADA"),
    ((P, M, dato("q_adm_kpa", True, "kPa")), "RECHAZADA"),
    ((), "FALTAN_DATOS"),
])
def test_nada_incompleto_llega_al_motor(datos, estado):
    p, e, llamadas = correr(Expediente(datos=datos))
    assert p.estado == estado and e.resultado is None and llamadas == []


def test_dice_que_falta_con_su_unidad():
    p, _, _ = correr(Expediente(datos=(P, M)))
    assert [(f.campo, f.unidad) for f in p.faltantes] == [("q_adm_kpa", "kPa")]


def test_un_supuesto_del_motor_se_acepta_por_su_nombre():
    exp = Expediente(datos=(P, Q))
    assert [a.campo for a in correr(exp)[0].asumidos] == ["M"]
    assert correr(exp, acepta_asumidos=frozenset({"M"}))[0].estado == "LISTA"


def test_la_capacidad_de_una_pieza_no_sirve_para_otra():
    de_zapata = dato("q_adm_kpa", 150, "kPa", elemento="Z-1")
    exp = Expediente(datos=(P, M, de_zapata))
    assert correr(exp, elemento="Z-1")[0].estado == "LISTA"
    assert correr(exp, elemento="M-1")[0].estado == "FALTAN_DATOS"


@pytest.mark.parametrize("mal", [{"unidad": ""}, {"unidad": " "}, {"prueba": ""}, {"prueba": "   "}, {"origen": "modelo"}, {"origen": "motor"}])
def test_un_dato_sin_unidad_prueba_u_origen_no_existe(mal):
    with pytest.raises(ValidationError):
        dato("q_adm_kpa", 150, "kPa", **mal)


def test_dos_valores_para_lo_mismo_es_una_contradiccion():
    with pytest.raises(ValidationError, match="más de un valor"):
        Expediente(datos=(Q, dato("q_adm_kpa", 200, "kPa")))


def test_un_valor_propuesto_no_pisa_uno_confirmado():
    with pytest.raises(ValueError, match="confirmado"):
        Expediente(datos=(Q,)).con(dato("q_adm_kpa", 200, "kPa", confirmado=False))


def test_cambiar_un_dato_retira_todo_lo_que_salio_de_el():
    area = dato("area_m2", 5.3, "m2", origen="motor", depende_de=(P.clave, Q.clave))
    costo = dato("costo_cop", 900, "COP", origen="motor", depende_de=(area.clave,))
    otro = dato("espesor_mm", 100, "mm", origen="motor", depende_de=(M.clave,))
    exp, vencidas = Expediente(datos=(P, Q, M, area, costo, otro)).con(dato("q_adm_kpa", 200, "kPa"))
    assert vencidas == [area.clave, costo.clave]
    assert {d.magnitud for d in exp.datos} == {"carga_kn", "q_adm_kpa", "momento_knm", "espesor_mm"} and exp.buscar("q_adm_kpa").valor == 200


def test_un_dato_propio_de_la_pieza_retira_lo_calculado_con_el_del_proyecto():
    area = dato("area_m2", 5.3, "m2", origen="motor", elemento="Z-1", depende_de=(P.clave, Q.clave))
    costo = dato("costo_cop", 900, "COP", origen="motor", depende_de=(area.clave,))
    de_otra = dato("area_m2", 4.0, "m2", origen="motor", elemento="Z-2", depende_de=(Q.clave,))
    exp, vencidas = Expediente(datos=(P, Q, area, costo, de_otra)).con(dato("q_adm_kpa", 90, "kPa", elemento="Z-1"))
    assert vencidas == sorted([area.clave, costo.clave]) and exp.buscar("area_m2", "Z-2").valor == 4.0


def test_no_se_ejecuta_con_la_preparacion_de_otro_motor():
    p = preparar(H, Expediente(datos=(P, Q, M)), ESQUEMA)
    with pytest.raises(ValueError, match="no de"):
        ejecutar(p, H.model_copy(update={"nombre": "otra"}), lambda *_: None)


def test_uno_de_exige_un_grupo_completo():
    h = Herramienta(nombre="e", ruta="/e", para_que="x", uno_de=(("municipio",), ("aa", "av")),
                    campos=tuple(CampoMotor(campo=c, magnitud=c, unidad="-") for c in ("municipio", "aa", "av")))
    libre = {"type": "object", "properties": {c: {} for c in ("municipio", "aa", "av")}, "additionalProperties": False}
    assert preparar(h, Expediente(datos=(dato("aa", 0.2, "-"),)), libre).estado == "FALTAN_DATOS"
    assert preparar(h, Expediente(datos=(dato("aa", 0.2, "-"), dato("av", 0.2, "-"))), libre).estado == "LISTA"


def test_una_magnitud_tiene_la_misma_unidad_en_todo_el_catalogo():
    unidades = {}
    for h in catalogo_chat().values():
        for c in h.campos:
            assert unidades.setdefault(c.magnitud, c.unidad) == c.unidad, (h.nombre, c.magnitud)


def test_confirmar_el_mismo_valor_no_retira_resultados():
    area = dato("area_m2", 5.3, "m2", origen="motor", depende_de=(Q.clave,))
    propuesto = Q.model_copy(update={"confirmado": False})
    exp, vencidas = Expediente(datos=(P, propuesto, area)).con(Q)
    assert vencidas == [] and exp.buscar("q_adm_kpa").confirmado and exp.buscar("area_m2") is area


def test_de_las_alternativas_se_envia_una_sola():
    h = Herramienta(nombre="e", ruta="/e", para_que="x", uno_de=(("municipio",), ("aa", "av")),
                    campos=tuple(CampoMotor(campo=c, magnitud=c, unidad="-") for c in ("municipio", "aa", "av")))
    libre = {"type": "object", "properties": {c: {} for c in ("municipio", "aa", "av")}, "additionalProperties": False}
    todos = Expediente(datos=(dato("aa", 0.2, "-"), dato("av", 0.2, "-"), dato("municipio", "Cali", "-")))
    assert preparar(h, todos, libre).argumentos == {"municipio": "Cali"}
