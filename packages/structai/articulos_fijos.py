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
    "fc_minimo": {"C.1.1.1": "todo concreto estructural, caso general",
                  "C.21.1.4.2": "solo pórticos especiales, muros especiales y vigas de acople, en estructuras DMO y DES"},
}
# Otras preguntas comunes en las que el buscador traía el caso particular y no el artículo general (#1653). Cada tema: palabras
# que deben estar todas, palabras que lo descartan y {numeral: a qué aplica}. Medido con 84 preguntas típicas: fallaban 18
# (scripts/evaluacion/preguntas_tipicas_nsr10.py). Es un remiendo: la causa es el modelo de búsqueda (#352), y lo que no está en la lista sigue igual.
_NO_CONCRETO = r"\bacero estructural\b|\bperfil(?:es)?\b|\bpernos?\b|\bsoldad\w+|\baluminio\b|\bmadera\b|\bguadua\b|\bmamposteria\b|\btanques?\b|\bpiscinas?\b|" \
               r"\bpreesforzad\w*|\bpuentes?\b|\bcostos?\b|\bprecios?\b|\bcuestan?\b|\bformados? en frio\b"
TEMAS: tuple[tuple[tuple[str, ...], str, dict[str, str]], ...] = (
    ((r"\brecubrimientos?\b", r"\bminim|\bcuant|\bque recubrimiento|\bnorma|\bnsr|\blosas?\b|\bvigas?\b|\bcolumnas?\b|\bmuros?\b|\bzapatas?\b"),
     _NO_CONCRETO + r"|\bprefabricad\w+|\bfuego\b|\btuberias?\b|\bdelta\b|\basfaltic\w+", {"C.7.7.1": "concreto construido en sitio, no preesforzado"}),
    ((r"\bestribos?\b", r"\bvigas?\b", r"\bseparacion|\bespaciamiento|\bespaciad\w+|\bcada cuant"), _NO_CONCRETO,
     {"C.11.4.5.1": "vigas, caso general por cortante", "C.21.3.4.6": "solo vigas de pórticos DMO, en la zona de confinamiento",
      "C.21.5.3.2": "solo vigas de pórticos DES, en la zona de confinamiento"}),
    ((r"\bestribos?\b", r"\bcolumnas?\b", r"\bseparacion|\bespaciamiento|\bespaciad\w+|\bcada cuant"), _NO_CONCRETO + r"|\bconfinad\w+|\bcasas?\b",
     {"C.7.10.5.2": "columnas, caso general", "C.21.3.5.6": "solo columnas de pórticos DMO, en la zona de confinamiento",
      "C.21.6.4.3": "solo columnas de pórticos DES, en la zona de confinamiento"}),
    ((r"\bpunzonamiento\b|\bcortante en dos direcciones\b",), _NO_CONCRETO + r"|\bpilotes?\b", {"C.11.11.2.1": "losas y zapatas no preesforzadas, sin refuerzo de cortante"}),
    ((r"\b(?:resistencia|capacidad)\b.*\bcortante\b|\bvc\b", r"\bconcreto\b", r"\bvigas?\b"), _NO_CONCRETO + r"|\bacople\b|\btorsion\b|\banclajes?\b",
     {"C.11.2.1.1": "elementos no preesforzados sometidos solo a cortante y flexión"}),
    ((r"\b(?:cilindros?|muestras?|probetas?|ensayos?)\b", r"\bcuant[ao]s\b|\bcada cuant|\bfrecuencia\b|\bnumero (?:minimo )?de\b", r"\bconcreto\b|\bvaciado\b|\bfundid\w+|\bfundicion\b|\bcilindros?\b"),
     _NO_CONCRETO + r"|\bsuelos?\b|\bsondeos?\b|\bpilotes?\b|\bnucleos?\b", {"C.5.6.2.1": "frecuencia de los ensayos de resistencia", "C.5.6.2.4": "qué es un ensayo"}),
    ((r"\bacept\w+|\bconform\w+|\brechaz\w+", r"\bresistencia\b|\bcilindros?\b", r"\bconcreto\b"), _NO_CONCRETO + r"|\bnucleos?\b",
     {"C.5.6.3.3": "aceptación por ensayos de cilindros"}),
    ((r"\btub(?:o|os|erias?)\b|\bductos?\b", r"\bembebid\w+|\bdentro\b|\bpor (?:la|una) (?:columna|losa|viga)", r"\bcolumnas?\b|\blosas?\b|\bvigas?\b|\bmuros?\b"),
     _NO_CONCRETO, {"C.6.3.4": "tuberías dentro de columnas", "C.6.3.5.1": "tuberías dentro de losas, muros o vigas"}),
    ((r"\bcuantias?\b|\b(?:acero|refuerzo) minimo\b|\bminimo (?:de )?(?:acero|refuerzo)\b", r"\blosas?\b"), _NO_CONCRETO + r"|\bmetal ?deck\b",
     {"C.7.12.2.1": "losas, refuerzo de retracción y temperatura", "C.10.5.4": "losas y zapatas de espesor uniforme, refuerzo mínimo a flexión"}),
    ((r"\bphi\b|\bfi\b|\bfactor(?:es)? de reduccion de (?:la )?resistencia", r"\bflexion|\bcortante|\bcompresion|\btraccion|\btorsion|\bconcreto|\bcolumnas?\b|\bvigas?\b"),
     _NO_CONCRETO + r"|\bacero\b|\banclajes?\b|\bsuelos?\b|\bpilotes?\b", {"C.9.3.2.1": "concreto reforzado, todos los factores φ"}),
    ((r"\bfy\b|\bfluencia\b", r"\bmaxim|\blimite|\bmayor|\bhasta\b"), _NO_CONCRETO,
     {"C.9.4": "refuerzo de concreto, caso general", "C.11.4.2": "solo refuerzo para cortante"}),
    ((r"\bespesor(?:es)?\b", r"\bmuros?\b", r"\bconcreto\b|\bestructurales\b|\bsotanos?\b", r"\bminim"),
     _NO_CONCRETO + r"|\bconfinad\w+|\bfuego\b|\bcontencion\b|\bdos pisos\b",
     {"C.14.5.3.1": "muros de carga, método empírico", "C.14.5.3.2": "solo muros exteriores de sótano y cimentación", "C.14.6.1": "solo muros que no son de carga"}),
    ((r"\bcolumnas? fuertes?\b|\bviga debil\b|\bresistencia minima a (?:la )?flexion de (?:las )?columnas\b",), _NO_CONCRETO,
     {"C.21.3.6.2": "solo columnas de pórticos DMO", "C.21.6.2.2": "solo columnas de pórticos DES"}),
    ((r"\bzapatas?\b|\blosas? de cimentacion\b", r"\bcuantias?\b|\b(?:acero|refuerzo) minimo\b|\bminimo (?:de )?(?:acero|refuerzo)\b"), _NO_CONCRETO,
     {"C.10.5.4": "zapatas y losas de espesor uniforme", "C.7.12.2.1": "cuantía a la que remite C.10.5.4"}),
)
SIN_CONTINUACION = {"C.1.1.1", "C.7.7.1", "C.21.3.4.6", "C.7.12.2.1"}          # lo que sigue en la base es comentario sobre los apéndices y no trae límites
# El texto extraído del PDF trae estas fórmulas desordenadas. Copiadas a mano de la página oficial.
FORMULAS = {
    "C.7.7.1": "Valores de la tabla: contra el suelo, 75 mm; a la intemperie o en contacto con suelo, 50 mm (barras No. 6 a No. 18) y 40 mm (No. 5 y "
               "menores); interior: losas, muros y viguetas 20 mm (hasta No. 11) y 40 mm (No. 14 y 18), vigas y columnas 40 mm. En ambiente "
               "corrosivo se exige más (C.7.7.6).",
    "C.21.3.4.6": "Espaciamiento máximo en esa zona, el menor de: d/4; 8 diámetros de la barra longitudinal menor; 24 diámetros del estribo; 300 mm.",
    "C.11.4.5.1": "Fórmula legible: s ≤ d/2 y s ≤ 600 mm; la mitad de esos valores si Vs > 0.33·√f'c·bw·d (C.11.4.5.3).",
    "C.9.3.2.1": "Todos los valores de C.9.3.2: controladas por tracción (flexión) 0.90; controladas por compresión 0.75 con espiral y 0.65 en los demás; "
                 "cortante y torsión 0.75; aplastamiento 0.65; modelos puntal-tensor 0.75.",
    "C.21.6.4.3": "Fórmula legible: s ≤ el menor de: un cuarto de la dimensión mínima; 6 diámetros de la barra longitudinal menor; "
                  "so = 100 + (350 − hx)/3, entre 100 y 150 mm.",
    "C.11.2.1.1": "Fórmula legible (C.11-3): Vc = 0.17·λ·√f'c·bw·d (MPa, mm, N).",
    "C.11.11.2.1": "Fórmula legible: Vc es el menor de (a) 0.17·(1 + 2/β)·λ·√f'c·bo·d; (b) 0.083·(αs·d/bo + 2)·λ·√f'c·bo·d; (c) 0.33·λ·√f'c·bo·d.",
    "C.7.12.2.1": "Valores: 0.0020 con barras Grado 280 o 350; 0.0018 con Grado 420 o malla electrosoldada; con más de 420 MPa, 0.0018·420/fy; nunca "
                  "menos de 0.0014. Sobre el área bruta.",
    "C.21.3.6.2": "Fórmula legible: ΣMnc ≥ 1.2·ΣMnb.",
    "C.21.6.2.2": "Fórmula legible: ΣMnc ≥ 1.2·ΣMnb.",
    "C.10.5.1": "Fórmula legible (C.10-3): As,mín = 0.25·√f'c / fy · bw·d, pero no menor que 1.4·bw·d / fy (f'c y fy en MPa). "
                "Como cuantía: ρmín = máx(0.25·√f'c / fy ; 1.4 / fy).",
    "C.1.1.1": "Fórmula legible: f'c ≥ 17 MPa. Es el piso: no depende del número de pisos ni de la ciudad. Un sistema DMO o DES (C.21.1.4.2) y la "
               "exposición a cloruros o sulfatos (Capítulo C.4) pueden exigir más; si no se sabe el sistema, dilo.",
    "C.21.1.4.2": "Fórmula legible: f'c ≥ 21 MPa. Excepción: estructuras de hasta tres pisos cuya resistencia sísmica sea de muros de carga; "
                  "para ellas rige C.1.1.1.",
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
    "C.1.1.1": "Concreto estructural, caso general (C.1.1.1): f'c no menor que 17 MPa.",
    "C.21.1.4.2": "Pórticos y muros especiales en estructuras DMO y DES (C.21.1.4.2): f'c no menor que 21 MPa, salvo estructuras de hasta "
                  "tres pisos con muros de carga.",
}
_TEMA = re.compile(r"\bcuantias?\b|\b(?:acero|refuerzo)(?: longitudinal)? (?:minimo|maximo)\b|\b(?:minimo|maximo) (?:de )?(?:acero|refuerzo)\b")
_OTRO_TEMA = re.compile(r"\b(?:estribos?|transversal(?:es)?|espiral(?:es)?|torsion|confinamiento|confinad[ao]s?|contencion|pilotes?|"
                        r"zapatas?|puentes?|costos?|precios?|cuestan?)\b|\bno reforzad[ao]s?\b")
# Mínimo de f'c (#1653): qué resistencia exige la norma, o si una resistencia dada sirve
_FC = r"(?:\bf\s?'?\s?c\b(?!r)|\bresistencia\b(?! (?:requerida|promedio|al? cortante|a flexion|a traccion|a (?:la )?tension)))"
_FC_MINIMO = re.compile(rf"{_FC}.*\b(?:minim[ao]s?|menor|inferior|exige|permite)\b|\b(?:minim[ao]s?|menor|inferior|exige|permite)\b.*{_FC}")
_FC_SIRVE = re.compile(r"\b(?:puedo|puede|sirve|cumple|permit\w+|acept\w+|vale)\b.*\b\d[\d.,]*\s?(?:mpa|psi|kg/cm2?)\b|"
                       r"\b\d[\d.,]*\s?(?:mpa|psi|kg/cm2?)\b.*\b(?:puedo|puede|sirve|cumple|permit\w+|acept\w+|vale)\b")
_FC_OTRO = re.compile(r"\b(?:fuego|incendios?|porcentaje|apuntala\w+|cilindros?|ensayos?|probetas?|nucleos?|dias de edad|desencofr\w+|durabilidad|expos\w+|cloruros?|sulfatos?|mar|marin[ao]|salin[ao]|"
                      r"impermeab\w+|tanques?|piscinas?|livian[ao]|ligero|mortero|mamposteria|confinamiento|confinad[ao]s?|bloques?|ladrillos?|relleno|"
                      r"grout|pilotes?|caissons?|preesforzad\w*|pretensad\w*|postensad\w*|tendon(?:es)?|torones|compuest[ao]s?|anclajes?|acero|"
                      r"puentes?|pavimentos?|vidrios?|madera|ciclopeo|cortante|flexion|traccion|tension|costos?|precios?|cuestan?)\b")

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


_LISTAS = [*ARTICULOS.values(), *(numerales for _, _, numerales in TEMAS)]
_NUMERAL_CD = re.compile(r"^NSR-10 Título [CD] ([CD](?:\.\d+)+) ")


def caso_de(contenido: str) -> str | None:
    """A qué aplica un fragmento, si es uno de los artículos de la lista."""
    m = _NUMERAL_CD.match(contenido or "")
    return next((d[m.group(1)] for d in _LISTAS if m.group(1) in d), None) if m else None


def numerales_para(pregunta: str) -> dict[str, str]:
    """{numeral: a qué aplica}. Vacío si no es una pregunta de cuantía o de f'c mínimo, o si habla de un caso que estos artículos no cubren."""
    t = unicodedata.normalize("NFD", pregunta.lower()).encode("ascii", "ignore").decode()
    if re.search(r"\bconcreto\b|\bhormigon\b|\bf\s?'?\s?c\b", t) and not _FC_OTRO.search(t) and (_FC_MINIMO.search(t) or _FC_SIRVE.search(t)):
        return dict(ARTICULOS["fc_minimo"])
    for claves, excluye, numerales in TEMAS:
        if all(re.search(c, t) for c in claves) and not re.search(excluye, t):
            return dict(numerales)
    if not _TEMA.search(t) or _OTRO_TEMA.search(t):
        return {}
    elementos = [e for e, patron in _ELEMENTO.items() if re.search(patron, t)]
    if "mamposteria" in elementos and "muro" in elementos:
        elementos.remove("muro")
    return {n: d for e in elementos for n, d in ARTICULOS[e].items()}
