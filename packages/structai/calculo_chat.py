"""«Calcula un pórtico de 5 pisos»: el chat no diseña elementos, lo hacen los motores en su pantalla.

Visto en producción el 2026-12-28: a esa petición el buscador reunió artículos sueltos y el modelo armó una guía con
citas equivocadas (A.6.5 para la deriva, que es la separación entre edificios; F.2, de acero, sin saber el material).
Aquí se responde sin modelo: qué pantalla lo calcula y qué datos pide. Solo se activa cuando el objeto del verbo es el
elemento mismo; «calcula la deriva de un pórtico» o «¿cómo se diseña una zapata?» siguen por el camino normativo.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Optional

SITIO = "https://www.structai.online"
MAX_PISOS = 10   # el tope del diseñador (apps/web/src/lib/edificio-api.ts)


@dataclass(frozen=True)
class Pantalla:
    nombre: str
    ruta: str
    que_hace: str
    datos: tuple[str, ...]


EDIFICIO = Pantalla(
    "Edificio 3D", "/edificio", "diseña pórticos de concreto reforzado y entrega deriva, refuerzo, cantidades y memoria",
    ("Municipio (de ahí salen Aa y Av), perfil de suelo y grupo de uso", "Luces en las dos direcciones y altura de cada piso",
     "Secciones de prueba de columnas y vigas", "Carga muerta y carga viva por metro cuadrado, y resistencia del concreto"))
ZAPATA = Pantalla(
    "Cimentaciones", "/cimentaciones", "diseña la zapata y entrega dimensiones, refuerzo, verificaciones y memoria",
    ("Cargas que baja la columna y sus dimensiones", "Capacidad admisible del suelo, del estudio de suelos", "Resistencia del concreto y del acero"))
MURO = Pantalla(
    "Cimentaciones", "/cimentaciones", "diseña el muro de contención y revisa volcamiento, deslizamiento y presión en el suelo",
    ("Altura de tierra que contiene y sobrecarga", "Peso unitario y ángulo de fricción del relleno y del suelo de apoyo",
     "Capacidad admisible del suelo, del estudio de suelos"))
PILOTES = Pantalla(
    "Cimentaciones", "/cimentaciones", "calcula la capacidad del pilote y del grupo",
    ("Diámetro, longitud y número de pilotes", "Estratos del suelo con sus propiedades, del estudio de suelos", "Carga que debe resistir el grupo"))

_OBJETOS = ((r"porticos?|edificios?|edificacion(?:es)?", EDIFICIO), (r"zapatas?", ZAPATA),
            (r"muros? de contencion", MURO), (r"pilotes?", PILOTES))
_VERBO = (r"\b(?:pre)?(?:calcul(?:a|ar|ame|as|eme|e)|disen(?:a|ar|ame|as|eme|e)|dimension(?:a|ar|ame|as|eme|e))"
          r"(?: el diseno de| el calculo de)?(?: un| una| unos| unas| el| la| los| las| mi| este| esta)? (?:%s)\b")
# Preguntan por la norma, por un precio o por un sistema que esas pantallas no diseñan.
_EXCLUYE = re.compile(r"\b(?:como|cual|cuales|que (?:dice|exige|pide|norma)|normas?|articulos?|numeral|formulas?|ecuacion(?:es)?|requisitos?|segun|"
                      r"precios?|cuestan?|costos?|presupuestos?|acero estructural|metalic[oa]s?|maderas?|guadua|mamposteria|"
                      r"puentes?|peru|ecuador)\b")


def _norm(s: str) -> str:
    t = unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def pantalla_para(pregunta: str) -> Optional[Pantalla]:
    t = _norm(pregunta)
    if _EXCLUYE.search(t):
        return None
    return next((p for objeto, p in _OBJETOS if re.search(_VERBO % objeto, t)), None)


def respuesta_directa(pregunta: str) -> Optional[dict]:
    """La respuesta completa, sin llamar al modelo; None si la pregunta no pide diseñar un elemento."""
    p = pantalla_para(pregunta)
    if p is None:
        return None
    partes = [f"Ese diseño no lo hago en el chat, para no darte cifras sin calcular. Lo hace la pantalla "
              f"[{p.nombre}]({SITIO}{p.ruta}): {p.que_hace}.",
              "**Ten a mano:**\n" + "\n".join(f"- {d}" for d in p.datos)]
    if p is EDIFICIO:
        pisos = re.search(r"\b(\d{1,3}) (?:pisos|niveles|plantas)\b", _norm(pregunta))
        if pisos and int(pisos.group(1)) > MAX_PISOS:
            partes.append(f"Ojo: hoy llega hasta {MAX_PISOS} pisos, así que uno de {int(pisos.group(1))} todavía no lo puede diseñar.")
        else:
            partes.append("Si aún no tienes las secciones, parte de una de sus plantillas y ajústala.")
    partes.append("Aquí sí puedo decirte qué exige la norma para cada paso.")
    return {"respuesta": "\n\n".join(partes), "normas_citadas": [], "fuentes": [], "chunks_usados": 0,
            "dominio": "calculo", "dominio_label": "Cálculo con motores de StructAI"}
