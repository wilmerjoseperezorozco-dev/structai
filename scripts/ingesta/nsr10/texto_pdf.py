"""Texto oficial de los artículos de la NSR-10, en orden de lectura y con sus fórmulas ya revisadas (#1547, #1548).

    python texto_pdf.py NSR10.pdf salida.json PREFIJO PAGINA_INICIAL PAGINA_FINAL

La salida es {numeral: [{"t": párrafo, "p": página, "duda": bool}]}. Ni el PDF ni la salida se publican en el repositorio.
Las figuras no se leen. Una tabla se guarda fila por fila solo si su cuadrícula se reconoce; si no, se anota en "tablas_sin_leer"."""
from __future__ import annotations

import json
import re
import sys

import formulas_pdf as fp
import formulas_revisadas as rev

ENCABEZADO, PIE = 40, 752
TITULO_TABLA = re.compile(r"^(Tabla|Figura) (?:[A-K](?:-[A-Z])?(?:\.\d+)+)-\d+\w*", re.I)
LITERAL = re.compile(r"^(\(?[a-z]{1,4}\)|\(?\d{1,2}\)|•|-\s)")
VINETA = {"\uf0b7": "•", "\uf02d": "−", "\uf0a3": "≤", "\uf0b3": "≥"}


OFICIALES = json.loads(rev.DESTINO.read_text(encoding="utf-8"))


def _esqueleto(t: str) -> str:
    return re.sub(r"[\s·^()\[\]]", "", t)


def _formula(num: str, crudo: str) -> tuple[str, bool]:
    """(texto revisado, dudosa). Es dudosa toda expresión con raíz, fracción o potencia que no esté entre las fórmulas revisadas."""
    clave = _esqueleto(crudo)
    for leida, buena in rev.CORRECCIONES.get(num, {}).items():
        if buena and _esqueleto(leida) == clave:
            return buena, False
    limpia = rev.pulir(crudo)
    if num.startswith("F.2.10") or num.startswith("F.2.11"):
        limpia = re.sub(r"\bI(?=[be]\b)", "ℓ", limpia)
    limpia = re.sub(r"\bbI\b", "bℓ", limpia).replace("√EFy", "√(E·Fy)").replace("(EFyw·tf)", "(E·Fyw·tf)")
    limpia = re.sub(r"\bsen·(?=\(?[θα])", "sen ", re.sub(r"\bsen²·(?=θ)", "sen² ", limpia))
    limpia = re.sub(r"\bφ([bcvtB]?)·(?=[A-Z][a-z]*\b)", r"φ\1", limpia)
    if any(_esqueleto(q.split(" (la página")[0]) == _esqueleto(limpia) for q in OFICIALES.get(num, [])):
        return limpia, False
    if re.fullmatch(r"\S+ = \S+ \S+|1500 ≤ wc ≤ 2500|\((KL/r|b/t|D/t)\)[mo]", limpia):
        return limpia, False
    simple = len(limpia) <= 6 or not re.search(r"[√/^⁰-⁹²³()\[\]]", limpia)
    return limpia, not fp.bien_formada(crudo) if simple and len(limpia) > 2 else not simple


def _unir_linea(num: str, linea: list[fp.Atomo]) -> tuple[str, bool]:
    linea = sorted(linea, key=lambda a: a.x0)
    tramos: list[list[fp.Atomo]] = []
    for a in linea:
        if tramos and tramos[-1][-1].mate == a.mate and (not a.mate or a.x0 - max(q.x1 for q in tramos[-1]) < 16):
            tramos[-1].append(a)
        else:
            tramos.append([a])
    s, duda = "", False
    for t in tramos:
        if t[0].mate:
            texto, d = _formula(num, fp._limpiar(fp.unir(t)))
            duda |= d
        else:
            texto = ""
            for a, b in zip(t, [None, *t]):
                t0 = a.texto.strip()
                if a.tam < 7.4 and re.fullmatch(r"[-−]?\d{1,2}", t0) and re.search(r"(10|m)$", texto):      # 44 × 10⁸, mm²
                    texto += t0.replace("-", "⁻").replace("−", "⁻").translate(fp.SUPER)
                    continue
                pegado = b is not None and a.x0 - b.x1 < 1.2
                texto += ("" if pegado or not texto else " ") + t0
        s += texto if not s or re.match(r"^[,.;:)]", texto) or s.endswith("(") else " " + texto
    s = re.sub(r"(?<=\d)\s*\^?D\b(?! ?=)", "°", s) if "^D" in s else s
    for k, v in VINETA.items():
        s = s.replace(k, v)
    s = re.sub(r"\b(c?mm?)([2346])\b", lambda m: m.group(1) + m.group(2).translate(fp.SUPER), s)
    return re.sub(r"\s+", " ", re.sub(r"\.{4,}", ": ", s)).strip(), duda


def _lineas(atomos: list[fp.Atomo]) -> list[list[fp.Atomo]]:
    lineas: list[list[fp.Atomo]] = []
    es_base = lambda a: a.estructura or a.tam >= fp.CUERPO - 0.6 or (not a.mate and a.tam >= 7.4)       # las notas van en 8 puntos
    base = [a for a in atomos if es_base(a)]
    for a in sorted(base, key=lambda a: a.yc):
        ln = next((q for q in reversed(lineas[-3:]) if abs(sum(x.yc for x in q) / len(q) - a.yc) < min(5, 0.45 * a.tam)), None)
        if ln is None:
            lineas.append([a])
        else:
            ln.append(a)
    for a in atomos:                                       # índices y exponentes: a la línea del símbolo que tienen al lado
        if es_base(a) or not lineas:
            continue
        def lejos(ln):
            y = sum(x.yc for x in ln) / len(ln)
            x = min(min(abs(a.x0 - q.x1), abs(q.x0 - a.x1), 0 if q.x0 <= a.xc <= q.x1 else 99) for q in ln)
            return abs(y - a.yc) + min(x, 30) * 0.4
        min(lineas, key=lejos).append(a)
    return sorted(lineas, key=lambda ln: sum(a.yc for a in ln) / len(ln))


def _filas(celdas: list[list[str] | None]) -> list[list[str]]:
    """Una fila de la cuadrícula puede traer varias filas de datos sin raya entre ellas: se separan si todas las celdas cuadran."""
    largos = {len(c) for c in celdas if c}
    if len(largos) == 1 and (n := largos.pop()) >= 3 and sum(bool(c) for c in celdas) >= 2 and all(len(x) < 26 for c in celdas if c for x in c):
        return [[c[i] for c in celdas if c] for i in range(n)]
    out = []
    for c in celdas:
        if not c:
            continue
        cortas = len(c) > 1 and all(re.search(r"\d", x) and len(x) < 14 or len(x) <= 2 for x in c)
        t = c[0]
        for a, b in zip(c, c[1:]):
            ec = re.search(r"[=<>≤≥]", b) and re.search(r"[=<>≤≥]", t) and len(b) < 40 and not re.search(r"[=<>≤≥]$|^[=<>≤≥]", a + b)
            t += ("; " if cortas or ec else " ") + b
        out.append(t)
    return [out]


def _tabla(tb, atomos: list[fp.Atomo], num: str) -> list[str]:
    filas = []
    for fila in tb.rows:
        celdas = []
        propias = [c for c in fila.cells if c]
        if not propias:
            continue
        y = min(((c[3] - c[1], (c[1] + c[3]) / 2) for c in propias))[1]          # las celdas que abarcan varias filas se repiten en cada una
        for c in sorted({q for q in tb.cells if q and q[1] < y < q[3]}, key=lambda q: q[0]):
            dentro = [a for a in atomos if c[0] - 1 <= a.xc <= c[2] + 1 and c[1] - 1 <= a.yc <= c[3] + 1]
            celdas.append([_unir_linea(num, ln)[0] for ln in _lineas(dentro)])
        filas += _filas(celdas)
    return [" | ".join(c for c in f if c) for f in filas if any(f)]


def extraer(pdf, prefijo: str, desde: int, hasta: int) -> dict:
    out: dict[str, list[dict]] = {}
    sin_leer: list[str] = []
    num, ultima_y = None, 0.0
    for n in range(desde, hasta + 1):
        pg = pdf[n]
        raices, rayas, inclinadas = fp._dibujos(pg)
        inclinadas = [q for q in inclinadas if not any(r[4] - 2 <= (q[0] + q[2]) / 2 <= r[0] + 2 and r[1] - 3 <= (q[1] + q[3]) / 2 <= r[3] + 3 for r in raices)]
        barras = [fp.Atomo("/", x0, (y0 + y1) / 2 - 5, x1, (y0 + y1) / 2 + 5, 10.0, True) for x0, y0, x1, y1 in inclinadas]
        at = [a for a in fp.resolver(fp.atomos_de(pg) + barras, raices, rayas) if ENCABEZADO < a.yc < PIE and a.texto.strip()]
        texto = pg.get_text()
        titulos = re.findall(r"(?m)^\s*(Tabla (?:F|C-D)[\d.]+-\w+)", texto)
        tablas = [t for t in pg.find_tables().tables if t.row_count > 1 and t.col_count > 1] if titulos else []
        if titulos and not tablas:
            sin_leer.append(f"{titulos[0]} (página {n + 1})")
        negritas = [(m.group(1), ln["bbox"][1]) for b in pg.get_text("dict")["blocks"] for ln in b.get("lines", [])
                    if (m := fp.NUMERAL.match("".join(s["text"] for s in ln["spans"]).strip()))
                    and any("Bold" in s["font"] and s["text"].strip().startswith(m.group(1)[:3]) for s in ln["spans"])]
        cajas = [t.bbox for t in tablas]
        dentro = lambda a: any(c[0] <= a.xc <= c[2] and c[1] <= a.yc <= c[3] for c in cajas)
        cosas = [(sum(a.yc for a in ln) / len(ln), min(a.x0 for a in ln), ln) for ln in _lineas([a for a in at if not dentro(a)])]
        cosas += [(t.bbox[1], 0.0, t) for t in tablas]
        ultima_y = 0.0
        for y, x0, ln in sorted(cosas, key=lambda q: q[0]):
            if not isinstance(ln, list):
                if num:
                    out[num] += [{"t": f, "p": n + 1, "duda": False, "tabla": True} for f in _tabla(ln, [a for a in at if dentro(a)], num)]
                ultima_y = ln.bbox[3]
                continue
            s, duda = _unir_linea(num or "", ln)
            m = fp.NUMERAL.match(s)
            nuevo = bool(m) and not re.match(r"-\d", s[m.end():]) and any(k == m.group(1) and abs(v - y) < 14 for k, v in negritas)
            if nuevo:
                num = m.group(1) if m.group(1).startswith(prefijo) else None
                if num:
                    out.setdefault(num, [])
            if num is None:
                continue
            ps = out[num]
            ecuacion = re.search(r"\((?:F|C-D)[\w.]*-\d+\w*\)$", s) or (ln[0].mate and all(a.mate for a in ln))
            definicion = bool(re.match(r"^\S{1,14}(?:,? \S{1,8})? = ", s)) and min(ln, key=lambda a: a.x0).mate
            if (nuevo or definicion or not ps or ps[-1].get("tabla") or TITULO_TABLA.match(s) or LITERAL.match(s) or ecuacion or ps[-1].get("ec")
                    or (ultima_y and y - ultima_y > 17) or ps[-1]["t"].endswith(":")):
                ps.append({"t": s, "p": n + 1, "y": round(y), "duda": duda, "ec": bool(ecuacion)})
            else:
                ps[-1]["t"] += " " + s
                ps[-1]["duda"] |= duda
            ultima_y = y
    return {"articulos": out, "tablas_sin_leer": sin_leer}


if __name__ == "__main__":
    import fitz
    r = extraer(fitz.open(sys.argv[1]), sys.argv[3], int(sys.argv[4]), int(sys.argv[5]))
    with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    print(len(r["articulos"]), "artículos;", len(r["tablas_sin_leer"]), "páginas con tabla sin leer")
