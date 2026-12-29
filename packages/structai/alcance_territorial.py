"""Normas que solo rigen en un municipio: compiten en la búsqueda únicamente si la pregunta nombra ese lugar o la norma.

Medido el 2026-12-22 con el POT de Barranquilla (2.919 fragmentos): sin este filtro, 22 de 278 preguntas nacionales
(7,9 %) recibían texto del decreto municipal entre los 10 primeros resultados. Además de ruido, sería un error de
fondo: el antejardín o la cesión de Barranquilla no aplican en otro municipio, y la respuesta no lo sabría.
"""
from __future__ import annotations

import re
import unicodedata

# norma_ref en motor_chunks -> patrón (sobre la pregunta sin tildes y en minúsculas) que la pone en juego
NORMAS_LOCALES: dict[str, re.Pattern[str]] = {
    "Decreto 0212 de 2014 (POT de Barranquilla)": re.compile(r"\bbarranquill(?:a|er[oa]s?)\b|\b0?212\s+de(?:l)?\s+2014\b"),
}


def _plano(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if unicodedata.category(c) != "Mn")


# «En Soledad, no en Barranquilla»: el lugar se nombra para descartarlo (#32)
_DESCARTADO = re.compile(r"\b(?:no\s+(?:en|de|para|(?:el|la|los|las)(?:\s+(?:de|en))?|aplica(?:n)?(?:\s+(?:a|en|para))?)|fuera\s+de|excepto(?:\s+en)?|salvo(?:\s+en)?)\s+barranquilla\b")


def normas_fuera_de_alcance(pregunta: str) -> tuple[str, ...]:
    """norma_ref que no deben competir por esta pregunta."""
    q = _DESCARTADO.sub(" ", _plano(pregunta or ""))
    return tuple(n for n, patron in NORMAS_LOCALES.items() if not patron.search(q))


# Vocabulario urbanístico de un POT. Solo decide el dominio cuando la pregunta ya puso en juego una norma municipal y el
# enrutador de palabras clave no encontró nada: el contrastivo mandaba «usos del antejardín en Barranquilla» a la norma
# de Ecuador y «sustituir zonas de uso público» a la de Perú (no conoce estos temas).
_URBANISTICO = re.compile(
    r"antejardin|voladizo|sotano|\baislamiento|\bcesion|\bretiros?\b|\bparques?\b|parqueadero|estacionamiento|"
    r"usos? (?:del suelo|permitid|publico)|indices? de (?:ocupacion|construccion)|altura maxima|edificabilidad|lindero|"
    r"licencia urban|plan parcial|planes parciales|espacio publico|plusvalia|\brondas?\b|zonas? de riesgo|afectacion|"
    r"tratamiento (?:de|urban)|\b0?212\s+de(?:l)?\s+2014\b")


def es_urbanismo_local(pregunta: str) -> bool:
    return len(normas_fuera_de_alcance(pregunta)) < len(NORMAS_LOCALES) and bool(_URBANISTICO.search(_plano(pregunta)))
