"""Expediente del proyecto (EXPERIMENTAL, #1515): cada dato dice de dónde salió, y un motor solo recibe datos de aquí.

Es la pieza que se interpone entre el chat y los motores. No calcula, no convierte unidades y no completa nada:
  - `Dato`: un valor con unidad, origen, prueba y estado. Un número sin unidad o un dato sin prueba no se puede crear.
  - `Expediente`: los datos del proyecto. Cambiar uno retira los resultados que dependían de él.
  - `Herramienta`: qué dato del expediente llena cada campo de un motor.
  - `preparar`: arma los argumentos y dice qué falta, qué está sin confirmar y qué supondría el motor.
  - `ejecutar`: llama al motor solo si `preparar` responde LISTA.

Límite: la prueba es un texto. Que la frase citada exista de verdad en lo que escribió el usuario lo comprueba la etapa C3 (#1517).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Callable, Literal, Mapping, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .compuerta import Asumido, revisar_invocacion
from .supuestos import supuestos_de

PROYECTO = "proyecto"
SIN_UNIDAD = "-"          # adimensional o dato que no es un número (una clase de suelo, un municipio)
Origen = Literal["usuario", "archivo", "territorio", "norma", "motor", "supuesto"]


class _Fijo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Dato(_Fijo):
    magnitud: str = Field(..., min_length=1)
    valor: Any = Field(..., description="None es válido si el motor lo admite: el usuario declara que no lo tiene")
    unidad: str = Field(..., min_length=1, description=f"«{SIN_UNIDAD}» si no aplica; nunca vacía")
    origen: Origen
    prueba: str = Field(..., min_length=3, description="La frase del usuario, la página del archivo, el código DANE, el numeral o el cálculo")
    confirmado: bool = Field(..., description="Lo que propone un modelo o un archivo entra en False hasta que el ingeniero lo acepta")
    elemento: str = Field(default=PROYECTO, min_length=1, description="«proyecto» o una pieza: la q_adm de una zapata no sirve para un muro")
    depende_de: tuple[str, ...] = Field(default=(), description="Claves de los datos con los que un motor lo calculó")

    @model_validator(mode="after")
    def _coherente(self) -> "Dato":
        if not self.prueba.strip() or not self.unidad.strip():
            raise ValueError(f"{self.magnitud}: la prueba y la unidad no pueden estar en blanco")
        if self.origen == "motor" and not self.depende_de:
            raise ValueError(f"{self.magnitud}: un resultado de un motor declara de qué datos depende")
        return self

    @property
    def clave(self) -> str:
        return f"{self.elemento}/{self.magnitud}"


class Expediente(_Fijo):
    datos: tuple[Dato, ...] = ()

    @model_validator(mode="after")
    def _sin_contradicciones(self) -> "Expediente":
        claves = [d.clave for d in self.datos]
        repetidas = sorted({c for c in claves if claves.count(c) > 1})
        if repetidas:
            raise ValueError(f"hay más de un valor para {', '.join(repetidas)}")
        return self

    def buscar(self, magnitud: str, elemento: str = PROYECTO) -> Optional[Dato]:
        """El dato de la pieza y, si no hay, el del proyecto. Nunca el de otra pieza."""
        por_clave = {d.clave: d for d in self.datos}
        return por_clave.get(f"{elemento}/{magnitud}") or por_clave.get(f"{PROYECTO}/{magnitud}")

    def con(self, dato: Dato) -> tuple["Expediente", list[str]]:
        """Agrega o reemplaza un dato. Devuelve también las claves de los resultados que dejaron de valer y se retiraron."""
        anterior = next((d for d in self.datos if d.clave == dato.clave), None)
        if anterior is not None and anterior.confirmado and not dato.confirmado:
            raise ValueError(f"{dato.clave}: ya hay un valor confirmado; uno propuesto no lo reemplaza sin que el ingeniero lo acepte")
        if anterior is not None and (anterior.valor, anterior.unidad) == (dato.valor, dato.unidad):
            return Expediente(datos=tuple(dato if d.clave == dato.clave else d for d in self.datos)), []   # solo se confirmó
        # Un dato nuevo de una pieza tapa al del proyecto: lo calculado con aquel para esa pieza tampoco vale ya.
        cambiadas = {dato.clave}
        previo = self.buscar(dato.magnitud, dato.elemento)
        vencidas: set[str] = set()
        while nuevas := {d.clave for d in self.datos if d.clave not in vencidas and d.clave != dato.clave
                         and (cambiadas | vencidas) & set(d.depende_de)}:
            vencidas |= nuevas
        if anterior is None and previo is not None:
            tapado = {d.clave for d in self.datos if d.elemento == dato.elemento and previo.clave in d.depende_de}
            while tapado - vencidas:
                vencidas |= tapado
                tapado = {d.clave for d in self.datos if vencidas & set(d.depende_de)}
        resto = tuple(d for d in self.datos if d.clave != dato.clave and d.clave not in vencidas)
        return Expediente(datos=(*resto, dato)), sorted(vencidas)


class CampoMotor(_Fijo):
    campo: str
    magnitud: str
    unidad: str


class Herramienta(_Fijo):
    nombre: str
    ruta: str
    para_que: str
    campos: tuple[CampoMotor, ...]
    uno_de: tuple[tuple[str, ...], ...] = Field(default=(), description="Alternativas en orden de preferencia: se envía solo la primera completa, aunque el esquema no lo exija")

    @model_validator(mode="after")
    def _campos_unicos(self) -> "Herramienta":
        nombres = [c.campo for c in self.campos]
        if len(nombres) != len(set(nombres)):
            raise ValueError(f"{self.nombre}: campo repetido")
        if any(f not in nombres for g in self.uno_de for f in g):
            raise ValueError(f"{self.nombre}: `uno_de` nombra un campo que no está declarado")
        return self


class Faltante(_Fijo):
    campo: str
    magnitud: str
    unidad: str


class Preparacion(_Fijo):
    herramienta: str
    estado: Literal["LISTA", "FALTAN_DATOS", "POR_CONFIRMAR", "RECHAZADA"]
    argumentos: dict[str, Any]
    usados: list[Dato]
    faltantes: list[Faltante]
    por_confirmar: list[Dato]
    asumidos: list[Asumido] = Field(..., description="Lo que el motor supondría o dejaría sin revisar y nadie ha aceptado todavía")
    problemas: list[str]
    sello: str = Field("", description="Huella de la ruta y los argumentos revisados; `ejecutar` la vuelve a calcular (#1517)")


class Ejecucion(_Fijo):
    preparacion: Preparacion
    resultado: Any = Field(..., description="None si no se llamó al motor")


def preparar(h: Herramienta, exp: Expediente, esquema: Mapping[str, Any], componentes: Mapping[str, Any] | None = None, *,
             elemento: str = PROYECTO, acepta_asumidos: frozenset[str] = frozenset()) -> Preparacion:
    """¿Se puede calcular? Los obligatorios los dice el contrato del motor, no el catálogo."""
    usados: list[Dato] = []
    argumentos: dict[str, Any] = {}
    problemas: list[str] = []
    hay = {c.campo: d for c in h.campos if (d := exp.buscar(c.magnitud, elemento)) is not None}
    elegido = next((g for g in h.uno_de if all(hay[f].valor is not None if f in hay else False for f in g)), ())
    sobran = {f for g in h.uno_de for f in g if f not in elegido} if elegido else set()     # son alternativas: se envía una sola
    for c in h.campos:
        d = hay.get(c.campo)
        if d is None or c.campo in sobran:
            continue
        usados.append(d)
        argumentos[c.campo] = d.valor
        if d.unidad != c.unidad:
            problemas.append(f"{c.campo}: el dato está en «{d.unidad}» y el motor lo pide en «{c.unidad}»")
    r = revisar_invocacion(esquema, argumentos, componentes)
    problemas += [f"{x}: el motor no conoce este campo" for x in r.desconocidos] + [f"{x}: tipo de dato no válido" for x in r.tipo_invalido] \
        + [f"{x}: fuera del límite que admite el motor" for x in r.fuera_de_limite]

    declarados = {c.campo: c for c in h.campos}
    faltan = [declarados[x].model_dump() if x in declarados else {"campo": x, "magnitud": x, "unidad": SIN_UNIDAD} for x in r.faltantes]
    if h.uno_de and not any(all(argumentos.get(f) is not None for f in g) for g in h.uno_de):
        faltan += [declarados[f].model_dump() for f in h.uno_de[0] if argumentos.get(f) is None]
    por_confirmar = [d for d in usados if not d.confirmado]
    asumidos = [a for a in supuestos_de(h.ruta, esquema, argumentos, componentes) if a.campo not in acepta_asumidos]
    estado = "RECHAZADA" if problemas else "FALTAN_DATOS" if faltan else "POR_CONFIRMAR" if por_confirmar or asumidos else "LISTA"
    return Preparacion(herramienta=h.nombre, estado=estado, argumentos=argumentos, usados=usados, faltantes=[Faltante(**f) for f in faltan],
                       por_confirmar=por_confirmar, asumidos=asumidos, problemas=problemas,
                       sello=_sello(h, argumentos))


def _sello(h: Herramienta, argumentos: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps([h.nombre, h.ruta, argumentos], sort_keys=True, default=str).encode()).hexdigest()


def ejecutar(p: Preparacion, h: Herramienta, invocar: Callable[[str, dict[str, Any]], Any]) -> Ejecucion:
    """Llama a `invocar(ruta, argumentos)` solo si la preparación está LISTA y es de esta herramienta."""
    if p.herramienta != h.nombre:
        raise ValueError(f"la preparación es de «{p.herramienta}», no de «{h.nombre}»")
    # `frozen` no congela lo que hay dentro del diccionario: cambiar 10 por −10 después de confirmar llegaba al motor.
    if p.sello != _sello(h, p.argumentos):
        raise ValueError("los argumentos o la ruta cambiaron después de la revisión: hay que preparar de nuevo")
    return Ejecucion(preparacion=p, resultado=invocar(h.ruta, p.argumentos) if p.estado == "LISTA" else None)


def catalogo_chat() -> dict[str, Herramienta]:
    """Lista cerrada de motores que el chat podrá usar."""
    crudo = json.loads(Path(__file__).with_name("catalogo_chat.json").read_text(encoding="utf-8"))
    hs = [Herramienta(**{**x, "campos": [dict(zip(("campo", "magnitud", "unidad"), c)) for c in x["campos"]]}) for x in crudo["herramientas"]]
    if len({h.nombre for h in hs}) != len(hs):
        raise ValueError("hay dos herramientas con el mismo nombre")
    return {h.nombre: h for h in hs}
