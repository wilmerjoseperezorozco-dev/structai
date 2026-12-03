"""Verifica que el título de un PR sea un commit convencional (#360).

Los PR se mezclan con squash: el título del PR se vuelve el asunto del commit en master, y de ahí salen el borrador del
CHANGELOG y la versión sugerida (changelog.py). Por eso se verifica el título, no cada commit de la rama.

Forma: `tipo(alcance opcional)!: descripción`, con un tipo de changelog.TIPOS_VALIDOS. El `!` marca una ruptura.

Uso (en el CI el título llega por una variable de entorno, nunca interpolado en el comando):
    python scripts/mantenimiento/titulo_pr.py "feat(api): esquema de salida en Vías (#356)"
    TITULO_PR="..." python scripts/mantenimiento/titulo_pr.py
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from changelog import TIPOS_VALIDOS  # noqa: E402

MAX_LARGO = 120
_FORMA = re.compile(r"^(?P<tipo>[a-z]+)(?:\((?P<alcance>[^()\s][^()]*)\))?(?P<rompe>!)?: (?P<desc>\S.*)$")


def problemas(titulo: str) -> List[str]:
    t = titulo.strip()
    m = _FORMA.match(t)
    if not m:
        return [f"«{t}» no tiene la forma `tipo(alcance): descripción` (ej.: `fix(vias): espesor mínimo (#106)`)"]
    out = []
    if m["tipo"] not in TIPOS_VALIDOS:
        out.append(f"el tipo «{m['tipo']}» no es válido; use uno de: {', '.join(TIPOS_VALIDOS)}")
    if len(t) > MAX_LARGO:
        out.append(f"el título tiene {len(t)} caracteres; el máximo es {MAX_LARGO}")
    return out


def main(argv: Optional[List[str]] = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    titulo = argv[0] if argv else os.environ.get("TITULO_PR", "")
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    p = problemas(titulo)
    for x in p:
        print(f"X {x}", file=sys.stderr)
    if not p:
        print("título de PR convencional: ok")
    return 1 if p else 0


if __name__ == "__main__":
    sys.exit(main())
