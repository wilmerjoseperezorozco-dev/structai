"""Reconstruye las fórmulas de la NSR-10 desde la geometría de la página oficial (#1544).

El extractor de texto perdía las raíces (son dibujos, no letras) y desordenaba las fracciones. Aquí cada raíz y cada
raya de fracción se toma del dibujo vectorial y se aplica a los símbolos que tiene debajo, encima o dentro.

    python formulas_pdf.py NSR10.pdf salida.json [--titulos CDF]

La salida es {numeral: [{"texto", "pagina", "caja"}]}. El PDF no se publica."""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass

NUMERAL = re.compile(r"^([A-K](?:-[A-Z])?(?:\.\d+)+)\b")
FUENTE_MATE = re.compile(r"TimesNewRoman|Symbol|MTExtra|MT-Extra|Euclid", re.I)
MT_EXTRA = {"A": "ℓ", "l": "ℓ", "K": "…", "L": "⋯"}
PARENTESIS = {**dict.fromkeys("⎛⎜⎝", "("), **dict.fromkeys("⎞⎟⎠", ")"), **dict.fromkeys("⎡⎢⎣", "["), **dict.fromkeys("⎤⎥⎦", "]"),
              **dict.fromkeys("⎧⎨⎩⎪", "{"), **dict.fromkeys("⎫⎬⎭", "}")}
CUERPO = 9.3                      # los símbolos van en 10 puntos; los índices, en 7 o 9
GRANDES = set("()[]{}")
SUPER = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


@dataclass
class Atomo:
    texto: str
    x0: float
    y0: float
    x1: float
    y1: float
    tam: float
    mate: bool
    estructura: bool = False      # raíz o fracción ya resuelta
    fraccion: bool = False
    real: tuple | None = None     # (y0, y1) de todo lo que contiene; y0–y1 de una fracción es solo la franja de su raya

    @property
    def xc(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def yc(self) -> float:
        return (self.y0 + self.y1) / 2


def _simple(t: str) -> bool:
    return bool(re.fullmatch(r"[^\s+\-−·/=≤≥]+", t)) and t.count("(") == t.count(")")


def _envolver(t: str) -> str:
    return t if _simple(t) else f"({t})"


def unir(atomos: list[Atomo]) -> str:
    """Escribe en una línea atomos que ya no contienen raíces ni fracciones sueltas: ordena por x y resuelve sub y superíndices."""
    if not atomos:
        return ""
    atomos = sorted(atomos, key=lambda a: a.x0)
    grande = max((a.tam for a in atomos if a.texto not in GRANDES), default=10.0)     # un paréntesis alto no fija el tamaño
    base = [a for a in atomos if a.tam > grande * 0.92 and not a.estructura] or atomos
    eje = sorted(a.yc for a in base)[len(base) // 2]
    piezas: list[tuple[str, str]] = []
    i = 0
    while i < len(atomos):
        a = atomos[i]
        t = a.texto.strip()
        if a.fraccion and len(atomos) > 1:                          # (a/b)·c no es a/(b·c)
            t = f"({t})"
        if a.tam <= grande * 0.92 and not a.estructura and a.texto not in GRANDES:   # índice: abajo se pega, arriba es potencia
            clase = "sup" if a.yc < eje - 2.2 else "sub"
            if clase == "sup" and piezas and piezas[-1][0] == "sup":
                piezas[-1] = ("sup", piezas[-1][1] + t)              # 5, / y 3 son un solo exponente
                i += 1
                continue
            piezas.append((clase, t))
        else:
            piezas.append(("n", t))
        i += 1
    # f, c (abajo) y ′ se dibujan apilados: el orden de lectura es f'c
    out: list[tuple[str, str]] = []
    for clase, t in piezas:
        if t in ("′", "'"):
            k = len(out)
            while k and out[k - 1][0] == "sub":
                k -= 1
            out.insert(k, ("pr", "'"))
        else:
            out.append((clase, t))
    out = [(c, t if c != "sup" else t.translate(SUPER) if t.isdigit() else f"^({t})" if "/" in t else f"^{t}") for c, t in out]
    for k in range(1, len(out)):                                    # ℓ con n abajo y 2 arriba se lee ℓn²
        j = k
        while j and out[j][0] == "sub" and out[j - 1][0] == "sup":
            out[j], out[j - 1] = out[j - 1], out[j]
            j -= 1
    s = ""
    for clase, t in out:
        if not t:
            continue
        if clase in ("sub", "sup", "pr") or not s:
            s += t
        elif re.match(r"^[+=−≤≥<>≈±×]", t) or re.search(r"[+=−≤≥<>≈±×]$", s):
            s += f" {t}"
        elif t[0] in ")]},;.:%" or s[-1] in "([{√":
            s += t
        elif re.match(r"^[\wα-ωΑ-Ωℓ√∑(\[]", t) and re.search(r"[\wα-ωΑ-Ωℓ)\]'⁰-⁹²³¹]$", s):
            s += f"·{t}"
        else:
            s += f" {t}"
    return re.sub(r"\s+", " ", s).replace("·)", ")").strip()


def _dibujos(pagina):
    """(raíces, rayas de fracción, barras inclinadas) como cajas. Una raíz es un trazo con bajada, subida y techo."""
    raices, rayas, inclinadas = [], [], []
    for g in pagina.get_drawings():
        r = g["rect"]
        lineas = [it for it in g["items"] if it[0] == "l"]
        if g["type"] == "s" and len(lineas) >= 3 and 5 < r.height < 60 and 5 < r.width < 400:
            u = lineas[-1]
            if abs(u[1].y - u[2].y) < 0.5 and abs(min(u[1].y, u[2].y) - r.y0) < 1:
                raices.append((min(u[1].x, u[2].x), r.y0, r.x1, r.y1, r.x0))
                continue
        # un mismo trazo puede traer las rayas de varias fracciones: se mira cada línea, no la caja del conjunto
        cajas = [(min(p.x, q.x), min(p.y, q.y), max(p.x, q.x), max(p.y, q.y), (q.x - p.x) * (q.y - p.y)) for _, p, q in lineas]
        cajas += [(it[1].x0, it[1].y0, it[1].x1, it[1].y1, 0) for it in g["items"] if it[0] == "re"]
        for x0, y0, x1, y1, giro in cajas:
            if y1 - y0 < 1.2 and 3 < x1 - x0 < 260:
                y = (y0 + y1) / 2
                if not any(abs(q[1] - y) < 1.3 and abs(q[0] - x0) < 2.5 and abs(q[2] - x1) < 2.5 for q in rayas):
                    rayas.append((x0, y, x1))
            elif len(lineas) <= 2 and giro < 0 and 6 < y1 - y0 < 45 and 2 < x1 - x0 < 16:
                if not any(abs(q[0] - x0) < 2 and abs(q[1] - y0) < 2 for q in inclinadas):
                    inclinadas.append((x0, y0, x1, y1))
    rayas = [q for q in rayas if not any(abs(q[1] - r[1]) < 1.5 and r[4] - 1 <= q[0] and q[2] <= r[2] + 1.5 for r in raices)]     # techo de raíz
    return raices, sorted(rayas), inclinadas


def _palabras(spans) -> list[dict]:
    """Los tramos se parten en palabras: «L ó G ó L» con índices r y e no se puede ordenar como un solo bloque."""
    out = []
    for s in spans:
        grupo: list = []
        for c in [*sorted(s["chars"], key=lambda q: q["bbox"][0]), None]:       # A.12.3 trae «3.0» escrito de derecha a izquierda
            parte = c is None or not c["c"].strip()
            trozo = c is not None and (c["c"] in PARENTESIS or (grupo and grupo[-1]["c"] in PARENTESIS))     # «)(» y «−(» pueden venir juntos
            if parte or trozo:
                texto = "".join(q["c"] for q in grupo)
                if texto.strip():
                    out.append({"text": texto, "font": s["font"], "size": s["size"],
                                "bbox": (grupo[0]["bbox"][0], s["bbox"][1], grupo[-1]["bbox"][2], s["bbox"][3])})
                grupo = [] if parte else [c]
            else:
                grupo.append(c)
    return out


def _alto(a: Atomo) -> tuple:
    return a.real or (a.y0, a.y1)


def _caja(at: list[Atomo], texto: str, tam: float, caja=None) -> Atomo:
    x0, y0, x1, y1 = caja or (min(a.x0 for a in at), min(a.y0 for a in at), max(a.x1 for a in at), max(a.y1 for a in at))
    return Atomo(texto, x0, y0, x1, y1, tam, True, True, real=(min([y0, *(_alto(a)[0] for a in at)]), max([y1, *(_alto(a)[1] for a in at)])))


def resolver(atomos: list[Atomo], raices, rayas) -> list[Atomo]:
    """Reemplaza cada raíz y fracción, de adentro hacia afuera, por un solo átomo."""
    tareas = [("raiz", r, r[2] - r[0]) for r in raices] + [("raya", r, r[2] - r[0]) for r in rayas]
    for tipo, r, _ in sorted(tareas, key=lambda t: t[2]):
        if tipo == "raiz":
            x0, y0, x1, y1, gancho = r
            dentro = [a for a in atomos if a.mate and x0 - 1.5 <= a.xc <= x1 + 1 and y0 - 3 <= a.yc <= y1 + 3]
            if not dentro:
                continue
            indice = [a for a in atomos if a.mate and a.tam < 8 and a.texto.strip() in ("3", "4", "5") and gancho - 4 <= a.xc <= x0 and a.yc < (y0 + y1) / 2 + 1]
            t = (indice[0].texto.strip().translate(SUPER) if indice else "") + "√" + _envolver(unir(dentro))
            quitar = dentro + indice[:1]
            nuevo = _caja(dentro, t, max(a.tam for a in dentro), (gancho, y0, x1, y1))
        else:
            x0, y, x1 = r
            def tapado(a):                                 # otra raya entre el símbolo y esta: es de la fracción de afuera
                return any(q[0] - 1 <= a.xc <= q[2] + 1 and min(a.yc, y) + 0.5 < q[1] < max(a.yc, y) - 0.5 for q in rayas)
            cerca = [a for a in atomos if a.mate and x0 - 1.5 <= a.xc <= x1 + 1.5 and not tapado(a)]
            arriba = [a for a in cerca if a.yc < y and (y - a.yc < 19 if a.estructura else a.y1 > y - 15)]
            abajo = [a for a in cerca if a.yc > y and (a.yc - y < 19 if a.estructura else a.y0 < y + 9)]
            if not arriba or not abajo:
                continue
            ancho = max(max(a.x1 for a in g) - min(a.x0 for a in g) for g in (arriba, abajo))
            if abs((x1 - x0) - ancho) > 7:                  # la raya de una fracción mide lo que su contenido; la de una tabla no
                continue
            t = f"{_envolver(unir(arriba))}/{_envolver(unir(abajo))}"
            quitar = arriba + abajo
            nuevo = _caja(quitar, t, 10.0)
            alto = 5.0                                      # la fracción se alinea por su raya, no por su caja
            nuevo.y0, nuevo.y1 = y - alto, y + alto
            nuevo.fraccion = True
        atomos = [a for a in atomos if not any(a is q for q in quitar)] + [nuevo]
    return atomos


def _inercia(t: str) -> str:
    """El PDF codifica la I de inercia como ele minúscula; la ele de longitud usa otra fuente."""
    return re.sub(r"^(E?)l(g|se|cr|e|s|x)?$", r"\1I\2", t)


def atomos_de(pagina) -> list[Atomo]:
    out: list[Atomo] = []
    grandes: list[Atomo] = []
    for b in pagina.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", []):
            for s in _palabras(ln["spans"]):
                mate = bool(FUENTE_MATE.search(s["font"]))
                t = _inercia(s["text"]) if mate else s["text"]
                if "Extra" in s["font"]:
                    t = "".join(MT_EXTRA.get(c, c) for c in t)
                if t.strip() in PARENTESIS:                  # paréntesis grande: tres o más trozos apilados son uno solo
                    p = Atomo(PARENTESIS[t.strip()], *s["bbox"], s["size"], mate)
                    igual = next((q for q in grandes if q.texto == p.texto and abs(q.x0 - p.x0) < 1.5
                                  and p.y0 < q.y1 + 4 and q.y0 < p.y1 + 4), None)
                    if igual:
                        igual.y0, igual.y1 = min(igual.y0, p.y0), max(igual.y1, p.y1)
                    else:
                        grandes.append(p)
                    continue
                out.append(Atomo(t, *s["bbox"], s["size"], mate))
    return out + grandes


def formulas_de_pagina(pagina) -> list[tuple[float, float, str, tuple]]:
    """(y, x, texto, caja) de cada tramo matemático de la página, con las palabras que lo rodean fuera."""
    raices, rayas, inclinadas = _dibujos(pagina)
    inclinadas = [q for q in inclinadas if not any(r[4] - 2 <= (q[0] + q[2]) / 2 <= r[0] + 2 and r[1] - 3 <= (q[1] + q[3]) / 2 <= r[3] + 3
                                                   for r in raices)]                       # el gancho de una raíz también es inclinado
    barras = [Atomo("/", x0, (y0 + y1) / 2 - 5, x1, (y0 + y1) / 2 + 5, 10.0, True) for x0, y0, x1, y1 in inclinadas]
    at = resolver(atomos_de(pagina) + barras, raices, rayas)
    mates = sorted((a for a in at if a.mate and a.texto.strip()), key=lambda a: (a.yc, a.x0))
    prosa = [a for a in at if not a.mate]
    lineas: list[list[Atomo]] = []
    lejos: list[Atomo] = []
    for a in sorted(mates, key=lambda a: (not a.estructura and a.tam < CUERPO, a.yc)):
        for ln in lineas:
            ref = next(q for q in ln if q.tam >= CUERPO or q.estructura) if any(q.tam >= CUERPO or q.estructura for q in ln) else ln[0]
            if abs(ref.yc - a.yc) < (4.5 if a.tam >= CUERPO else 8):
                ln.append(a)
                break
        else:
            (lejos if a.tam < CUERPO and not a.estructura else lineas).append(a if a.tam < CUERPO and not a.estructura else [a])
    for a in lejos:                                                # exponente de un paréntesis alto: (Mcr/Ma)³
        for ln in lineas:
            if any(q.texto in ")]" and 0 <= a.x0 - q.x1 + 1.5 < 5 and q.y0 - 5 < a.yc < q.y1 for q in ln):
                ln.append(a)
                break
    out = []
    for ln in lineas:
        ln.sort(key=lambda a: a.x0)
        tramos, actual = [], [ln[0]]
        for a in ln[1:]:
            hueco = a.x0 - max(q.x1 for q in actual)
            corta = any(max(q.x1 for q in actual) - 2 < p.xc < a.x0 + 2 and abs(p.yc - a.yc) < 6 for p in prosa)     # palabra, coma o punto
            if hueco > 16 or corta:
                tramos.append(actual)
                actual = [a]
            else:
                actual.append(a)
        tramos.append(actual)
        for t in tramos:
            caja = (min(a.x0 for a in t), min(_alto(a)[0] for a in t), max(a.x1 for a in t), max(_alto(a)[1] for a in t))
            texto = _limpiar(unir(t))
            if bien_formada(texto) and _conserva(texto, pagina, caja):
                out.append((caja[1], caja[0], texto, caja))
    return out


def _cierre(t: str, i: int) -> int:
    """Posición del paréntesis que cierra el abierto en i."""
    prof = 0
    for k in range(i, len(t)):
        prof += (t[k] in "([{") - (t[k] in ")]}")
        if prof == 0:
            return k
    return -1


def _limpiar(t: str) -> str:
    """Quita llamadas de nota y paréntesis dobles, y agrupa el denominador: «a / b·c» impreso con barra es a/(b·c)."""
    t = re.sub(r"\s*\^?[‡§†*]", "", t).replace(" ≤φ", " ≤ φ").replace("−γ", "− γ")
    i = 0
    while (i := t.find("((", i)) >= 0:
        a, b = _cierre(t, i), _cierre(t, i + 1)
        if a >= 0 and a == b + 1:
            t = t[:i] + t[i + 1:b] + t[b + 1:]
        else:
            i += 1
    i = 0
    while (i := t.find(" / ", i)) >= 0:
        k, prof, producto = i + 3, 0, False
        while k < len(t):
            prof += (t[k] in "([{") - (t[k] in ")]}")
            if prof < 0 or (prof == 0 and t[k] in " ,"):
                break
            producto |= prof == 0 and t[k] == "·"
            k += 1
        t = t[:i] + "/" + (f"({t[i + 3:k]})" if producto else t[i + 3:k]) + t[k:]
        i += 1
    return t


def bien_formada(t: str) -> bool:
    """Descarta restos: paréntesis sin pareja o vacíos, operador suelto al comienzo o al final."""
    prof = 0
    for c in t:
        prof += (c in "([{") - (c in ")]}")
        if prof < 0:
            return False
    return prof == 0 and "()" not in t and not re.search(r"[(\[]\s*[+=/·≤≥]", t) and not re.match(r"^[+=/·≤≥^,]", t) and not re.search(r"[+=/·≤≥^−√]$", t)


_CONTAR = re.compile(r"[0-9A-Za-zα-ωΑ-Ω]")


def _conserva(texto: str, pagina, caja) -> bool:
    """Cada letra y cifra matemática dentro de la caja debe estar en el texto, ni más ni menos veces."""
    normal = texto.translate({ord(s): n for n, s in zip("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")})
    vistos = "".join(a.texto for a in atomos_de(pagina) if a.mate and caja[0] - 1 <= a.xc <= caja[2] + 1 and caja[1] - 1 <= a.yc <= caja[3] + 1)
    vistos = vistos.replace("ℓ", "")
    return sorted(_CONTAR.findall(vistos)) == sorted(_CONTAR.findall(normal.replace("ℓ", "")))


def util(t: str) -> bool:
    """Interesa lo que el texto plano pierde: raíz, fracción o ecuación con operaciones."""
    if t in ("√f'c", "√f'ci"):
        return False
    if ".." in t or len(t) <= 6 or re.fullmatch(r"[\w'ℓ()\[\]]+/[\w'ℓ]+", t):          # «d/2» ya está bien en el texto
        return False
    return "√" in t or "/" in t or ("=" in t and bool(re.search(r"[+−·²³]", t)))


def extraer(pdf, titulos: str) -> dict[str, list[dict]]:
    salida: dict[str, list[dict]] = {}
    actual = None
    for n in range(len(pdf)):
        pg = pdf[n]
        if re.search(r"equivalencia entre", pg.get_text()[:1500], re.I):    # tablas SI–mks–inglés: no son del último numeral
            continue
        marcas = []
        for b in pg.get_text("dict")["blocks"]:
            for ln in b.get("lines", []):
                t = "".join(s["text"] for s in ln["spans"]).strip()
                m = NUMERAL.match(t)
                if m and any("Bold" in s["font"] and s["text"].strip().startswith(m.group(1)[:3]) for s in ln["spans"]):
                    marcas.append((ln["bbox"][1], m.group(1)))
        marcas.sort()
        if not marcas and actual is None:
            continue
        if any(m[1][0] in titulos for m in marcas) or (actual and actual[0] in titulos):
            for y, _x, t, caja in sorted(formulas_de_pagina(pg)):
                previas = [m for m in marcas if m[0] <= y + 8]
                num = previas[-1][1] if previas else actual
                if num and num[0] in titulos and util(t) and all(f["texto"] != t for f in salida.get(num, [])):
                    salida.setdefault(num, []).append({"texto": t, "pagina": n, "caja": [round(v, 1) for v in caja]})
        if marcas:
            actual = marcas[-1][1]
    return salida


if __name__ == "__main__":
    import fitz
    titulos = sys.argv[sys.argv.index("--titulos") + 1] if "--titulos" in sys.argv else "C"
    d = extraer(fitz.open(sys.argv[1]), titulos)
    with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print(len(d), "artículos,", sum(map(len, d.values())), "fórmulas")
