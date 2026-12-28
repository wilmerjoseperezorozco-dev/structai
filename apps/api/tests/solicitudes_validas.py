"""Solicitudes válidas por endpoint y cambios de un solo campo (#1341, #1356).

`datos/solicitudes_validas.json` guarda cuerpos que hoy responden 200: los graba de las pruebas de los routers
`scripts/mantenimiento/grabar_solicitudes.py` y los que ninguna prueba enviaba se escribieron a mano. Son datos de prueba:
no dicen que el resultado sea correcto, solo sirven de punto de partida para cambiar un campo a la vez.
"""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path
from typing import Any, Iterator

ARCHIVO = Path(__file__).parent / "datos" / "solicitudes_validas.json"
Ruta = tuple


def cargar() -> dict[str, list[dict]]:
    return json.loads(ARCHIVO.read_text(encoding="utf-8"))


def resolver(s: dict, comp: dict) -> dict:
    while "$ref" in s:
        s = comp[s["$ref"].split("/")[-1]]
    return resolver(s["allOf"][0], comp) if len(s.get("allOf", [])) == 1 else s


def opciones(s: dict, comp: dict) -> list[dict]:
    """Las variantes de un esquema, con anyOf/oneOf anidados aplanados."""
    s = resolver(s, comp)
    for k in ("anyOf", "oneOf"):
        if k in s:
            return [o for x in s[k] for o in opciones(x, comp)]
    return [s]


def _encaja(s: dict, v: Any, comp: dict) -> bool:
    """¿Esta variante describe el valor? Basta para elegir la rama: tipo, const, enum, campos obligatorios y discriminadores."""
    if "const" in s:
        return v == s["const"]
    if "enum" in s:
        return v in s["enum"]
    t = s.get("type")
    if "properties" in s or t == "object":
        props = s.get("properties", {})
        if not isinstance(v, dict) or any(r not in v for r in s.get("required", [])):
            return False
        if s.get("additionalProperties") is False and set(v) - set(props):
            return False
        return all(any(_encaja(o, v[k], comp) for o in opciones(p, comp)) for k, p in props.items()
                   if k in v and any("const" in o or "enum" in o for o in opciones(p, comp)))
    if t == "array":
        return isinstance(v, list)
    numero = isinstance(v, (int, float)) and not isinstance(v, bool)
    return {"number": numero, "integer": numero, "string": isinstance(v, str), "boolean": isinstance(v, bool),
            "null": v is None}.get(t, True)


def hojas(s: dict, v: Any, comp: dict, ruta: Ruta = ()) -> Iterator[tuple[Ruta, Any, list[dict]]]:
    """(ruta, valor, variantes) de cada dato escalar del cuerpo. De una lista larga mira solo el primer elemento."""
    ops = opciones(s, comp)
    rama = next((o for o in ops if _encaja(o, v, comp)), None)
    if rama is None:
        return
    if isinstance(v, dict):
        for k, p in rama.get("properties", {}).items():
            if k in v:
                yield from hojas(p, v[k], comp, ruta + (k,))
    elif isinstance(v, list):
        prefijo = rama.get("prefixItems")
        pares = zip(prefijo, v) if prefijo else [(rama.get("items", {}), v[0])] if v else []
        for i, (p, x) in enumerate(pares):
            yield from hojas(p, x, comp, ruta + (i,))
    else:
        yield ruta, v, ops


def cambiar(cuerpo: dict, ruta: Ruta, valor: Any) -> dict:
    c = copy.deepcopy(cuerpo)
    d = c
    for k in ruta[:-1]:
        d = d[k]
    d[ruta[-1]] = valor
    return c


def nombre(ruta: Ruta) -> str:
    return ".".join("[]" if isinstance(k, int) else str(k) for k in ruta)


def invalidos(ops: list[dict]) -> Iterator[tuple[str, Any]]:
    """Valores que el propio contrato prohíbe para esta hoja. No supone nada que el esquema no diga."""
    nums = [o for o in ops if o.get("type") in ("number", "integer")]
    if nums:
        minimos = [o["exclusiveMinimum"] if "exclusiveMinimum" in o else o["minimum"] - 1 if "minimum" in o else None for o in nums]
        maximos = [o["exclusiveMaximum"] if "exclusiveMaximum" in o else o["maximum"] + 1 if "maximum" in o else None for o in nums]
        if None not in minimos:
            yield "bajo el mínimo", min(minimos)
        if None not in maximos:
            yield "sobre el máximo", max(maximos)
        yield "NaN", math.nan
        yield "infinito", math.inf
        yield "texto NaN", "NaN"
    elif any("enum" in o or "const" in o for o in ops) and not any(o.get("type") == "string" and "enum" not in o and "const" not in o for o in ops):
        yield "fuera de la lista", "__no_existe__"


def fallas_de_rechazo(enviar: Any, esquema: dict, comp: dict, cuerpos: list[dict]) -> tuple[int, list[str]]:
    """Cambia un solo dato por uno que el contrato prohíbe y exige 422. `enviar(cuerpo)` manda el JSON tal cual (con NaN e Infinity)."""
    vistos: set[tuple[str, str]] = set()
    fallas = []
    for cuerpo in cuerpos:
        for ruta, _, ops in hojas(esquema, cuerpo, comp):
            for clase, malo in invalidos(ops):
                clave = (nombre(ruta), clase)
                if clave in vistos:
                    continue
                vistos.add(clave)
                r = enviar(cambiar(cuerpo, ruta, malo))
                if r.status_code != 422:
                    fallas.append(f"{clave[0]} {clase} ({malo}): {r.status_code} {r.text[:120]}")
    return len(vistos), fallas


def alternos(v: Any, ops: list[dict]) -> list[Any]:
    """Otros valores plausibles para la misma hoja; el endpoint dirá con 422 cuáles no son válidos."""
    lista = [x for o in ops for x in o.get("enum", [])]
    if lista:
        candidatos: list[Any] = lista[:8]
    elif isinstance(v, bool):
        candidatos = [not v]
    elif isinstance(v, (int, float)):
        entero = not any(o.get("type") == "number" for o in ops)
        candidatos = [v + 1, v - 1, v * 2, v + 5] if entero else [v * 1.1, v * 0.9, v * 2, v * 0.5, 1.0, 0.1, -0.1]
    else:
        candidatos = [v + " bis"] if isinstance(v, str) else []
    return [x for x in candidatos if x != v]


def aplanar(o: Any, ruta: Ruta = ()) -> Iterator[tuple[Ruta, Any]]:
    if isinstance(o, dict):
        for k, v in o.items():
            yield from aplanar(v, ruta + (k,))
    elif isinstance(o, list):
        yield ruta + ("#",), len(o)
        for i, v in enumerate(o):
            yield from aplanar(v, ruta + (i,))
    else:
        yield ruta, o


def _salida(r: Any) -> dict[Ruta, Any]:
    if "json" in r.headers.get("content-type", ""):
        return dict(aplanar(r.json()))
    return {("bytes",): len(r.content)}


def efectos(enviar: Any, cuerpo: dict, hojas_: list, ya: set[str]) -> dict[str, bool]:
    """Por cada hoja con al menos un valor alterno aceptado: ¿cambia algo de la respuesta? Ignora lo que varía al repetir (uuid, hora)."""
    r1, r2 = enviar(cuerpo), enviar(cuerpo)
    if r1.status_code != 200:
        return {}
    a, b = _salida(r1), _salida(r2)
    ruido = {k for k in a if a[k] != b.get(k)}
    base = {k: v for k, v in a.items() if k not in ruido}
    res: dict[str, bool] = {}
    for ruta, v, ops in hojas_:
        n = nombre(ruta)
        if n in ya or res.get(n):
            continue
        for x in alternos(v, ops):
            r = enviar(cambiar(cuerpo, ruta, x))
            if r.status_code == 200:
                res[n] = {k: z for k, z in _salida(r).items() if k not in ruido} != base
                if res[n]:
                    break
    return res


