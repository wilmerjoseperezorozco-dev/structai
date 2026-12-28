"""Ingesta del Anexo Técnico del Decreto 1711 de 2021 (#189) en nsr10_chunks.

Qué agrega:
  1. Apéndice F.4-A — Sistemas estructurales de resistencia sísmica con perfiles de lámina formada en frío
     para edificaciones de uno o dos pisos (páginas 6 a 39 del PDF; páginas 1 a 34 del apéndice).
  2. La tabla de la Figura B.6.4-1 modificada (velocidad del viento básico por región, incluidas las regiones
     6 y 7 de San Andrés y Providencia).

Fuente: PDF oficial de MinVivienda, "decreto-1711-del-13-de-diciembre-de-2021.pdf" (39 páginas,
sha256 b179e3039a7b7fc025a5efe49f451b001cc06c43a4ef75f4f4f82f9675b71279). El texto se extrae con PDFium
(pypdfium2, Apache-2.0/BSD): pypdf parte palabras con espacios espurios ("pl anos", "deb en").

Qué NO se digitaliza y por qué:
  - La nomenclatura del apéndice: los subíndices salen desordenados ("cA" por A_c).
  - Las tablas, salvo la F.4.A.8-1: al extraerse, las columnas se mezclan y un valor queda sin su fila. En su
    lugar va un fragmento que dice que la tabla no está digitalizada y en qué página consultarla. La F.4.A.8-1
    (R0 y Ω0 por sistema) se transcribió a mano y se cotejó contra la página renderizada.
  - Las ecuaciones: los glifos de la fuente Symbol (Ω, ω, β, ∑, ≤) se recuperan, pero la disposición en dos
    dimensiones (fracciones, subíndices) no. Se quitan las líneas destrozadas y, en el lugar de cada ecuación
    numerada, queda una nota con su número y su página.

Uso (modo de prueba por defecto: solo imprime):
  python -I _ingest_decreto_1711_f4a_b641.py --extraer PDF TXT     # requiere pypdfium2
  python _ingest_decreto_1711_f4a_b641.py --txt TXT                  # muestra los fragmentos
  python _ingest_decreto_1711_f4a_b641.py --txt TXT --aplicar --env RUTA/.env
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

LIMITE_TOKENS = 128
MODELO = "paraphrase-multilingual-MiniLM-L12-v2"
CAPITULO_F = "NSR-10 Título F — Estructuras Metálicas"
CAPITULO_B = ("NSR-10 Título B — Cargas (Capítulo B.6, Fuerzas de viento — completo: método simplificado, "
              "método analítico B.6.5 y túnel de viento B.6.6)")
FUENTE = "Decreto 1711 de 2021, Anexo Técnico (MinVivienda)"
PAG_PDF_PRIMERA, PAG_PDF_ULTIMA = 6, 39  # el apéndice; página del apéndice = página del PDF − 5

ENCABEZADO = re.compile(r"^(F\.4\.A\.\d+(?:\.\d+)*)\.?\s+—\s+(.*)$")
TITULO_TABLA = re.compile(r"^Tabla (F\.4\.A[\d.\-]+)\s+[—–-]\s+(.*)$")
NUM_ECUACION = re.compile(r"\((F\.4\.A\.[\d.]+-\d+)\)")


def linea_destrozada(s: str) -> bool:
    """Línea de ecuación cuyos símbolos se perdieron: empieza por "=" o casi todo son letras sueltas."""
    if s.startswith("="):
        return True
    t = s.split()
    return len(t) >= 3 and sum(len(x) <= 2 for x in t) / len(t) > 0.6
INICIO_PARRAFO = re.compile(r"^(\([a-z0-9]{1,3}\)|\d{1,2}\.\s|[a-z]\)\s|•)")

TABLA_F4A81 = (
    "Tabla F.4.A.8-1 — Parámetros sísmicos (solo edificaciones de uno o dos pisos; no se permite mayor número de pisos). "
    "En todos los sistemas el sistema de resistencia para cargas verticales es el mismo, y el uso está permitido con altura "
    "máxima de 2 pisos en las zonas de amenaza sísmica alta, intermedia y baja.\n"
    "- Paneles sísmicos con entramado de perfiles doblados en frío y enchapes en tableros de madera (F.4.A.5.1): R0 = 5.0, Ω0 = 3.0.\n"
    "- Muros con entramado de perfiles doblados en frío y enchapes en láminas de acero (F.4.A.5.2): R0 = 5.0, Ω0 = 3.0.\n"
    "- Sistemas de muros arriostrados con cintas con entramado liviano de acero (F.4.A.5.3): R0 = 3.0, Ω0 = 2.0.\n"
    "- Pórticos armados con perfiles de lámina doblada en frío, empernados (F.4.A.5.4): R0 = 2.0, Ω0 = 1.5.\n"
    "- Muros con entramado de perfiles doblados en frío y enchapes con tableros de yeso o de fibrocemento (F.4.A.5.5): "
    "R0 = 2.0, Ω0 = 2.0."
)

# Figura B.6.4-1 modificada por el Decreto 1711 de 2021 (página 5 del PDF), cotejada contra la imagen renderizada.
# (región, m/s en B.2.3, km/h en B.2.3, m/s en B.2.4, km/h en B.2.4)
VIENTO = [(1, 17, 60, 22, 75), (2, 22, 80, 28, 100), (3, 28, 100, 35, 125), (4, 33, 120, 42, 150),
          (5, 36, 130, 46, 165), (6, 44, 160, 56, 200), (7, 49, 175, 61, 220)]


# Fuente Symbol: PDFium entrega sus glifos en el área de uso privado (U+F020–U+F0FF = código Symbol + 0xF000).
_SYM_MAY = "ΑΒΧΔΕΦΓΗΙϑΚΛΜΝΟΠΘΡΣΤΥςΩΞΨΖ"
_SYM_MIN = "αβχδεφγηιϕκλμνοπθρστυϖωξψζ"
SYMBOL = {0xF000 + c: chr(c) for c in range(0x20, 0x7F)}
SYMBOL.update({0xF041 + i: ch for i, ch in enumerate(_SYM_MAY)})
SYMBOL.update({0xF061 + i: ch for i, ch in enumerate(_SYM_MIN)})
SYMBOL.update({0xF022: "∀", 0xF024: "∃", 0xF02D: "−", 0xF040: "≅", 0xF0A2: "′", 0xF0A3: "≤", 0xF0A5: "∞",
               0xF0B0: "°", 0xF0B1: "±", 0xF0B2: "″", 0xF0B3: "≥", 0xF0B4: "×", 0xF0B6: "∂", 0xF0B7: "•",
               0xF0B8: "÷", 0xF0B9: "≠", 0xF0BB: "≈", 0xF0D6: "√", 0xF0D7: "⋅", 0xF0E5: "∑", 0xF0F2: "∫"})


def simbolos(texto: str) -> str:
    """Traduce los glifos de la fuente Symbol; las piezas de paréntesis grandes y demás se quitan."""
    return "".join(SYMBOL.get(ord(ch), "" if 0xE000 <= ord(ch) <= 0xF8FF else ch) for ch in texto)


def extraer(pdf: str, txt: str) -> None:
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(pdf)
    partes = []
    for i in range(len(doc)):
        t = doc[i].get_textpage().get_text_range().replace("\r\n", "\n")
        partes.append(f"\n===== PÁGINA {i + 1} =====\n{t}")
    Path(txt).write_text("".join(partes), encoding="utf-8")


def paginas(txt: str) -> dict[int, list[str]]:
    texto = simbolos(Path(txt).read_text(encoding="utf-8"))
    trozos = re.split(r"\n===== PÁGINA (\d+) =====\n", texto)
    return {int(trozos[i]): trozos[i + 1].split("\n") for i in range(1, len(trozos), 2)}


def lineas_apendice(pags: dict[int, list[str]]) -> list[tuple[int, str]]:
    """Líneas del apéndice sin el encabezado de página ni el número de página, con su página del apéndice."""
    out = []
    for p in range(PAG_PDF_PRIMERA, PAG_PDF_ULTIMA + 1):
        for ln in pags[p]:
            s = ln.strip()
            if not s or s.startswith("NSR-10 Apéndice F.4-A") or s == "edificaciones de uno y dos pisos" or s.isdigit():
                continue
            out.append((p - 5, s))
    # La nomenclatura (subíndices desordenados) va hasta "F.4.A.1 — REQUISITOS GENERALES": se omite.
    i0 = next(i for i, (_, s) in enumerate(out) if s.startswith("F.4.A.1 — REQUISITOS GENERALES"))
    return out[i0:]


def secciones(lineas: list[tuple[int, str]]) -> list[dict]:
    """Agrupa por sección de segundo nivel (F.4.A.x.y) y reemplaza las tablas."""
    secs: list[dict] = []
    actual = None
    en_tabla = False
    for pag, s in lineas:
        m = ENCABEZADO.match(s)
        mt = TITULO_TABLA.match(s)
        if mt and actual is not None:
            en_tabla = True
            num, tit = mt.group(1), mt.group(2).rstrip(" .")
            if num == "F.4.A.8-1":
                actual["parrafos"].append(TABLA_F4A81)
            else:
                actual["parrafos"].append(
                    f"Tabla {num} — {tit}. Esta tabla no está digitalizada en el corpus (sus columnas no se extraen "
                    f"con fiabilidad): consulte sus valores en la página {pag} del Apéndice F.4-A, {FUENTE}.")
            continue
        if m:
            en_tabla = False
            num = m.group(1)
            nivel2 = ".".join(num.split(".")[:5])  # F.4.A.x.y
            if actual is None or actual["seccion"] != nivel2:
                actual = {"seccion": nivel2, "titulo": "", "pagina": pag, "parrafos": []}
                secs.append(actual)
            if num == nivel2 and not actual["titulo"]:
                actual["titulo"] = m.group(2).split(" — ")[0].strip(" .")
            actual["parrafos"].append(s)
            continue
        if en_tabla or actual is None:
            continue
        ecs = NUM_ECUACION.findall(s)
        if ecs:
            s = "; ".join(f"[Ecuación ({e}) no digitalizada: consúltela en la página {pag} del Apéndice F.4-A.]"
                          for e in ecs)
            actual["parrafos"].append(s)
            continue
        if linea_destrozada(s):
            continue
        if INICIO_PARRAFO.match(s) or not actual["parrafos"]:
            actual["parrafos"].append(s)
        else:
            actual["parrafos"][-1] += " " + s
    for sec in secs:
        if not sec["titulo"]:
            sec["titulo"] = sec["seccion"]
    return secs


def _ntok(tok, texto: str) -> int:
    return len(tok.encode(texto, add_special_tokens=True))


def _empacar(tok, prefijo: str, unidades: list[str]) -> list[str]:
    piezas, buf = [], ""
    for u in unidades:
        cand = (buf + " " + u).strip()
        if buf and _ntok(tok, prefijo + cand) > LIMITE_TOKENS:
            piezas.append(buf)
            buf = u
        else:
            buf = cand
    return piezas + ([buf] if buf else [])


def _partir(tok, prefijo: str, texto: str) -> list[str]:
    """Parte un párrafo para que prefijo + pieza ≤ 128 tokens: por oraciones y, si una sigue larga, por palabras."""
    if _ntok(tok, prefijo + texto) <= LIMITE_TOKENS:
        return [texto]
    out = []
    for pieza in _empacar(tok, prefijo, re.split(r"(?<=[.;:])\s+", texto)):
        if _ntok(tok, prefijo + pieza) <= LIMITE_TOKENS:
            out.append(pieza)
        else:
            out.extend(_empacar(tok, prefijo, pieza.split(" ")))
    return out


def fragmentos(secs: list[dict], tok) -> list[dict]:
    filas = []
    for sec in secs:
        prefijo = f"NSR-10 Apéndice F.4-A, {sec['seccion']}: "
        piezas, buf = [], ""
        for par in sec["parrafos"]:
            for trozo in _partir(tok, prefijo, par):
                cand = (buf + "\n" + trozo).strip() if buf else trozo
                if buf and _ntok(tok, prefijo + cand) > LIMITE_TOKENS:
                    piezas.append(buf)
                    buf = trozo
                else:
                    buf = cand
        if buf:
            piezas.append(buf)
        slug = sec["seccion"].replace("F.4.A.", "").replace(".", "_")
        for k, pieza in enumerate(piezas, 1):
            filas.append({
                "id": f"NSR10-F-F4A_{slug}_r{k}",
                "capitulo": CAPITULO_F,
                "seccion": f"Apéndice F.4-A, {sec['seccion']} (pág. {sec['pagina']})",
                "titulo": (f"{sec['titulo']} — Apéndice F.4-A, perfiles de lámina formada en frío para edificaciones "
                           "de uno o dos pisos (Decreto 1711 de 2021)"),
                "texto": prefijo + pieza,
            })
    return filas


def fragmentos_viento() -> list[dict]:
    islas = {6: " (isla de San Andrés)", 7: " (islas de Providencia y Santa Catalina)"}

    def filas(regiones):
        return "; ".join(f"región {r}{islas.get(r, '')}: {a} m/s ({b} km/h) y {c} m/s ({d} km/h)"
                         for r, a, b, c, d in VIENTO if r in regiones)
    base = {"capitulo": CAPITULO_B, "seccion": "B.6.4 — Figura B.6.4-1 (modificada por el Decreto 1711 de 2021)",
            "titulo": ("Velocidad del viento básico por región (zonas de amenaza eólica), con las regiones 6 y 7 "
                       "de San Andrés y Providencia")}
    return [
        {**base, "id": "NSR10-B-B_6_4_fig_B641_tabla_d1711_r1",
         "texto": ("NSR-10 Figura B.6.4-1, velocidad del viento básico (Decreto 1711 de 2021), para las "
                   f"combinaciones de carga de B.2.3 y de B.2.4 respectivamente: {filas({1, 2, 3})}.")},
        {**base, "id": "NSR10-B-B_6_4_fig_B641_tabla_d1711_r2",
         "texto": ("NSR-10 Figura B.6.4-1, velocidad del viento básico (Decreto 1711 de 2021), para las "
                   f"combinaciones de carga de B.2.3 y de B.2.4 respectivamente: {filas({4, 5})}.")},
        {**base, "id": "NSR10-B-B_6_4_fig_B641_tabla_d1711_r3",
         "texto": ("NSR-10 Figura B.6.4-1, velocidad del viento básico (Decreto 1711 de 2021), para las "
                   f"combinaciones de carga de B.2.3 y de B.2.4 respectivamente: {filas({6, 7})}.")},
        {**base, "id": "NSR10-B-B_6_4_fig_B641_tabla_d1711_r4",
         "texto": ("NSR-10 Figura B.6.4-1 (Decreto 1711 de 2021): la región 6 corresponde a la isla de San Andrés y "
                   "la región 7 a las islas de Providencia y Santa Catalina. Las zonas marcadas \"Véase la Nota\" no "
                   "han sido estudiadas; mientras no haya datos confiables se calculan con 28 m/s (100 km/h) para las "
                   "combinaciones de B.2.3 y 35 m/s (125 km/h) para las de B.2.4.")},
        # Reemplaza el fragmento PENDIENTE que decía que el mapa no estaba digitalizado (#189).
        {"id": "NSR10-B-B_6_2_a_B_6_4_r5", "capitulo": CAPITULO_B, "seccion": "B.6.2 a B.6.4",
         "titulo": ("Definiciones clave (edificio bajo, rigido, exposicion) y Metodo 1 Simplificado: "
                    "ecuaciones B.6.4-1/B.6.4-2"),
         "texto": ("PENDIENTE: los valores específicos de Ps10/Pnet10 de las figuras B.6.4-2 y B.6.4-3 no están "
                   "digitalizados (son gráficos). La velocidad básica de viento V por región de la Figura B.6.4-1, "
                   "modificada por el Decreto 1711 de 2021, sí está (regiones 1 a 7). En San Andrés (región 6): 44 m/s "
                   "para B.2.3 y 56 m/s para B.2.4; en Providencia y Santa Catalina (región 7): 49 y 61 m/s.")},
    ]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--extraer", nargs=2, metavar=("PDF", "TXT"))
    ap.add_argument("--txt")
    ap.add_argument("--aplicar", action="store_true")
    ap.add_argument("--env", default=str(Path.home() / "dev" / "structai" / "apps" / "api" / ".env"))
    a = ap.parse_args()
    if a.extraer:
        extraer(*a.extraer)
        return 0
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(f"sentence-transformers/{MODELO}")
    filas = fragmentos(secciones(lineas_apendice(paginas(a.txt))), tok) + fragmentos_viento()
    excedidos = [f["id"] for f in filas if _ntok(tok, f["texto"]) > LIMITE_TOKENS]
    ids = [f["id"] for f in filas]
    assert len(ids) == len(set(ids)), "ids repetidos"
    print(f"{len(filas)} fragmentos; {len(excedidos)} sobre {LIMITE_TOKENS} tokens: {excedidos[:5]}")
    if not a.aplicar:
        for f in filas:
            print(f"\n[{f['id']}] {f['seccion']} ({_ntok(tok, f['texto'])} tok)\n{f['texto']}")
        return 0
    if excedidos:
        print("Hay fragmentos sobre el límite: no se aplica.")
        return 1
    from dotenv import load_dotenv
    from sentence_transformers import SentenceTransformer
    from supabase import create_client
    load_dotenv(a.env)
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    vec = SentenceTransformer(MODELO).encode([f["texto"] for f in filas], normalize_embeddings=True)
    for f, v in zip(filas, vec):
        f["embedding"] = v.tolist()
    for i in range(0, len(filas), 100):
        sb.table("nsr10_chunks").upsert(filas[i:i + 100], on_conflict="id").execute()
    print(f"OK: {len(filas)} fragmentos cargados.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
