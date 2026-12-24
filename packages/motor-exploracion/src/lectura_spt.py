"""Lectura de una tabla de sondeos con SPT (#1517, EXPERIMENTAL): propone datos, nunca los da por buenos.

Recibe filas ya leídas (de Excel o CSV); no abre archivos. Regla de oro: un valor que no se puede leer con certeza se queda en
None con su problema. Un rechazo no se convierte en N = 50, y N no se corrige por energía aquí.

Lo que permite atrapar errores sin conocer la respuesta es que un registro SPT se repite: N debe ser la suma de los dos últimos
tramos, y la profundidad debe crecer dentro de cada sondeo. Si el archivo trae N sin los golpes por tramo, un dígito mal copiado
es indetectable, y `comprobable` lo dice.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Literal, Optional, Sequence

from pydantic import BaseModel, ConfigDict

M_POR_UNIDAD = {"m": 1.0, "cm": 0.01, "ft": 0.3048}
PROFUNDIDAD_RARA_M = 100.0      # por encima se pregunta: suele ser una columna en cm o en pies
N_RARO = 100

Campo = Literal["sondeo", "profundidad", "g1", "g2", "g3", "n", "n60", "tipo"]
_CAMPOS: tuple[tuple[Campo, str], ...] = (      # el orden importa: N60 y N1(60) antes que N
    ("n60", r"n ?1? ?\(? ?60\b.*|.*\bn ?60\b.*|.*corregid.*"),
    ("g1", r".*(0 ?(-|a) ?15|0 ?(-|a) ?6 ?(in|\")).*|n ?1|g ?1|golpes de asiento"),
    ("g2", r".*(15 ?(-|a) ?30|6 ?(-|a) ?12 ?(in|\")).*|n ?2|g ?2"),
    ("g3", r".*(30 ?(-|a) ?45|12 ?(-|a) ?18 ?(in|\")).*|n ?3|g ?3"),
    ("tipo", r"tipo( de)?( ensayo| punta| muestreador)?( \(.*\))?"),
    ("sondeo", r"(sondeo|perforacion|barreno|borehole|bh|id sondeo|hoyo)\b.*"),
    ("profundidad", r"(prof|profundidad|depth|cota de ensayo)\b.*"),
    ("n", r"n|n ?spt|spt|n (de )?campo.*|n registrado|golpes ?/ ?pie|n ?\(? ?golpes ?/ ?(pie|30 ?cm) ?\)?|spt n|n value"),
)


class _Fijo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class EnsayoLeido(_Fijo):
    fila: int
    sondeo: Optional[str]
    profundidad_m: Optional[float]
    golpes: tuple[Optional[int], Optional[int], Optional[int]]
    n_campo: Optional[int]
    n60: Optional[float]
    rechazo: bool
    comprobable: bool


class Problema(_Fijo):
    fila: Optional[int]
    campo: str
    motivo: str


class LecturaSPT(_Fijo):
    ensayos: list[EnsayoLeido]
    problemas: list[Problema]
    columnas: dict[str, str]
    ignoradas: list[str]
    unidad_profundidad: Optional[Literal["m", "cm", "ft"]]
    legible: bool


def _norm(x: Any) -> str:
    s = unicodedata.normalize("NFKD", str(x if x is not None else "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[\s_.:]+", " ", s).strip()


def _campo(titulo: Any) -> Optional[Campo]:
    s = _norm(titulo)
    return next((c for c, r in _CAMPOS if s and re.fullmatch(r, s)), None)


def _unidad(titulo: Any) -> Optional[str]:
    s = _norm(titulo)
    hay = {u for u, r in (("cm", r"\bcms?\b"), ("m", r"\b(m|mts?|metros?)\b"), ("ft", r"\b(ft|feet|pies?)\b")) if re.search(r, s)}
    return hay.pop() if len(hay) == 1 else None


def _numero(x: Any) -> Optional[float]:
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x) if x == x and abs(x) != float("inf") else None
    s = str(x).strip()
    return float(s.replace(",", ".")) if re.fullmatch(r"-?\d+(?:[.,]\d+)?", s) else None


def _vacia(x: Any) -> bool:
    return x is None or str(x).strip() in ("", "-", "--", "—", "n/a", "N/A")


def _es_rechazo(x: Any) -> bool:
    s = _norm(x)
    return bool(re.fullmatch(r"r|rechazo.*|refusal|>=? ?\d+|\d+ ?/ ?\d+.*|\d+\+", s))


def leer_spt(filas: Sequence[Sequence[Any]]) -> LecturaSPT:
    problemas: list[Problema] = []
    ignoradas: list[str] = []

    def falla(fila: Optional[int], campo: str, motivo: str) -> None:
        problemas.append(Problema(fila=fila, campo=campo, motivo=motivo))

    def fin(ens: list[EnsayoLeido], cols: dict[str, str], u: Optional[str], ok: bool) -> LecturaSPT:
        return LecturaSPT(ensayos=ens, problemas=problemas, columnas=cols, ignoradas=ignoradas, unidad_profundidad=u, legible=ok)  # type: ignore[arg-type]

    cab = next((i for i, f in enumerate(filas[:30]) if "profundidad" in (c := [_campo(x) for x in f]) and ({"n", "n60", "g3"} & set(c))), None)
    if cab is None:
        falla(None, "encabezado", "no encontré una fila de títulos con la profundidad y los golpes")
        return fin([], {}, None, False)
    campos = [_campo(x) for x in filas[cab]]
    ignoradas += [str(x) for x, c in zip(filas[cab], campos) if c is None and not _vacia(x)]
    repetidos = {c for c in campos if c and campos.count(c) > 1}
    if repetidos:
        falla(cab + 1, "encabezado", f"hay más de una columna para {', '.join(sorted(repetidos))}: dime cuál es")
        return fin([], {}, None, False)
    col = {c: j for j, c in enumerate(campos) if c}
    titulos = {c: str(filas[cab][j]) for c, j in col.items()}
    unidad = _unidad(filas[cab][col["profundidad"]])
    if unidad is None:
        falla(cab + 1, "profundidad", "el título no dice la unidad (m, cm o pies): no la supongo")

    ensayos: list[EnsayoLeido] = []
    sondeo: Optional[str] = None
    ultima: dict[Optional[str], float] = {}
    for i, f in enumerate(filas[cab + 1:], cab + 2):
        celda = {c: (f[j] if j < len(f) else None) for c, j in col.items()}
        if all(_vacia(x) for x in celda.values()):
            continue
        if not _vacia(celda.get("sondeo")):
            sondeo = str(celda["sondeo"]).strip()       # una celda combinada solo trae el nombre en su primera fila
        if all(_vacia(v) for c, v in celda.items() if c not in ("sondeo", "tipo")):
            continue
        p = _numero(celda["profundidad"])
        prof = round(p * M_POR_UNIDAD[unidad], 4) if p is not None and unidad else None
        if p is None:
            falla(i, "profundidad", f"no es un número: {celda['profundidad']!r}")
        elif prof is not None:
            if prof < 0 or prof > PROFUNDIDAD_RARA_M:
                falla(i, "profundidad", f"{prof:g} m no parece un SPT: ¿la columna está en otra unidad?")
                prof = None
            elif sondeo in ultima and prof <= ultima[sondeo]:
                falla(i, "profundidad", f"{prof:g} m no es mayor que la anterior ({ultima[sondeo]:g} m) del mismo sondeo")
            if prof is not None:
                ultima[sondeo] = max(prof, ultima.get(sondeo, prof))

        def entero(c: str) -> Optional[int]:
            v = celda.get(c)
            if _vacia(v) or _es_rechazo(v):
                return None
            x = _numero(v)
            if x is None or x < 0 or x != int(x):
                falla(i, c, f"no es un número entero de golpes: {v!r}")
                return None
            return int(x)

        rechazo = any(_es_rechazo(celda.get(c)) for c in ("g1", "g2", "g3", "n"))
        golpes = (entero("g1"), entero("g2"), entero("g3"))
        n = entero("n")
        suma = golpes[1] + golpes[2] if golpes[1] is not None and golpes[2] is not None else None
        if n is not None and suma is not None and n != suma:
            falla(i, "n", f"dice N = {n}, pero los dos últimos tramos suman {suma}")
            n = None
        elif n is None and _vacia(celda.get("n")) and suma is not None and not rechazo:
            n = suma
        if rechazo:
            n = None
            falla(i, "n", "rechazo: el registro no da un N; no lo cambio por 50")
        elif n is not None and n > N_RARO:
            falla(i, "n", f"N = {n} es demasiado alto para un SPT normal: confírmalo")
        if re.fullmatch(r"c|cono.*|spt ?\(? ?c ?\)?|cone", _norm(celda.get("tipo"))):
            falla(i, "tipo", "el ensayo se hizo con cono, no con cuchara partida: su N no es el de las correlaciones usuales")
        n60 = _numero(celda.get("n60"))
        if n is None and not rechazo and n60 is None and not any(q.fila == i and q.campo in ("n", "g2", "g3") for q in problemas):
            falla(i, "n", "sin N ni golpes")
        ensayos.append(EnsayoLeido(fila=i, sondeo=sondeo, profundidad_m=prof, golpes=golpes, n_campo=n, n60=n60, rechazo=rechazo,
                                   comprobable=n is not None and suma is not None and not _vacia(celda.get("n"))))
    if not ensayos:
        falla(None, "filas", "la tabla no tiene ensayos")
    if ensayos and "sondeo" not in col:
        falla(None, "sondeo", "la tabla no dice a qué sondeo pertenece cada fila")
    return fin(ensayos, titulos, unidad, bool(ensayos))
