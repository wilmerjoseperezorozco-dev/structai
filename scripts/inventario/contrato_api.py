"""Exporta el contrato de la API (docs/api/openapi.json + docs/api/ENDPOINTS.md) desde el código de apps/api (F1, #356).

El contrato sale de `main.app.openapi()`: es lo que FastAPI declara, no lo que alguien escribió a mano. Si un router
cambia y el contrato no se regenera, `--verificar` falla en el CI (mismo patrón que registro_motores.py).

Trinquete: `MAX_SIN_SALIDA_TIPADA` es el número máximo de endpoints sin esquema de respuesta. Solo puede bajar. Si
agregas un endpoint sin `response_model`, el CI falla; si tipas uno, baja el número en el mismo PR.

No usa secretos: si las variables de entorno no existen, pone valores ficticios solo para poder importar la app.
Fija ENABLE_* a sus valores por defecto para que el contrato no dependa de la máquina.

Uso (con las dependencias de apps/api instaladas):
    python scripts/inventario/contrato_api.py             # reescribe docs/api/
    python scripts/inventario/contrato_api.py --verificar # falla si docs/api/ está desactualizado o el trinquete sube
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter, OrderedDict
from pathlib import Path
from typing import Dict, List, Optional

RAIZ = Path(__file__).resolve().parents[2]
API = RAIZ / "apps" / "api"
SALIDA = RAIZ / "docs" / "api"
OPENAPI = SALIDA / "openapi.json"
ENDPOINTS = SALIDA / "ENDPOINTS.md"
PREFIJO_DUPLICADO = "/v1/"
METODOS = ("get", "post", "put", "patch", "delete")

# Línea base del 28 nov 2026: 100 de 117 endpoints sin esquema de respuesta. Solo puede bajar.
# 2 dic 2026: Vías tipado (20 endpoints, #356) → 80; GeoPot (12) → 68.
MAX_SIN_SALIDA_TIPADA = 42

_FICTICIAS = {
    "SUPABASE_URL": "http://localhost:9",
    "SUPABASE_KEY": "ficticia",
    "SUPABASE_SERVICE_KEY": "ficticia",
    "SUPABASE_JWT_SECRET": "ficticia",
    "GROQ_API_KEY": "ficticia",
    "OPENAI_API_KEY": "ficticia",
    "API_SECRET": "ficticia",
}
_FIJAS = {"ENABLE_YOLO": "false", "ENABLE_ESTRUCTURAL": "false", "ENABLE_MCP": "false", "SENTRY_DSN": ""}


def generar_openapi() -> dict:
    for k, v in _FICTICIAS.items():
        os.environ.setdefault(k, v)
    os.environ.update(_FIJAS)
    sys.path.insert(0, str(API))
    os.chdir(API)
    import main  # noqa: PLC0415  (import tardío: necesita el entorno de arriba)

    return main.app.openapi()


def _ref(esquema: dict) -> str:
    if not esquema:
        return ""
    if "$ref" in esquema:
        return esquema["$ref"].rsplit("/", 1)[-1]
    if esquema.get("type") == "array" and "$ref" in esquema.get("items", {}):
        return esquema["items"]["$ref"].rsplit("/", 1)[-1] + "[]"
    adicional = esquema.get("additionalProperties")
    if esquema.get("type") == "object" and isinstance(adicional, dict) and "$ref" in adicional:
        return "Dict[str, " + adicional["$ref"].rsplit("/", 1)[-1] + "]"
    # Unión de esquemas declarados (p. ej. sísmica por municipio o por departamento): cuenta como salida tipada solo
    # si todas sus ramas tienen esquema.
    ramas = esquema.get("anyOf") or esquema.get("oneOf") or []
    nombres = [_ref(r) for r in ramas]
    if nombres and all(nombres):
        return " | ".join(nombres)
    return ""


def salida_200(op: dict) -> str:
    """Esquema de la respuesta 200: el $ref JSON si está tipado; si la respuesta es un archivo declarado (PDF, imagen,
    CSV…) y no JSON, «archivo <tipo>»; si no, "". Misma regla que catalogo_motores.salida_200 (#356)."""
    contenido = op.get("responses", {}).get("200", {}).get("content", {})
    if "application/json" in contenido:
        return _ref(contenido["application/json"].get("schema", {}))
    binarios = [t for t in contenido if t != "application/json"]
    return f"archivo {binarios[0]}" if len(binarios) == 1 else ""


def endpoints(spec: dict) -> List[Dict[str, str]]:
    """Un registro por operación, sin la copia bajo /v1."""
    out = []
    for ruta, ops in spec.get("paths", {}).items():
        if ruta.startswith(PREFIJO_DUPLICADO):
            continue
        for metodo in METODOS:
            op = ops.get(metodo)
            if not op:
                continue
            cuerpo = op.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema", {})
            out.append({
                "metodo": metodo.upper(),
                "ruta": ruta,
                "grupo": (op.get("tags") or ["(sin grupo)"])[0],
                "entrada": _ref(cuerpo),
                "salida": salida_200(op),
                "resumen": (op.get("summary") or "").strip(),
            })
    return sorted(out, key=lambda e: (e["grupo"], e["ruta"], e["metodo"]))


def _celda(s: str) -> str:
    return s.replace("|", "\\|") if s else "—"


def render_md(spec: dict, eps: List[Dict[str, str]]) -> str:
    sin = [e for e in eps if not e["salida"]]
    por_grupo: "OrderedDict[str, List[Dict[str, str]]]" = OrderedDict()
    for e in eps:
        por_grupo.setdefault(e["grupo"], []).append(e)
    tot = Counter(e["grupo"] for e in eps)
    tip = Counter(e["grupo"] for e in eps if e["salida"])
    info = spec.get("info", {})
    lin = [
        "# Contrato de la API de StructAI",
        "",
        "> Archivo **generado** por `scripts/inventario/contrato_api.py` desde `main.app.openapi()`. No lo edites a mano:",
        "> cambia el router y regenera. El CI falla si este archivo y el código no coinciden.",
        "",
        f"API: **{info.get('title', '')} v{info.get('version', '')}**. El contrato completo, legible por máquina, está en",
        "[`openapi.json`](openapi.json). Cada ruta existe además con el prefijo `/v1` (mismo comportamiento).",
        "",
        "## Resumen",
        "",
        "| Indicador | Valor |",
        "|---|---:|",
        f"| Endpoints (sin contar la copia en `/v1`) | {len(eps)} |",
        f"| Con esquema de salida declarado | {len(eps) - len(sin)} |",
        f"| Sin esquema de salida (devuelven un `dict` libre) | {len(sin)} |",
        f"| Máximo permitido sin esquema (trinquete, solo baja) | {MAX_SIN_SALIDA_TIPADA} |",
        "",
        "Un endpoint sin esquema de salida obliga a leer el código para saber qué devuelve, y un cambio en el motor puede",
        "romper la web sin que ninguna prueba avise. Tiparlos es la meta de F1 (#356).",
        "",
        "## Por grupo",
        "",
        "| Grupo | Endpoints | Con salida tipada |",
        "|---|---:|---:|",
    ]
    for g in por_grupo:
        lin.append(f"| {g} | {tot[g]} | {tip[g]} |")
    for g, filas in por_grupo.items():
        lin += ["", f"## {g}", "", "| Método | Ruta | Entrada | Salida | Resumen |", "|---|---|---|---|---|"]
        for e in filas:
            lin.append(f"| {e['metodo']} | `{e['ruta']}` | {_celda(e['entrada'])} | {_celda(e['salida'])} | "
                       f"{_celda(e['resumen'])} |")
    return "\n".join(lin) + "\n"


def serializar(spec: dict) -> str:
    return json.dumps(spec, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--verificar", action="store_true", help="no escribe; falla si docs/api/ está desactualizado")
    args = ap.parse_args(argv)
    spec = generar_openapi()
    eps = endpoints(spec)
    nuevo_json, nuevo_md = serializar(spec), render_md(spec, eps)
    sin = sum(1 for e in eps if not e["salida"])
    errores = []
    if sin > MAX_SIN_SALIDA_TIPADA:
        nuevos = [f"{e['metodo']} {e['ruta']}" for e in eps if not e["salida"]]
        errores.append(f"{sin} endpoints sin esquema de salida; el máximo es {MAX_SIN_SALIDA_TIPADA}. Agrega "
                       f"response_model al endpoint nuevo. Sin esquema hoy: {', '.join(nuevos[-5:])} …")
    if args.verificar:
        for ruta, nuevo in ((OPENAPI, nuevo_json), (ENDPOINTS, nuevo_md)):
            actual = ruta.read_text(encoding="utf-8") if ruta.exists() else ""
            if actual != nuevo:
                errores.append(f"{ruta.relative_to(RAIZ)} está desactualizado: corre "
                               "`python scripts/inventario/contrato_api.py` y commitea el resultado.")
        if sin < MAX_SIN_SALIDA_TIPADA:
            errores.append(f"Bien: ahora hay {sin} endpoints sin esquema. Baja MAX_SIN_SALIDA_TIPADA a {sin} en "
                           "scripts/inventario/contrato_api.py para que el trinquete no retroceda.")
    else:
        SALIDA.mkdir(parents=True, exist_ok=True)
        OPENAPI.write_text(nuevo_json, encoding="utf-8", newline="\n")
        ENDPOINTS.write_text(nuevo_md, encoding="utf-8", newline="\n")
        print(f"Escrito docs/api/: {len(eps)} endpoints, {len(eps) - sin} con salida tipada, {sin} sin esquema.")
    for e in errores:
        print(f"ERROR: {e}", file=sys.stderr)
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
