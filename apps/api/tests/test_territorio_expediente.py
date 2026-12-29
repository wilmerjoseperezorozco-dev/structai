"""#1516: el territorio entra al expediente con fuente, sin confirmar, y nunca rellena lo que solo da el estudio de suelos."""
from __future__ import annotations

import pytest
import solicitudes_validas as sv
from test_robustez_entradas import CASOS, cliente  # noqa: F401  (fixture; importa main.py)

import territorio_expediente as te
from contrato_motor.expediente import Dato, Expediente, catalogo_chat, ejecutar, preparar

ESPECTRO = catalogo_chat()["espectro_nsr10"]
ESQUEMA, COMP = next((e, c) for p, e, c in CASOS if p == ESPECTRO.ruta)
# Municipios de control, leídos del Apéndice A-4
CONTROL = {"08001": ("Barranquilla", 0.10, 0.10), "11001": ("Bogotá D. C.", 0.15, 0.20), "05001": ("Medellín", 0.15, 0.20),
           "76001": ("Cali", 0.25, 0.25), "44001": ("Riohacha", 0.10, 0.15), "88001": ("San Andrés", 0.10, 0.10)}


def _valores(t):
    return {d.magnitud: d.valor for d in t.datos}


def _del_usuario(magnitud, valor):
    return Dato(magnitud=magnitud, valor=valor, unidad="-", origen="usuario", prueba="lo escribió el usuario", confirmado=True)


@pytest.mark.parametrize("codigo", CONTROL)
def test_municipios_de_control(codigo):
    v = _valores(te.datos_de_municipio(codigo, confirmado=True, prueba="control"))
    assert (v["municipio"], v["coef_aceleracion_aa"], v["coef_velocidad_av"]) == CONTROL[codigo]
    assert v["zona_amenaza_sismica"] == {"08001": "Baja", "88001": "Baja", "76001": "Alta"}.get(codigo, "Intermedia")


def test_los_1117_municipios_del_apendice_salen_igual_que_en_la_tabla():
    filas = te.a4._datos()["municipios"]
    assert len(filas) == 1117
    for f in filas:
        v = _valores(te.datos_de_municipio(f["codigo"], confirmado=True, prueba="tabla"))
        assert (v["coef_aceleracion_aa"], v["coef_velocidad_av"]) == (f["aa"], f["av"])


def test_un_codigo_que_no_esta_no_se_estima():
    with pytest.raises(te.a4.MunicipioNoEncontrado):
        te.datos_de_municipio("99999", confirmado=True, prueba="control")


def test_desde_la_ficha_entra_sin_confirmar_y_sin_coordenada():
    t = te.desde_ficha({"punto": {"lat": 10.98, "lon": -74.80}, "municipio": {"codigo_municipio": "08001", "aa_sgc": 0.1, "av_sgc": 0.1}})
    assert t.datos and not any(d.confirmado for d in t.datos) and t.advertencias == ()
    assert "10.98" not in t.model_dump_json() and "74.8" not in t.model_dump_json()
    assert not {d.magnitud for d in t.datos} & set(t.no_incluye) and "perfil_suelo_clase" in t.no_incluye


def test_con_varios_municipios_no_hay_datos():
    c = [{"codigo_municipio": "08001", "municipio": "BARRANQUILLA", "departamento": "ATLÁNTICO"},
         {"codigo_municipio": "08758", "municipio": "SOLEDAD", "departamento": "ATLÁNTICO"}]
    t = te.desde_ficha({"punto": {}, "municipio": None, "municipios_candidatos": c})
    assert t.datos == () and len(t.candidatos) == 2


def test_si_el_sgc_y_la_norma_difieren_se_advierte_y_manda_la_norma():
    t = te.datos_de_municipio("76001", confirmado=False, prueba="control", aa_sgc=0.20, av_sgc=0.25)
    assert _valores(t)["coef_aceleracion_aa"] == 0.25
    assert any("A4-SGC" in a for a in t.advertencias)


def test_flujo_completo_hasta_el_espectro(cliente):  # noqa: F811
    todos = frozenset(sv.resolver(ESQUEMA, COMP)["properties"])

    def invocar(ruta, args):
        return cliente.post(ruta, json=args)

    def estado(exp):
        p = preparar(ESPECTRO, exp, ESQUEMA, COMP, acepta_asumidos=todos)
        return p, ejecutar(p, ESPECTRO, invocar).resultado

    propuesto = te.datos_de_municipio("08001", confirmado=False, prueba="mapa")
    exp, _ = te.incorporar(Expediente(), propuesto)
    p, r = estado(exp)                                         # el territorio solo no alcanza: falta el suelo
    assert p.estado == "FALTAN_DATOS" and r is None and {f.campo for f in p.faltantes} == {"perfil_suelo", "grupo_uso"}
    for d in (_del_usuario("perfil_suelo_clase", "D"), _del_usuario("grupo_uso", "I")):
        exp, _ = exp.con(d)
    p, r = estado(exp)
    assert p.estado == "POR_CONFIRMAR" and r is None

    exp, retirados = te.incorporar(exp, te.datos_de_municipio("08001", confirmado=True, prueba="mapa, aceptado por el usuario"))
    p, r = estado(exp)
    assert p.estado == "LISTA" and p.argumentos["codigo_dane"] == "08001" and not {"aa", "av", "municipio"} & set(p.argumentos)
    assert r.status_code == 200 and (r.json()["aa"], r.json()["av"]) == (0.10, 0.10) and retirados == []

    sa = Dato(magnitud="sa_meseta_g", valor=r.json()["sa_meseta_g"], unidad="g", origen="motor", prueba="/geopot/espectro", confirmado=True,
              depende_de=tuple(d.clave for d in p.usados))
    exp, _ = exp.con(sa)
    exp, retirados = te.incorporar(exp, te.datos_de_municipio("76001", confirmado=True, prueba="corregido por el usuario"))
    assert retirados == ["proyecto/sa_meseta_g"] and exp.buscar("coef_aceleracion_aa").valor == 0.25


def test_un_municipio_propuesto_no_pisa_el_confirmado():
    exp, _ = te.incorporar(Expediente(), te.datos_de_municipio("08001", confirmado=True, prueba="usuario"))
    with pytest.raises(ValueError, match="confirmado"):
        te.incorporar(exp, te.datos_de_municipio("76001", confirmado=False, prueba="mapa"))
