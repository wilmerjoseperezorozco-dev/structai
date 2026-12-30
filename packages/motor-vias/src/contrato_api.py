"""Salida con contrato uniforme de motor-vias (#357).

Se agrega a /vias/geometrico y /vias/pavimentos como campo `resultados`, sin quitar los campos de siempre: una entrada
por restricción verificada y, en pavimentos, los espesores y el número estructural.
"""
from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

_UNIDADES = {"friccion": "adimensional", "radio": "m", "ancho": "m", "velocidad": "km/h", "peralte": "%", "pendiente": "%", "bombeo": "%",
             "espesor": "cm", "cbr": "%"}


def _clave(nombre: str) -> str:
    t = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")


def _unidad(nombre: str) -> str:
    n = _clave(nombre)
    return next((u for k, u in _UNIDADES.items() if k in n), "según la restricción")


def _restricciones(rs: list[dict], manual: str, supuestos: list[str]) -> dict[str, ResultadoMotor]:
    out = {}
    for r in rs:
        nombre = str(r.get("nombre", "restriccion"))
        limite = {k: r[k] for k in ("minimo", "maximo", "rango") if k in r}
        lado = ("≥ mínimo" if "minimo" in limite else "≤ máximo" if "maximo" in limite else "dentro del rango")
        extra = {k: v for k, v in r.items() if k not in ("nombre", "valor", "cumple", "referencia", *limite)}
        clave = _clave(nombre)
        n = 2
        while clave in out:
            clave, n = f"{_clave(nombre)}_{n}", n + 1
        out[clave] = ResultadoMotor(
            valor={"valor": r.get("valor"), **limite, "cumple": r.get("cumple"), **extra},
            unidad_si=_unidad(nombre), ecuacion=f"{nombre}: valor de diseño {lado}",
            referencia_normativa=f"{manual}, {r['referencia']}" if r.get("referencia") else manual,
            supuestos=supuestos, en_borde_dominio=False,
            advertencias=([] if r.get("cumple") else ["No cumple: revise el parámetro antes de seguir."]))
    return out


def geometrico_con_contrato(resultado: dict, req) -> dict[str, ResultadoMotor]:
    sup = [f"vía {req.tipo_via.value if hasattr(req.tipo_via, 'value') else req.tipo_via}, "
           f"terreno {req.topografia.value if hasattr(req.topografia, 'value') else req.topografia}",
           f"velocidad de diseño {req.velocidad_diseno:g} km/h; TPD {req.volumen_transito}",
           "solo se verifican los parámetros enviados"]
    return _restricciones(resultado.get("restricciones_aplicadas", []),
                          "Manual de Diseño Geométrico de Carreteras INVIAS 2008 (bombeo según actualización 2025)", sup)


_MODO_TRANSITO = {"esal_declarado": "declarado", "tpd_con_n_y_r": "estimado desde el TPD con n y r",
                  "tpd_y_factor_proyeccion": "estimado desde el TPD con factor de proyección"}


def pavimento_con_contrato(resultado: dict, req) -> dict[str, ResultadoMotor]:
    tipo = str(resultado.get("tipo_pavimento", ""))
    rigido = "concreto" in tipo.lower() or "rigido" in _clave(tipo)
    sup = [f"pavimento {tipo}", f"ESAL = {resultado['transito']['esals_millones']:.6g} millones ({_MODO_TRANSITO[resultado['transito']['modo']]}); CBR subrasante = {req.cbr_subrasante:g} %",
           (("confiabilidad por defecto según el tipo de vía" if req.confiabilidad is None else f"confiabilidad {req.confiabilidad:g} %")
            + f"; serviciabilidad final {req.serviciabilidad_final:g}") if rigido else
           "SN requerido de una tabla ESAL–CBR con coeficientes de capa fijos: la confiabilidad y los módulos no intervienen"]
    adv = (["Pavimento rígido: espesor de losa con la ecuación AASHTO-93, pendiente de validación por un ingeniero de "
            "pavimentos (#106)."] if rigido else [])
    adv += [t for t in resultado.get("sugerencias", []) if t.startswith(("No entran en el cálculo", "CBR "))]
    ecuacion = ("log10 W18 = f(D, Δserviciabilidad, S'c, Cd, J, Ec, k, ZR·So) (AASHTO-93, pavimento rígido); D es el espesor de losa"
                if rigido else "SN = a1·D1 + a2·m2·D2 + a3·m3·D3 (AASHTO-93), espesores por capa")
    out = {"estructura": ResultadoMotor(
        valor={"rodadura_cm": resultado.get("espesor_rodadura"), "base_cm": resultado.get("espesor_base"),
               "subbase_cm": resultado.get("espesor_subbase"), "total_cm": resultado.get("espesor_total"),
               "numero_estructural": None if rigido else resultado.get("numero_estructural"),     # el SN no aplica al rígido
               "espesor_equivalente_concreto_cm": resultado.get("espesor_equivalente_concreto"),
               "cumple": resultado.get("cumple")},
        unidad_si="cm", ecuacion=ecuacion,
        referencia_normativa="AASHTO Guide for Design of Pavement Structures 1993; INVIAS, Manual de diseño de pavimentos",
        supuestos=sup, en_borde_dominio=rigido, advertencias=adv)}
    out.update(_restricciones(resultado.get("restricciones", []), "INVIAS, Manual de diseño de pavimentos", sup))
    return out
