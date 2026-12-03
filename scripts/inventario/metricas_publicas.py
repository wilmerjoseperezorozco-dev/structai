"""Resumen mensual de las cifras públicas del repositorio (#360): motores, contrato, endpoints tipados, pruebas y versión.

Todas salen del código y de los archivos generados (docs/motores.json, docs/api/openapi.json, los tags de git); ninguna
se escribe a mano. Imprime una tabla en Markdown para el resumen del workflow mensual.

Además avisa (código de salida 3, no es un fallo) si la última versión publicada tiene más de DIAS_AVISO días y hay
commits sin publicar: el CHANGELOG lo redacta una persona y es fácil que se quede atrás.

Uso:
    python scripts/inventario/metricas_publicas.py
    python scripts/inventario/metricas_publicas.py --hoy 2026-12-02   # fecha fija (pruebas)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

import catalogo_motores as cm  # noqa: E402

RAIZ = cm.RAIZ
DIAS_AVISO = 45
_TAG = re.compile(r"^v\d+\.\d+\.\d+$")


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, text=True, check=True,
                          encoding="utf-8").stdout.strip()


def ultima_version() -> Optional[tuple]:
    """(tag, fecha, commits desde el tag) o None si no hay tags vX.Y.Z alcanzables."""
    tags = [t for t in _git("tag", "--sort=-v:refname", "--merged", "HEAD").split() if _TAG.match(t)]
    if not tags:
        return None
    tag = tags[0]
    fecha = dt.date.fromisoformat(_git("log", "-1", "--format=%cs", tag))
    commits = int(_git("rev-list", "--count", f"{tag}..HEAD") or 0)
    return tag, fecha, commits


def aviso_version(fecha_tag: dt.date, commits: int, hoy: dt.date) -> Optional[str]:
    dias = (hoy - fecha_tag).days
    if commits > 0 and dias > DIAS_AVISO:
        return (f"La última versión publicada tiene {dias} días y hay {commits} commits sin publicar: preparar el "
                "CHANGELOG (`changelog.py --borrador` y `--siguiente`, ver docs/VERSIONES.md).")
    return None


def metricas() -> dict:
    cat = [m for m in json.loads(cm.CATALOGO.read_text(encoding="utf-8"))["motores"]
           if m["paquete"] in set(cm.paquetes_motor())]
    spec = json.loads(cm.OPENAPI.read_text(encoding="utf-8"))
    eps = [e for e in _todos_endpoints(spec)]
    return {
        "motores": len(cat),
        "motores_con_contrato": sum(cm.usa_contrato(m["paquete"]) for m in cat),
        "pruebas_motores": sum(cm.pruebas(m["paquete"])[1] for m in cat),
        "endpoints": len(eps),
        "endpoints_tipados": sum(1 for e in eps if e),
    }


def _todos_endpoints(spec: dict) -> List[str]:
    """Nombre del esquema de salida de cada operación fuera de /v1 ("" si no declara)."""
    out = []
    for ruta, ops in spec.get("paths", {}).items():
        if ruta.startswith("/v1/"):
            continue
        for metodo in cm.METODOS:
            if metodo in ops:
                esquema = ops[metodo].get("responses", {}).get("200", {}).get("content", {}) \
                    .get("application/json", {}).get("schema", {})
                out.append(cm._ref(esquema) if esquema else "")
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hoy", help="AAAA-MM-DD")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    hoy = dt.date.fromisoformat(args.hoy) if args.hoy else dt.date.today()
    m = metricas()
    lin = [f"## Cifras públicas del repositorio ({hoy.isoformat()})", "", "| Cifra | Valor |", "|---|---:|",
           f"| Motores en el catálogo | {m['motores']} |",
           f"| Motores con contrato uniforme `ResultadoMotor` | {m['motores_con_contrato']} |",
           f"| Funciones de prueba en los paquetes de motores | {m['pruebas_motores']} |",
           f"| Endpoints de la API (sin `/v1`) | {m['endpoints']} |",
           f"| Endpoints con salida declarada | {m['endpoints_tipados']} |"]
    v = ultima_version()
    aviso = None
    if v:
        tag, fecha, commits = v
        lin.append(f"| Última versión publicada | {tag} ({fecha.isoformat()}, {commits} commits después) |")
        aviso = aviso_version(fecha, commits, hoy)
    print("\n".join(lin))
    if aviso:
        print(f"\n**Aviso:** {aviso}")
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
