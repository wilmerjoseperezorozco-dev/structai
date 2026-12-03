"""Genera apps/web/src/data/changelog.json desde CHANGELOG.md para la página structai.online/changelog (#359).

Solo entran las versiones publicadas (con número): «[Sin publicar]» es un borrador y no se muestra. El texto se copia
tal cual, sin el formato Markdown (negrillas, código y enlaces quedan como texto plano), incluidas las «Limitaciones
documentadas» de cada versión: la página muestra lo que falta, no solo lo que se agregó.

Uso:
    python scripts/inventario/changelog_web.py             # reescribe el JSON
    python scripts/inventario/changelog_web.py --verificar # falla si el JSON no corresponde a CHANGELOG.md
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import List, Optional

RAIZ = Path(__file__).resolve().parents[2]
CHANGELOG = RAIZ / "CHANGELOG.md"
SALIDA = RAIZ / "apps" / "web" / "src" / "data" / "changelog.json"

_RE_VERSION = re.compile(r"^## \[(\d+\.\d+\.\d+)\](?:\s*[—-]\s*(.+))?$")
_RE_ENLACE = re.compile(r"\[([^\]]+)\]\([^)]+\)")


def texto_plano(s: str) -> str:
    s = _RE_ENLACE.sub(r"\1", s)
    return s.replace("**", "").replace("`", "").strip()


def versiones(md: str) -> List[dict]:
    out: List[dict] = []
    actual: Optional[dict] = None
    seccion: Optional[dict] = None
    for linea in md.replace("\r\n", "\n").split("\n"):
        if linea.startswith("## "):
            m = _RE_VERSION.match(linea.strip())
            actual = {"version": m.group(1), "titulo": texto_plano(m.group(2) or ""), "periodo": "",
                      "secciones": []} if m else None
            if actual:
                out.append(actual)
            seccion = None
            continue
        if actual is None:
            continue
        if linea.startswith("Periodo:"):
            actual["periodo"] = texto_plano(linea[len("Periodo:"):]).rstrip(".")
        elif linea.startswith("### "):
            seccion = {"titulo": texto_plano(linea[4:]), "items": []}
            actual["secciones"].append(seccion)
        elif linea.startswith("- ") and seccion is not None:
            seccion["items"].append(texto_plano(linea[2:]))
        elif linea.startswith("  ") and linea.strip() and seccion is not None and seccion["items"]:
            seccion["items"][-1] += " " + texto_plano(linea)  # continuación de un punto
    return out


def generar() -> str:
    doc = {"_nota": "Generado por scripts/inventario/changelog_web.py desde CHANGELOG.md; no editar a mano.",
           "versiones": versiones(CHANGELOG.read_text(encoding="utf-8"))}
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--verificar", action="store_true")
    args = ap.parse_args(argv)
    nuevo = generar()
    actual = SALIDA.read_text(encoding="utf-8").replace("\r\n", "\n") if SALIDA.exists() else None
    if actual == nuevo:
        return 0
    if args.verificar:
        print(f"ERROR: {SALIDA.relative_to(RAIZ)} está desactualizado: corre "
              "`python scripts/inventario/changelog_web.py`", file=sys.stderr)
        return 1
    SALIDA.write_text(nuevo, encoding="utf-8", newline="\n")
    print(f"escrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
