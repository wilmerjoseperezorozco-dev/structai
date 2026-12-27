"""Convierte artículos de la NSR-10 leídos por texto_pdf.py en fragmentos para `nsr10_chunks` y los carga solo si no estaban.

El texto de la norma no viaja en el repositorio: entra y sale por archivos que viven fuera de él.

    python lote_articulos.py trocear articulos.json numerales.json lote.json
    python lote_articulos.py cargar lote.json              # simulación: no escribe nada
    python lote_articulos.py cargar lote.json --escribir   # inserta; nunca actualiza ni borra una fila que ya exista

No usa `carga_segura.reemplazar`: allí `nsr10_chunks` se agrupa por capítulo, y un lote parcial retiraría el resto del título.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import carga_segura as cs  # noqa: E402

MAXIMO, MAXIMO_FILA = 500, 680                        # el índice actual tiene mediana 299 y máximo 634; el vector solo lee los primeros 128 tokens
CAPITULOS = {"C": "NSR-10 Título C — Concreto Estructural", "F": "NSR-10 Título F — Estructuras Metálicas"}
_LITERAL = re.compile(r"\([a-z]\)\s")
_ROTULO = re.compile(r"(?=.{1,110}$)(\([a-z]+\)\s[^=≤≥]*|[^=≤≥]*:)$")
_EC = re.compile(r"\((?:[A-K](?:-[A-Z])?)[.\-][\d.\-]+[a-z]?\)\s*$")


def titulo_de(numeral: str, primero: str) -> tuple[str, str]:
    """«F.2.1 — Nombre — Texto…» -> («Nombre», «Texto…»). Sin nombre propio, el título queda vacío."""
    resto = re.sub(r"^" + re.escape(numeral) + r"\s*[—–-]?\s*", "", primero).strip()
    m = re.match(r"([^—–]{3,170}?)\s+[—–-]\s+(?=\S)|([^—–]{3,110})$", resto)
    if not m or (m.group(2) and re.search(r"\b(deben?|deberá|determinarán|es|son|será|serán|permite|exceder)\b|:$", resto)):
        return "", resto
    nombre = (m.group(1) or m.group(2)).strip().rstrip(".")
    return nombre, resto[m.end():].strip() if m.group(1) else ""


def _partir(t: str, tope: int) -> list[str]:
    """Parte por frases; si una frase sola no cabe, por punto y coma, coma o espacio. No pierde ni una palabra."""
    out = []
    while len(t) > tope:
        for corte in (r"(?<=[.;:])\s", r"(?<=,)\s", r"\s"):
            ms = [m for m in re.finditer(corte, t[: tope + 1]) if m.start() > tope // 3]
            if ms:
                break
        if not ms:
            break
        out.append(t[: ms[-1].start()].strip())
        t = t[ms[-1].end():].strip()
    return out + [t]


def filas_con_encabezado(filas: list[str]) -> list[str]:
    """«a | b» con su encabezado -> «Encabezado 1: a; Encabezado 2: b». Si las columnas no cuadran, la fila queda como está."""
    partes = [[c.strip() for c in f.split(" | ")] for f in filas]
    if partes[0][0].endswith(":"):
        return [" ".join(p) for p in partes]                                 # cuadro sin encabezado: «Ángulo: | θ ≥ 30°»
    n = 1
    while n < len(partes) and set(partes[n]) & set(partes[n - 1]) and not re.search(r"\d", "".join(partes[n][:1])) and len(partes[n]) >= len(partes[n - 1]) and n < 3:
        n += 1
    cab = partes[n - 1]
    if len(cab) < 2:
        return filas
    out, seccion, usada = [], "", True
    for p in partes[n:]:
        if len(p) == 1 and len(cab) > 2:                                    # renglón que abre una sección: acompaña a cada fila que cubre
            if not usada:
                out.append(seccion)
            seccion, usada = p[0], False
            continue
        fila = "; ".join(f"{c}: {v}" for c, v in zip(cab, p)) if len(p) == len(cab) else " | ".join(p)
        out.append(f"[{seccion}] {fila}" if seccion else fila)
        usada = True
    if not usada:
        out.append(seccion)
    return out or filas


def _unidades(ps: list[dict]) -> list[tuple[str, str, bool]]:
    """(contexto, texto, va pegada a la anterior): el contexto es el título de la tabla a la que pertenece la fila."""
    out, i, tabla = [], 0, ""
    while i < len(ps):
        t = ps[i]["t"].strip()
        if ps[i].get("tabla"):
            j = i
            while j < len(ps) and ps[j].get("tabla"):
                j += 1
            out += [(tabla, f, False) for f in filas_con_encabezado([p["t"].strip() for p in ps[i:j]])]
            i = j
            continue
        if re.match(r"Tabla [A-K]\S*\d", t) and len(t) < 260 and i + 1 < len(ps) and ps[i + 1].get("tabla"):
            tabla = re.sub(r"\s*\(continuación\)", "", t)
        elif out and not out[-1][0] and (re.match(r"[a-záéíóúñ]", t) and not re.match(r"\w{1,8}\s*=|donde|[a-z]\)", t)) and not re.search(r"[.:;]$", out[-1][1]) \
                and not _EC.search(out[-1][1]) and "=" not in out[-1][1]:
            out[-1] = ("", out[-1][1] + " " + t, out[-1][2])                # renglón que la página partió a mitad de frase
        else:
            out.append(("", t, bool(_EC.search(t)) or t in ("donde", "donde:", "y", "y:")))
        i += 1
    return out


def trocear(numeral: str, ps: list[dict], maximo: int = MAXIMO) -> list[dict]:
    """Fragmentos de un artículo, cada uno encabezado por su numeral y su nombre (y por el de la tabla, si es de una)."""
    if len(ps) > 1 and len(ps[0]["t"]) < 110 and re.match(re.escape(numeral) + r"\s*[—–-]", ps[1]["t"]):
        ps = ps[1:]                                                         # renglón del índice del capítulo, repetido
    nombre, primero = titulo_de(numeral, ps[0]["t"])
    if len(nombre) > 110:
        primero = f"{nombre} — {primero}"                                    # el encabezado lo recorta; el texto lo conserva entero
    ps = ([{**ps[0], "t": primero}] if primero else []) + ps[1:]
    cabeza = f"{numeral} — {nombre[:110]}" if nombre else numeral
    grupos: list[tuple[str, list[str]]] = []
    literal = ""                                                            # el caso «(d) Para almas en T:» al que pertenece lo que sigue
    for ctx, texto, pegada in _unidades(ps):
        pre = f"{cabeza} — {ctx[:150]}" if ctx else cabeza
        tope = (MAXIMO_FILA if ctx and len(texto) + len(pre) + 2 > maximo else maximo) - len(pre) - 2     # una fila de tabla no se parte
        for k, t in enumerate(_partir(texto, tope)):
            if grupos and grupos[-1][0] == pre and len("\n".join(grupos[-1][1])) + 1 + len(t) <= tope:
                grupos[-1][1].append(t)
            else:
                nuevo = [t]
                if grupos and grupos[-1][0] == pre and k == 0:              # la ecuación viaja con la frase que la presenta, y el rótulo con su contenido
                    while len(grupos[-1][1]) > 1 and len("\n".join([grupos[-1][1][-1], *nuevo])) <= tope and (
                            _ROTULO.match(grupos[-1][1][-1]) or (pegada and len(nuevo) == 1)):
                        nuevo.insert(0, grupos[-1][1].pop())
                if literal and not ctx and not _LITERAL.match(nuevo[0]) and len("\n".join(nuevo)) + len(literal) + 9 <= tope:
                    nuevo.insert(0, f"[sigue {literal}]")
                grupos.append((pre, nuevo))
        if not ctx and re.match(r"\([a-z]\)|donde", texto):
            literal = texto.rstrip(" :.") if _LITERAL.match(texto) and len(texto) < 120 else ""
    if not grupos:
        grupos = [(cabeza, [])]
    ident = "NSR10-" + numeral[0] + "-" + re.sub(r"[.\-]", "_", numeral)
    seccion = f"{numeral} ({nombre[:110]})" if nombre else numeral
    return [{"id": f"{ident}_lote1_p{i}", "capitulo": CAPITULOS[numeral[0]], "seccion": seccion, "titulo": pre[:500],
             "texto": pre + (": " + "\n".join(ts) if ts else "")} for i, (pre, ts) in enumerate(grupos, 1)]


def revisar(filas: list[dict]) -> list[str]:
    """Motivos para no cargar el lote."""
    p = []
    if len({f["id"] for f in filas}) != len(filas):
        p.append("hay ids repetidos")
    for f in filas:
        if set(f) != {"id", "capitulo", "seccion", "titulo", "texto"} or not all(isinstance(v, str) and v.strip() for v in f.values()):
            p.append(f"{f.get('id')}: campos incompletos")
        elif len(f["texto"]) > MAXIMO_FILA:
            p.append(f"{f['id']}: {len(f['texto'])} caracteres")
        elif "█" in f["texto"] or "\ufffd" in f["texto"]:
            p.append(f"{f['id']}: símbolo sin leer")
    return p


def _norma_del_capitulo(sb, capitulo: str) -> str:
    """La fila de `normas_registro` a la que ya apunta el resto del capítulo; sin ella no se sabría si el artículo está vigente."""
    r = sb.table("nsr10_chunks").select("norma_id").eq("capitulo", capitulo).not_.is_("norma_id", "null").limit(1000).execute().data
    ids = {f["norma_id"] for f in r}
    if len(ids) != 1:
        raise cs.CargaRechazada(f"No se escribió nada: {capitulo} apunta a {len(ids)} normas, se esperaba una")
    return ids.pop()


def cargar(sb, filas: list[dict], escribir: bool, vectorizar=cs._vectorizar) -> bool:
    """Inserta el lote entero o nada nuevo sobre lo que ya hay. True si escribió."""
    if p := revisar(filas):
        raise cs.CargaRechazada("No se escribió nada:\n  " + "\n  ".join(p[:20]))
    ids = [f["id"] for f in filas]
    ya = [r["id"] for i in range(0, len(ids), 200) for r in sb.table("nsr10_chunks").select("id").in_("id", ids[i:i + 200]).execute().data]
    if ya:
        raise cs.CargaRechazada(f"No se escribió nada: {len(ya)} fragmentos ya existen (por ejemplo {ya[0]})")
    norma = {c: _norma_del_capitulo(sb, c) for c in {f["capitulo"] for f in filas}}
    print(f"nsr10_chunks: {len(filas)} filas nuevas de {len({f['seccion'] for f in filas})} artículos; ninguna existente cambia")
    if not escribir:
        print("[simulación] no se escribió nada; para cargar, repita con --escribir")
        return False
    hechas: list[str] = []
    vectores = vectorizar([f["texto"] for f in filas])
    try:
        for i in range(0, len(filas), cs.LOTE):
            lote = [{**f, "norma_id": norma[f["capitulo"]], "embedding": v} for f, v in zip(filas[i:i + cs.LOTE], vectores[i:i + cs.LOTE], strict=True)]
            hechas += [r["id"] for r in sb.table("nsr10_chunks").insert(lote).execute().data]
    except Exception:
        cs._borrar(sb, "nsr10_chunks", hechas)                              # solo lo que acaba de insertar esta corrida
        print("La inserción falló: se retiró lo insertado y la base quedó como estaba.")
        raise
    print(f"OK: {len(hechas)} filas cargadas")
    return True


def main(argv: list[str]) -> None:
    if argv[0] == "trocear":
        arts, nums = (json.loads(Path(p).read_text(encoding="utf-8")) for p in argv[1:3])
        filas = [f for n in nums for f in trocear(n, arts[n])]
        if p := revisar(filas):
            raise SystemExit("\n".join(p))
        Path(argv[3]).write_text(json.dumps(filas, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(nums)} artículos, {len(filas)} fragmentos")
    else:
        cargar(cs.conectar(), json.loads(Path(argv[1]).read_text(encoding="utf-8")), "--escribir" in argv)


if __name__ == "__main__":
    main(sys.argv[1:])
