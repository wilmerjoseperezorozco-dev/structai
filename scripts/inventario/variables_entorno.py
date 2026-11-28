"""
Cada variable de entorno que el código lee debe estar documentada en el
.env.example de su aplicación (docs/PROTOCOLO_CALIDAD.md, R8).

Por qué: el 2026-11-28 la analítica Umami estaba programada pero apagada en
producción porque nadie sabía que existían NEXT_PUBLIC_UMAMI_*; la web no
tenía .env.example y el de la API listaba 5 de 31 variables (y decía que la
síntesis usaba GPT-4o-mini, cuando el generador principal es Groq).

Uso:
    python scripts/inventario/variables_entorno.py             # informe
    python scripts/inventario/variables_entorno.py --verificar # falla si falta alguna

Solo lee nombres; nunca abre un .env real.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]

PY_LECTURA = re.compile(r"""(?:getenv|environ\.get|environ\.setdefault|environ\[)\(?\s*["']([A-Z][A-Z0-9_]+)["']""")
TS_LECTURA = re.compile(r"process\.env\.([A-Z][A-Z0-9_]+)")

APPS = {
    "api": dict(
        ejemplo=RAIZ / "apps/api/.env.example",
        fuentes=[RAIZ / "apps/api", RAIZ / "packages/construdata"],
        patron=PY_LECTURA, sufijos=(".py",),
        # Carpetas de pruebas, scripts sueltos y código archivado no corren en el servidor.
        excluir=("tests", "_archivo", ".venv", "__pycache__", "scripts", "locustfile"),
        # Las que pone la plataforma, no el equipo.
        de_plataforma=set(),
    ),
    "web": dict(
        ejemplo=RAIZ / "apps/web/.env.example",
        fuentes=[RAIZ / "apps/web/src"],
        patron=TS_LECTURA, sufijos=(".ts", ".tsx", ".js"),
        excluir=("node_modules", ".next"),
        de_plataforma={"NEXT_RUNTIME", "NODE_ENV"},
    ),
}


def leidas(cfg) -> dict[str, list[str]]:
    usos: dict[str, list[str]] = {}
    for base in cfg["fuentes"]:
        for f in base.rglob("*"):
            if f.suffix not in cfg["sufijos"] or any(x in f.parts or x in f.name for x in cfg["excluir"]):
                continue
            for m in cfg["patron"].finditer(f.read_text(encoding="utf-8", errors="ignore")):
                usos.setdefault(m.group(1), []).append(str(f.relative_to(RAIZ)).replace("\\", "/"))
    return {k: v for k, v in usos.items() if k not in cfg["de_plataforma"]}


def documentadas(ejemplo: Path) -> set[str]:
    if not ejemplo.exists():
        return set()
    return {m.group(1) for m in re.finditer(r"^([A-Z][A-Z0-9_]+)=", ejemplo.read_text(encoding="utf-8"), re.M)}


def main() -> int:
    verificar = "--verificar" in sys.argv
    faltan_total = 0
    for app, cfg in APPS.items():
        usos, doc = leidas(cfg), documentadas(cfg["ejemplo"])
        faltan = sorted(set(usos) - doc)
        sobran = sorted(doc - set(usos))
        faltan_total += len(faltan)
        print(f"{app}: {len(usos)} variables leídas, {len(doc)} documentadas en {cfg['ejemplo'].relative_to(RAIZ)}")
        for v in faltan:
            print(f"  FALTA {v}  (leída en {usos[v][0]})")
        for v in sobran:
            print(f"  aviso: {v} está documentada pero ningún archivo la lee")
    if verificar and faltan_total:
        print(f"ERROR: {faltan_total} variables sin documentar: agrégalas al .env.example (nombre y valor seguro, nunca la clave).")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
