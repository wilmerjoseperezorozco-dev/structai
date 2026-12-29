"""Estimación en pesos de 2026 de un precio de 2018 del catálogo propio. No escribe nada en la base (#528).

Dos niveles, según lo medido en scripts/precios/actualizacion_2018 (19 parejas de mercado del mismo producto en 2018 y 2026):
- «comprobado»: familias cuyo precio de 2026 cayó dentro del rango. Índice del DANE × nivel, con rango del 80 %.
- «solo índice»: el resto. Únicamente el alza oficial, sin rango, avisando que suele quedarse corta.
El cemento, la soldadura y el desencofrante quedaron fuera del rango: no se estiman, solo se avisa que el precio es de 2018.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

_F = json.loads((Path(__file__).resolve().parent / "factores_precios_2018.json").read_text(encoding="utf-8"))
FUENTES_2018 = ("catalogo_structai", "referencia_nacional")
_LARGO_NOMBRE = 60                          # los nombres más largos son filas mal leídas del archivo original

_COMPROBADO = tuple((re.compile(patron, re.IGNORECASE), indice) for patron, indice in (
    (r"^concreto (corriente|cte|fluido)\b.*\bpsi\b", "Concreto común"),
    (r"^(acero (corr|figurado)|barra corrugada|hierro (figurado|varilla))", "Acero corrugado"),
    (r"^alambre negro", "Alambre"),
    (r"^malla electrosoldada", "Malla"),
    (r"^puntilla", "Elementos metálicos"),
    (r"^(tabla (chapa|burra)|repisa|durmiente|tabl[oó]n|list[oó]n|cerco|planch[oó]n)\b", "Formaleta y accesorios"),
    (r"^membrana curadora", "Materiales"),
    (r"^arena lavada juan de acosta", "Materiales"),
    (r"^(vibrador|mezcladora|concretadora)\b", "Equipo"),
))
_FUERA_DE_RANGO = re.compile(r"^(cemento (gris|blanco)|soldadura 60|desencofrante)", re.IGNORECASE)
# Precio regulado: subió por decisión del Gobierno, no con los materiales. El ACPM daría $5.500 y está sobre $11.000.
# Solo el producto: «Vibrador a gasolina» es un equipo y sí se estima.
_COMBUSTIBLE = re.compile(r"^(combustible|a\.?\s?c\.?\s?p\.?\s?m\b|di[eé]sel|gasolina)", re.IGNORECASE)
_MANO_DE_OBRA = re.compile(r"^(mano de obra|hora (cuadrilla|ayudante|oficial)|ayudante|oficial|maestro)\b", re.IGNORECASE)
_EQUIPO = re.compile(r"^(alquiler|andamio|bulldozer|cargador|compresor|formaleta|paral|retroexcavadora|vibrocompactador|volqueta)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Estimacion:
    valor: float
    factor: float
    comprobado: bool
    minimo: Optional[float] = None
    maximo: Optional[float] = None


def estimar(nombre: str, unidad: Optional[str], precio: Optional[float], tipo_fuente: Optional[str], tipo: str = "insumo") -> Optional[Estimacion]:
    """None si el precio no es de 2018, es un porcentaje, la fila está mal leída o el índice ya falló en ese insumo."""
    if tipo_fuente not in FUENTES_2018 or not precio or not math.isfinite(precio) or precio <= 0 or (unidad or "").strip() == "%" or len(nombre) > _LARGO_NOMBRE:
        return None
    indices, texto = _F["indices"], nombre.strip()
    if tipo != "actividad":
        if _FUERA_DE_RANGO.match(texto) or _COMBUSTIBLE.match(texto):
            return None
        for patron, clave in _COMPROBADO:
            if patron.match(texto):
                factor = indices[clave] * _F["nivel"]
                valor = precio * factor
                return Estimacion(valor, factor, True, valor / _F["rango"], valor * _F["rango"])
    clave = ("Total" if tipo == "actividad" else "Mano de obra" if _MANO_DE_OBRA.match(texto) else "Equipo" if _EQUIPO.match(texto) else "Materiales")
    return Estimacion(precio * indices[clave], indices[clave], False)


def _cop(x: float) -> str:
    """Dos cifras significativas: más sería aparentar una precisión que no hay."""
    redondo = round(x, 2 - len(str(int(x)))) if x >= 10 else x
    return f"${redondo:,.0f}".replace(",", ".")


def texto(e: Estimacion) -> str:
    if e.comprobado:
        return (f"estimado a {_F['hasta'][:4]}: unos {_cop(e.valor)} COP, entre {_cop(e.minimo)} y {_cop(e.maximo)} "
                "(índice del DANE ajustado con precios reales; es una estimación, no una cotización)")
    return (f"solo con el alza oficial del DANE serían unos {_cop(e.valor)} COP a {_F['hasta'][:4]}; "
            "sin comprobar con precios reales y suele quedarse corto")
