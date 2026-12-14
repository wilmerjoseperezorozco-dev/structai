"""Genera apps/web/src/data/hipotesis.json desde docs/hipotesis/registro_hipotesis.json para la portada (#210, F1).

La portada muestra cuántas hipótesis se confirmaron y cuántas NO, y las últimas registradas, incluidas las que
salieron en contra. Antes esa sección se escribía a mano y quedaba atrasada; ahora la cifra sale del registro y el CI
falla si el JSON de la web no corresponde a él.

Uso:
    python scripts/inventario/hipotesis_web.py             # reescribe el JSON
    python scripts/inventario/hipotesis_web.py --verificar # falla si el JSON no corresponde al registro
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import List, Optional

RAIZ = Path(__file__).resolve().parents[2]
REGISTRO = RAIZ / "docs" / "hipotesis" / "registro_hipotesis.json"
SALIDA = RAIZ / "apps" / "web" / "src" / "data" / "hipotesis.json"
REPO = "https://github.com/wilmerjoseperezorozco-dev/structai"

# Cuántas de las últimas hipótesis del registro se listan en la portada.
ULTIMAS = 6

# Veredictos que cuentan como resultado adverso: la portada los muestra igual que los favorables.
ADVERSOS = {"NO_CONFIRMADA", "EN_CONTRA"}


def generar() -> str:
    reg = json.loads(REGISTRO.read_text(encoding="utf-8"))
    hip = reg["hipotesis"]
    conteo = Counter(h["veredicto"] for h in hip)
    ultimas = [
        {
            "id": h["id"],
            "titulo": h["titulo"],
            "veredicto": h["veredicto"],
            "dominio": h["dominio"],
            "adversa": h["veredicto"] in ADVERSOS,
            "issue": f"{REPO}/issues/{h['issue']}" if h.get("issue") else None,
        }
        for h in reversed(hip[-ULTIMAS:])
    ]
    salida = {
        "_nota": "Generado por scripts/inventario/hipotesis_web.py desde docs/hipotesis/registro_hipotesis.json; no editar a mano.",
        "actualizado": reg["actualizado"],
        "total": len(hip),
        "confirmadas": conteo.get("CONFIRMADA", 0),
        "adversas": sum(conteo.get(v, 0) for v in ADVERSOS),
        "por_veredicto": dict(sorted(conteo.items(), key=lambda kv: (-kv[1], kv[0]))),
        "ultimas": ultimas,
    }
    return json.dumps(salida, ensure_ascii=False, indent=1) + "\n"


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
              "`python scripts/inventario/hipotesis_web.py`", file=sys.stderr)
        return 1
    SALIDA.write_text(nuevo, encoding="utf-8", newline="\n")
    print(f"escrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
