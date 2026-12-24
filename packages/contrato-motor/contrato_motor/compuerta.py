"""Compuerta de invocación (EXPERIMENTAL, FZ3): decide si una solicitud está completa ANTES de llamar a un motor.

Ningún modelo de lenguaje invoca motores hoy. Si algún día lo hace, esta función se interpone: lee el JSON Schema del
endpoint y devuelve LISTA, FALTAN_DATOS o RECHAZADA. No completa ni adivina nada. Los valores por defecto que el motor
usaría se listan en `asumidos`, para que quien pregunta los vea antes de calcular.

No sustituye la validación del motor (rangos, listas cerradas y reglas entre campos): la precede.
"""
from __future__ import annotations

import math
from typing import Any, Literal, Mapping

from pydantic import BaseModel, ConfigDict


class Asumido(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    campo: str
    valor: Any
    tipo: Literal["por_defecto", "supone", "no_revisa"] = "por_defecto"
    nombre: str = ""
    texto: str = ""          # qué supone o qué deja sin revisar, cuando el contrato no lo muestra (#1508)


class RevisionInvocacion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    estado: Literal["LISTA", "FALTAN_DATOS", "RECHAZADA"]
    faltantes: list[str]
    desconocidos: list[str]
    tipo_invalido: list[str]
    asumidos: list[Asumido]


# faltantes, desconocidos, tipo inválido (ruta, valor), asumidos, opcionales sin dato ni valor por defecto
Hallazgos = tuple[list[str], list[str], list[tuple[str, Any]], list[Asumido], list[str]]


def _resolver(s: Mapping[str, Any], comp: Mapping[str, Any]) -> Mapping[str, Any]:
    while True:
        if "$ref" in s:
            s = comp[s["$ref"].rsplit("/", 1)[-1]]
        elif len(s.get("allOf", [])) == 1:
            s = s["allOf"][0]
        else:
            return s


def _tipo_ok(s: Mapping[str, Any], v: Any) -> bool:
    if "const" in s:
        return type(v) is type(s["const"]) and v == s["const"]
    if "enum" in s:
        return any(type(v) is type(e) and v == e for e in s["enum"])
    t = s.get("type")
    if t in ("number", "integer"):  # True es un int en Python: aquí no cuenta como número
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and (t == "number" or v == int(v))
    if t == "object" or "properties" in s:
        return isinstance(v, Mapping)
    return {"string": isinstance(v, str), "boolean": isinstance(v, bool), "null": v is None,
            "array": isinstance(v, (list, tuple))}.get(t, True) if isinstance(t, str) else True


def _une(partes: list[Hallazgos]) -> Hallazgos:
    return ([x for p in partes for x in p[0]], [x for p in partes for x in p[1]],
            [x for p in partes for x in p[2]], [x for p in partes for x in p[3]], [x for p in partes for x in p[4]])


def _revisar(s: Mapping[str, Any], v: Any, comp: Mapping[str, Any], ruta: str) -> Hallazgos:
    s = _resolver(s, comp)
    for k in ("anyOf", "oneOf"):
        if k in s:  # primero que sea de la misma clase (objeto, lista, número); luego, la variante con menos problemas en total
            ramas = [_revisar(o, v, comp, ruta) for o in s[k]]
            propio = ruta or "(cuerpo)"
            return min(ramas, key=lambda h: (any(r == propio for r, _ in h[2]), len(h[0]) + len(h[1]) + len(h[2])))
    if not _tipo_ok(s, v):
        return [], [], [(ruta or "(cuerpo)", v)], [], []
    if isinstance(v, Mapping):
        props, extra = s.get("properties", {}), s.get("additionalProperties")
        pre = f"{ruta}." if ruta else ""
        partes: list[Hallazgos] = [(
            [pre + k for k in s.get("required", []) if k not in v],
            [pre + str(k) for k in v if k not in props] if props and not extra else [],
            [],
            [Asumido(campo=pre + k, valor=p["default"]) for k, p in props.items() if k not in v and p.get("default") is not None],
            [pre + k for k, p in props.items() if v.get(k) is None and k not in s.get("required", []) and p.get("default") is None],
        )]
        partes += [_revisar(props[k], x, comp, pre + str(k)) for k, x in v.items() if k in props]
        if isinstance(extra, Mapping):
            partes += [_revisar(extra, x, comp, pre + str(k)) for k, x in v.items() if k not in props]
        return _une(partes)
    if isinstance(v, (list, tuple)):
        prefijo = s.get("prefixItems", [])
        return _une([_revisar(prefijo[i] if i < len(prefijo) else s.get("items", {}), x, comp, f"{ruta}[{i}]") for i, x in enumerate(v)])
    return [], [], [], [], []


def revisar_invocacion(esquema: Mapping[str, Any], argumentos: Any, componentes: Mapping[str, Any] | None = None) -> RevisionInvocacion:
    """¿Se puede llamar al motor con estos argumentos? `componentes` son los `components.schemas` del OpenAPI (o `$defs`)."""
    faltan, sobran, tipo, asumidos, _ = _revisar(esquema, argumentos, componentes or esquema.get("$defs", {}), "")
    estado = "RECHAZADA" if sobran or tipo else "FALTAN_DATOS" if faltan else "LISTA"
    return RevisionInvocacion(estado=estado, faltantes=faltan, desconocidos=sobran, tipo_invalido=[r for r, _ in tipo], asumidos=asumidos)


def booleanos_fuera_de_lugar(esquema: Mapping[str, Any], argumentos: Any, componentes: Mapping[str, Any] | None = None) -> list[str]:
    """Rutas donde viene `true` o `false` y el contrato pide otra cosa. Pydantic los convertiría en 1 y 0 (#1507)."""
    return [r for r, v in _revisar(esquema, argumentos, componentes or esquema.get("$defs", {}), "")[2] if isinstance(v, bool)]
