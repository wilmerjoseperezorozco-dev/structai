"""Estado de cumplimiento de la memoria de cálculo (#826): la ausencia de una verificación nunca es una aprobación."""
import json

import pytest
from pydantic import ValidationError

from contrato_motor import memoria_calculo as mc


def _verif(cumple=True):
    return mc.Verificacion(nombre="Flexión", demanda=80.0, capacidad=100.0, unidad="kN·m", cumple=cumple, referencia="C.9.3")


def _elemento(verificaciones):
    return mc.ElementoDisenado(grupo="Vigas nivel 1", tipo="viga", cantidad=4, seccion="300×500 mm",
                               refuerzo={"inferior": "3#5"}, verificaciones=verificaciones)


def _memoria(diseno, resultados=None, **kw):
    return mc.MemoriaCalculo(motor="prueba", proyecto={"nombre": "Caso"}, datos_entrada=[], cargas=[], modelacion=[],
                             resultados_analisis=resultados if resultados is not None else {"cumple_deriva": True},
                             diseno=diseno, no_verifica=["Cimentación"], **kw)


def test_caso_completo_cumple():
    m = _memoria([_elemento([_verif()])])
    assert m.estado == "CUMPLE" and m.cumple and m.pendientes == []
    d = json.loads(m.a_json())
    assert d["estado"] == "CUMPLE" and d["cumple"] is True


def test_diseno_vacio_no_es_evaluable():
    m = _memoria([])
    assert m.estado == "NO EVALUABLE" and not m.cumple
    assert any("elementos" in p for p in m.pendientes)


def test_deriva_ausente_no_es_evaluable():
    m = _memoria([_elemento([_verif()])], resultados={})
    assert m.estado == "NO EVALUABLE"
    assert any("deriva" in p for p in m.pendientes)


def test_deriva_falsa_no_cumple():
    assert _memoria([_elemento([_verif()])], resultados={"cumple_deriva": False}).estado == "NO CUMPLE"


def test_deriva_no_booleana_no_es_evaluable():
    assert _memoria([_elemento([_verif()])], resultados={"cumple_deriva": None}).estado == "NO EVALUABLE"


def test_elemento_sin_verificaciones_no_es_evaluable():
    m = _memoria([_elemento([_verif()]), _elemento([])])
    assert m.estado == "NO EVALUABLE"
    assert m.pendientes == ["Vigas nivel 1: sin verificaciones"]


def test_una_falla_es_no_cumple_aunque_falten_datos():
    # Una verificación fallida ya es un resultado: no se oculta detrás de NO EVALUABLE.
    assert _memoria([_elemento([_verif(False)])], resultados={}).estado == "NO CUMPLE"


def test_deriva_no_aplica_con_razon():
    m = _memoria([_elemento([_verif()])], resultados={}, deriva_no_aplica="Evaluación geotécnica")
    assert m.estado == "CUMPLE"


@pytest.mark.parametrize("razon", ["", "   "])
def test_deriva_no_aplica_exige_razon(razon):
    with pytest.raises(ValidationError):
        _memoria([_elemento([_verif()])], resultados={}, deriva_no_aplica=razon)


def test_no_se_puede_evaluar_y_declarar_no_aplicable():
    with pytest.raises(ValidationError):
        _memoria([_elemento([_verif()])], resultados={"cumple_deriva": True}, deriva_no_aplica="No aplica")


def test_json_y_html_conservan_no_evaluable():
    m = _memoria([])
    d = json.loads(m.a_json())
    assert d["estado"] == "NO EVALUABLE" and d["cumple"] is None and d["pendientes"]
    h = m.a_html()
    assert "<b>NO EVALUABLE</b>" in h and "<b>CUMPLE</b>" not in h
    assert "No se puede declarar el cumplimiento" in h


def test_esquema_sube_de_version():
    assert _memoria([_elemento([_verif()])]).esquema == "structai.memoria_calculo/0.2"


def test_una_memoria_con_elementos_sin_disenar_no_aprueba():
    """#815: los elementos que fallan no tienen fila en `diseno`; con el resto aprobado la memoria decía CUMPLE."""
    m = _memoria([_elemento([_verif()])])
    assert m.estado == "CUMPLE"
    con = m.model_copy(update={"fallas_diseno": ["Columnas del piso 1 (250 mm): ningún refuerzo cumple"]})
    assert con.estado == "NO CUMPLE" and con.cumple is False and json.loads(con.a_json())["cumple"] is False


def test_cumple_no_contradice_los_numeros_826():
    base = dict(nombre="Flexión", unidad="kN·m", referencia="C.9.3")
    for d, c in ((100, 10), (1, 0), (float("nan"), 1), (1, float("inf"))):
        with pytest.raises(ValueError):
            mc.Verificacion(demanda=d, capacidad=c, cumple=True, **base)
    assert mc.Verificacion(demanda=300, capacidad=350, cumple=True, **base).cumple             # un mínimo: 300 pedidos, 350 dispuestos
    assert mc.Verificacion(demanda=100 + 1e-7, capacidad=100, cumple=True, **base).cumple      # redondeo
    assert not mc.Verificacion(demanda=1, capacidad=2, cumple=False, **base).cumple


def test_cumple_tampoco_se_contradice_en_la_frontera_ni_al_cambiar_un_dato_826():
    base = dict(nombre="Flexión", unidad="kN·m", referencia="C.9.3", cumple=True)
    for d, c in ((9e-7, 0.0), (9e-7, 1e-8)):
        with pytest.raises(ValueError):
            mc.Verificacion(demanda=d, capacidad=c, **base)
    v = mc.Verificacion(demanda=1, capacidad=2, **base)
    with pytest.raises(ValueError):
        v.demanda = 100
