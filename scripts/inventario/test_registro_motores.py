import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import registro_motores as rm


def _motor(**kw):
    base = dict(id="x", prefijo="/x", paquete="motor-x", endpoints=[], pruebas_paquete=1, pruebas_router=1, en_ci=True, condicion_3=True)
    base.update(kw)
    return base


def test_endpoints_detecta_limite_y_422_y_excluye_salud():
    texto = ('@router.get("/salud")\ndef s(): ...\n'
             '@router.post("/a")\n@limiter.limit("10/minute")\ndef a():\n    raise HTTPException(status_code=422)\n'
             '@router.post("/b")\ndef b(): ...\n')
    eps = rm._endpoints(texto)
    assert [e["ruta"] for e in eps] == ["/a", "/b"]
    assert eps[0]["limite"] and eps[0]["falla_422"] and not eps[1]["limite"] and not eps[1]["falla_422"]


_CAB = '@router.post("/a", summary="x")\n'


def _uno(texto):
    (e,) = rm._endpoints(texto)
    return e


def test_comentarios_y_docstrings_no_demuestran_nada_1376():
    e = _uno(_CAB + 'def a():\n    """Responde 422 y usa limiter.limit(10)."""\n    # raise HTTPException(status_code=422); limiter.limit("1/s")\n    return 422\n')
    assert e["limite"] is False and e["falla_422"] is False
    assert rm._condicion_3([e], True) is False


def test_el_limitador_de_otra_funcion_no_cuenta_1376():
    texto = (_CAB + 'def a():\n    raise HTTPException(status_code=422)\n\n'
             '@limiter.limit("5/minute")\ndef ayudante(): ...\n')
    assert _uno(texto)["limite"] is False


def test_ruta_con_limite_y_rechazo_reales_pasa_1376():
    e = _uno(_CAB + '@limiter.limit(LIMITE)\nasync def a():\n    try:\n        return f()\n    except ValueError as x:\n'
                    '        raise HTTPException(status_code=422, detail=str(x))\n')
    assert rm._condicion_3([e], True) is True and rm._condicion_3([e], False) is False


def test_el_rechazo_puede_estar_en_una_funcion_del_mismo_router_1376():
    ayuda = 'def _llamar(f):\n    try:\n        return f()\n    except ValueError as e:\n        raise HTTPException(422, str(e))\n\n'
    assert _uno(ayuda + _CAB + 'def a():\n    return _llamar(g)\n')["falla_422"] is True
    assert _uno(ayuda + _CAB + 'def a():\n    return g()\n')["falla_422"] is False              # existe, pero no la llama
    assert _uno(_CAB + 'def a():\n    def interna():\n        raise HTTPException(422)\n    return 1\n')["falla_422"] is False


def test_un_codigo_que_no_es_literal_queda_sin_demostrar_1376():
    e = _uno(_CAB + '@limiter.limit("1/s")\ndef a():\n    raise HTTPException(status_code=codigo)\n')
    assert e["falla_422"] is None and rm._condicion_3([e], True) is None
    assert "| ? |" in rm.renderizar([_motor(condicion_3=None)], {})
    assert _uno(_CAB + 'def a():\n    raise HTTPException(status_code=404)\n')["falla_422"] is False


def test_una_ruta_no_literal_detiene_el_inventario_1376():
    with pytest.raises(rm.ErrorRegistro):
        rm._endpoints('@router.post(RUTA)\ndef a(): ...\n')


def test_un_si_en_condicion_4_exige_revision_y_fecha():
    m = [_motor()]
    assert rm.validar_atestaciones(m, {"x": {"condicion_4": {"valor": True, "evidencia": "llamada"}}})
    assert not rm.validar_atestaciones(m, {"x": {"condicion_4": {"valor": True, "evidencia": "e", "revision": "r", "fecha": "2026-11-10"}}})


def test_un_si_sin_evidencia_se_rechaza_y_un_motor_desconocido_tambien():
    m = [_motor()]
    assert rm.validar_atestaciones(m, {"x": {"condicion_1": {"valor": True}}})
    assert rm.validar_atestaciones(m, {"y": {}})


def test_sin_atestar_es_interrogante_nunca_si():
    assert rm._celda(None, "condicion_1") == "?" and rm._celda({"condicion_1": {"valor": False}}, "condicion_1") == "no"


def test_el_conteo_de_completos_exige_las_cuatro():
    a = {"x": {c: {"valor": True, "evidencia": "e", "revision": "r", "fecha": "f"} for c in rm.CONDICIONES}}
    assert "1 de 1 motores inventariados" in rm.renderizar([_motor()], a)
    a["x"]["condicion_2"]["valor"] = False
    assert "0 de 1 motores inventariados" in rm.renderizar([_motor()], a)


def test_denominador_es_el_inventario_y_el_umbral_va_aparte_1092():
    motores = [_motor()] + [dict(_motor(), id=f"m{i}") for i in range(12)]          # 13 motores ≠ UMBRAL_DAG
    a = {"x": {c: {"valor": True, "evidencia": "e", "revision": "r", "fecha": "f"} for c in rm.CONDICIONES}}
    txt = rm.renderizar(motores, a)
    assert len(motores) != rm.UMBRAL_DAG
    assert f"1 de {len(motores)} motores inventariados" in txt
    assert f"se requieren {rm.UMBRAL_DAG}" in txt and f"faltan {rm.UMBRAL_DAG - 1}" in txt


def test_el_documento_versionado_esta_al_dia():
    assert rm.main(["--verificar"]) == 0


def test_descubre_todo_router_de_motor_aunque_no_tenga_contrato_1338():
    ids = {m["id"] for m in rm.descubrir()}
    assert {"resistencia", "estatica", "fluidos", "suelos"} <= ids
    con_router = {r.stem for r in rm.RUTAS.glob("*.py") if "APIRouter(" in r.read_text(encoding="utf-8")}
    assert ids == con_router and "__init__" not in ids


def test_un_router_sin_dueno_claro_detiene_el_inventario_1338():
    duenos = {"/a": "motor-a", "/b": "motor-b"}
    assert rm._paquete_del_router("a.py", "/a", {"motor-a", "motor-b"}, duenos) == "motor-a"
    for prefijo, cargados in ((None, {"motor-a"}), ("/a", {"motor-b"}), ("/nuevo", {"motor-a"}), ("/a", set())):
        with pytest.raises(rm.ErrorRegistro):
            rm._paquete_del_router("x.py", prefijo, cargados, duenos)


def test_pendiente_no_es_lo_mismo_que_comprobado_que_no_1180():
    fila = {"valor": False, "evidencia": "falta la llamada real"}
    assert rm._celda({"condicion_4": fila}, "condicion_4") == "no"
    assert rm._celda({"condicion_4": {**fila, "estado": "pendiente"}}, "condicion_4") == "pendiente"
    assert rm._celda({}, "condicion_4") == "?"
    m = [_motor()]
    assert not rm.validar_atestaciones(m, {"x": {"condicion_4": {**fila, "estado": "pendiente"}}})
    assert rm.validar_atestaciones(m, {"x": {"condicion_4": {**fila, "estado": "quizas"}}})
    assert rm.validar_atestaciones(m, {"x": {"condicion_4": {
        "valor": True, "estado": "pendiente", "evidencia": "e", "revision": "r", "fecha": "2026-12-28"}}})


def test_la_matriz_separa_desplegado_de_verificado_1180():
    import matriz_madurez as mm
    assert mm._operacion(None) == "?"
    assert mm._operacion({"valor": True}) == "en producción verificado"
    assert mm._operacion({"valor": False, "estado": "pendiente", "desplegado": {"commit": "a"}}) == "desplegado, sin verificar con llamada real"
    assert mm._operacion({"valor": False, "estado": "pendiente"}) == "despliegue sin comprobar"
    assert mm._operacion({"valor": False}) == "no desplegado"


def test_el_valor_atestado_es_un_booleano_estricto_613():
    m = [{"id": "x"}]
    for v in (1, 0, "true", None):
        assert rm.validar_atestaciones(m, {"x": {"condicion_4": {"valor": v, "evidencia": "e"}}}), v
    assert not rm.validar_atestaciones(m, {"x": {"condicion_4": {"valor": False}}})
