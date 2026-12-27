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
# Lo que una respuesta de cuantía no puede callar. El modelo a veces deja fuera un caso (una de dos corridas de muros
# omitió el refuerzo horizontal): se comprueba en el código, no se le pide. Valores copiados de la página oficial.
GENERALES = {
    "C.10.9.1": "Columnas, caso general (C.10.9.1): refuerzo longitudinal entre 0.01·Ag y 0.04·Ag.",
    "C.10.5.1": "Vigas, caso general (C.10.5.1): ρmín = máx(0.25·√f'c / fy ; 1.4 / fy), con f'c y fy en MPa.",
    "C.14.3.2": "Muros, refuerzo vertical (C.14.3.2): ρℓ ≥ 0.0012 con barras corrugadas hasta No. 5 (16M) y fy ≥ 420 MPa; 0.0015 "
                "con otras barras corrugadas; 0.0012 con refuerzo electrosoldado hasta MW200 o MD200.",
    "C.14.3.3": "Muros, refuerzo horizontal (C.14.3.3): ρt ≥ 0.0020 con barras corrugadas hasta No. 5 (16M) y fy ≥ 420 MPa; 0.0025 "
                "con otras barras corrugadas; 0.0020 con refuerzo electrosoldado hasta MW200 o MD200.",
}
_TEMA = re.compile(r"\bcuantias?\b|\b(?:acero|refuerzo)(?: longitudinal)? (?:minimo|maximo)\b|\b(?:minimo|maximo) (?:de )?(?:acero|refuerzo)\b")
_OTRO_TEMA = re.compile(r"\b(?:estribos?|transversal(?:es)?|espiral(?:es)?|torsion|confinamiento|confinad[ao]s?|contencion|pilotes?|"
                        r"zapatas?|puentes?|costos?|precios?|cuestan?)\b|\bno reforzad[ao]s?\b")
_ELEMENTO = {"columna": r"\bcolumnas?\b", "viga": r"\bvigas?\b", "muro": r"\bmuros?\b", "mamposteria": r"\bmamposteria\b"}


_CONCRETA = re.compile(r"\becuaci[oó]n(?:es)?\b|\b[A-K](?:-[A-G])?\.\d+", re.IGNORECASE)
REGLA = ("Cada artículo marcado «[Aplica a: …]» vale solo para ese caso. Responde primero con el caso general, completo "
         "(cada dirección o tipo de refuerzo con su valor), y después los casos «solo …», diciendo a cuál corresponden. "
         "No presentes un caso particular como la regla de todos, ni menciones un elemento que no se preguntó.")

def completar(pregunta: str, respuesta: str) -> str:
    """Agrega los artículos del caso general que la respuesta no cita, salvo si se preguntó por una ecuación o artículo concreto."""
    if _CONCRETA.search(pregunta):
        return respuesta
    faltan = [GENERALES[n] for n in numerales_para(pregunta)
              if n in GENERALES and not re.search(re.escape(n) + r"(?!\d|\.\d)", respuesta)]
    return respuesta + "\n\n**También aplica:**\n" + "\n".join(f"- {x}" for x in faltan) if faltan else respuesta


_NUMERAL_CD = re.compile(r"^NSR-10 Título [CD] ([CD](?:\.\d+)+) ")


def caso_de(contenido: str) -> str | None:
    """A qué aplica un fragmento, si es uno de los artículos de la lista."""
    m = _NUMERAL_CD.match(contenido or "")
    return next((d[m.group(1)] for d in ARTICULOS.values() if m.group(1) in d), None) if m else None


def numerales_para(pregunta: str) -> dict[str, str]:
    """{numeral: a qué aplica}. Vacío si no es una pregunta de cuantía o si habla de un caso que estos artículos no cubren."""
    t = unicodedata.normalize("NFD", pregunta.lower()).encode("ascii", "ignore").decode()
    if not _TEMA.search(t) or _OTRO_TEMA.search(t):
        return {}
    elementos = [e for e, patron in _ELEMENTO.items() if re.search(patron, t)]
    if "mamposteria" in elementos and "muro" in elementos:
        elementos.remove("muro")
    return {n: d for e in elementos for n, d in ARTICULOS[e].items()}
