"""A qué obras aplica un artículo de la NSR-10, para que un caso especial no se lea como regla general (#1653).

El corpus guarda cada artículo suelto: «f'c no debe ser menor que 21 MPa» llegaba al modelo sin decir que es de pórticos
especiales, y las cuantías de C.23 (tanques) sin decir que son de tanques. El ámbito sale del título oficial del capítulo
o de la sección; solo se marca lo que tiene un ámbito limitado."""
from __future__ import annotations

import re

_DMI, _DMO, _DES = "capacidad mínima (DMI)", "capacidad moderada (DMO)", "capacidad especial (DES)"
AMBITO = {
    "C.14.5": "muros de concreto diseñados por el método empírico",
    "C.15.11": "pilotes y cajones de cimentación",
    "C.18": "concreto preesforzado",
    "C.19": "cáscaras y losas plegadas",
    "C.20": "evaluación de estructuras existentes",
    "C.21": "diseño sísmico de estructuras de concreto (Capítulo C.21)",
    "C.21.1.4": "concreto de pórticos especiales, muros especiales y vigas de acople en estructuras DMO y DES",
    "C.21.1.5": "refuerzo de elementos sísmicos en estructuras DMO y DES",
    "C.21.2": f"pórticos de concreto de {_DMI}",
    "C.21.3": f"pórticos de concreto de {_DMO}",
    "C.21.4": f"muros estructurales de concreto de {_DMO}",
    "C.21.5": f"vigas de pórticos de concreto de {_DES}",
    "C.21.6": f"columnas de pórticos de concreto de {_DES}",
    "C.21.7": f"nudos de pórticos de concreto de {_DES}",
    "C.21.8": f"pórticos prefabricados de concreto de {_DES}",
    "C.21.9": f"muros estructurales y vigas de acople de {_DES}",
    "C.21.10": f"muros estructurales prefabricados de {_DES}",
    "C.21.11": f"diafragmas y cerchas estructurales de {_DES}",
    "C.21.12": f"cimentaciones de estructuras de {_DES}",
    "C.21.13": "elementos que no hacen parte del sistema de resistencia sísmica",
    "C.22": "concreto simple estructural (sin refuerzo)",
    "C.23": "tanques y estructuras de ingeniería ambiental de concreto (Capítulo C.23); no es la regla de los edificios",
    "C-G": "método alternativo de esfuerzos admisibles",
    "E": "casas de uno y dos pisos (Título E)",
    "F.3": "estructuras de acero con diseño sísmico (Capítulo F.3)",
    "F.4": "perfiles de acero formados en frío (Capítulo F.4)",
    "F.5": "estructuras de aluminio (Capítulo F.5)",
    "G.12": "estructuras de guadua (Capítulo G.12)",
}
REGLA = ("Un fragmento con «[Ámbito: solo …]» vale solo para ese caso. Si la pregunta es general, no lo presentes como la regla de todas las obras: "
         "úsalo solo si trata de lo que se preguntó, y di a qué se limita.")
_NUMERAL = re.compile(r"\b([A-K](?:-[A-G])?(?:\.\d+)*)(?=[\s\-—–(,;:]|$)")


def _de_numeral(numeral: str) -> str | None:
    partes = numeral.split(".")
    return next((AMBITO[p] for k in range(len(partes), 0, -1) if (p := ".".join(partes[:k])) in AMBITO), None)


def ambito(norma: str | None, seccion: str | None) -> str | None:
    """Ámbito de un fragmento de la NSR-10 según su sección, o None si es de aplicación general o no se reconoce."""
    n = norma or ""
    if not (n.startswith("NSR-10 Título") or n in set("ABCDEFGHIJK")):
        return None
    m = _NUMERAL.match((seccion or "").strip())
    if m and "." in m[1] or m and "-" in m[1]:
        return _de_numeral(m[1])
    return AMBITO["E"] if n == "E" or n.startswith("NSR-10 Título E") else None
