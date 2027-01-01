"""Lo que el texto guardado de la NSR-10 trae roto, no trae o ya no rige, agregado al leer (#1544). No cambia la base de datos.

- Fórmulas: la extracción del PDF perdía raíces, fracciones y exponentes. formulas_nsr10.json las trae leídas de la página
  oficial y revisadas una por una contra el recorte (scripts/ingesta/nsr10/formulas_revisadas.py).
- Artículos ausentes: resumen técnico de los que la medición encontró sin guardar.
- Vigencia: umbrales que cambió una ley posterior."""
from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

MAX_FORMULAS = 1500          # caracteres de fórmulas por pregunta: unos 400 tokens del cupo por minuto
_NUMERAL = re.compile(r"(?<![\w.\-])([A-K](?:-[A-G])?(?:\.\d+)+)(?=\s*(?:—|–|\())")

_SUPERVISION = ("[Vigencia: el artículo 4 de la Ley 1796 de 2016 cambió el artículo 18 de la Ley 400 de 1997. Hoy la supervisión técnica es "
                "obligatoria desde más de 2000 m² de área construida, no 3000 m². Responde con el valor vigente y cita esa ley.]")
VIGENCIA = {"A.1.3.9": _SUPERVISION, "D.1.3.1": _SUPERVISION, "I.1.2.1": _SUPERVISION}
# Resúmenes propios guardados en la base con datos que la norma no dice (#1653). Por sección; el texto guardado no cambia.
CORRECCIONES = {
    "NSR-10 / ACI 318 — Resistencia mínima y conformidad del concreto":
        "[Corrección: el f'c mínimo no depende de la zona sísmica. Es 17 MPa para todo concreto estructural (C.1.1.1) y 21 MPa en pórticos y muros "
        "especiales de estructuras DMO y DES (C.21.1.4.2). Aceptación según C.5.6.3.3: cada promedio de TRES ensayos consecutivos ≥ f'c, y ningún "
        "ensayo por debajo de f'c en más de 3.5 MPa (f'c hasta 35 MPa) o de 0.10·f'c (f'c mayor). Valen estos valores y no los del resumen.]",
    "NSR-10 — Zonificación sísmica por departamento":
        "[Corrección: zona BAJA es Aa y Av hasta 0.10; INTERMEDIA, alguno mayor de 0.10 y ninguno mayor de 0.20; ALTA, alguno mayor de 0.20 (A.2.3). "
        "El f'c mínimo no depende de la zona: 17 MPa para todo concreto estructural (C.1.1.1) y 21 MPa en pórticos y muros especiales de estructuras "
        "DMO y DES (C.21.1.4.2). Las demás «medidas por zona» de este resumen no son texto de la norma: no las cites como exigencia.]",
}

# Fórmulas mal escritas en la base, cotejadas con la página oficial. Se corrigen al leer. Salieron de comparar 362 fragmentos con
# fórmulas contra la norma (#1653): los números eran los mismos y solo cambiaba el orden, así que ninguna revisión de cifras las veía.
FORMULAS_MAL = {
    "T0=0.1*Aa*Fa/(Av*Fv)": "T0=0.1*Av*Fv/(Aa*Fa)",                                                               # A.2.6-6
    "Lmin = Mo*t/Ap": "Lmin = Mo*Ap/t",                                                                           # E.3.6-1
    "[a/h − (a/h)²/√((a/h)²+1+(a/h))]": "[a/h − (a/h)²/((a/h) + √(1+(a/h)²))]",                                     # F.4.3.3-74
}

# numeral → (norma, palabras que deben estar todas en la pregunta, texto)
AUSENTES: dict[str, tuple[str, tuple[str, ...], str]] = {
    "B.4.2.1": ("NSR-10 Título B — Cargas", (r"cargas? vivas?", r"viviendas?|residencial(?:es)?|apartamentos?|casas?", r"escaleras?|balcon(?:es)?|cuartos?|\bminim"),
                "B.4.2.1 (Tabla B.4.2.1-1), uso residencial — balcones 5.0 kN/m²; cuartos privados y sus corredores 1.8 kN/m²; escaleras 3.0 kN/m²."),
    "B.4.2.1-1": ("NSR-10 Título B — Cargas", (r"cargas? vivas?", r"parqueaderos?|garajes?|estacionamientos?|sotanos?"),
                  "B.4.2.1 (Tabla B.4.2.1-1), garajes — automóviles de pasajeros 2.5 kN/m²; vehículos de carga de hasta 2000 kg de capacidad 5.0 kN/m²."),
    "E.3.6.4": ("NSR-10 Título E — Casas de Uno y Dos Pisos", (r"longitud", r"\bmuros?\b", r"\bcasas?\b|\bviviendas?\b|confinad\w+|uno y dos pisos"),
                "E.3.6.4 — Longitud mínima de muros confinados en cada dirección: Lmín = Mo·Ap/t (m), con Ap en m² y t en mm. Mo (Tabla E.3.6-1) según Aa: "
                "0.40, 33; 0.35, 30; 0.30, 25; 0.25, 21; 0.20, 17; 0.15, 13; 0.10, 8; 0.05, 4."),
    "H.3.2.3": ("NSR-10 Título H — Estudios Geotécnicos", (r"sondeos?|perforaciones", r"\bminim|cuantos|numero|profundidad", ),
                "H.3.2.3 (Tabla H.3.2-1) — Mínimo por unidad de construcción: categoría baja (hasta 3 niveles y 800 kN por columna), 3 sondeos de 6 m; media (4 a 10 "
                "niveles, 801 a 4000 kN), 4 de 15 m; alta (11 a 20 niveles, 4001 a 8000 kN), 4 de 25 m; especial (más de 20 niveles o de 8000 kN), 5 de "
                "30 m. Manda la condición más desfavorable (H.3.1.1) y la profundidad se ajusta según H.3.2.5."),
    "B.6.5.11.1.1": ("NSR-10 Título B — Cargas", (r"presion(?:es)? interna|\bri\b", r"volumen|reduccion|\bri\b"),
                     "B.6.5.11.1.1 — Factor de reducción Ri de la presión interna, para edificios parcialmente cerrados de gran volumen sin "
                     "particiones. Aog = área total de aberturas en el cerramiento (m²); Vi = volumen interno sin particiones (m³)."),
    "F.2.9.3.2.2": ("NSR-10 Título F — Estructuras Metálicas", (r"compuest[ao]s?", r"momento negativo"),
                    "F.2.9.3.2.2 — Vigas compuestas, momento negativo. La resistencia se determina con la sección de acero sola (F.2.6). "
                    "Alternativa: distribución plástica de esfuerzos en la sección compuesta, con φb = 0.90, si se cumplen las tres "
                    "condiciones: (a) viga de acero compacta y arriostrada según F.2.6; (b) conectores de cortante (espigos, pernos o "
                    "canales) que unen la losa a la viga en la región de momento negativo; (c) refuerzo de la losa paralelo a la viga, "
                    "dentro del ancho efectivo, desarrollado adecuadamente."),
    "F.2.14.5.5.3": ("NSR-10 Título F — Estructuras Metálicas", (r"agujeros? de acceso", r"inspecci|particulas|tintas|ensayos?|espesor"),
                     "F.2.14.5.5.3 — Agujeros de acceso cortados por fusión: se inspeccionan con partículas magnéticas o tintas penetrantes "
                     "cuando el espesor de la aleta supera 51 mm en perfiles laminados, o el del alma supera 51 mm en perfiles armados. No "
                     "se acepta ninguna grieta, sin importar su tamaño o ubicación. (El límite de 38 mm de F.3.10 es del capítulo sísmico.)"),
}
# Artículos que sí están guardados pero que el buscador deja fuera porque no usan las palabras del usuario
GUARDADOS = {"C.5.6.3.3": (r"cilindros?|ensayos? de resistencia|probetas?", r"acept|cumpl|satisfac|rechaz|\bbajo\b|pas[ao]\b|aprueb")}


@lru_cache(maxsize=1)
def formulas() -> dict[str, list[str]]:
    with open(Path(__file__).with_name("formulas_nsr10.json"), encoding="utf-8") as f:
        return json.load(f)


def _plano(t: str) -> str:
    return unicodedata.normalize("NFD", t.lower()).encode("ascii", "ignore").decode()


def _todas(claves: tuple[str, ...], pregunta: str) -> bool:
    return all(re.search(c, pregunta) for c in claves)


def ausentes_para(pregunta: str) -> dict[str, tuple[str, str]]:
    """{numeral: (norma, texto)} de los artículos sin guardar que tratan de lo que se pregunta."""
    t = _plano(pregunta)
    return {n: (norma, texto) for n, (norma, claves, texto) in AUSENTES.items() if _todas(claves, t)}


def guardados_para(pregunta: str) -> tuple[str, ...]:
    t = _plano(pregunta)
    return tuple(n for n, claves in GUARDADOS.items() if _todas(claves, t))


def es_nsr10(norma: str | None, titulo: str = "") -> bool:
    """En la base la NSR-10 aparece como «NSR-10 Título C — …» y, en unas 2000 filas, solo como «C»."""
    n = norma or ""
    return n.startswith(f"NSR-10 Título {titulo}" if titulo else "NSR-10") or (n in set("ABCDEFGHIJK") and titulo in ("", n))


def corregir(texto: str) -> str:
    for mala, buena in FORMULAS_MAL.items():
        texto = texto.replace(mala, buena)
    return texto


def _sin_espacios(t: str) -> str:
    return re.sub(r"[\s·()]", "", t)


def notas(norma: str | None, seccion: str | None, texto: str, cupo: int) -> str:
    """Lo que hay que agregar a un fragmento: fórmulas oficiales de los artículos que contiene y avisos de vigencia."""
    if (seccion or "") in CORRECCIONES and re.search(r"zona BAJA 17\.5|Aa<0\.15g", texto):      # el texto ya corregido en la base no la necesita
        return f"\n{CORRECCIONES[seccion]}"
    if not es_nsr10(norma):
        return ""
    numerales = dict.fromkeys(_NUMERAL.findall(texto))
    if re.fullmatch(r"[A-K](?:-[A-G])?(?:\.\d+)+", seccion or ""):
        numerales.setdefault(seccion)
    out = "".join(f"\n{v}" for v in dict.fromkeys(VIGENCIA[n] for n in numerales if n in VIGENCIA))
    if "Fórmula legible" in texto:                     # artículos_fijos ya la puso
        return out
    plano = _sin_espacios(texto)
    for n in numerales:
        nuevas, usado = [], 110 + len(n)                                         # 110: el rótulo de la línea
        for f in formulas().get(n, []):
            if _sin_espacios(f) not in plano and usado + len(f) + 3 <= cupo:
                nuevas.append(f)
                usado += len(f) + 3
        linea = f"\n[Fórmulas de {n} leídas de la página oficial; si el texto las trae distintas o incompletas, valen estas: {' ; '.join(nuevas)}]"
        if nuevas:
            out += linea
            cupo -= len(linea)
    return out
