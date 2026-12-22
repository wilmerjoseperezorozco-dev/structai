"""Respaldo local de Supabase, solo lectura: cada tabla de `public` a JSONL comprimido, con conteos y SHA-256.

    python scripts/respaldo/respaldar_proyecto.py --env apps/api/.env --destino C:/ruta/fuera/del/repo
    python scripts/respaldo/respaldar_proyecto.py --verificar C:/ruta/fuera/del/repo/2026-12-22_ref

Incluye los usuarios de Auth sin su contraseña (la API de administración no la entrega): al restaurar, cada usuario la
restablece por correo. NO incluye el esquema (está en las migraciones del repo), los secretos ni la configuración de
Auth. Contiene datos personales: guardarlo fuera de git, y no compartirlo.
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import hashlib
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

PAGINA = 1000
_NUM = "\x00num:"                                    # marca los decimales para copiarlos tal como llegan
_NUM_JSON = re.compile(r'"\\u0000num:([^"]*)"')
RAIZ = Path(__file__).resolve().parents[2]


def tablas_y_claves(openapi: dict) -> dict[str, list[str]]:
    """Tablas (no vistas ni RPC) y su clave primaria, según el esquema que publica PostgREST."""
    salida = {}
    for nombre, d in openapi.get("definitions", {}).items():
        operaciones = openapi.get("paths", {}).get(f"/{nombre}", {})
        if "post" not in operaciones:
            continue
        salida[nombre] = [c for c, p in d.get("properties", {}).items() if "<pk/>" in (p.get("description") or "")]
    return salida


def filas(pedir, tabla: str, clave: list[str]):
    """Recorre la tabla en páginas. Con clave simple avanza por valor (no repite ni salta filas si alguien escribe a la vez)."""
    orden = ",".join(f"{c}.asc" for c in clave)
    ultimo, desde = None, 0
    while True:
        params = {"select": "*", "limit": str(PAGINA)}
        if orden:
            params["order"] = orden
        if len(clave) == 1:
            if ultimo is not None:
                params[clave[0]] = f"gt.{ultimo}"
        else:
            params["offset"] = str(desde)
        pagina = pedir(tabla, params)
        yield from pagina
        if not pagina:
            return
        desde += len(pagina)
        if len(clave) == 1:
            ultimo = str(pagina[-1][clave[0]]).removeprefix(_NUM)


def leer_exacto(texto: str):
    """json.loads sin pasar los decimales por binario: numeric puede traer más cifras que un float."""
    return json.loads(texto, parse_float=lambda s: _NUM + s)


def linea(fila) -> str:
    return _NUM_JSON.sub(r"\1", json.dumps(fila, ensure_ascii=False))


def escribir(ruta: Path, generador) -> dict:
    n = 0
    with gzip.open(ruta, "wt", encoding="utf-8", newline="\n") as f:
        for fila in generador:
            f.write(linea(fila) + "\n")
            n += 1
    return {"filas": n, "sha256": hashlib.sha256(ruta.read_bytes()).hexdigest(), "bytes": ruta.stat().st_size}


def verificar(carpeta: Path) -> list[str]:
    m = json.loads((carpeta / "manifiesto.json").read_text(encoding="utf-8"))
    errores = []
    for tabla, d in m["tablas"].items():
        ruta = carpeta / f"{tabla}.jsonl.gz"
        if not ruta.exists():
            errores.append(f"{tabla}: falta el archivo")
            continue
        if hashlib.sha256(ruta.read_bytes()).hexdigest() != d["sha256"]:
            errores.append(f"{tabla}: el archivo cambió desde el respaldo")
            continue
        with gzip.open(ruta, "rt", encoding="utf-8") as f:
            leidas = sum(1 for renglon in f if json.loads(renglon) is not None)
        if leidas != d["filas"]:
            errores.append(f"{tabla}: {leidas} filas legibles y el manifiesto dice {d['filas']}")
        if "filas_en_la_base" in d and d["filas"] != d["filas_en_la_base"]:
            errores.append(f"{tabla}: se copiaron {d['filas']} de {d['filas_en_la_base']} filas")
    return errores


def respaldar(env: Path, destino: Path) -> Path:
    import httpx
    from dotenv import dotenv_values

    conf = dotenv_values(env)
    url, llave = conf["SUPABASE_URL"].rstrip("/"), conf["SUPABASE_SERVICE_KEY"]
    destino = destino.resolve()
    if destino == RAIZ or RAIZ in destino.parents:
        raise SystemExit("El destino debe estar fuera del repositorio: el respaldo tiene datos personales.")
    carpeta = destino / f"{dt.date.today().isoformat()}_{urlparse(url).hostname.split('.')[0]}"
    carpeta.mkdir(parents=True, exist_ok=False)
    cab = {"apikey": llave, "Authorization": f"Bearer {llave}"}
    with httpx.Client(base_url=url, headers=cab, timeout=90, transport=httpx.HTTPTransport(retries=3)) as c:
        def pedir(tabla, params):
            r = c.get(f"/rest/v1/{tabla}", params=params)
            r.raise_for_status()
            return leer_exacto(r.text)

        def contar(tabla):
            r = c.head(f"/rest/v1/{tabla}", params={"select": "*"}, headers={"Prefer": "count=exact"})
            r.raise_for_status()
            return int(r.headers["content-range"].split("/")[1])

        def una(par):
            tabla, clave = par
            d = escribir(carpeta / f"{tabla}.jsonl.gz", filas(pedir, tabla, clave))
            d["filas_en_la_base"] = contar(tabla)
            return tabla, d

        r = c.get("/rest/v1/")
        r.raise_for_status()
        with ThreadPoolExecutor(3) as ej:
            tablas = dict(ej.map(una, sorted(tablas_y_claves(r.json()).items())))

        def usuarios():
            pagina = 1
            while True:
                r = c.get("/auth/v1/admin/users", params={"page": pagina, "per_page": 200})
                r.raise_for_status()
                lote = r.json()["users"]
                yield from lote
                if len(lote) < 200:
                    return
                pagina += 1
        tablas["_auth_usuarios"] = escribir(carpeta / "_auth_usuarios.jsonl.gz", usuarios())
    (carpeta / "manifiesto.json").write_text(json.dumps(
        {"proyecto": urlparse(url).hostname.split(".")[0], "fecha": dt.datetime.now(dt.timezone.utc).isoformat(),
         "tablas": tablas}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return carpeta


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--env", type=Path, default=RAIZ / "apps/api/.env")
    ap.add_argument("--destino", type=Path)
    ap.add_argument("--verificar", type=Path)
    a = ap.parse_args()
    if not (a.destino or a.verificar):
        ap.error("indique --destino o --verificar")
    carpeta = a.verificar or respaldar(a.env, a.destino)
    m = json.loads((carpeta / "manifiesto.json").read_text(encoding="utf-8"))["tablas"]
    errores = verificar(carpeta)
    print(f"{carpeta}: {len(m)} tablas, {sum(d['filas'] for d in m.values())} filas, "
          f"{sum(d['bytes'] for d in m.values()) / 1e6:.1f} MB")
    print("\n".join(errores) if errores else "Verificado: archivos legibles y conteos iguales a los de la base")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
