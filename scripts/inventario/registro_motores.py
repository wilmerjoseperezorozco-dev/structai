"""Genera docs/REGISTRO_MOTORES.md: registro de motores «medidos a producción» (docs/REGLAS_MOTORES_DE_CALCULO.md).

Qué se comprueba solo y qué no:
  * Condición 3 (contrato, 422, límite de tasa) se deduce del árbol del código de cada router (#1376): se recalcula siempre.
  * Condiciones 1, 2 y 4 (referencia independiente, revisión adversaria, despliegue verificado) NO se pueden deducir del
    código. Se leen de docs/registro_motores.json, donde alguien las atestigua con evidencia. Sin atestar = «?», nunca «sí».
  * Un «sí» en la condición 4 exige la versión desplegada (digest en Lambda; antes revisión de Cloud Run), fecha y evidencia; sin ellas el script falla.

Uso:
    python scripts/inventario/registro_motores.py            # reescribe docs/REGISTRO_MOTORES.md
    python scripts/inventario/registro_motores.py --verificar # falla si el documento está desactualizado o es inconsistente
"""
import argparse
import ast
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set

RAIZ = Path(__file__).resolve().parents[2]
RUTAS = RAIZ / "apps" / "api" / "routers"
PRUEBAS_API = RAIZ / "apps" / "api" / "tests"
CATALOGO = RAIZ / "docs" / "motores.json"
ATESTACIONES = RAIZ / "docs" / "registro_motores.json"
SALIDA = RAIZ / "docs" / "REGISTRO_MOTORES.md"
CI = RAIZ / ".github" / "workflows" / "ci.yml"
UMBRAL_DAG = 10
CONDICIONES = ("condicion_1", "condicion_2", "condicion_4")

_RE_PREFIJO = re.compile(r'APIRouter\(\s*prefix="([^"]+)"')
_RE_PAQUETE = re.compile(r'"packages"\s*/\s*"([a-z0-9-]+)"')


class ErrorRegistro(ValueError):
    pass


def paquetes_en_matriz() -> Set[str]:
    """Paquetes de la lista `paquete: [...]` del job test-motores de ci.yml (no basta con que el nombre aparezca en el texto)."""
    m = re.search(r"paquete:\s*\[([^\]]+)\]", CI.read_text(encoding="utf-8"))
    return {p.strip() for p in m.group(1).split(",")} if m else set()


def _es_llamada(nodo: ast.AST, objeto: str, atributos: Set[str]) -> bool:
    """¿El nodo es `objeto.atributo(...)`? Se mira el árbol del código: un comentario o un docstring nunca cuentan (#1376)."""
    return (isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Attribute) and nodo.func.attr in atributos
            and isinstance(nodo.func.value, ast.Name) and nodo.func.value.id == objeto)


def _propios(nodo: ast.AST):
    """Nodos del cuerpo de una función sin entrar en funciones o clases definidas dentro (podrían no ejecutarse)."""
    for hijo in ast.iter_child_nodes(nodo):
        if not isinstance(hijo, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            yield hijo
            yield from _propios(hijo)


def _rechazo_422(fn: ast.AST, funciones: Dict[str, ast.AST], vistas: Set[str]) -> Optional[bool]:
    """True: lanza HTTPException 422 en su cuerpo o en una función del mismo router que llama. None: hay un código de estado que
    no es literal y no se puede saber sin ejecutar. False: no hay rechazo explícito."""
    dudoso = False
    for n in _propios(fn):
        if isinstance(n, ast.Raise) and isinstance(n.exc, ast.Call) and ast.unparse(n.exc.func).split(".")[-1] == "HTTPException":
            codigo = next((k.value for k in n.exc.keywords if k.arg == "status_code"), n.exc.args[0] if n.exc.args else None)
            if isinstance(codigo, ast.Constant):
                if codigo.value == 422:
                    return True
            elif codigo is not None and "HTTP_422" in ast.unparse(codigo):
                return True
            elif codigo is None or not ast.unparse(codigo).startswith("status.HTTP_"):
                dudoso = True
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in funciones and n.func.id not in vistas:
            interno = _rechazo_422(funciones[n.func.id], funciones, vistas | {n.func.id})
            if interno:
                return True
            dudoso = dudoso or interno is None
    return None if dudoso else False


def _endpoints(texto: str) -> List[dict]:
    """Cada endpoint con lo que el código demuestra: límite de tasa aplicado a ESA función y rechazo 422 explícito."""
    arbol = ast.parse(texto)
    funciones = {n.name: n for n in arbol.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    filas = []
    for fn in funciones.values():
        limite = any(_es_llamada(d, "limiter", {"limit"}) for d in fn.decorator_list)
        for d in fn.decorator_list:
            if not _es_llamada(d, "router", {"get", "post"}):
                continue
            ruta = d.args[0] if d.args else next((k.value for k in d.keywords if k.arg == "path"), None)
            if not (isinstance(ruta, ast.Constant) and isinstance(ruta.value, str)):
                raise ErrorRegistro(f"{fn.name}: la ruta del endpoint no es un texto literal; no se puede inventariar")
            filas.append({"metodo": d.func.attr.upper(), "ruta": ruta.value, "limite": limite,
                          "falla_422": _rechazo_422(fn, funciones, {fn.name}), "linea": d.lineno})
    return [f for f in sorted(filas, key=lambda f: f["linea"]) if f["ruta"] != "/salud"]


def _condicion_3(endpoints: List[dict], usa_resultado: bool) -> Optional[bool]:
    """None («?») si lo único que falta por demostrar es un código de estado que el análisis no puede leer."""
    if not endpoints or not usa_resultado or any(not e["limite"] or e["falla_422"] is False for e in endpoints):
        return False
    return None if any(e["falla_422"] is None for e in endpoints) else True


def _contar_pruebas(directorio: Path) -> int:
    if not directorio.is_dir():
        return 0
    return sum(len(re.findall(r"^\s*(?:async\s+)?def test_", p.read_text(encoding="utf-8"), re.M))
               for p in directorio.rglob("test_*.py"))


def _duenos() -> Dict[str, str]:
    """Prefijo de ruta → paquete que lo declara en el catálogo, incluidas las `rutas_apagadas` (router que existe pero no se publica)."""
    return {r: m["paquete"] for m in json.loads(CATALOGO.read_text(encoding="utf-8"))["motores"]
            for r in m["rutas"] + m.get("rutas_apagadas", [])}


def _paquete_del_router(archivo: str, prefijo: Optional[str], cargados: Set[str], duenos: Dict[str, str]) -> str:
    """El paquete dueño del prefijo, que además el router debe cargar. Lo que no encaja detiene el inventario, no se omite."""
    if prefijo is None:
        raise ErrorRegistro(f"{archivo}: el router no declara un prefijo literal; no se puede inventariar")
    candidatos = {p for r, p in duenos.items() if r == prefijo or r.startswith(prefijo + "/")} & cargados
    if len(candidatos) != 1:
        raise ErrorRegistro(f"{archivo}: {prefijo} debe tener un solo paquete dueño en docs/motores.json entre los que carga "
                            f"({', '.join(sorted(cargados)) or 'ninguno'}); hay {sorted(candidatos)}")
    return candidatos.pop()


def descubrir() -> List[dict]:
    """Todo router que carga un paquete del catálogo (docs/motores.json), tenga o no contrato uniforme (#1338): sin contrato aparece
    con la condición 3 en «no», no desaparece del denominador."""
    en_matriz = paquetes_en_matriz()
    duenos = _duenos()
    motores = []
    for ruta in sorted(RUTAS.glob("*.py")):
        texto = ruta.read_text(encoding="utf-8")
        if "APIRouter(" not in texto:
            continue
        prefijo = _RE_PREFIJO.search(texto)
        paquete = _paquete_del_router(ruta.name, prefijo.group(1) if prefijo else None, set(_RE_PAQUETE.findall(texto)), duenos)
        eps = _endpoints(texto)
        carpeta = RAIZ / "packages" / paquete
        usa_resultado = any("ResultadoMotor" in p.read_text(encoding="utf-8") for p in carpeta.rglob("*.py")
                            if "tests" not in p.parts)
        motores.append({
            "id": ruta.stem, "prefijo": prefijo.group(1), "paquete": paquete, "endpoints": eps,
            "pruebas_paquete": _contar_pruebas(carpeta / "tests"),
            "pruebas_router": _contar_pruebas_router(ruta.stem),
            "en_ci": paquete in en_matriz,
            "condicion_3": _condicion_3(eps, usa_resultado),
        })
    return motores


def _contar_pruebas_router(nombre: str) -> int:
    total = 0
    for candidato in PRUEBAS_API.glob(f"test_router_{nombre.replace('_api', '')}*.py"):
        total += len(re.findall(r"^\s*(?:async\s+)?def test_", candidato.read_text(encoding="utf-8"), re.M))
    return total


def cargar_atestaciones() -> Dict[str, dict]:
    if not ATESTACIONES.exists():
        return {}
    datos = json.loads(ATESTACIONES.read_text(encoding="utf-8"))
    return datos.get("motores", {})


def validar_atestaciones(motores: List[dict], atest: Dict[str, dict]) -> List[str]:
    """Inconsistencias entre lo atestado y lo que el código permite afirmar."""
    problemas = []
    conocidos = {m["id"] for m in motores}
    for mid, a in atest.items():
        if mid not in conocidos:
            problemas.append(f"{mid}: atestado pero no existe un router de motor con ese nombre")
            continue
        for c in CONDICIONES:
            e = a.get(c)
            if e is None:
                continue
            if type(e.get("valor")) is not bool:              # 1 y 0 son iguales a True y False en Python (#613)
                problemas.append(f"{mid}.{c}: «valor» debe ser true o false")
            elif e.get("estado") not in (None, "pendiente") or (e.get("estado") and e["valor"] is True):
                problemas.append(f"{mid}.{c}: «estado» solo admite «pendiente», y con «valor» false")
            elif e["valor"] is True and not e.get("evidencia"):
                problemas.append(f"{mid}.{c}: un «sí» exige evidencia (archivo, commit o issue)")
        c4 = a.get("condicion_4")
        if c4 and c4.get("valor") is True and not (c4.get("revision") and c4.get("fecha")):
            problemas.append(f"{mid}.condicion_4: un «sí» exige la versión desplegada (digest de la imagen en Lambda) y la fecha de la llamada real")
    return problemas


def _celda(a: Optional[dict], c: str) -> str:
    e = (a or {}).get(c)
    if e is None:
        return "?"
    return "sí" if e["valor"] else ("pendiente" if e.get("estado") == "pendiente" else "no")


def renderizar(motores: List[dict], atest: Dict[str, dict]) -> str:
    filas, completos = [], []
    for m in motores:
        a = atest.get(m["id"], {})
        c = [_celda(a, "condicion_1"), _celda(a, "condicion_2"), {True: "sí", False: "no", None: "?"}[m["condicion_3"]], _celda(a, "condicion_4")]
        if all(x == "sí" for x in c):
            completos.append(m["id"])
        eps = ", ".join(f"{e['metodo']} {m['prefijo']}{e['ruta']}" for e in m["endpoints"]) or "—"
        filas.append(f"| `{m['id']}` | `{m['paquete']}` | {c[0]} | {c[1]} | {c[2]} | {c[3]} | "
                     f"{m['pruebas_paquete']} / {m['pruebas_router']} | {'sí' if m['en_ci'] else 'no'} | {eps} |")
    detalle = []
    for m in motores:
        a = atest.get(m["id"], {})
        notas = [f"- {c.replace('_', ' ')}: {a[c].get('evidencia', 'sin evidencia')}"
                 + (f" (revisión {a[c]['revision']}, {a[c]['fecha']})" if a[c].get("revision") else "")
                 for c in CONDICIONES if a.get(c) is not None]
        if m["endpoints"]:
            faltan = [f"{e['metodo']} {m['prefijo']}{e['ruta']}" for e in m["endpoints"] if not (e["limite"] and e["falla_422"])]
            if faltan:
                notas.append("- condición 3: sin límite de tasa o sin 422 explícito (o sin poder demostrarlo) en " + ", ".join(faltan))
        if notas:
            detalle.append(f"### `{m['id']}`\n" + "\n".join(notas))
    return "\n".join([
        "# Registro de motores medidos a producción",
        "",
        "Generado por `scripts/inventario/registro_motores.py`; no editar a mano. Criterio: sección «Criterio de motor «medido a "
        "producción»» de [REGLAS_MOTORES_DE_CALCULO.md](REGLAS_MOTORES_DE_CALCULO.md).",
        "",
        "1. Pruebas rojo→verde contra referencia independiente · 2. Revisión adversaria corregida · 3. Contrato, 422 y límite de tasa · "
        "4. Desplegado en producción (AWS Lambda) y verificado con llamada real.",
        "",
        "**Cómo se llenan las celdas.** La condición 3 se deduce del árbol del código de cada router: el límite de tasa debe "
        "decorar la función del endpoint y el 422 debe lanzarse en ella o en una función del mismo router que llama; comentarios y "
        "docstrings no cuentan, y la validación automática del esquema tampoco. No se ejecuta la ruta. Las condiciones 1, 2 y 4 no se pueden "
        "deducir: se atestiguan con evidencia en [registro_motores.json](registro_motores.json). «?» significa sin atestar, "
        "**no** que cumpla; «no» significa que se comprobó que no cumple; «pendiente», que falta comprobarlo en la versión vigente (#1180).",
        "",
        # #1092: el total sale del inventario; UMBRAL_DAG es el mínimo para conectar el DAG, no el universo auditado
        f"**Estado: {len(completos)} de {len(motores)} motores inventariados cumplen las cuatro condiciones.** "
        f"Para conectar el DAG de `packages/dag-proyecto` se requieren {UMBRAL_DAG}: "
        f"{'umbral alcanzado, el DAG puede conectarse' if len(completos) >= UMBRAL_DAG else f'faltan {UMBRAL_DAG - len(completos)}, el DAG sigue sin conectarse'}.",
        "",
        "| Motor (router) | Paquete | 1 | 2 | 3 | 4 | Pruebas paquete / router | CI | Endpoints |",
        "|---|---|---|---|---|---|---|---|---|",
        *filas,
        "",
        "El conteo de pruebas son funciones `test_*`; una prueba parametrizada cuenta una vez.",
        "",
        "## Evidencia atestada",
        "",
        "\n\n".join(detalle) if detalle else "Ninguna condición atestada todavía.",
        "",
    ])


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--verificar", action="store_true", help="no escribe; falla si el documento está desactualizado")
    args = ap.parse_args(argv)
    motores, atest = descubrir(), cargar_atestaciones()
    problemas = validar_atestaciones(motores, atest)
    if problemas:
        print("Atestaciones inconsistentes:\n  " + "\n  ".join(problemas), file=sys.stderr)
        return 2
    texto = renderizar(motores, atest)
    if args.verificar:
        if not SALIDA.exists() or SALIDA.read_text(encoding="utf-8") != texto:
            print("docs/REGISTRO_MOTORES.md está desactualizado: ejecute scripts/inventario/registro_motores.py", file=sys.stderr)
            return 1
        return 0
    SALIDA.write_text(texto, encoding="utf-8", newline="\n")
    print(f"{SALIDA.relative_to(RAIZ)} escrito: {len(motores)} routers de motor")
    return 0


if __name__ == "__main__":
    sys.exit(main())
