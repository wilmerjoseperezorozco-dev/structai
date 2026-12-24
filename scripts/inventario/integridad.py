"""Integridad registro → código → API → web (#658, épica #656; PROTOCOLO_CALIDAD R12–R15).

Cuatro comprobaciones que ninguna otra guarda hacía y cuya falta se descubrió en la auditoría del 2026-12-09:

  R12  Hipótesis → API.      Toda hipótesis con destino MOTOR declara en `endpoints` qué ruta del API la ejecuta,
                             y esa ruta existe en docs/api/openapi.json.
  R13  Regla → consumidor.   Toda regla de abstención tiene al menos un consumidor en código de ejecución (un archivo
                             que usa `contrato_motor.abstencion` y nombra el valor de su `tema`/`uso`), o la regla
                             declara `solo_registro` con el motivo.
  R14  Router → prueba.      Todo router de apps/api/routers tiene al menos una prueba que llama a sus rutas.
  R15  Web → API.            Toda ruta del API que llama la web existe en docs/api/openapi.json.
  R16  Código → API.         Toda función o clase pública de packages/*/src es alcanzable desde apps/api siguiendo
                             nombres (o su paquete declara por qué no va al API). Lo extraviado va en trinquete (#1202).

Lo que ya estaba roto el día de la auditoría queda en un trinquete: el contador no puede subir y, cuando baja, el
CI pide bajar la constante en el mismo PR, para que lo arreglado no pueda volver a romperse en silencio.

Uso:
    python scripts/inventario/integridad.py             # informe
    python scripts/inventario/integridad.py --verificar # CI
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
REGISTRO = RAIZ / "docs" / "hipotesis" / "registro_hipotesis.json"
OPENAPI = RAIZ / "docs" / "api" / "openapi.json"
ROUTERS = RAIZ / "apps" / "api" / "routers"

# Trinquetes medidos el 2026-12-09 (#656). Solo pueden bajar.
MAX_MOTOR_SIN_ENDPOINT = 3       # optimizador 3D (324, 334: 73 s, no cabe en Lambda sin trabajo asíncrono) y zapata troncopiramidal (#1202)
MAX_REGLAS_SIN_CONSUMIDOR = 25     # consumidas: caudal regional, licuación Mw<7, las 2 de R_piso y Aa municipal (#1516)
MAX_ROUTERS_SIN_PRUEBA = 3       # escombros, priorizacion, vulnerabilidad_vivienda (estructural con prueba desde #726)
MAX_DEFINICIONES_SIN_API = 232     # 2026-12-21: −1 con el flujo de motor-suelos (#1243 F2); antes −4 por /orquestador/portico-punta-a-punta (#1269)

METODOS = {"GET", "POST", "PUT", "PATCH", "DELETE"}
CLAVES_ACTIVACION = ("tema", "uso")
DIRS_EJECUCION = ("apps/api", "packages")
DIRS_PRUEBAS = ("apps/api/tests",)
WEB = "apps/web/src"
# Paquetes que no van al API a propósito (R16). Agregar aquí exige justificarlo en el PR.
PAQUETES_SIN_API_A_PROPOSITO = {
    "eval-stats": "estadística de los experimentos (McNemar, bootstrap, Holm); se usa en scripts de evaluación",
    "rag-audit-kit": "auditoría del corpus RAG; corre en scripts y en el CI, no atiende usuarios",
    "shared-types": "tipos TypeScript generados del contrato",
    "bim-intelligence": "servidor MCP local de desarrollo (Qdrant, vigilante de archivos); no atiende al API. "
                        "Su extractor IFC se evalúa aparte para BIM (#934)",
    "lectura-archivos": "lectores de SPT y DXF en validación (#1517); se conectan al expediente en la etapa C3. "
                        "Al conectarlos hay que quitar esta línea",
}
# Rutas que existen pero no salen en el OpenAPI, con su motivo. Agregar aquí exige justificarlo en el PR.
RUTAS_FUERA_DE_OPENAPI = {
    "/mcp": "servidor MCP montado aparte por fastapi_mcp solo si ENABLE_MCP=true (apps/api/mcp_server.py); "
            "la web sondea si está activo antes de usarlo",
    "/docs": "documentación interactiva que FastAPI sirve sola (docs_url en apps/api/main.py); no es una operación "
             "del contrato, así que no figura en openapi.json. La guía /desarrolladores la enlaza",
}


def _ls(*rutas: str) -> list[str]:
    try:
        salida = subprocess.run(["git", "ls-files", "--", *rutas], cwd=RAIZ, capture_output=True, text=True,
                                check=True, encoding="utf-8").stdout
        return [l for l in salida.splitlines() if l]
    except (OSError, subprocess.CalledProcessError):
        return [p.relative_to(RAIZ).as_posix() for r in rutas for p in (RAIZ / r).rglob("*") if p.is_file()]


def _leer(ruta: str) -> str:
    try:
        return (RAIZ / ruta).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def _es_prueba(ruta: str) -> bool:
    nombre = ruta.rsplit("/", 1)[-1]
    return "/tests/" in ruta or "/validacion/" in ruta or nombre.startswith("test_") or nombre == "conftest.py"


def rutas_api(openapi: dict) -> set[tuple[str, str]]:
    return {(m.upper(), p) for p, ops in openapi["paths"].items() for m in ops if m.upper() in METODOS}


# ---------------------------------------------------------------- R12
def hipotesis_sin_endpoint(reg: dict, api: set[tuple[str, str]]) -> tuple[list[str], list[str]]:
    """Devuelve (sin_endpoint, errores). Un endpoint declarado que no existe es error duro, no trinquete."""
    sin, err = [], []
    for h in reg["hipotesis"]:
        eps = h.get("endpoints") or []
        for e in eps:
            partes = e.split(" ", 1)
            if len(partes) != 2 or partes[0] not in METODOS or (partes[0], partes[1]) not in api:
                err.append(f"{h['id']}: el endpoint {e!r} no existe en docs/api/openapi.json (formato 'POST /ruta')")
        if h["destino"] == "MOTOR" and not eps:
            sin.append(h["id"])
    return sin, err


# ---------------------------------------------------------------- R13
def consumidores_abstencion() -> dict[str, str]:
    """Archivos de ejecución (no pruebas) que usan el módulo de abstención, con su texto."""
    out = {}
    for r in _ls(*DIRS_EJECUCION):
        if not r.endswith(".py") or _es_prueba(r) or r.endswith("contrato_motor/abstencion.py"):
            continue
        t = _leer(r)
        if re.search(r"\babstencion\b", t) and re.search(r"debe_abstenerse|reglas_aplicables|advertencias|abstencion\.", t):
            out[r] = t
    return out


def reglas_sin_consumidor(reg: dict, consumidores: dict[str, str]) -> list[str]:
    sin = []
    for h in reg["hipotesis"]:
        r = h.get("regla")
        if not r or r.get("solo_registro"):
            continue
        valores = [v for k in CLAVES_ACTIVACION for v in r["cuando"].get(k, [])]
        if not valores:                               # sin tema ni uso: nadie puede pedirla por tema
            sin.append(h["id"])
            continue
        if not any(re.search(r"[\"']" + re.escape(v) + r"[\"']", t) for v in valores for t in consumidores.values()):
            sin.append(h["id"])
    return sin


# ---------------------------------------------------------------- R14
def rutas_de_router(texto: str) -> tuple[str, list[str]]:
    m = re.search(r"APIRouter\([^)]*prefix\s*=\s*[\"']([^\"']+)[\"']", texto)
    prefijo = m.group(1) if m else ""
    rutas = re.findall(r"@router\.(?:get|post|put|patch|delete)\(\s*[\"']([^\"']*)[\"']", texto)
    return prefijo, [prefijo + r for r in rutas]


def routers_sin_prueba() -> list[str]:
    pruebas = "\n".join(_leer(r) for r in _ls(*DIRS_PRUEBAS) if r.endswith(".py"))
    sin = []
    for f in sorted(ROUTERS.glob("*.py")):
        if f.name == "__init__.py":
            continue
        prefijo, rutas = rutas_de_router(f.read_text(encoding="utf-8"))
        rutas = [r for r in rutas if not r.endswith("/salud")] or rutas
        if not rutas:
            continue
        patrones = [re.escape(re.sub(r"\{[^}]+\}", "§", r)).replace("§", r"[^\"'/?]+") for r in rutas]
        if prefijo:
            patrones.append(re.escape(prefijo) + r"(?=[/\"'?])")
        if not any(re.search(r"[\"'`]" + p, pruebas) for p in patrones):
            sin.append(f.stem)
    return sin


# ---------------------------------------------------------------- R15
PATRON_WEB = re.compile(r"\$\{[^}]*(?:API|BASE|api)[^}]*\}(/[A-Za-z0-9_\-/.{}$]+)")


def rutas_web_rotas(openapi: dict) -> list[str]:
    plantillas = [re.compile("^" + re.sub(r"\\\{[^}]+\\\}", r"[^/]+", re.escape(p)) + "$") for p in openapi["paths"]]
    rotas = set()
    for r in _ls(WEB):
        if not r.endswith((".ts", ".tsx")):
            continue
        for m in PATRON_WEB.finditer(_leer(r)):
            ruta = m.group(1).split("?")[0].rstrip("/")
            ruta = re.sub(r"\$\{[^}]*\}", "X", ruta)
            if "$" in ruta or not ruta:
                continue
            if ruta not in RUTAS_FUERA_DE_OPENAPI and not any(p.match(ruta) for p in plantillas):
                rotas.add(f"{r}: {ruta}")
    return sorted(rotas)


# ---------------------------------------------------------------- R16
_NOMBRE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def definiciones_publicas() -> dict[tuple[str, str, str], tuple[int, str]]:
    """(paquete, módulo, nombre) -> (líneas, código) de cada función o clase de primer nivel de packages/*/src."""
    defs = {}
    for r in _ls("packages"):
        partes = r.split("/")
        if not r.endswith(".py") or len(partes) < 4 or partes[2] != "src" or _es_prueba(r):
            continue
        if partes[1] in PAQUETES_SIN_API_A_PROPOSITO:
            continue
        t = _leer(r)
        try:
            arbol = ast.parse(t)
        except SyntaxError:
            continue
        modulo = "/".join(partes[3:])[:-3]
        for n in arbol.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                defs[(partes[1], modulo, n.name)] = ((n.end_lineno or n.lineno) - n.lineno + 1,
                                                     ast.get_source_segment(t, n) or "")
    return defs


def definiciones_sin_api(defs: dict, texto_api: str) -> list[tuple[str, str, str, int]]:
    """Cierre por nombre: lo que apps/api nombra es alcanzable, y lo que lo alcanzable nombra, también.

    Es optimista ante homónimos (dos funciones con el mismo nombre se cuentan alcanzadas las dos) y no ve
    importaciones dinámicas: lo que reporta es una cota inferior de lo extraviado.
    """
    por_nombre: dict[str, list] = {}
    for k in defs:
        por_nombre.setdefault(k[2], []).append(k)
    nombres_api = set(_NOMBRE.findall(texto_api))
    pila = [k for nom, ks in por_nombre.items() if nom in nombres_api for k in ks]
    alcanzadas: set = set()
    while pila:
        k = pila.pop()
        if k in alcanzadas:
            continue
        alcanzadas.add(k)
        for nom in set(_NOMBRE.findall(defs[k][1])) - {k[2]}:
            pila.extend(k2 for k2 in por_nombre.get(nom, ()) if k2 not in alcanzadas)
    return sorted((p, m, n, l) for (p, m, n), (l, _) in defs.items()
                  if (p, m, n) not in alcanzadas and not n.startswith("_"))


def texto_api() -> str:
    return "\n".join(_leer(r) for r in _ls("apps/api") if r.endswith(".py") and not _es_prueba(r))


# ---------------------------------------------------------------- informe
def medir() -> dict:
    reg = json.loads(REGISTRO.read_text(encoding="utf-8"))
    openapi = json.loads(OPENAPI.read_text(encoding="utf-8"))
    sin_ep, err_ep = hipotesis_sin_endpoint(reg, rutas_api(openapi))
    return {"motor_sin_endpoint": sin_ep, "errores_endpoints": err_ep,
            "reglas_sin_consumidor": reglas_sin_consumidor(reg, consumidores_abstencion()),
            "routers_sin_prueba": routers_sin_prueba(), "rutas_web_rotas": rutas_web_rotas(openapi),
            "definiciones_sin_api": definiciones_sin_api(definiciones_publicas(), texto_api())}


def _trinquete(nombre: str, actual: list, maximo: int, constante: str) -> list[str]:
    n = len(actual)
    if n > maximo:
        return [f"{nombre}: {n} > {maximo} permitidos. Nuevos: revise {actual}"]
    if n < maximo:
        return [f"{nombre}: bajó a {n} (antes {maximo}). Baje {constante} a {n} en scripts/inventario/integridad.py"]
    return []


def verificar(m: dict) -> list[str]:
    err = list(m["errores_endpoints"])
    err += _trinquete("R12 hipótesis MOTOR sin endpoint", m["motor_sin_endpoint"], MAX_MOTOR_SIN_ENDPOINT,
                      "MAX_MOTOR_SIN_ENDPOINT")
    err += _trinquete("R13 reglas de abstención sin consumidor", m["reglas_sin_consumidor"], MAX_REGLAS_SIN_CONSUMIDOR,
                      "MAX_REGLAS_SIN_CONSUMIDOR")
    err += _trinquete("R14 routers sin prueba", m["routers_sin_prueba"], MAX_ROUTERS_SIN_PRUEBA,
                      "MAX_ROUTERS_SIN_PRUEBA")
    sin_api = [f"{p}/{mod}.{n}" for p, mod, n, _ in m["definiciones_sin_api"]]
    err += _trinquete("R16 funciones y clases sin API", sin_api, MAX_DEFINICIONES_SIN_API, "MAX_DEFINICIONES_SIN_API")
    err += [f"R15 la web llama a una ruta que no existe en el API: {r}" for r in m["rutas_web_rotas"]]
    return err


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--verificar", action="store_true")
    ap.add_argument("--detalle", action="store_true", help="lista R16 por módulo, de más a menos líneas")
    a = ap.parse_args(argv)
    m = medir()
    print(f"R12 hipótesis MOTOR sin endpoint: {len(m['motor_sin_endpoint'])} {m['motor_sin_endpoint']}")
    print(f"R13 reglas sin consumidor:        {len(m['reglas_sin_consumidor'])}")
    print(f"R14 routers sin prueba:           {len(m['routers_sin_prueba'])} {m['routers_sin_prueba']}")
    print(f"R15 rutas web rotas:              {len(m['rutas_web_rotas'])}")
    sin_api = m["definiciones_sin_api"]
    print(f"R16 funciones y clases sin API:   {len(sin_api)} ({sum(l for *_, l in sin_api)} líneas)")
    if a.detalle:
        por_mod: dict[str, list] = {}
        for p, mod, n, l in sin_api:
            por_mod.setdefault(f"{p}/{mod}", []).append((n, l))
        for k, v in sorted(por_mod.items(), key=lambda kv: -sum(l for _, l in kv[1])):
            print(f"  {sum(l for _, l in v):5d}  {k}: " + ", ".join(n for n, _ in sorted(v, key=lambda x: -x[1])))
    if not a.verificar:
        return 0
    err = verificar(m)
    for e in err:
        print("ERROR", e)
    return 1 if err else 0


if __name__ == "__main__":
    sys.exit(main())
