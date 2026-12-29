"""
Cada página de apps/web debe decir a los buscadores qué es (docs/PROTOCOLO_CALIDAD.md, R7):

  - o es indexable: declara su propio `canonical` (en su page.tsx o en un
    layout.tsx de su segmento, no el de la raíz) y aparece en sitemap.ts;
  - o no lo es: un layout de su segmento declara `robots: { index: false }`.

Por qué: el layout raíz declara canonical "/" y Next.js lo hereda a todas las
páginas que no lo sobrescriben. Hasta el 2026-11-28 /diagnostico, /pricing,
/comparacion y las 13 páginas privadas le decían a Google que eran copias de
la portada.

Uso:
    python scripts/inventario/seo_web.py             # informe
    python scripts/inventario/seo_web.py --verificar # falla si algo no cuadra
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
APP = RAIZ / "apps/web/src/app"


def _ruta(carpeta: Path) -> str:
    partes = [p for p in carpeta.relative_to(APP).parts if not (p.startswith("(") and p.endswith(")"))]
    return "/" + "/".join(partes)


def _cadena(carpeta: Path):
    """Archivos que aportan metadata a la página, del más cercano al raíz (sin incluir la raíz)."""
    actual = carpeta
    while actual != APP:
        for nombre in ("page.tsx", "layout.tsx"):
            f = actual / nombre
            if f.exists():
                yield f
        actual = actual.parent


def main() -> int:
    verificar = "--verificar" in sys.argv
    sitemap = (APP / "sitemap.ts").read_text(encoding="utf-8")
    en_sitemap = {"/" + m.group(1) if m.group(1) else "/" for m in re.finditer(r"\$\{base\}/([a-z0-9/-]*)", sitemap)}
    problemas: list[str] = []
    indexables: set[str] = set()
    for page in sorted(APP.rglob("page.tsx")):
        carpeta = page.parent
        ruta = _ruta(carpeta)
        if "[" in ruta:  # rutas dinámicas: fuera del alcance de este chequeo
            continue
        textos = [f.read_text(encoding="utf-8") for f in _cadena(carpeta)]
        noindex = any(re.search(r"index:\s*false", t) for t in textos)
        canonical_propio = any(re.search(r"canonical:\s*[\"'`]", t) for t in textos)
        if ruta == "/":
            canonical_propio = True  # la portada usa el canonical "/" de la raíz, que es el suyo
        if noindex:
            if ruta in en_sitemap:
                problemas.append(f"{ruta}: está en sitemap.ts pero es noindex")
            continue
        indexables.add(ruta)
        if not canonical_propio:
            problemas.append(f"{ruta}: sin canonical propio ni noindex (hereda el canonical \"/\" de la raíz)")
        if ruta not in en_sitemap:
            problemas.append(f"{ruta}: indexable pero falta en sitemap.ts")
    for ruta in sorted(en_sitemap - indexables):
        problemas.append(f"{ruta}: está en sitemap.ts pero no hay página indexable")
    print(f"web: {len(indexables)} páginas indexables, {len(en_sitemap)} en sitemap.ts")
    for p in problemas:
        print("  " + p)
    if verificar and problemas:
        print(f"ERROR: {len(problemas)} problemas de SEO (ver docs/PROTOCOLO_CALIDAD.md, R7).")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
