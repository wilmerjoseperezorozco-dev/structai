"""Lectura de una tabla de sondeos con SPT (#1517, EXPERIMENTAL): propone datos, nunca los da por buenos.

Recibe filas ya leídas (de Excel o CSV); no abre archivos. Regla de oro: un valor que no se puede leer con certeza se queda en
None con su problema. Un rechazo no se convierte en N = 50, y N no se corrige por energía aquí.

Lo que permite atrapar errores sin conocer la respuesta es que un registro SPT se repite: N debe ser la suma de los dos últimos
tramos, y la profundidad debe crecer dentro de cada sondeo. Si faltan golpes por tramo, un dígito mal copiado es indetectable:
el lector se abstiene (n_campo = None) aunque el archivo traiga un N.

Formato colombiano: además lee muestra, clase SUCS, LL, LP, IP y humedad. IP debe ser LL − LP, y la clase de un suelo fino debe
cuadrar con la carta de plasticidad (ASTM D2487). Si no cuadra, la clase queda en None: no se elige cuál de los dos está mal.
"""
from __future__ import annotations

import math
import re
import unicodedata
from typing import Any, Literal, Optional, Sequence

from pydantic import BaseModel, ConfigDict

M_POR_UNIDAD = {"m": 1.0, "cm": 0.01, "ft": 0.3048}
PROFUNDIDAD_RARA_M = 100.0      # por encima se pregunta: suele ser una columna en cm o en pies
N_RARO = 100

LIMITES_PCT = {"ll": 500.0, "lp": 300.0, "ip": 400.0, "w": 800.0}       # por encima no hay suelo natural creíble
_SUCS = {"GW", "GP", "GM", "GC", "SW", "SP", "SM", "SC", "ML", "CL", "OL", "MH", "CH", "OH", "PT"}
_DOBLES = {"GW-GM", "GW-GC", "GP-GM", "GP-GC", "GC-GM", "SW-SM", "SW-SC", "SP-SM", "SP-SC", "SC-SM", "CL-ML"}

Campo = Literal["sondeo", "profundidad", "g1", "g2", "g3", "n", "n60", "tipo", "muestra", "sucs", "ll", "lp", "ip", "w"]
_TRAMOS: tuple[Campo, ...] = ("g1", "g2", "g3")
_CAMPOS: tuple[tuple[Campo, str], ...] = (      # el orden importa: N60 y N1(60) antes que N
    ("n60", r"n ?1? ?\(? ?60\b.*|.*\bn ?60\b.*|.*corregid.*"),
    ("g1", r".*(0 ?(-|a) ?15|0 ?(-|a) ?6 ?(in|\")).*|n ?1|g ?1|golpes de asiento"),
    ("g2", r".*(15 ?(-|a) ?30|6 ?(-|a) ?12 ?(in|\")).*|n ?2|g ?2"),
    ("g3", r".*(30 ?(-|a) ?45|12 ?(-|a) ?18 ?(in|\")).*|n ?3|g ?3"),
    ("muestra", r"(n|no|num|numero|id)? ?(de )?muestra( (n|no))?"),
    ("sucs", r"(clasificacion |clase |simbolo )?\(?(sucs|uscs|s u c s|u s c s)\)?|clasificacion"),
    ("ll", r"(l ?l|w ?l|limite liquido)( ?\(?%\)?)?"),
    ("lp", r"(l ?p|w ?p|limite plastico)( ?\(?%\)?)?"),
    ("ip", r"(i ?p|indice (de )?plasticidad)( ?\(?%\)?)?"),
    ("w", r"(w|w ?n|humedad( natural)?|contenido de (humedad|agua))( ?\(?%\)?)?"),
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
    muestra: Optional[str]
    sucs: Optional[str]
    ll_pct: Optional[float]
    lp_pct: Optional[float]
    ip_pct: Optional[float]
    no_plastico: bool
    humedad_pct: Optional[float]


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


def _sucs(x: Any) -> Optional[str]:
    s = re.sub(r"\s*[-/–]\s*", "-", str(x).strip().upper())
    if s in _SUCS | _DOBLES:
        return "Pt" if s == "PT" else s
    al_reves = "-".join(reversed(s.split("-")))
    return al_reves if al_reves in _DOBLES else None


def contradice_carta(sucs: str, ll: Optional[float], ip: Optional[float], no_plastico: bool = False) -> Optional[str]:
    """Por qué una clase de suelo fino no cabe en la carta de plasticidad; None si cabe o si faltan datos para saberlo."""
    if no_plastico:
        return "un suelo no plástico no puede ser arcilla" if sucs in ("CL", "CH", "CL-ML") else None
    if ll is not None and sucs in ("CH", "MH", "OH") and ll < 50:
        return f"{sucs} exige LL de 50 o más y dice {ll:g}"
    if ll is not None and sucs in ("CL", "ML", "OL", "CL-ML") and ll >= 50:
        return f"{sucs} exige LL menor que 50 y dice {ll:g}"
    if ll is None or ip is None:
        return None
    linea_a = 0.73 * (ll - 20)
    if sucs in ("CL", "CH", "CL-ML") and ip < linea_a:
        return f"{sucs} va sobre la línea A y con LL = {ll:g} e IP = {ip:g} queda debajo"
    if sucs == "MH" and ip >= linea_a:
        return f"MH va bajo la línea A y con LL = {ll:g} e IP = {ip:g} queda encima"
    if (sucs == "CL" and ip <= 7) or (sucs == "CL-ML" and not 4 <= ip <= 7) or (sucs == "ML" and ip >= 4 and ip >= linea_a):
        return f"{sucs} no corresponde a LL = {ll:g} e IP = {ip:g}"
    return None


def _titulos(filas: Sequence[Sequence[Any]], i: int) -> tuple[list[Any], int]:
    """Títulos de la fila i y cuántas filas ocupan. En los informes el grupo «Golpes» va arriba y los tramos en la fila de abajo."""
    una = list(filas[i])
    if i + 1 >= len(filas) or not any(_campo(x) == "profundidad" for x in una):
        return una, 1
    abajo = list(filas[i + 1]) + [None] * max(0, len(una) - len(filas[i + 1]))
    una += [None] * (len(abajo) - len(una))
    hay = [x for x in abajo if not _vacia(x)]
    es_subtitulo = bool(hay) and all(isinstance(x, str) for x in hay) and sum(_campo(x) is not None for x in hay) >= max(2, len(hay) / 2)
    return ([b if not _vacia(b) else a for a, b in zip(una, abajo)], 2) if es_subtitulo else (una, 1)


def leer_spt(filas: Sequence[Sequence[Any]]) -> LecturaSPT:
    problemas: list[Problema] = []
    ignoradas: list[str] = []

    def falla(fila: Optional[int], campo: str, motivo: str) -> None:
        problemas.append(Problema(fila=fila, campo=campo, motivo=motivo))

    def fin(ens: list[EnsayoLeido], cols: dict[str, str], u: Optional[str], ok: bool) -> LecturaSPT:
        return LecturaSPT(ensayos=ens, problemas=problemas, columnas=cols, ignoradas=ignoradas, unidad_profundidad=u, legible=ok)  # type: ignore[arg-type]

    cab = next((i for i, f in enumerate(filas[:30]) if "profundidad" in (c := [_campo(x) for x in _titulos(filas, i)[0]]) and ({"n", "n60", "g3"} & set(c))), None)
    if cab is None:
        falla(None, "encabezado", "no encontré una fila de títulos con la profundidad y los golpes")
        return fin([], {}, None, False)
    encabezado, alto = _titulos(filas, cab)
    campos = [_campo(x) for x in encabezado]
    ignoradas += [str(x) for x, c in zip(encabezado, campos) if c is None and not _vacia(x)]
    repetidos = {c for c in campos if c and campos.count(c) > 1}
    if repetidos:
        falla(cab + 1, "encabezado", f"hay más de una columna para {', '.join(sorted(repetidos))}: dime cuál es")
        return fin([], {}, None, False)
    col = {c: j for j, c in enumerate(campos) if c}
    titulos = {c: str(encabezado[j]) for c, j in col.items()}
    unidad = _unidad(encabezado[col["profundidad"]])
    if unidad is None:
        falla(cab + 1, "profundidad", "el título no dice la unidad (m, cm o pies): no la supongo")

    nombre_tramo = {"g1": "0-15 cm", "g2": "15-30 cm", "g3": "30-45 cm"}
    ensayos: list[EnsayoLeido] = []
    sondeo: Optional[str] = None
    ultima: dict[Optional[str], float] = {}
    for i, f in enumerate(filas[cab + alto:], cab + alto + 1):
        celda = {c: (f[j] if j < len(f) else None) for c, j in col.items()}
        if all(_vacia(x) for x in celda.values()):
            continue
        if not _vacia(celda.get("sondeo")):
            sondeo = str(celda["sondeo"]).strip()       # una celda combinada solo trae el nombre en su primera fila
        if all(_vacia(v) for c, v in celda.items() if c not in ("sondeo", "tipo", "muestra")):
            continue
        # muestra de laboratorio sin SPT (Shelby, bolsa): no es un ensayo con el N perdido
        sin_spt = all(_vacia(celda.get(c)) for c in (*_TRAMOS, "n", "n60"))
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
        faltan = [c for c in _TRAMOS if _vacia(celda.get(c))]
        if faltan and not rechazo and not sin_spt:
            falla(i, "n", f"faltan golpes por tramo ({', '.join(nombre_tramo[c] for c in faltan)}): sin ellos no puedo comprobar N")
            n = None
        if rechazo:
            n = None
            falla(i, "n", "rechazo: el registro no da un N; no lo cambio por 50")
        elif n is not None and n > N_RARO:
            falla(i, "n", f"N = {n} es demasiado alto para un SPT normal: confírmalo")
        if re.fullmatch(r"c|cono.*|spt ?\(? ?c ?\)?|cone", _norm(celda.get("tipo"))):
            falla(i, "tipo", "el ensayo se hizo con cono, no con cuchara partida: su N no es el de las correlaciones usuales")
        n60 = _numero(celda.get("n60"))
        if n60 is not None and not (math.isfinite(n60) and n60 >= 0):
            falla(i, "n60", f"N60 = {n60:g} no es posible: no puede ser negativo")
            n60 = None
        if n is None and not rechazo and not sin_spt and n60 is None and not any(q.fila == i and q.campo in ("n", "g2", "g3") for q in problemas):
            falla(i, "n", "sin N ni golpes")

        def porcentaje(c: str) -> Optional[float]:
            v = celda.get(c)
            if _vacia(v) or (c in ("ll", "lp", "ip") and re.fullmatch(r"n ?p|no plastico", _norm(v))):
                return None
            x = _numero(str(v).rstrip(" %") if isinstance(v, str) else v)
            if x is None or not 0 <= x <= LIMITES_PCT[c]:
                falla(i, c, f"no es un porcentaje creíble: {v!r}")
                return None
            return x

        ll, lp, ip, w = (porcentaje(c) for c in ("ll", "lp", "ip", "w"))
        np = any(re.fullmatch(r"n ?p|no plastico", _norm(celda.get(c))) for c in ("ll", "lp", "ip"))
        if np and ip:
            falla(i, "ip", f"dice no plástico y también IP = {ip:g}")
            ip, np = None, False
        if ll is not None and ip is not None and (ip > ll or (lp is not None and abs(ll - lp - ip) > 1.0)):
            falla(i, "ip", f"IP = {ip:g} no cuadra con LL = {ll:g}" + (f" y LP = {lp:g}" if lp is not None else ""))
            ll = lp = ip = None
        s = celda.get("sucs")
        sucs = None if _vacia(s) else _sucs(s)
        if sucs is None and not _vacia(s):
            falla(i, "sucs", f"no es una clase SUCS: {s!r}")
        elif sucs is not None and (motivo := contradice_carta(sucs, ll, ip, np)):
            falla(i, "sucs", motivo)
            sucs = None
        ensayos.append(EnsayoLeido(fila=i, sondeo=sondeo, profundidad_m=prof, golpes=golpes, n_campo=n, n60=n60, rechazo=rechazo,
                                   muestra=None if _vacia(celda.get("muestra")) else str(celda["muestra"]).strip(), sucs=sucs,
                                   ll_pct=ll, lp_pct=lp, ip_pct=ip, no_plastico=np, humedad_pct=w,
                                   comprobable=n is not None and suma is not None and not _vacia(celda.get("n"))))
    if not ensayos:
        falla(None, "filas", "la tabla no tiene ensayos")
    if ensayos and "sondeo" not in col:
        falla(None, "sondeo", "la tabla no dice a qué sondeo pertenece cada fila")
    return fin(ensayos, titulos, unidad, bool(ensayos))
