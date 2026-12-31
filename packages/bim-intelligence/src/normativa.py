"""Qué se puede afirmar de la vigencia de un fragmento normativo a partir de sus metadatos (#1351).

El RAS sigue existiendo; lo sustituido es su versión de la Resolución 1096 de 2000 («RAS 2000»), que derogó la Resolución 0330
de 2017. Este módulo no comprueba la vigencia: solo impide que se afirme sin acto y año.
"""
from __future__ import annotations

import re

_RAS_HISTORICO = re.compile(r"RAS[\s-]*2000|(?:resoluci[oó]n|res\.?)\s*(?:n[o°º.]*\s*)?1096", re.I)


def estado_normativo(payload: dict) -> dict:
    """{acto, anio, vigencia} de un fragmento. `vigencia` nunca dice «vigente»: ese dato no está en el corpus."""
    acto, anio = payload.get("norm_act"), payload.get("norm_year")
    # el título solo identifica el fragmento si no hay acto: «Comparación con RAS 2000» de la Res. 0330 no es la norma derogada (#1351)
    campos = ("norm_act", "norm_type") if acto else ("norm_type", "title")
    identidad = " ".join(str(payload.get(c) or "") for c in campos)
    if _RAS_HISTORICO.search(identidad):
        vigencia = "no vigente: marco de la Resolución 1096 de 2000, derogado por la Resolución 0330 de 2017"
    elif acto and anio:
        vigencia = f"sin comprobar: {acto} de {anio} según los metadatos; confirme si fue modificado"
    else:
        vigencia = "desconocida: el fragmento no indica acto o año"
    return {"acto": acto, "anio": anio, "vigencia": vigencia}
