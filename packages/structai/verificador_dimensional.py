"""Verificador dimensional de respuestas (issue #577).

Este módulo extrae cada cantidad (número + unidad) de una respuesta generada y hace dos revisiones,
sin dependencias externas y con un álgebra de unidades propia:

1. **Coherencia símbolo–unidad.** Si la respuesta escribe «Vu = 358 kN·m», la unidad es de momento y Vu
   es una fuerza. Lo mismo para Mu en kN, f'c en kN, As en m, etc.
2. **Respaldo con conversión.** Cada cantidad se pasa a SI y se compara con las cantidades del contexto,
   también en SI. Hay tres casos:
   - el mismo valor físico en otra unidad (21 MPa ↔ 214 kgf/cm²) cuenta como respaldado;
   - el mismo número con otra dimensión (21 MPa → «21 kN») o con otro prefijo (21 MPa → «21 kPa») es un
     **cambio de unidad**;
   - un número que no aparece en ninguna forma queda como `sin_respaldo`. Es informativo, porque el
     modelo pudo calcularlo a partir del contexto.

Lo que **no** hace: no decide si un cálculo es correcto ni lee el texto de la norma. Solo revisa que las
unidades sean coherentes entre sí y con el contexto. Por el criterio preregistrado en #577, no se activa en
producción hasta medir precisión ≥ 0,95 y recall ≥ 0,90 sobre 200 respuestas etiquetadas a mano.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

G = 9.80665

# Dimensión como (M, L, T) en el sistema masa–longitud–tiempo.
FUERZA = (1, 1, -2)
MOMENTO = (1, 2, -2)
ESFUERZO = (1, -1, -2)
CARGA_LINEAL = (1, 0, -2)
PESO_UNITARIO = (1, -2, -2)
LONGITUD = (0, 1, 0)
AREA = (0, 2, 0)
VOLUMEN = (0, 3, 0)
CAUDAL = (0, 3, -1)
MASA = (1, 0, 0)

NOMBRE_DIMENSION = {
    FUERZA: "fuerza", MOMENTO: "momento", ESFUERZO: "esfuerzo", CARGA_LINEAL: "carga por longitud",
    PESO_UNITARIO: "peso unitario", LONGITUD: "longitud", AREA: "área", VOLUMEN: "volumen",
    CAUDAL: "caudal", MASA: "masa",
}

# Grafía normalizada → (dimensión, factor a SI). La normalización (ver _normalizar) convierte ²/³ en 2/3 y
# los separadores de producto (·, *, -, espacio entre unidades) en «·».
UNIDADES: dict[str, tuple[tuple[int, int, int], float]] = {
    # fuerza
    "N": (FUERZA, 1.0), "kN": (FUERZA, 1e3), "MN": (FUERZA, 1e6), "kgf": (FUERZA, G), "tf": (FUERZA, 1e3 * G),
    # momento
    "N·m": (MOMENTO, 1.0), "kN·m": (MOMENTO, 1e3), "kNm": (MOMENTO, 1e3), "MN·m": (MOMENTO, 1e6),
    "N·mm": (MOMENTO, 1e-3), "kN·mm": (MOMENTO, 1.0), "kgf·m": (MOMENTO, G), "kgf·cm": (MOMENTO, G / 100),
    "tf·m": (MOMENTO, 1e3 * G), "t·m": (MOMENTO, 1e3 * G),
    # esfuerzo
    "Pa": (ESFUERZO, 1.0), "kPa": (ESFUERZO, 1e3), "MPa": (ESFUERZO, 1e6), "GPa": (ESFUERZO, 1e9),
    "N/mm2": (ESFUERZO, 1e6), "kN/m2": (ESFUERZO, 1e3), "N/m2": (ESFUERZO, 1.0),
    "kgf/cm2": (ESFUERZO, G * 1e4), "kg/cm2": (ESFUERZO, G * 1e4), "tf/m2": (ESFUERZO, 1e3 * G),
    "t/m2": (ESFUERZO, 1e3 * G), "psi": (ESFUERZO, 6894.757), "ksi": (ESFUERZO, 6894757.0),
    # carga por longitud y peso unitario
    "kN/m": (CARGA_LINEAL, 1e3), "N/m": (CARGA_LINEAL, 1.0), "kgf/m": (CARGA_LINEAL, G), "tf/m": (CARGA_LINEAL, 1e3 * G),
    "kN/m3": (PESO_UNITARIO, 1e3), "N/m3": (PESO_UNITARIO, 1.0),
    # geometría
    "mm": (LONGITUD, 1e-3), "cm": (LONGITUD, 1e-2), "m": (LONGITUD, 1.0), "km": (LONGITUD, 1e3),
    "mm2": (AREA, 1e-6), "cm2": (AREA, 1e-4), "m2": (AREA, 1.0), "ha": (AREA, 1e4),
    "m3": (VOLUMEN, 1.0), "L": (VOLUMEN, 1e-3), "litros": (VOLUMEN, 1e-3),
    "m3/s": (CAUDAL, 1.0), "L/s": (CAUDAL, 1e-3), "l/s": (CAUDAL, 1e-3), "lps": (CAUDAL, 1e-3),
    # masa (no se compara con fuerza: «268 kg de acero» es masa)
    "kg": (MASA, 1.0), "t": (MASA, 1e3), "ton": (MASA, 1e3),
}

# Símbolos de magnitud y la dimensión que exigen.
SIMBOLOS: list[tuple[re.Pattern, tuple[int, int, int], str]] = [
    (re.compile(r"^[VPT][unsc]?$|^[VP]_?[unsc]$"), FUERZA, "fuerza"),
    (re.compile(r"^M[unr]?$|^M_?[unr]$"), MOMENTO, "momento"),
    (re.compile(r"^(f'?c|f′c|fy|fyt|fu|E[sc]|q[ua]|q_?adm|σ\w*|τ\w*)$"), ESFUERZO, "esfuerzo"),
    (re.compile(r"^A[sgv](?:_?min|_?max)?$|^A_?[sgv]$"), AREA, "área"),
    (re.compile(r"^(γ|gamma)\w*$"), PESO_UNITARIO, "peso unitario"),
]

_NUMERAL = re.compile(r"\b(?:Tabla\s+|Figura\s+)?[A-K]\.\d+(?:\.\d+)*(?:\(\w\))?(?:-\d+)?", re.I)
_NUM = r"-?\d{1,3}(?:[ .]\d{3})+(?:,\d+)?|-?\d+(?:[.,]\d+)?"
_GRAFIAS = sorted(UNIDADES, key=len, reverse=True)
_UNIDAD = "|".join(re.escape(u) for u in _GRAFIAS)
_CANTIDAD = re.compile(rf"(?P<num>{_NUM})\s?(?P<uni>{_UNIDAD})(?![\w/·²³])")
_ASIGNACION = re.compile(rf"(?P<sim>[A-Za-zστγ][\w'′]{{0,6}})\s*(?:=|≈|:)\s*(?P<num>{_NUM})\s?(?P<uni>{_UNIDAD})(?![\w/·²³])")


def _normalizar(texto: str) -> str:
    t = (texto or "").replace("²", "2").replace("³", "3").replace("⋅", "·").replace("×", "·")
    # separadores de producto entre unidades: kN-m, kN*m, kN.m, kN m → kN·m
    t = re.sub(r"\b(k?N|MN|kgf|tf|t)\s?[-*.]\s?(m|mm|cm)\b", r"\1·\2", t)
    t = re.sub(r"\b(k?N|MN|kgf|tf)\s(m|mm|cm)\b(?!\w)", r"\1·\2", t)
    t = re.sub(r"\b(kN|N|kgf|tf|t|kg)\s?/\s?(m|cm|mm)(2|3)?\b", r"\1/\2\3", t)
    return _NUMERAL.sub(" ", t)


def _a_float(s: str) -> float | None:
    s = s.strip()
    if re.fullmatch(r"-?\d{1,3}(?:[ .]\d{3})+(?:,\d+)?", s):
        s = s.replace(" ", "").replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


@dataclass(frozen=True)
class Cantidad:
    texto: str
    numero: float
    unidad: str
    dimension: tuple[int, int, int]
    valor_si: float
    simbolo: str | None = None


@dataclass
class Hallazgo:
    tipo: str            # dimension_incoherente | cambio_de_unidad | sin_respaldo
    texto: str
    detalle: str
    grave: bool


@dataclass
class Informe:
    cantidades: list[Cantidad] = field(default_factory=list)
    hallazgos: list[Hallazgo] = field(default_factory=list)

    @property
    def graves(self) -> list[Hallazgo]:
        return [h for h in self.hallazgos if h.grave]

    def como_dict(self) -> dict:
        return {
            "n_cantidades": len(self.cantidades),
            "hallazgos": [{"tipo": h.tipo, "texto": h.texto, "detalle": h.detalle, "grave": h.grave} for h in self.hallazgos],
            "n_graves": len(self.graves),
        }


def extraer(texto: str) -> list[Cantidad]:
    t = _normalizar(texto)
    simbolo_en = {m.start("num"): m.group("sim") for m in _ASIGNACION.finditer(t)}
    salida = []
    for m in _CANTIDAD.finditer(t):
        n = _a_float(m.group("num"))
        if n is None:
            continue
        dim, f = UNIDADES[m.group("uni")]
        salida.append(Cantidad(m.group(0).strip(), n, m.group("uni"), dim, n * f, simbolo_en.get(m.start("num"))))
    return salida


def _dimension_esperada(simbolo: str) -> tuple[tuple[int, int, int], str] | None:
    for patron, dim, nombre in SIMBOLOS:
        if patron.match(simbolo):
            return dim, nombre
    return None


def _cerca(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol * max(abs(a), abs(b), 1e-12)


def verificar(respuesta: str, contexto: str = "", tolerancia: float = 0.03) -> Informe:
    """Revisa coherencia símbolo–unidad y respaldo con conversión contra el contexto.

    `tolerancia` es relativa (3 % cubre redondeos usuales de conversión, p. ej. 21 MPa ↔ 210 kgf/cm²)."""
    inf = Informe(cantidades=extraer(respuesta))
    ctx = extraer(contexto) if contexto else []
    for c in inf.cantidades:
        if c.simbolo:
            esperada = _dimension_esperada(c.simbolo)
            if esperada and esperada[0] != c.dimension:
                inf.hallazgos.append(Hallazgo(
                    "dimension_incoherente", c.texto,
                    f"{c.simbolo} es {esperada[1]}, pero {c.unidad} es {NOMBRE_DIMENSION.get(c.dimension, 'otra dimensión')}",
                    True))
                continue
        if not ctx or c.dimension == MASA:
            continue
        if any(k.dimension == c.dimension and _cerca(k.valor_si, c.valor_si, tolerancia) for k in ctx):
            continue
        mismo_numero = [k for k in ctx if _cerca(k.numero, c.numero, 1e-9)]
        if mismo_numero:
            k = mismo_numero[0]
            if k.dimension != c.dimension:
                detalle = (f"el contexto trae {k.texto} ({NOMBRE_DIMENSION.get(k.dimension, '?')}); la respuesta lo "
                           f"escribe en {c.unidad} ({NOMBRE_DIMENSION.get(c.dimension, '?')})")
            else:
                detalle = f"el contexto trae {k.texto}; {c.texto} difiere por el prefijo (factor {c.valor_si / k.valor_si:g})"
            inf.hallazgos.append(Hallazgo("cambio_de_unidad", c.texto, detalle, True))
        else:
            inf.hallazgos.append(Hallazgo("sin_respaldo", c.texto, "no aparece en el contexto en ninguna unidad equivalente", False))
    return inf
