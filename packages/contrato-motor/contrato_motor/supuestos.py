"""Qué supuso o dejó de revisar un motor porque faltaba un dato opcional (#1508). No calcula ni cambia ningún resultado.

El esquema dice los valores por defecto. Lo que el motor resuelve por dentro cuando el dato es nulo no se ve en el esquema:
está escrito, ruta por ruta, en `supuestos_motor.json`.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping

from .compuerta import Asumido, _revisar

CABECERA = "X-StructAI-Supuestos"
MAXIMO_CABECERA = 6000          # bytes: el balanceador corta la respuesta si las cabeceras pasan de unos 10 kB
_INDICE = re.compile(r"\[\d+\]")


@lru_cache(maxsize=1)
def declarados() -> dict[str, dict[str, dict[str, Any]]]:
    return json.loads(Path(__file__).with_name("supuestos_motor.json").read_text(encoding="utf-8"))["rutas"]


def supuestos_de(ruta: str, esquema: Mapping[str, Any], argumentos: Any, componentes: Mapping[str, Any] | None = None) -> list[Asumido]:
    """Valores por defecto del contrato, y lo que el motor hace con cada dato opcional que no se dio."""
    _, _, _, por_defecto, ausentes = _revisar(esquema, argumentos, componentes or esquema.get("$defs", {}), "")
    del_motor = declarados().get(ruta, {})
    salida = list(por_defecto)
    for campo in ausentes:
        d = del_motor.get(_INDICE.sub("[]", campo))
        if d and ("cuando" not in d or any(argumentos.get(c) is not None for c in d["cuando"])):
            salida.append(Asumido(campo=campo, valor=None, tipo=d["tipo"], nombre=d["nombre"], texto=d["texto"]))
    return salida


def cabecera(supuestos: list[Asumido]) -> str:
    """JSON en ASCII. Las piezas repetidas de una lista se dicen una vez; si no cabe todo, `omitidos` dice cuántos faltan."""
    vistos: dict[str, dict[str, Any]] = {}
    for a in sorted(supuestos, key=lambda a: a.tipo == "por_defecto"):      # primero lo que el contrato no muestra
        d = {"campo": _INDICE.sub("[]", a.campo), "nombre": a.nombre or a.campo, "tipo": a.tipo,
             "texto": a.texto or json.dumps(a.valor, ensure_ascii=False)}
        vistos.setdefault(json.dumps(d), d)
    lista = list(vistos.values())
    cabe = len(lista)
    while True:
        s = json.dumps({"lista": lista[:cabe], "omitidos": len(lista) - cabe}, separators=(",", ":"))
        if len(s) <= MAXIMO_CABECERA or cabe == 0:
            return s
        cabe -= 1
