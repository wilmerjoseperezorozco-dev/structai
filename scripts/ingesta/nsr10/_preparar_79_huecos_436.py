"""Dry-run del lote #436: extrae numerales del PDF local sin escribir en la base.

El PDF y la salida JSON deben quedar en raw/ (gitignored). El manifiesto
versionado contiene solo numerales, páginas y dictámenes, nunca texto normativo.

Uso:
  python _preparar_79_huecos_436.py --pdf <NSR10-consolidado.pdf> \
      --out raw/436_extraccion_privada.json

No procesa el Título I desde el PDF de 2010: el Decreto 945 de 2017 lo
modificó y suprimió dos numerales. No intenta OCR de ecuaciones/figuras.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from pypdf import PdfReader

HERE = Path(__file__).resolve().parent
MANIFEST = HERE.parents[2] / "docs/evaluacion/nsr10_79_manifiesto_2026-12-08.json"
# Exigir espacios alrededor del separador. Sin esto, una referencia a una
# tabla al inicio de línea (p. ej. K.4.3-3) parece un encabezado K.4.3 y
# trunca silenciosamente el párrafo anterior.
HEADING = re.compile(r"(?m)^[ \t]{0,80}([A-K]\.\d+(?:\.\d+){0,7})(?![\d.])[ \t]+[—–-][ \t]+")
CHAPTER_HEADER = re.compile(r"(?m)^NSR-10\s*[–—-]\s*Cap[ií]tulo\s+([A-K]\.\d+)\b")


def preparar(pdf: Path, manifest: Path) -> list[dict]:
    inventory = json.loads(manifest.read_text(encoding="utf-8"))
    selected = [x for x in inventory if x["estado"] in {
        "pendiente_extraccion_fiel", "pendiente_extraccion_fiel_K",
        "nomenclatura_con_cuerpo_requiere_cotejo_visual",
    }]
    if not selected:
        raise ValueError("El manifiesto no contiene numerales para extraer")
    reader = PdfReader(str(pdf))
    if len(reader.pages) < max(x["pagina_pdf"] for x in selected):
        raise ValueError("PDF más corto que las páginas del manifiesto")
    # Hasta ocho páginas por candidato: algunas tablas K.4.3-1 a K.4.3-6
    # cruzan cuatro páginas. Exigir el siguiente encabezado evita recortar
    # silenciosamente el último fragmento de una ventana corta.
    needed = sorted({p for x in selected for p in range(x["pagina_pdf"], min(len(reader.pages), x["pagina_pdf"] + 8) + 1)})
    pages = {p: reader.pages[p - 1].extract_text() or "" for p in needed}
    result = []
    for x in selected:
        n = x["numeral"]
        p = x["pagina_pdf"]
        # La extracción puede cruzar página; anclar en la página auditada.
        text = "\n".join(pages.get(q, "") for q in range(p, min(len(reader.pages), p + 8) + 1))
        matches = list(HEADING.finditer(text))
        starts = [(i, m) for i, m in enumerate(matches) if m.group(1) == n]
        if len(starts) != 1:
            result.append({"numeral": n, "pagina_pdf": p, "estado": "revision_manual_encabezado", "encontrados": len(starts)})
            continue
        i, m = starts[0]
        if i + 1 == len(matches):
            result.append({"numeral": n, "pagina_pdf": p, "estado": "revision_manual_sin_siguiente_encabezado"})
            continue
        end = matches[i + 1].start()
        fragment = text[m.start():end].strip()
        # Un encabezado del capítulo siguiente puede anteceder al primer
        # numeral siguiente (H.2.6.1 -> H.3.0). No pertenece al fragmento.
        chapter = ".".join(n.split(".")[:2])
        for chapter_header in CHAPTER_HEADER.finditer(fragment):
            if chapter_header.group(1) != chapter:
                fragment = fragment[:chapter_header.start()].strip()
                break
        # Los encabezados/pies repetidos quedan explícitos para depuración humana.
        flags = []
        if "NSR-10 - Capítulo" in fragment or "NSR-10 – Capítulo" in fragment:
            flags.append("encabezado_pagina_intermedio")
        if "Tabla " in fragment or "TABLA " in fragment:
            flags.append("tabla_cotejar_imagen")
        if "Figura " in fragment or "FIGURA " in fragment:
            flags.append("figura_cotejar_imagen")
        if n in {"H.2.0", "H.3.0"}:
            flags.append("nomenclatura_simbolos_cotejar_imagen")
        result.append({"numeral": n, "pagina_pdf": p, "estado": "dry_run_sin_validar",
                       "chars": len(fragment), "flags": flags, "texto_privado": fragment})
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", type=Path, required=True)
    ap.add_argument("--manifest", type=Path, default=MANIFEST)
    ap.add_argument("--out", type=Path, default=HERE / "raw/436_extraccion_privada.json")
    args = ap.parse_args()
    if "raw" not in args.out.parts:
        raise ValueError("La salida con texto normativo debe quedar en raw/ (gitignored)")
    entries = preparar(args.pdf, args.manifest)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"candidatos": len(entries), "localizados": sum(x["estado"] == "dry_run_sin_validar" for x in entries),
                      "revision_manual": [x["numeral"] for x in entries if x["estado"] != "dry_run_sin_validar"],
                      "salida_privada": str(args.out)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
