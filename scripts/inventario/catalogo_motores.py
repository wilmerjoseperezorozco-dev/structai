"""Genera la ficha de cada motor en packages/<motor>/README.md desde docs/motores.json y el código (F2, #357).

Qué sale de dónde:
  * docs/motores.json (escrito a mano): qué calcula, normas, rutas y límites conocidos, cada límite con su fuente.
  * El código, siempre recalculado: endpoints y si declaran su salida (docs/api/openapi.json), archivos y funciones de
    prueba del paquete, si el paquete usa el contrato uniforme (`contrato_motor`) y si está en el CI (ci.yml).
  * README.md de la raíz: la tabla del catálogo y las cifras de los badges (motores catalogados, pruebas de motores,
    hipótesis y reglas de abstención) se recalculan aquí, y --verificar falla si no coinciden (#1220, #1138).
  * docs/registro_motores.json: si el despliegue en producción (AWS Lambda) está atestado con evidencia. Sin atestar = «sin atestar».

La ficha va entre dos marcas en el README. Lo que esté fuera de las marcas (texto escrito a mano) no se toca; si el
README no existe, se crea solo con la ficha.

Uso:
    python scripts/inventario/catalogo_motores.py             # reescribe las fichas
    python scripts/inventario/catalogo_motores.py --verificar # falla si una ficha está desactualizada, si falta un
                                                              # motor en el catálogo, si una ruta no existe en la API o
                                                              # si una ruta de la API no tiene dueño declarado (#1330)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

RAIZ = Path(__file__).resolve().parents[2]
PAQUETES = RAIZ / "packages"
CATALOGO = RAIZ / "docs" / "motores.json"
OPENAPI = RAIZ / "docs" / "api" / "openapi.json"
REGISTRO = RAIZ / "docs" / "registro_motores.json"
CI = RAIZ / ".github" / "workflows" / "ci.yml"
INICIO = "<!-- ficha-catalogo:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->"
FIN = "<!-- ficha-catalogo:fin -->"
README_RAIZ = RAIZ / "README.md"
INICIO_RAIZ = "<!-- catalogo-motores:inicio (generado por scripts/inventario/catalogo_motores.py; no editar a mano) -->"
FIN_RAIZ = "<!-- catalogo-motores:fin -->"
WEB = RAIZ / "apps" / "web" / "src" / "data" / "motores.json"  # tarjetas de structai.online/motores (#359)
EXTRA = {"orquestador", "dag-proyecto"}  # no se llaman motor-* pero se catalogan como motores
METODOS = ("get", "post", "put", "patch", "delete")
_RE_TEST = re.compile(r"^\s*def (test_\w+)", re.M)
_RE_CONTRATO = re.compile(r"\bcontrato_motor\b")


def paquetes_motor() -> List[str]:
    return sorted(p.name for p in PAQUETES.iterdir()
                  if p.is_dir() and (p.name.startswith("motor-") or p.name in EXTRA))


def _ref(esquema: dict) -> str:
    if "$ref" in esquema:
        return esquema["$ref"].rsplit("/", 1)[-1]
    if esquema.get("type") == "array" and "$ref" in esquema.get("items", {}):
        return esquema["items"]["$ref"].rsplit("/", 1)[-1] + "[]"
    ad = esquema.get("additionalProperties")
    if esquema.get("type") == "object" and isinstance(ad, dict) and "$ref" in ad:
        return "Dict[str, " + ad["$ref"].rsplit("/", 1)[-1] + "]"
    # Unión de esquemas (misma regla que contrato_api.py): tipada solo si todas sus ramas lo están.
    nombres = [_ref(r) for r in esquema.get("anyOf") or esquema.get("oneOf") or []]
    if nombres and all(nombres):
        return " | ".join(nombres)
    return ""


def salida_200(op: dict) -> str:
    """Esquema de la respuesta 200: el $ref JSON si está tipado; si la respuesta es un archivo declarado (PDF, imagen,
    CSV…) y no JSON, «archivo <tipo>»; si no, "". La misma regla está en contrato_api.py (#356)."""
    contenido = op.get("responses", {}).get("200", {}).get("content", {})
    if "application/json" in contenido:
        return _ref(contenido["application/json"].get("schema", {}))
    binarios = [t for t in contenido if t != "application/json"]
    return f"archivo {binarios[0]}" if len(binarios) == 1 else ""


def endpoints_por_ruta(spec: dict, rutas: List[str]) -> List[Dict[str, str]]:
    out = []
    for ruta, ops in spec.get("paths", {}).items():
        if ruta.startswith("/v1/") or not any(ruta == r or ruta.startswith(r + "/") for r in rutas):
            continue
        for m in METODOS:
            op = ops.get(m)
            if op:
                cuerpo = op.get("requestBody", {}).get("content", {}).get("application/json", {})
                out.append({"metodo": m.upper(), "ruta": ruta, "salida": salida_200(op),
                            "entrada": _ref(cuerpo.get("schema", {})), "resumen": (op.get("summary") or "").strip()})
    return sorted(out, key=lambda e: (e["ruta"], e["metodo"]))


def problemas_de_propiedad(spec: dict, cat: List[dict], sin_motor: Dict[str, str]) -> List[str]:
    """Cada ruta de la API tiene exactamente un motor dueño o está en `rutas_sin_motor` con su motivo (#1330).

    `/v1/...` repite las mismas rutas: solo se exige que cada una tenga su gemela sin versión."""
    rutas = set(spec.get("paths", {}))
    errores = [f"{r}: alias /v1 sin su ruta base" for r in sorted(rutas) if r.startswith("/v1/") and r[3:] not in rutas]
    for r in sorted(r for r in rutas if not r.startswith("/v1/")):
        duenos = sorted({m["paquete"] for m in cat for p in m.get("rutas", []) if r == p or r.startswith(p + "/")})
        if r in sin_motor and duenos:
            errores.append(f"{r}: está en rutas_sin_motor y también es de {', '.join(duenos)}")
        elif len(duenos) > 1:
            errores.append(f"{r}: tiene varios dueños en docs/motores.json: {', '.join(duenos)}")
        elif not duenos and r not in sin_motor:
            errores.append(f"{r}: no tiene motor dueño; agréguela a «rutas» de su motor o a «rutas_sin_motor» con el motivo")
    errores += [f"{a}: está en rutas_apagadas de {m['paquete']} pero la API la publica; pásela a «rutas»"
                for m in cat for a in m.get("rutas_apagadas", []) if any(r == a or r.startswith(a + "/") for r in rutas)]
    errores += [f"{r}: está en rutas_sin_motor pero la API no la tiene" for r in sorted(set(sin_motor) - rutas)]
    return errores + [f"{r}: falta el motivo en rutas_sin_motor" for r, v in sin_motor.items() if not v.strip()]


def _archivos_py(paquete: str):
    return sorted(f for f in (PAQUETES / paquete).rglob("*.py") if "__pycache__" not in f.parts)


def pruebas(paquete: str) -> tuple:
    archivos = [f for f in _archivos_py(paquete) if f.name.startswith("test_")]
    return len(archivos), sum(len(set(_RE_TEST.findall(f.read_text(encoding="utf-8")))) for f in archivos)


def usa_contrato(paquete: str) -> bool:
    for f in _archivos_py(paquete):
        if "tests" in f.parts or f.name.startswith("test_"):
            continue
        if _RE_CONTRATO.search(f.read_text(encoding="utf-8")):
            return True
    return False


def en_ci(paquete: str) -> bool:
    m = re.search(r"paquete:\s*\[([^\]]+)\]", CI.read_text(encoding="utf-8"))
    return bool(m) and paquete in [x.strip() for x in m.group(1).split(",")]


def despliegue(paquete: str, registro: dict) -> str:
    clave = paquete[len("motor-"):] if paquete.startswith("motor-") else paquete
    clave = clave.replace("-", "_")
    for k in (clave, clave + "_api", paquete):
        c4 = registro.get("motores", {}).get(k, {}).get("condicion_4")
        if isinstance(c4, dict) and c4.get("valor") is True:
            return "sí, atestado en `docs/registro_motores.json`"
        if isinstance(c4, dict) and c4.get("valor") is False:
            # Tras una mudanza la atestación vieja pasa a «historial»: el motor sigue desplegado, falta la llamada real.
            return "pendiente de re-verificar (ver `docs/registro_motores.json`)" if c4.get("historial") else "no (comprobado)"
    return "sin atestar"


def _si_no(b: bool) -> str:
    return "sí" if b else "no"


def _celda(s: str) -> str:
    return s.replace("|", "\\|") if s else "—"


def _apagado(m: dict) -> bool:
    """Todas sus rutas están en `rutas_apagadas` de docs/motores.json. No se deduce del texto de un límite (#359, #1196)."""
    return bool(m.get("rutas_apagadas")) and not m["rutas"]


def ficha(m: dict, spec: dict, registro: dict) -> str:
    p = m["paquete"]
    eps = endpoints_por_ruta(spec, m["rutas"])
    tipados = sum(1 for e in eps if e["salida"])
    n_arch, n_func = pruebas(p)
    desp = despliegue(p, registro)
    if _apagado(m):
        estado = "apagado en producción"
    elif not eps:
        estado = "sin endpoint"
    elif desp.startswith("sí"):
        estado = "con endpoint, despliegue verificado"
    else:
        estado = "con endpoint, despliegue sin verificar"
    lin = [INICIO, "", f"## {m['nombre']}", "", m["que_calcula"], "",
           "| Ficha | |", "|---|---|",
           f"| Estado | **{estado}** |",
           f"| Normas y métodos | {'; '.join(m['normas'])} |",
           f"| Endpoints | {len(eps)} ({tipados} con salida declarada) |",
           f"| Contrato uniforme `ResultadoMotor` | {_si_no(usa_contrato(p))} |",
           f"| Pruebas del paquete | {n_func} funciones en {n_arch} archivos |",
           f"| En el CI (job `test-motores`) | {_si_no(en_ci(p))} |",
           f"| Despliegue en producción | {desp} |", ""]
    if eps:
        lin += ["### Endpoints", "", "| Método | Ruta | Entrada | Salida | Resumen |", "|---|---|---|---|---|"]
        lin += [f"| {e['metodo']} | `{e['ruta']}` | {_celda(e['entrada'])} | "
                f"{_celda(e['salida']) if e['salida'] else 'sin esquema'} | {_celda(e['resumen'])} |" for e in eps]
        lin += ["", "Todas las rutas existen también con el prefijo `/v1`. Contrato completo: "
                "[`docs/api/ENDPOINTS.md`](../../docs/api/ENDPOINTS.md).", ""]
    lin += ["### Límites conocidos", ""]
    lin += [f"- {x}" for x in m["limites"]] or ["- Ninguno documentado todavía en `docs/motores.json`. Que no haya "
                                                 "límites escritos no significa que no existan."]
    lin += ["", "### Cómo correr las pruebas", "", "```bash", f"cd packages/{p}", "pytest tests/ -q", "```", "",
            "Resultado de apoyo al diseño: orienta y no autoriza. La responsabilidad del diseño es del ingeniero "
            "(Ley 400 de 1997).", "", FIN]
    return "\n".join(lin)


def _estado(m: dict, eps: list, desp: str) -> str:
    if _apagado(m):
        return "apagado en producción"
    if not eps:
        return "sin endpoint"
    return "con endpoint" + (", despliegue verificado" if desp.startswith("sí") else "")


def catalogo_web(cat: List[dict], spec: dict, registro: dict) -> str:
    """Catálogo para las tarjetas de structai.online/motores (#359): mismos datos y mismo estado que el README.

    Solo hechos que salen del catálogo o del código. No hay cifras de uso ni de usuarios."""
    salida = []
    for m in cat:
        p = m["paquete"]
        eps = endpoints_por_ruta(spec, m["rutas"])
        desp = despliegue(p, registro)
        _, n_func = pruebas(p)
        salida.append({
            "paquete": p,
            "nombre": m["nombre"],
            "que_calcula": m["que_calcula"],
            "normas": m["normas"],
            "estado": _estado(m, eps, desp),
            "endpoints": len(eps),
            "endpoints_con_salida_declarada": sum(1 for e in eps if e["salida"]),
            "contrato_uniforme": usa_contrato(p),
            "pruebas": n_func,
            "despliegue_verificado": desp.startswith("sí"),
            "limites": [x.replace("`", "") for x in m["limites"]],
        })
    doc = {"_nota": "Generado por scripts/inventario/catalogo_motores.py desde docs/motores.json y el código; "
                    "no editar a mano.", "motores": salida}
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


def tabla_raiz(cat: List[dict], spec: dict, registro: dict) -> str:
    """Tabla del catálogo para el README de la raíz: un renglón por motor, enlazado a su ficha."""
    lin = [INICIO_RAIZ, "", "| Motor | Normas y métodos | Endpoints | Contrato `ResultadoMotor` | Pruebas | Estado |",
           "|---|---|---:|:---:|---:|---|"]
    con_contrato = 0
    for m in cat:
        p = m["paquete"]
        eps = endpoints_por_ruta(spec, m["rutas"])
        contrato = usa_contrato(p)
        con_contrato += contrato
        _, n_func = pruebas(p)
        lin.append(f"| [{m['nombre']}](packages/{p}/README.md) | {_celda('; '.join(m['normas']))} | {len(eps)} | "
                   f"{'sí' if contrato else 'no'} | {n_func} | {_estado(m, eps, despliegue(p, registro))} |")
    lin += ["", f"{len(cat)} motores; {con_contrato} entregan el contrato uniforme. Los límites conocidos de cada "
            "uno están en su ficha y en [`docs/motores.json`](docs/motores.json).", "", FIN_RAIZ]
    return "\n".join(lin)


HIPOTESIS = RAIZ / "docs" / "hipotesis" / "registro_hipotesis.json"
# Métricas del README de la raíz (#1220, #1138). Definiciones:
#  * motores catalogados = paquetes de docs/motores.json que existen en packages/ (incluye orquestador y dag-proyecto);
#  * pruebas de motores  = funciones test_* distintas por archivo en esos paquetes (la misma cuenta de las fichas).
#    La insignia va redondeada hacia abajo a la centena («3 700+»): con la cifra exacta, toda rama abierta chocaba en esa línea;
#  * hipótesis           = entradas de docs/hipotesis/registro_hipotesis.json; reglas = las que tienen «regla».
_METRICAS = (
    (re.compile(r"(badge/motores(?:%20catalogados)?-)\d+(-)"), "motores"),
    (re.compile(r"(badge/pruebas%20de%20motores-)[\d%20B]+(-)"), "pruebas_badge"),
    (re.compile(r"(badge/hip%C3%B3tesis%20registradas-)\d+(-)"), "hipotesis"),
    (re.compile(r"(registro central\]\(docs/hipotesis/REGISTRO_HIPOTESIS\.md\), que lleva )\d+( hipótesis)"), "hipotesis"),
    (re.compile(r"(\n- )\d+( confirmadas;)"), "confirmadas"),
    (re.compile(r"(\n- )\d+( no confirmadas;)"), "no_confirmadas"),
    (re.compile(r"(\n- )\d+( con evidencia en contra;)"), "en_contra"),
    (re.compile(r"(\n- las demás )[^\r\n]*(\.\r?\n)"), "resto"),
    (re.compile(r"(dejaron \*\*)\d+( reglas de abstención registradas\*\*)"), "reglas"),
)


# Los tres primeros veredictos van en su propia línea; los demás se nombran todos, para que las categorías sumen el total.
_RESTO = {"DESCRIPTIVA": "descriptivas", "NO_CONCLUYENTE": "no concluyentes", "NO_EVALUABLE": "no evaluables",
          "EXPLORATORIA": "exploratorias", "VALIDACION": "de validación"}


def resto_veredictos(hs: List[dict]) -> str:
    fuera = [h["veredicto"] for h in hs if h["veredicto"] not in ("CONFIRMADA", "NO_CONFIRMADA", "EN_CONTRA")]
    if sin_nombre := set(fuera) - set(_RESTO):
        raise SystemExit(f"README.md: veredictos sin nombre público: {sorted(sin_nombre)}")
    partes = sorted(((fuera.count(v), n) for v, n in _RESTO.items() if v in fuera), key=lambda t: (-t[0], t[1]))
    return f"{len(fuera)}: " + ", ".join(f"{c} {n}" for c, n in partes)


def metricas(cat: List[dict]) -> Dict[str, str]:
    n_pruebas = sum(pruebas(m["paquete"])[1] for m in cat)
    hs = json.loads(HIPOTESIS.read_text(encoding="utf-8"))["hipotesis"]
    return {"motores": str(len(cat)), "pruebas_badge": f"{n_pruebas // 100 * 100:,}".replace(",", "%20") + "%2B",
            "hipotesis": str(len(hs)),
            **{k: str(sum(1 for h in hs if h["veredicto"] == v)) for k, v in
               (("confirmadas", "CONFIRMADA"), ("no_confirmadas", "NO_CONFIRMADA"), ("en_contra", "EN_CONTRA"))},
            "resto": resto_veredictos(hs),
            "reglas": str(sum(1 for h in hs if h.get("regla")))}


def aplicar_metricas(texto: str, valores: Dict[str, str]) -> str:
    for patron, clave in _METRICAS:
        texto, n = patron.subn(lambda m, v=valores[clave]: m.group(1) + v + m.group(2), texto)
        if n != 1:
            raise SystemExit(f"README.md: la métrica «{clave}» aparece {n} veces con el patrón {patron.pattern!r}")
    return texto


def aplicar_raiz(texto: str, bloque: str) -> str:
    if INICIO_RAIZ not in texto or FIN_RAIZ not in texto:
        raise SystemExit("README.md no tiene las marcas del catálogo de motores")
    a, resto = texto.split(INICIO_RAIZ, 1)
    _, b = resto.split(FIN_RAIZ, 1)
    return a + bloque + b


def aplicar(texto_actual: Optional[str], paquete: str, bloque: str) -> str:
    if texto_actual is None:
        return f"# {paquete}\n\n{bloque}\n"
    if INICIO in texto_actual and FIN in texto_actual:
        a, resto = texto_actual.split(INICIO, 1)
        _, b = resto.split(FIN, 1)
        return a + bloque + b
    lineas = texto_actual.splitlines(keepends=True)
    if lineas and lineas[0].startswith("# "):  # la ficha va debajo del título escrito a mano
        return lineas[0] + "\n" + bloque + "\n\n" + "".join(lineas[1:]).lstrip("\n")
    return bloque + "\n\n" + texto_actual


def leer(ruta: Path) -> Optional[str]:
    if not ruta.exists():
        return None
    return ruta.read_text(encoding="utf-8").replace("\r\n", "\n")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--verificar", action="store_true")
    args = ap.parse_args(argv)
    catalogo = json.loads(CATALOGO.read_text(encoding="utf-8"))
    cat = catalogo["motores"]
    spec = json.loads(OPENAPI.read_text(encoding="utf-8"))
    registro = json.loads(REGISTRO.read_text(encoding="utf-8"))
    existentes = paquetes_motor()
    errores = problemas_de_propiedad(spec, cat, catalogo.get("rutas_sin_motor", {}))
    en_cat = [m["paquete"] for m in cat]
    for falta in sorted(set(existentes) - set(en_cat)):
        errores.append(f"{falta} existe en packages/ pero no está en docs/motores.json")
    for sobra in sorted(set(en_cat) - set(existentes)):
        errores.append(f"{sobra} está en docs/motores.json pero no existe en packages/")
    for m in cat:
        if m["paquete"] not in existentes:
            continue
        faltan = [c for c in ("nombre", "que_calcula", "normas", "rutas", "limites") if c not in m]
        if faltan:
            errores.append(f"{m['paquete']}: faltan {', '.join(faltan)} en docs/motores.json")
            continue
        rotas = [r for r in m["rutas"] if not endpoints_por_ruta(spec, [r])]
        if rotas:
            errores.append(f"{m['paquete']}: rutas que no existen en docs/api/openapi.json: {', '.join(rotas)}")
            continue
        ruta = PAQUETES / m["paquete"] / "README.md"
        actual = leer(ruta)
        nuevo = aplicar(actual, m["paquete"], ficha(m, spec, registro))
        if actual == nuevo:
            continue
        if args.verificar:
            errores.append(f"{ruta.relative_to(RAIZ)} está desactualizado: corre "
                           "`python scripts/inventario/catalogo_motores.py`")
        else:
            ruta.write_text(nuevo, encoding="utf-8", newline="\n")
            print(f"escrito {ruta.relative_to(RAIZ)}")
    raiz = leer(README_RAIZ)
    if raiz is not None and INICIO_RAIZ in raiz:
        vigentes = [m for m in cat if m["paquete"] in existentes]
        nueva = aplicar_metricas(aplicar_raiz(raiz, tabla_raiz(vigentes, spec, registro)), metricas(vigentes))
        if nueva != raiz:
            if args.verificar:
                errores.append("README.md: la tabla del catálogo o sus métricas (motores, pruebas, hipótesis, reglas) "
                               "están desactualizadas: corre "
                               "`python scripts/inventario/catalogo_motores.py`")
            else:
                README_RAIZ.write_text(nueva, encoding="utf-8", newline="\n")
                print("escrito README.md (catálogo de motores)")
    web = catalogo_web([m for m in cat if m["paquete"] in existentes], spec, registro)
    if leer(WEB) != web:
        if args.verificar:
            errores.append(f"{WEB.relative_to(RAIZ)} está desactualizado: corre "
                           "`python scripts/inventario/catalogo_motores.py`")
        else:
            WEB.write_text(web, encoding="utf-8", newline="\n")
            print(f"escrito {WEB.relative_to(RAIZ)}")
    for e in errores:
        print(f"ERROR: {e}", file=sys.stderr)
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
