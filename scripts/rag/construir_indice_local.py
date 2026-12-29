"""Construye la instantánea del corpus RAG para la búsqueda híbrida en memoria (packages/structai/indice_local.py).

    python scripts/rag/construir_indice_local.py [--si-cambio] [--env apps/api/.env]

* UNA lectura de solo lectura por la API REST de Supabase: los 5 corpus (nsr10_chunks, ntc_chunks, motor_chunks,
  peru_e030_chunks, ecuador_nec_se_ds_chunks) con su embedding, más normas_registro para la vigencia.
* Escribe ``apps/api/datos_indice/indice_rag.npz`` + ``.manifiesto.json`` (sha256). La carpeta está en .gitignore (el
  texto de las normas no va a un repositorio público) pero NO en .dockerignore: viaja en la imagen y el
  arranque en frío de Lambda la lee del disco, sin egress de Supabase.
* ``--si-cambio``: pide a la base la huella de lo que forma el índice (texto, metadatos, embedding y normas_registro,
  #1061; función huella_indice_rag). Si es la del manifiesto no descarga nada; si solo cambió el analizador, rehace el
  índice léxico sin red. Sin la función o sin huella guardada, descarga las tablas y compara su hash. Lo usa
  infra/aws/desplegar.sh antes de construir la imagen. La huella barata (conteo + último created_at) no basta: las
  correcciones in situ (UPDATE por id) no cambian ni el conteo ni created_at.
* La clave se lee del .env y nunca se imprime.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from importlib.metadata import version
from pathlib import Path

import httpx
from dotenv import dotenv_values

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "packages" / "structai"))
from indice_local import CORPUS, IndiceLocal, construir_archivo  # noqa: E402

DESTINO = RAIZ / "apps" / "api" / "datos_indice" / "indice_rag.npz"

# corpus -> (tabla, columna norma, columna contenido, tiene motor, tiene norma_id)
TABLAS = {
    "nsr10": ("nsr10_chunks", "capitulo", "texto", False, True),
    "ntc": ("ntc_chunks", "norma", "contenido", False, True),
    "motor": ("motor_chunks", "norma_ref", "contenido", True, True),
    "peru": ("peru_e030_chunks", "capitulo", "texto", False, False),
    "ecuador": ("ecuador_nec_se_ds_chunks", "capitulo", "texto", False, False),
}
PAGINA = 500
# Sube si cambia qué entra en hash_datos: un manifiesto de otra versión nunca se da por al día (#1061)
VERSION_HUELLA = 2


def _cliente(archivo_env: Path) -> tuple[httpx.Client, str]:
    env = {**dotenv_values(archivo_env), **{k: v for k, v in os.environ.items() if k.startswith("SUPABASE_")}}
    url, clave = env.get("SUPABASE_URL"), env.get("SUPABASE_SERVICE_KEY")
    if not url or not clave:
        raise SystemExit(f"Faltan SUPABASE_URL / SUPABASE_SERVICE_KEY en {archivo_env}")
    return httpx.Client(headers={"apikey": clave, "Authorization": f"Bearer {clave}"}, timeout=180), url.rstrip("/")


def _conteo(cli, url, tabla) -> int:
    r = cli.get(f"{url}/rest/v1/{tabla}", params={"select": "id", "limit": "1"}, headers={"Prefer": "count=exact"})
    r.raise_for_status()
    return int(r.headers["content-range"].split("/")[-1])


def _ultimo(cli, url, tabla, col) -> str | None:
    r = cli.get(f"{url}/rest/v1/{tabla}", params={"select": col, "order": f"{col}.desc.nullslast", "limit": "1"})
    r.raise_for_status()
    d = r.json()
    return d[0][col] if d else None


def huella(cli, url) -> dict:
    h = {t: {"filas": _conteo(cli, url, t), "ultimo": _ultimo(cli, url, t, "created_at")} for t, *_ in TABLAS.values()}
    h["normas_registro"] = {"filas": _conteo(cli, url, "normas_registro"),
                            "ultimo": _ultimo(cli, url, "normas_registro", "updated_at")}
    return h


def huella_bd(cli, url) -> dict | None:
    """Huella del contenido calculada dentro de la base, sin descargarlo. None si la base no la da: se leen las tablas."""
    h = {}
    for t in [t for t, *_ in TABLAS.values()] + ["normas_registro"]:
        r = cli.post(f"{url}/rest/v1/rpc/huella_indice_rag", json={"p_tabla": t})
        d = r.json() if r.status_code == 200 else None
        if not (isinstance(d, dict) and d.get("md5")):
            print(f"  la base no dio la huella de {t} (HTTP {r.status_code}): se leen las tablas", flush=True)
            return None
        h[t] = d
    return h


def codigo() -> str:
    """Identifica el analizador léxico: con otro, los mismos datos dan otro índice."""
    fuente = (RAIZ / "packages" / "structai" / "indice_local.py").read_text(encoding="utf-8")
    return hashlib.sha256(f"{version('snowballstemmer')}\n{fuente}".encode("utf-8")).hexdigest()


def _manifiesto_util(destino: Path) -> dict:
    """El manifiesto, o {} si falta, es de otra versión o el archivo no es el suyo."""
    ruta = destino.with_suffix(".manifiesto.json")
    if not (destino.exists() and ruta.exists()):
        return {}
    m = json.loads(ruta.read_text(encoding="utf-8"))
    propio = hashlib.sha256(destino.read_bytes()).hexdigest() == m.get("sha256")
    return m if propio and m.get("version_huella") == VERSION_HUELLA else {}


def _leer(cli, url, tabla, columnas) -> list[dict]:
    filas, ini = [], 0
    while True:
        r = cli.get(f"{url}/rest/v1/{tabla}", params={"select": columnas, "order": "id.asc", "offset": str(ini),
                                                      "limit": str(PAGINA)})
        r.raise_for_status()
        p = r.json()
        if not p:                       # el servidor puede dar páginas más cortas que las pedidas (#1061)
            return filas
        filas += p
        ini += len(p)


def hash_datos(filas: list[dict], normas: dict) -> str:
    """sha256 de todo lo que forma el índice, independiente del orden de lectura: un UPDATE in situ, un cambio solo
    de embedding o un borrado con inserción compensatoria lo cambian (#1061)."""
    h = hashlib.sha256()
    for f in sorted(filas, key=lambda f: (f["corpus"], f["id"])):
        h.update(json.dumps(f, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        h.update(b"\n")
    h.update(json.dumps(normas, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    return h.hexdigest()


def construir(archivo_env: Path, destino: Path, si_cambio: bool) -> dict | None:
    cli, url = _cliente(archivo_env)
    previo = _manifiesto_util(destino) if si_cambio else {}
    hb = huella_bd(cli, url)
    if hb and previo.get("huella_bd") == hb:
        if previo.get("codigo") == codigo():
            print("Índice local al día según la huella de la base: no se descargó nada.")
            return None
        print("Los datos no cambiaron, el analizador sí: se rehace el índice léxico sin descargar.")
        return rehacer_sin_red(destino)
    h = huella(cli, url)
    filas = []
    for corpus, (tabla, c_norma, c_cont, con_motor, con_nid) in TABLAS.items():
        cols = ["id", c_norma, "seccion", c_cont, "embedding"] + (["motor"] if con_motor else []) + (["norma_id"] if con_nid else [])
        datos = _leer(cli, url, tabla, ",".join(cols))
        if len(datos) != h[tabla]["filas"]:
            raise SystemExit(f"{tabla}: se leyeron {len(datos)} filas y la base tiene {h[tabla]['filas']}")
        for d in datos:
            e = d.get("embedding")
            filas.append({"corpus": corpus, "id": str(d["id"]), "norma": d.get(c_norma), "seccion": d.get("seccion"),
                          "contenido": d.get(c_cont), "motor": d.get("motor"), "norma_id": d.get("norma_id"),
                          "embedding": json.loads(e) if isinstance(e, str) else e})
        print(f"  {tabla}: {len(datos):,} filas", flush=True)
    normas = {n["id"]: {k: n.get(k) for k in ("nombre_completo", "estado_vigencia", "derogada_por", "alcance_derogacion")}
              for n in _leer(cli, url, "normas_registro", "id,nombre_completo,estado_vigencia,derogada_por,alcance_derogacion")}
    if len(normas) != h["normas_registro"]["filas"]:
        raise SystemExit(f"normas_registro: se leyeron {len(normas)} filas y la base tiene {h['normas_registro']['filas']}")
    hd = hash_datos(filas, normas)
    # Solo se guarda si nada cambió mientras se leía: si no, la próxima vez se daría por bueno un índice a medias.
    extra = {"huella_supabase": h, "hash_datos": hd, "version_huella": VERSION_HUELLA, "codigo": codigo()}
    despues = huella_bd(cli, url) if hb else None
    if despues and despues != hb:
        raise SystemExit("La base cambió mientras se leía: no se guardó el índice y queda el anterior. Vuelva a ejecutarlo.")
    if despues:
        extra["huella_bd"] = hb
    if previo.get("hash_datos") == hd and previo.get("codigo") == extra["codigo"]:
        destino.with_suffix(".manifiesto.json").write_text(json.dumps({**previo, **extra}, indent=2, ensure_ascii=False),
                                                           encoding="utf-8")
        print(f"Índice local al día: mismo contenido que la instantánea (hash_datos {hd[:12]}).")
        return None
    man = construir_archivo(filas, normas, destino, extra)
    print(json.dumps({k: man[k] for k in ("filas_por_corpus", "lexemas", "bytes", "sha256", "hash_datos")}, indent=2,
                     ensure_ascii=False))
    return man


def rehacer_sin_red(destino: Path) -> dict:
    """Recalcula el índice léxico desde la instantánea existente (mismo texto y embeddings), sin tocar Supabase. Sirve
    cuando cambia el analizador de indice_local.py."""
    idx = IndiceLocal.cargar(destino)
    filas = [{"corpus": CORPUS[int(idx.corpus[i])], "id": idx.ids[i], "norma": idx.normas[i], "seccion": idx.secciones[i],
              "contenido": idx.contenidos[i], "motor": idx.motores[i], "norma_id": idx.norma_ids[i],
              "embedding": idx.emb[i] if idx.tiene_emb[i] else None} for i in range(idx.n)]
    # mismo contenido: se conservan la huella y el hash de datos (solo cambia el índice léxico derivado)
    man = construir_archivo(filas, idx.normas_registro, destino,
                            {k: idx.manifiesto[k] for k in ("huella_supabase", "hash_datos", "version_huella", "huella_bd")
                             if k in idx.manifiesto} | {"codigo": codigo()})
    print(json.dumps({k: man[k] for k in ("filas_por_corpus", "lexemas", "bytes", "sha256")}, indent=2, ensure_ascii=False))
    return man


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", type=Path, default=RAIZ / "apps" / "api" / ".env")
    ap.add_argument("--destino", type=Path, default=DESTINO)
    ap.add_argument("--si-cambio", action="store_true")
    ap.add_argument("--sin-red", action="store_true", help="rehace el índice léxico desde la instantánea existente")
    a = ap.parse_args()
    if a.sin_red:
        rehacer_sin_red(a.destino)
    else:
        construir(a.env, a.destino, a.si_cambio)


if __name__ == "__main__":
    main()
