"""
Decreto Distrital 0212 de 2014 (POT de Barranquilla 2012-2032) -> motor_chunks (motor='geopot').

Fuente: PDF oficial de la Alcaldía Distrital de Barranquilla. Es el texto ORIGINAL de 2014, no una compilación: no
incorpora actos posteriores, por eso el registro lo declara con vigencia 'desconocido' y la respuesta lleva el aviso.

  1) python -I scripts/ingesta/pot/pot_barranquilla.py extraer RUTA.pdf   -> normativa_raw/pot/barranquilla/*.json (local)
  2) python scripts/ingesta/pot/pot_barranquilla.py cargar [--escribir]   -> simulación por defecto; solo INSERTA

* Cada pieza cabe en los 128 tokens reales del codificador, con su encabezado incluido (#352, #952).
* El texto oficial repite la numeración 457-481 (hasta tres veces, 39 artículos): cada serie se rotula aparte, no se funde.
* Las tablas no se cargan (el PDF entrega sus celdas sin fila ni columna): se quita su recuadro, se cuentan los renglones
  en el JSON y el artículo lleva un fragmento que lo avisa, para que nadie complete el valor de memoria.
* Si la norma ya tiene fragmentos, 'cargar' se detiene. No borra nada.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DESTINO = ROOT / "packages" / "construdata" / "normativa_raw" / "pot" / "barranquilla" / "DECRETO-0212-2014.json"
CODIGO = "DECRETO-0212-2014-BARRANQUILLA"
NORMA_REF = "Decreto 0212 de 2014 (POT de Barranquilla)"
TITULO = "Decreto 0212 de 2014, POT de Barranquilla"
MODELO = "paraphrase-multilingual-MiniLM-L12-v2"
MAX_TOKENS = 128
ULTIMO_ARTICULO = 697

_ENCABEZADO = re.compile(r"DECRETO\s+No\.\s*0212\s+DE\s+2014\s+POR EL CUAL SE ADOPTA EL PLAN DE ORDENAMIENTO TERRITORIAL DEL "
                         r"DISTRITO\s+ESPECIAL,\s+INDUSTRIAL Y PORTUARIO DE\s+BARRANQUILLA\s+2012-2032\s+(?:\d+\s*\n)?")
_ARTICULO = re.compile(r"^[ \t]*Art[íi]culo\s+(\d+)\s*[°º.\-]*\s*", re.I | re.M)
_DIVISION = re.compile(r"^[ \t]*(?:LIBRO|T[ÍI]TULO|CAP[ÍI]TULO|SUBCAP[ÍI]TULO|SECCI[ÓO]N|PARTE)\s+[IVXLC\d]+[.\s]*$", re.M)
# no corta tras «4.» ni «a.»: el número de un inciso viaja con su texto
_FIN_ORACION = re.compile(r"(?<=[.;:])(?<!\b\d\.)(?<!\b\d\d\.)(?<!\b[A-Za-z]\.)\s+(?=[A-ZÁÉÍÓÚÑ0-9(•\-])")
AVISO_TABLA = ("Este artículo incluye una tabla o un gráfico que no está en esta base de consulta: sus valores se leen en el "
               "decreto oficial.")
MAX_PALABRAS_EPIGRAFE = 14


TABLA = "\u241e"      # marca que deja texto_sin_tablas donde había una tabla


def texto_sin_tablas(pagina) -> str:
    """Texto de la página sin los renglones cuyo centro cae dentro de una tabla dibujada; deja una marca por tabla."""
    import pymupdf
    if len(pagina.get_drawings()) < 4:
        return pagina.get_text()
    cajas = [pymupdf.Rect(t.bbox) for t in pagina.find_tables().tables if t.row_count >= 2 and t.col_count >= 2]
    if not cajas:
        return pagina.get_text()
    salida, marcadas = [], set()
    for bloque in pagina.get_text("dict", sort=False)["blocks"]:
        for linea in bloque.get("lines", []):
            r = pymupdf.Rect(linea["bbox"])
            centro = pymupdf.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)
            dentro = next((i for i, c in enumerate(cajas) if c.contains(centro)), None)
            if dentro is None:
                salida.append("".join(x["text"] for x in linea["spans"]))
            elif dentro not in marcadas:
                marcadas.add(dentro)
                salida.append(TABLA)
    return "\n".join(salida)


def limpiar(paginas: list[str]) -> str:
    return "\n".join(_ENCABEZADO.sub("", p) for p in paginas)


def _titulo_en_mayusculas(resto: str) -> bool:
    letras = [c for c in resto.split(".")[0][:60] if c.isalpha()]      # solo el epígrafe, que cierra en el primer punto
    return len(letras) >= 5 and sum(c.isupper() for c in letras) / len(letras) > 0.8


def articulos(texto: str) -> list[dict]:
    """Encabezados reales: los de título en mayúsculas, o los que siguen la secuencia. Una cita no abre artículo."""
    cabezas, esperado, vistos = [], 1, {}
    for m in _ARTICULO.finditer(texto):
        n = int(m.group(1))
        if not (_titulo_en_mayusculas(texto[m.end():m.end() + 80]) or n == esperado):
            continue
        esperado = n + 1
        vistos[n] = vistos.get(n, 0) + 1
        cabezas.append((m.start(), m.end(), n, vistos[n]))
    salida = []
    for i, (_, fin, n, vez) in enumerate(cabezas):
        hasta = cabezas[i + 1][0] if i + 1 < len(cabezas) else len(texto)
        salida.append({"n": n, "vez": vez, "cuerpo": texto[fin:hasta]})
    return salida


def separar_tabla(cuerpo: str) -> tuple[str, list[str]]:
    """Prosa y renglones de tabla. Tabla = racha de >=6 renglones cortos (<45 caracteres) sin cierre de oración."""
    cuerpo = _DIVISION.split(cuerpo)[0] if _DIVISION.search(cuerpo) else cuerpo
    lineas = [re.sub(r"\s+", " ", x).strip() for x in cuerpo.split("\n")]
    lineas = [x for x in lineas if x]
    prosa, tabla, racha = [], [], []

    def volcar():
        (tabla if len(racha) >= 6 else prosa).extend(racha)
        racha.clear()

    for x in lineas:
        if len(x) < 45 and not re.search(r"[.;:]$", x) and not re.match(r"^(\d+|[a-z])[.)]$", x):
            racha.append(x)
        else:
            volcar()
            prosa.append(x)
    volcar()
    return " ".join(prosa).replace(TABLA, "").strip(), tabla


def partir(prefijo: str, texto: str, contar) -> list[str]:
    """Piezas por oración que, con el prefijo, caben en MAX_TOKENS; una oración larga se corta por palabras."""
    unidades = []
    for o in _FIN_ORACION.split(texto):
        if contar(prefijo + o) <= MAX_TOKENS:
            unidades.append(o)
            continue
        palabras, n = o.split(), 2      # en partes iguales: así no queda una cola de tres palabras sin sentido
        while True:
            t = [" ".join(palabras[len(palabras) * i // n:len(palabras) * (i + 1) // n]) for i in range(n)]
            if all(contar(prefijo + x) <= MAX_TOKENS for x in t):
                break
            n += 1
            if n > len(palabras):
                raise SystemExit(f"No se puede partir: {prefijo}")
        unidades.extend(t)
    piezas, actual = [], ""
    for u in unidades:
        prueba = f"{actual} {u}".strip()
        if actual and contar(prefijo + prueba) > MAX_TOKENS:
            piezas.append(actual)
            actual = u
        else:
            actual = prueba
    return piezas + ([actual] if actual else [])


def fragmentos(texto: str, contar) -> tuple[list[dict], dict]:
    arts = articulos(texto)
    faltan = sorted(set(range(1, ULTIMO_ARTICULO + 1)) - {a["n"] for a in arts})
    if faltan:
        raise SystemExit(f"Artículos sin localizar: {faltan}")
    chunks, omitidos = [], {}
    for a in arts:
        prosa, tabla = separar_tabla(a["cuerpo"])
        rotulo = f"Artículo {a['n']}" + (" (segunda numeración)" if a["vez"] == 2 else f" (numeración {a['vez']})" if a["vez"] > 2 else "")
        if tabla:
            omitidos[rotulo] = len(tabla)
        m = re.match(r"([^.]{4,200})\.\s*", prosa)
        epigrafe = ""
        if m and _titulo_en_mayusculas(m.group(1)):
            epigrafe, prosa = m.group(1).strip().capitalize(), prosa[m.end():]
        palabras = epigrafe.split()
        corto = " ".join(palabras[:MAX_PALABRAS_EPIGRAFE]) + ("…" if len(palabras) > MAX_PALABRAS_EPIGRAFE else "")
        prefijo = f"POT de Barranquilla (Decreto 0212 de 2014), {rotulo}" + (f", {corto}. " if corto else ". ")
        piezas = [p for p in partir(prefijo, prosa, contar) if len(re.findall(r"[^\W\d_]{3,}", p)) >= 3]
        if tabla or TABLA in a["cuerpo"]:
            piezas.append(AVISO_TABLA)
        for k, p in enumerate(piezas, 1):
            parte = f" (parte {k}/{len(piezas)})" if len(piezas) > 1 else ""
            chunks.append({"seccion": rotulo + parte, "titulo": f"{TITULO}, {rotulo}" + (f". {epigrafe}" if epigrafe else ""),
                           "contenido": prefijo + p})
    return chunks, {"articulos": len(arts), "renglones_de_tabla_omitidos": omitidos}


def _contador():
    import os
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from transformers import AutoTokenizer
    tk = AutoTokenizer.from_pretrained(f"sentence-transformers/{MODELO}")
    return lambda s: len(tk(s, truncation=False)["input_ids"])


def cmd_extraer(pdf: Path) -> None:
    import pymupdf
    with pymupdf.open(pdf) as d:
        paginas = [texto_sin_tablas(p) for p in d]
    if "0212" not in paginas[0] or "BARRANQUILLA" not in paginas[0]:
        raise SystemExit("El PDF no es el Decreto 0212 de 2014 de Barranquilla")
    contar = _contador()
    chunks, resumen = fragmentos(limpiar(paginas), contar)
    largos = [c["seccion"] for c in chunks if contar(c["contenido"]) > MAX_TOKENS]
    if largos:
        raise SystemExit(f"{len(largos)} fragmentos pasan de {MAX_TOKENS} tokens: {largos[:5]}")
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text(json.dumps({"codigo": CODIGO, **resumen, "chunks": chunks}, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{resumen['articulos']} artículos -> {len(chunks)} fragmentos; "
          f"{sum(AVISO_TABLA in c['contenido'] for c in chunks)} artículos con tabla no cargada")


def cmd_cargar(escribir: bool) -> None:
    import os
    chunks = json.loads(DESTINO.read_text(encoding="utf-8"))["chunks"]
    contar = _contador()
    if any(contar(c["contenido"]) > MAX_TOKENS for c in chunks):
        raise SystemExit(f"Hay fragmentos de más de {MAX_TOKENS} tokens")
    print(f"{CODIGO}: {len(chunks)} fragmentos")
    if not escribir:
        print("[simulación] no se escribió nada")
        return
    from sentence_transformers import SentenceTransformer
    from supabase import create_client
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    r = sb.table("normas_registro").select("id").eq("codigo", CODIGO).execute().data
    if not r:
        raise SystemExit(f"{CODIGO} no está en normas_registro: aplicar la migración primero")
    nid = r[0]["id"]
    previos = sb.table("motor_chunks").select("id", count="exact").eq("norma_id", nid).limit(1).execute().count
    if previos:
        raise SystemExit(f"Ya hay {previos} fragmentos de {CODIGO}: no se inserta ni se borra nada")
    emb = SentenceTransformer(MODELO).encode([c["contenido"] for c in chunks], normalize_embeddings=True, batch_size=32).tolist()
    filas = [{"motor": "geopot", "norma_id": nid, "norma_ref": NORMA_REF, **c, "embedding": e} for c, e in zip(chunks, emb)]
    for i in range(0, len(filas), 50):
        sb.table("motor_chunks").insert(filas[i:i + 50]).execute()
    total = sb.table("motor_chunks").select("id", count="exact").eq("norma_id", nid).limit(1).execute().count
    print(f"insertados {total} de {len(filas)}")
    if total != len(filas):
        raise SystemExit("El conteo no coincide: revisar antes de reconstruir el índice")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) >= 3 and sys.argv[1] == "extraer":
        cmd_extraer(Path(sys.argv[2]))
    elif len(sys.argv) >= 2 and sys.argv[1] == "cargar":
        cmd_cargar("--escribir" in sys.argv)
    else:
        raise SystemExit(__doc__)
