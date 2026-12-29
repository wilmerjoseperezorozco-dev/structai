"""
Guarda de robustez de TODOS los endpoints de cálculo (docs/PROTOCOLO_CALIDAD.md, regla R2 y R3).

No prueba que un cálculo sea correcto (eso lo hace cada motor contra su
referencia). Prueba lo que ninguna prueba unitaria ve porque nadie la
escribió: que ningún endpoint responda 500, se cuelgue o devuelva un valor
centinela («?», -1, "N/A") cuando la entrada es vacía, cero, negativa, justo en
el borde declarado o enorme. Lo encontró la primera corrida (2026-11-28):
  - /vias/topografia/cierre daba 500 con distancia negativa;
  - /geopot/laboratorio/suelos/uscs aceptaba 10¹² % de finos y devolvía «?».

Los cuerpos se generan desde el esquema OpenAPI de la app, así que un
endpoint nuevo queda cubierto sin escribir nada.

Nada sale a la red ni escribe: se apaga el cliente de Supabase de main.py
(registrar_apu_calculo sale temprano con _uso_sb = None) y se excluyen los
endpoints que llaman a un LLM, a Supabase o a servicios externos.
"""
from __future__ import annotations

import math
import os
import re
import sys
import threading
import time
from pathlib import Path

import pytest

API_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_DIR))
os.environ.setdefault("SUPABASE_JWT_SECRET", "test-secret-solo-para-pytest-no-es-real")

import main as main_module  # noqa: E402
from auth import AuthenticatedUser, get_current_user  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from rate_limit import limiter  # noqa: E402

# Endpoints que no son cálculo puro: LLM, RAG, Supabase, visión, administración,
# servicios externos. /v1/ es el mismo router con otro prefijo.
EXCLUIDOS = ("/ask", "/consultar", "/consultas", "/detect", "/admin", "/proyecto", "/sitio", "/pagos", "/voz", "/v1/")
MODOS = ("vacio", "cero", "negativo", "borde", "enorme")
LIMITE_SEGUNDOS = 20
CENTINELAS = re.compile(r'"(?:simbolo\w*|valor|resultado|clase|grupo\w*)"\s*:\s*(?:"\?"|"N/A"|-1\b)')
# En el modo «negativo» el -1 puede ser el eco del dato de entrada, no un centinela.
CENTINELAS_TEXTO = re.compile(r'"(?:simbolo\w*|valor|resultado|clase|grupo\w*)"\s*:\s*(?:"\?"|"N/A")')

# Trinquete (R3): campos numéricos de entrada sin ningún límite declarado. Solo
# puede bajar; si agregas un campo, ponle ge/gt/le/lt. Era 179 el 2026-11-28, antes de acotar porcentajes, USCS, AASHTO y cierre.
MAX_NUMERICOS_SIN_LIMITE = 56  # 2026-12-29: −6 con los límites de granulometría, cilindros, compactación y TPD geométrico
# Porcentajes que pueden pasar de 100 con razón física (no es un descuido).
PORCENTAJES_SIN_MAXIMO_JUSTIFICADOS = {
    "humedad_pct": "la humedad gravimétrica de arcillas y suelos orgánicos pasa de 100 %",
    "contenido_humedad_porcentaje": "ídem",
}


@pytest.fixture(scope="module")
def cliente():
    import jwt

    limiter.enabled = False
    sb_original = main_module._uso_sb
    main_module._uso_sb = None  # ninguna escritura a Supabase durante esta prueba
    app = main_module.app
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(id="u-robustez", email=None)
    token = jwt.encode({"sub": "00000000-0000-4000-8000-0000000000aa", "aud": "authenticated",
                        "exp": time.time() + 3600}, os.environ["SUPABASE_JWT_SECRET"], algorithm="HS256")
    try:
        yield TestClient(app, raise_server_exceptions=False, headers={"Authorization": f"Bearer {token}"})
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        main_module._uso_sb = sb_original
        limiter.enabled = True


def _spec():
    return main_module.app.openapi()


def _resolver(s, comp):
    while "$ref" in s:
        s = comp[s["$ref"].split("/")[-1]]
    if "allOf" in s and len(s["allOf"]) == 1:
        return _resolver(s["allOf"][0], comp)
    return s


def _generar(s, modo, comp, prof=0):
    s = _resolver(s, comp)
    if prof > 6:
        return None
    for k in ("anyOf", "oneOf"):
        if k in s:
            opciones = [o for o in s[k] if _resolver(o, comp).get("type") != "null"]
            return _generar(opciones[0], modo, comp, prof + 1) if opciones else None
    if "enum" in s:
        return s["enum"][0]
    if "const" in s:
        return s["const"]
    t = s.get("type")
    if t == "object" or "properties" in s:
        props = s.get("properties", {})
        return {k: _generar(props[k], modo, comp, prof + 1) for k in s.get("required", []) if k in props}
    if t == "array":
        prefijo = s.get("prefixItems")
        if prefijo:
            return [_generar(i, modo, comp, prof + 1) for i in prefijo]
        n = s.get("minItems", 0) if modo == "cero" else max(s.get("minItems", 0), 1)
        return [_generar(s.get("items", {}), modo, comp, prof + 1) for _ in range(n)]
    if t in ("number", "integer"):
        if modo == "cero":
            v = 0
        elif modo == "negativo":
            v = -1
        elif modo == "enorme":
            v = 1e12
        elif "exclusiveMinimum" in s:
            v = s["exclusiveMinimum"] + 1e-9
        elif "minimum" in s:
            v = s["minimum"]
        elif "exclusiveMaximum" in s:
            v = s["exclusiveMaximum"] - 1e-9
        elif "maximum" in s:
            v = s["maximum"]
        else:
            v = 1e-9
        if t == "integer":
            v = int(math.ceil(v)) if modo == "borde" else int(min(v, 10**9))
        return v
    if t == "boolean":
        return False
    if t == "string":
        return "" if modo == "cero" else "x"
    return None


def _casos():
    spec = _spec()
    comp = spec.get("components", {}).get("schemas", {})
    for path, ops in sorted(spec["paths"].items()):
        if "post" not in ops or path.startswith(EXCLUIDOS):
            continue
        esquema = (ops["post"].get("requestBody", {}).get("content", {})
                   .get("application/json", {}).get("schema"))
        if esquema:
            yield path, esquema, comp


CASOS = list(_casos())


def test_hay_endpoints_que_probar():
    assert len(CASOS) >= 80, f"solo {len(CASOS)} endpoints POST: ¿cambió el esquema o la lista de excluidos?"


@pytest.mark.parametrize("path,esquema,comp", CASOS, ids=[c[0] for c in CASOS])
def test_ningun_endpoint_da_500_se_cuelga_o_devuelve_centinela(cliente, path, esquema, comp):
    fallos = []
    for modo in MODOS:
        cuerpo = {} if modo == "vacio" else _generar(esquema, modo, comp)
        salida: list = []
        hilo = threading.Thread(target=lambda: salida.append(cliente.post(path, json=cuerpo)), daemon=True)
        t0 = time.time()
        hilo.start()
        hilo.join(LIMITE_SEGUNDOS)
        if not salida:
            fallos.append(f"{modo}: no respondió en {LIMITE_SEGUNDOS} s con {cuerpo}")
            break
        r = salida[0]
        if r.status_code >= 500:
            fallos.append(f"{modo}: {r.status_code} con {cuerpo} → {r.text[:200]}")
        elif r.status_code == 200 and (patron := CENTINELAS_TEXTO if modo == "negativo" else CENTINELAS).search(r.text):
            fallos.append(f"{modo}: 200 con un valor centinela ({patron.search(r.text).group(0)}) para {cuerpo}")
        elif time.time() - t0 > LIMITE_SEGUNDOS / 2:
            fallos.append(f"{modo}: tardó {time.time() - t0:.1f} s con {cuerpo}")
    assert not fallos, "\n".join(fallos)


def _campos_de_entrada():
    spec = _spec()
    comp = spec["components"]["schemas"]
    usados: set[str] = set()

    def recorrer(o):
        if isinstance(o, dict):
            if "$ref" in o:
                n = o["$ref"].split("/")[-1]
                if n not in usados:
                    usados.add(n)
                    recorrer(comp[n])
            for v in o.values():
                recorrer(v)
        elif isinstance(o, list):
            for v in o:
                recorrer(v)

    for ops in spec["paths"].values():
        for op in ops.values():
            recorrer(op.get("requestBody", {}))
    for nombre in sorted(usados):
        for campo, f in comp[nombre].get("properties", {}).items():
            tipos = [f] + f.get("anyOf", [])
            numericos = [t for t in tipos if t.get("type") in ("number", "integer")]
            if numericos:
                yield nombre, campo, numericos + [f]


def _tiene(tipos, *claves):
    return any(k in t for t in tipos for k in claves)


def test_trinquete_campos_numericos_sin_limite():
    sin_limite = [f"{n}.{c}" for n, c, t in _campos_de_entrada()
                  if not _tiene(t, "minimum", "exclusiveMinimum", "maximum", "exclusiveMaximum", "enum", "const")]  # un enum está acotado
    protocolo = (API_DIR.parents[1] / "docs" / "PROTOCOLO_CALIDAD.md").read_text(encoding="utf-8")
    assert protocolo.count(f"({MAX_NUMERICOS_SIN_LIMITE} y solo puede bajar") == 1, "PROTOCOLO_CALIDAD.md (R3) cita otra cifra"
    # Igualdad, no «≤»: la cifra del protocolo es siempre la medida (#920)
    assert len(sin_limite) == MAX_NUMERICOS_SIN_LIMITE, (
        f"{len(sin_limite)} campos numéricos de entrada sin límite; el trinquete y el protocolo dicen {MAX_NUMERICOS_SIN_LIMITE}. "
        "Si subió, declara ge/gt/le/lt en el campo nuevo; si bajó, baja el trinquete y la cifra de R3.")


def test_todo_porcentaje_tiene_maximo():
    faltan = [f"{n}.{c}" for n, c, t in _campos_de_entrada()
              if re.search(r"pct|porcent", c) and c not in PORCENTAJES_SIN_MAXIMO_JUSTIFICADOS
              and not _tiene(t, "maximum", "exclusiveMaximum")]
    assert not faltan, f"porcentajes sin máximo (le=100 o justificar en la lista): {faltan}"
