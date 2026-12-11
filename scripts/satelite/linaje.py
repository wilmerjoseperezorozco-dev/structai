"""Linaje de los insumos de V1 (#1018): qué corte de OSM, qué DEM y qué polígonos produjeron cada artefacto.

Solo biblioteca estándar, para que el análisis pueda verificar el manifiesto sin cargar la tubería geoespacial.
El manifiesto no conserva los datos de OSM (licencia ODbL): guarda el hash SHA-256 del JSON bruto de Overpass, que
basta para comprobar que una caché local es la misma que produjo el resultado.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import subprocess
from pathlib import Path

CAMPOS_DEPTO = ("osm_vias", "osm_lugares", "dem", "poligonos")


def sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def registrar_consulta(ruta_cache: Path, consulta: str, endpoint: str) -> None:
    """Junto a cada respuesta bruta de Overpass guarda la consulta exacta y la hora (UTC) en que se hizo."""
    ruta_cache.with_suffix(".consulta.json").write_text(json.dumps({
        "consulta": consulta, "endpoint": endpoint,
        "hora_consulta_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    }, ensure_ascii=False), encoding="utf-8")


def insumo_overpass(ruta_cache: Path) -> dict:
    datos = json.loads(ruta_cache.read_text(encoding="utf-8"))
    lado = ruta_cache.with_suffix(".consulta.json")
    meta = json.loads(lado.read_text(encoding="utf-8")) if lado.exists() else {}
    return {
        "archivo": ruta_cache.name,
        "sha256": sha256(ruta_cache),
        "timestamp_osm_base": (datos.get("osm3s") or {}).get("timestamp_osm_base"),
        "consulta": meta.get("consulta"),
        "endpoint": meta.get("endpoint"),
        # None = caché anterior a #1018: la hora de la consulta no quedó registrada.
        "hora_consulta_utc": meta.get("hora_consulta_utc"),
        "n_elementos": len(datos.get("elements", [])),
    }


def insumo_archivo(ruta: Path, **extra) -> dict:
    return {"archivo": ruta.name, "sha256": sha256(ruta), **extra}


def version_tuberia(raiz: Path) -> dict:
    def git(*args):
        try:
            return subprocess.run(["git", "-C", str(raiz), *args], capture_output=True, text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return None
    estado = git("status", "--porcelain", "--", "scripts/satelite")
    return {"commit": git("rev-parse", "HEAD"), "cambios_sin_commit": None if estado is None else bool(estado)}


def faltantes(manifiesto: dict | None, deptos) -> list[str]:
    """Departamentos del artefacto sin linaje completo (sin manifiesto, sin un insumo o sin corte de OSM)."""
    por_depto = (manifiesto or {}).get("departamentos", {})
    malos = []
    for d in sorted(set(deptos)):
        m = por_depto.get(d)
        if (not m or any(k not in m for k in CAMPOS_DEPTO)
                or not all(m[k].get("timestamp_osm_base") for k in ("osm_vias", "osm_lugares"))):
            malos.append(d)
    return malos
