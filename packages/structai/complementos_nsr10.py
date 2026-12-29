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

# numeral → (norma, palabras que deben estar todas en la pregunta, texto)
AUSENTES: dict[str, tuple[str, tuple[str, ...], str]] = {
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


def _sin_espacios(t: str) -> str:
    return re.sub(r"[\s·()]", "", t)


def notas(norma: str | None, seccion: str | None, texto: str, cupo: int) -> str:
    """Lo que hay que agregar a un fragmento: fórmulas oficiales de los artículos que contiene y avisos de vigencia."""
    if (seccion or "") in CORRECCIONES:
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
