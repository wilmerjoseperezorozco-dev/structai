"""Artículos de cuantía que siempre entran al contexto cuando la pregunta nombra el elemento (#1535, #1540).

La norma escribe estos límites sin las palabras del usuario («elementos no compuestos a compresión» en vez de
«columnas»), y al buscar aparecían antes los de muros o pilotes: el asistente podía dar el límite de otro elemento.
Lista corta, comprobada contra el texto oficial de la NSR-10. No es una mejora del buscador y no se cuenta como tal."""
from __future__ import annotations

import re
import unicodedata

ARTICULOS: dict[str, dict[str, str]] = {
    "columna": {"C.10.9.1": "columnas, caso general", "C.21.3.5.2": "solo columnas de pórticos DMO", "C.21.6.3.1": "solo columnas de pórticos DES"},
    "viga": {"C.10.5.1": "vigas, caso general", "C.21.3.4.3": "solo vigas de pórticos DMO", "C.21.5.2.1": "solo vigas de pórticos DES"},
    "muro": {"C.14.3.2": "muros de concreto, caso general, refuerzo VERTICAL",
             "C.14.3.3": "muros de concreto, caso general, refuerzo HORIZONTAL",
             "C.21.9.2.1": "solo muros estructurales especiales (DES); no es el caso general"},
    "mamposteria": {"D.6.3.2": "muros de mampostería de cavidad reforzada",
                    "D.7.3.1": "muros de mampostería reforzada de perforación vertical",
                    "D.8.3.1": "muros de mampostería parcialmente reforzada"},
}
# El texto extraído del PDF trae estas fórmulas desordenadas. Copiadas a mano de la página oficial.
FORMULAS = {
    "C.10.5.1": "Fórmula legible (C.10-3): As,mín = 0.25·√f'c / fy · bw·d, pero no menor que 1.4·bw·d / fy (f'c y fy en MPa). "
                "Como cuantía: ρmín = máx(0.25·√f'c / fy ; 1.4 / fy).",
    "C.21.9.2.1": "Fórmula legible: la reducción a C.14.3 se permite si Vu no excede 0.083·Acv·λ·√f'c.",
}
_TEMA = re.compile(r"\bcuantias?\b|\b(?:acero|refuerzo)(?: longitudinal)? (?:minimo|maximo)\b|\b(?:minimo|maximo) (?:de )?(?:acero|refuerzo)\b")
_OTRO_TEMA = re.compile(r"\b(?:estribos?|transversal(?:es)?|espiral(?:es)?|torsion|confinamiento|confinad[ao]s?|contencion|pilotes?|"
                        r"zapatas?|puentes?|costos?|precios?|cuestan?)\b|\bno reforzad[ao]s?\b")
_ELEMENTO = {"columna": r"\bcolumnas?\b", "viga": r"\bvigas?\b", "muro": r"\bmuros?\b", "mamposteria": r"\bmamposteria\b"}


REGLA = ("Cada artículo marcado «[Aplica a: …]» vale solo para ese caso. Responde primero con el caso general, completo "
         "(cada dirección o tipo de refuerzo con su valor), y después los casos «solo …», diciendo a cuál corresponden. "
         "No presentes un caso particular como la regla de todos.")


def numerales_para(pregunta: str) -> dict[str, str]:
    """{numeral: a qué aplica}. Vacío si no es una pregunta de cuantía o si habla de un caso que estos artículos no cubren."""
    t = unicodedata.normalize("NFD", pregunta.lower()).encode("ascii", "ignore").decode()
    if not _TEMA.search(t) or _OTRO_TEMA.search(t):
        return {}
    elementos = [e for e, patron in _ELEMENTO.items() if re.search(patron, t)]
    if "mamposteria" in elementos and "muro" in elementos:
        elementos.remove("muro")
    return {n: d for e in elementos for n, d in ARTICULOS[e].items()}
