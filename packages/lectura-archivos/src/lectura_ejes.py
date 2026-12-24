"""Lectura de los ejes de una planta DXF (#1517, EXPERIMENTAL): propone luces, nunca las da por buenas.

No usa los nombres de las capas, porque cada oficina pone los suyos. Un eje es una línea con un rótulo (A, B… o 1, 2…) en la
prolongación de uno de sus extremos. Una planta es un grupo de ejes que se cruzan.

La unidad que declara el archivo puede ser falsa. El plano se delata solo: si las luces dibujadas aparecen escritas como cota, la
unidad queda respaldada; si aparecen con otra escala, hay contradicción. En ningún caso se confirma aquí: la acepta el ingeniero.
"""
from __future__ import annotations

import math
import re
from collections import defaultdict
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict

M_POR_UNIDAD = {1: 0.0254, 2: 0.3048, 4: 0.001, 5: 0.01, 6: 1.0}      # $INSUNITS de DXF
NOMBRE = {1: "pulgadas", 2: "pies", 4: "mm", 5: "cm", 6: "m"}
LUZ_M = (0.8, 30.0)
_ROTULO = re.compile(r"[A-Z]{1,2}'?|\d{1,2}'?")


class _Fijo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Familia(_Fijo):
    ejes: list[str]
    luces_dibujo: list[float]
    luces_m: Optional[list[float]]


class Planta(_Fijo):
    familias: list[Familia]
    unidad_archivo: Optional[str]
    unidad_sugerida: Optional[str]
    respaldo: Literal["COTAS", "SIN_COTAS", "CONTRADICCION"]


class LecturaEjes(_Fijo):
    plantas: list[Planta]
    problemas: list[str]


def _entidades(doc):
    for e in doc.modelspace():
        if e.dxftype() == "INSERT":
            yield from e.virtual_entities()
        else:
            yield e


def _centro(e) -> tuple[float, float]:
    if e.dxftype() == "MTEXT":
        return (e.dxf.insert.x, e.dxf.insert.y)
    p = e.dxf.align_point if (e.dxf.halign or e.dxf.valign) and e.dxf.hasattr("align_point") else e.dxf.insert
    return (p.x, p.y)


def _numero(s: str) -> Optional[float]:
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*(?:m|mm|cm)?", s.strip())
    return float(m.group(1).replace(",", ".")) if m else None


def _unir(segmentos, tol, hueco):
    """Une los tramos colineales que se tocan (un eje partido). Si hay un hueco son ejes distintos: otra planta en la misma hoja."""
    grupos: list[tuple[float, float, list]] = []
    for a, b in segmentos:
        ang = math.atan2(b[1] - a[1], b[0] - a[0]) % math.pi
        if math.pi - ang < 1e-3:
            ang = 0.0
        ux, uy = math.cos(ang), math.sin(ang)
        d = -uy * a[0] + ux * a[1]
        t = tuple(sorted((ux * a[0] + uy * a[1], ux * b[0] + uy * b[1])))
        g = next((g for g in grupos if abs(g[0] - ang) < 1e-3 and abs(g[1] - d) < tol), None)
        if g:
            g[2].append(t)
        else:
            grupos.append((ang, d, [t]))
    salida = []
    for ang, d, tramos in grupos:
        tramos.sort()
        i, f = tramos[0]
        for x, y in tramos[1:]:
            if x <= f + hueco:
                f = max(f, y)
            else:
                salida.append((ang, d, i, f))
                i, f = x, y
        salida.append((ang, d, i, f))
    return salida


def leer_ejes(doc) -> LecturaEjes:
    textos, segmentos, numeros = [], [], []
    for e in _entidades(doc):
        t = e.dxftype()
        if t in ("TEXT", "MTEXT"):
            s = (e.dxf.text if t == "TEXT" else e.plain_text()).strip()
            alto = float(e.dxf.height if t == "TEXT" else e.dxf.char_height)
            if _ROTULO.fullmatch(s):
                textos.append((s, *_centro(e), alto))
            if (v := _numero(s)) is not None:
                numeros.append(v)
        elif t == "LINE":
            segmentos.append(((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)))
        elif t == "LWPOLYLINE" and len(e) == 2:
            segmentos.append(tuple((p[0], p[1]) for p in e.get_points()))
        elif t == "DIMENSION":
            # Sin texto propio («» o «<>») la medida es automática y repite la geometría: no respalda nada.
            if (v := _numero(e.dxf.get("text", ""))) is not None:
                numeros.append(v)
    segmentos = [(a, b) for a, b in segmentos if math.dist(a, b) > 0]
    if not textos or not segmentos:
        return LecturaEjes(plantas=[], problemas=["no encontré rótulos de ejes junto a líneas"])
    largo = max(math.dist(a, b) for a, b in segmentos)
    lineas = _unir(segmentos, largo * 1e-5, largo * 1e-3)

    # Cada rótulo se queda con la línea más larga que apunta a él.
    ejes: dict[int, set[str]] = defaultdict(set)
    for s, x, y, alto in textos:
        mejor = None
        for k, (ang, d, t0, t1) in enumerate(lineas):
            ux, uy = math.cos(ang), math.sin(ang)
            t, lejos = ux * x + uy * y, abs(-uy * x + ux * y - d)
            hueco = max(t0 - t, t - t1)
            if t1 - t0 >= 8 * alto and -0.5 * alto <= hueco <= max(4 * alto, 0.05 * (t1 - t0)) and lejos <= 1.2 * alto:
                if mejor is None or t1 - t0 > mejor[0]:
                    mejor = (t1 - t0, k)
        if mejor:
            ejes[mejor[1]].add(s)

    problemas: list[str] = []
    for k in [k for k, v in ejes.items() if len(v) > 1]:
        problemas.append(f"un mismo eje tiene varios rótulos: {', '.join(sorted(ejes[k]))}")

    def cruzan(a, b):
        det = math.sin(b[0] - a[0])
        if abs(det) < 0.02:
            return False
        ta = (b[1] - a[1] * math.cos(b[0] - a[0])) / -det
        tb = (a[1] - b[1] * math.cos(b[0] - a[0])) / det
        return a[2] - 1e-6 * largo <= ta <= a[3] + 1e-6 * largo and b[2] - 1e-6 * largo <= tb <= b[3] + 1e-6 * largo

    pendientes, plantas, sueltos = set(ejes), [], set()
    while pendientes:
        grupo, cola = set(), [pendientes.pop()]
        while cola:
            k = cola.pop()
            grupo.add(k)
            nuevos = {j for j in pendientes if cruzan(lineas[k], lineas[j])}
            pendientes -= nuevos
            cola += nuevos
        porang: dict[int, list[int]] = defaultdict(list)
        for k in grupo:
            porang[round(math.degrees(lineas[k][0]) * 2) % 360].append(k)
        if len(porang) < 2:
            sueltos |= {s for k in grupo for s in ejes[k]}
            continue
        if len(porang) > 2:
            problemas.append("hay ejes en más de dos direcciones: no propongo luces")
            continue
        for v in porang.values():                               # un eje dibujado igual que los demás, pero sin rótulo, borra una luz
            a, _, t0, t1 = lineas[v[0]]
            tol = 0.01 * (t1 - t0)
            if any(j not in ejes and abs(g[0] - a) < 1e-3 and abs(g[2] - t0) < tol and abs(g[3] - t1) < tol for j, g in enumerate(lineas)):
                problemas.append("hay una línea igual a los ejes y sin rótulo: puede faltar una luz")
        plantas.append(_planta(doc, [sorted(v, key=lambda k: lineas[k][1]) for v in porang.values()], lineas, ejes, numeros, problemas))
    # Una elevación repite rótulos de la planta. Un rótulo que no está en ninguna planta es un eje que se perdería.
    perdidos = sorted(sueltos - {n for p in plantas for f in p.familias for s in f.ejes for n in s.split("/")})
    if plantas and perdidos:
        problemas.append(f"hay ejes rotulados que no se cruzan con los demás: {', '.join(perdidos)}")
    if not plantas and not problemas:
        problemas.append("no encontré ejes que se crucen")
    return LecturaEjes(plantas=plantas, problemas=problemas)


def _planta(doc, familias, lineas, ejes, numeros, problemas) -> Planta:
    ins = doc.header.get("$INSUNITS", 0)
    fams, luces = [], []
    for f in familias:
        nombres = ["/".join(sorted(ejes[k])) for k in f]
        ds = [abs(lineas[b][1] - lineas[a][1]) for a, b in zip(f, f[1:])]
        if _orden(nombres) == -1:
            nombres, ds = nombres[::-1], ds[::-1]
        elif _orden(nombres) == 0:
            problemas.append(f"los ejes {', '.join(nombres)} no van en orden o falta alguno")
        if nombres[0] not in ("A", "0", "1"):
            problemas.append(f"los ejes empiezan en {nombres[0]}: puede ser solo una parte de la planta")
        fams.append((nombres, ds))
        luces += ds
    candidatas = [u for u, k in M_POR_UNIDAD.items() if luces and all(LUZ_M[0] <= x * k <= LUZ_M[1] for x in luces)]

    def cotada(u):          # ¿cada luz, convertida con esa unidad, está escrita en m, cm o mm?
        escritas = lambda x: any(abs(v - x * M_POR_UNIDAD[u] * f) <= 0.006 * x * M_POR_UNIDAD[u] * f for v in numeros for f in (1, 100, 1000))
        return bool(luces) and all(escritas(x) for x in luces)

    con_cota = [u for u in candidatas if cotada(u)]
    archivo = ins if ins in M_POR_UNIDAD else None
    if con_cota:
        sugerida = archivo if archivo in con_cota else (con_cota[0] if len(con_cota) == 1 else None)
        respaldo = "COTAS" if archivo in (None, sugerida) and sugerida else "CONTRADICCION"
    else:
        sugerida = archivo if archivo in candidatas else None
        respaldo = "SIN_COTAS" if sugerida or archivo is None else "CONTRADICCION"
    if respaldo == "CONTRADICCION":
        problemas.append(f"el archivo dice {NOMBRE.get(ins, 'sin unidad')}, pero las luces o las cotas no concuerdan con eso")
    elif sugerida is None:
        problemas.append("el archivo no dice la unidad y no hay cotas que la respalden")
    k = M_POR_UNIDAD[sugerida] if sugerida and respaldo != "CONTRADICCION" else None
    return Planta(familias=[Familia(ejes=n, luces_dibujo=[round(x, 6) for x in d], luces_m=[round(x * k, 4) for x in d] if k else None) for n, d in fams],
                  unidad_archivo=NOMBRE.get(ins), unidad_sugerida=NOMBRE.get(sugerida) if sugerida else None, respaldo=respaldo)


def _orden(nombres: list[str]) -> int:
    """1 si van seguidos (A, B, C…), -1 si van al revés, 0 si hay un salto, una repetición o una mezcla."""
    def valor(s: str) -> Optional[int]:
        if s.isdigit():
            return int(s)
        return ord(s) - 64 if len(s) == 1 and s.isalpha() else None
    v = [valor(s) for s in nombres]
    if None in v or len({s.isdigit() for s in nombres}) > 1:
        return 0
    pasos = {b - a for a, b in zip(v, v[1:])}                       # type: ignore[operator]
    return 1 if pasos <= {1} else -1 if pasos == {-1} else 0
