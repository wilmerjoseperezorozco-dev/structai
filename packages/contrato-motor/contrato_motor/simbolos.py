"""Diccionario de símbolos (EXPERIMENTAL, #1531): qué magnitudes puede nombrar cada símbolo.

Un símbolo suelto no dice qué es: φ es ángulo de fricción, factor de reducción o diámetro de barra. Aquí nunca se elige:
`simbolos_en` devuelve todos los significados y quien llama pregunta. Tampoco se reescribe lo que escribió el usuario.
Los caracteres gemelos (µ y μ, ϕ y φ, ∆ y Δ) se reconocen como iguales; sin NFKC, que cambia 10⁻⁵ por 10−5.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

# De uno a uno: las posiciones del texto comparable son las del texto original.
_GEMELOS = str.maketrans({"µ": "μ", "ϕ": "φ", "∆": "Δ", "ϵ": "ε", "⌀": "Ø", "ø": "Ø", "'": "′", "’": "′", "´": "′"})
_NUMERO = r"[-−+]?\d+(?:[.,]\d+)*(?:\s?[×x·]\s?10(?:[⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+|\^[-−]?\d+))?"
_LETRA = r"A-Za-zÁÉÍÓÚÜÑáéíóúüñͰ-ϿØ"
_GRIEGA = re.compile(rf"(?<![{_LETRA}\d_′])[Α-Ωα-ωØ][{_LETRA}\d₀-₉_]*′?[{_LETRA}\d]*")
_NO_SON_DATO = re.compile(r"^(π|Σ)")                      # constante y sumatoria
_PREFIJO_UNIDAD = re.compile(r"\d\s?$")                    # «5 µm», «10 kΩ», «200 με»
_UNIDAD_GRIEGA = re.compile(r"^(μ[mgsεLN]|Ω|με)")


class _Fijo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Magnitud(_Fijo):
    clave: str
    nombre: str
    simbolo: str
    formas: tuple[str, ...] = ()
    unidad: str = Field(..., min_length=1, description="«-» si es adimensional")
    campo: Optional[str] = Field(default=None, description="Esquema.campo del contrato del API; None si solo está en la norma")
    norma: Optional[str] = Field(default=None, description="Numeral donde se leyó la definición; None si no se ha leído")
    expediente: Optional[str] = Field(default=None, description="Magnitud de catalogo_chat.json")


class SimboloHallado(_Fijo):
    texto: str = Field(..., description="Tal como lo escribió el usuario")
    inicio: int
    fin: int
    posibles: tuple[str, ...] = Field(..., description="Claves de todas las magnitudes; vacía si no está en el diccionario")


class Mencion(_Fijo):
    clave: str
    valor: str = Field(..., description="El número tal como se escribió, sin convertirlo")
    unidad: str


def _comparable(texto: str) -> str:
    return texto.translate(_GEMELOS)


@lru_cache(maxsize=1)
def diccionario() -> dict[str, Magnitud]:
    datos = json.loads(Path(__file__).with_name("simbolos.json").read_text(encoding="utf-8"))["magnitudes"]
    return {d["clave"]: Magnitud(**d) for d in datos}


@lru_cache(maxsize=1)
def _por_forma() -> dict[str, tuple[str, ...]]:
    indice: dict[str, list[str]] = {}
    for m in diccionario().values():
        for forma in (m.simbolo, *m.formas):
            indice.setdefault(_comparable(forma).replace("_", ""), []).append(m.clave)
    return {f: tuple(dict.fromkeys(claves)) for f, claves in indice.items()}


def significados(simbolo: str) -> tuple[Magnitud, ...]:
    """Todas las magnitudes que puede nombrar el símbolo, sin orden de preferencia. Vacía si no está."""
    return tuple(diccionario()[c] for c in _por_forma().get(_comparable(simbolo.strip()).replace("_", ""), ()))


@lru_cache(maxsize=1)
def _latinas() -> re.Pattern[str]:
    # Una letra latina es también una palabra («a», «c», «I»): solo cuenta como símbolo si le sigue un signo igual.
    formas = sorted((f for f in _por_forma() if not re.search(r"[Ͱ-ϿØ]", f)), key=len, reverse=True)
    return re.compile(rf"(?<![{_LETRA}\d_′])(?:{'|'.join(re.escape(f) for f in formas)})(?=\s*=)")


def simbolos_en(texto: str) -> tuple[SimboloHallado, ...]:
    """Los símbolos sueltos del texto y todo lo que pueden significar. Los que ya dicen su magnitud no aparecen."""
    base = _comparable(texto)
    dichos = [m.span() for m in _insertados().finditer(base)]
    hallados = []
    for m in sorted((*_GRIEGA.finditer(base), *_latinas().finditer(base)), key=lambda x: x.start()):
        forma, (a, b) = m.group(0), m.span()
        if any(i <= a and b <= f for i, f in dichos) or _NO_SON_DATO.match(forma):
            continue
        if _UNIDAD_GRIEGA.match(forma) and _PREFIJO_UNIDAD.search(base[:a]):
            continue
        if re.match(r"[φØ]\d", forma):                      # «φ1/2"», «Ø16», «φ30»: el número no es parte del símbolo
            forma, b = forma[0], a + 1
        hallados.append(SimboloHallado(texto=texto[a:b], inicio=a, fin=b,
                                       posibles=tuple(x.clave for x in significados(forma))))
    return tuple(hallados)


def escribir(clave: str, valor: str) -> str:
    """El texto que inserta la tecla: «ángulo de fricción φ = 32 grados». El número va como se escribió."""
    if not re.fullmatch(_NUMERO, valor):
        raise ValueError(f"«{valor}» no es un número")
    m = diccionario()[clave]
    return f"{m.nombre} {m.simbolo} = {valor}" + ("" if m.unidad == "-" else f" {m.unidad}")


@lru_cache(maxsize=1)
def _insertados() -> re.Pattern[str]:
    # El nombre más largo primero: «peso unitario saturado» antes que «peso unitario».
    piezas = []
    for m in sorted(diccionario().values(), key=lambda x: len(x.nombre), reverse=True):
        unidad = "" if m.unidad == "-" else rf"\s{re.escape(_comparable(m.unidad))}(?![{_LETRA}\d/·²³⁴])"
        piezas.append(rf"(?P<{m.clave}>{re.escape(m.nombre)}\s{re.escape(_comparable(m.simbolo))}\s=\s(?:{_NUMERO})(?![.,]?\d|\s?[×x·]\s?10){unidad})")
    return re.compile(rf"(?<![{_LETRA}])(?:{'|'.join(piezas)})")


def leer(texto: str) -> tuple[Mencion, ...]:
    """Lo contrario de `escribir`. Solo lee la forma completa: nombre, símbolo, número y la unidad del diccionario."""
    menciones = []
    for hallazgo in _insertados().finditer(_comparable(texto)):
        m = diccionario()[str(hallazgo.lastgroup)]
        trozo = texto[hallazgo.start():hallazgo.end()]
        valor = trozo.split(" = ", 1)[1]
        menciones.append(Mencion(clave=m.clave, unidad=m.unidad,
                                 valor=valor if m.unidad == "-" else valor[: -len(m.unidad) - 1]))
    return tuple(menciones)
