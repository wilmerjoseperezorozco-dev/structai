"""
Carga masiva del histórico real de emergencias reportadas a la UNGRD
(2019-2024, datos.gov.co) -- ver issue #21 del repo structai y
infra/supabase/migrations/20260824130000_crear_tabla_ungrd_emergencias.sql
para el detalle completo de la investigación.

Dos datasets con esquema DISTINTO para el detalle de ayuda logística
(materiales, kits, subsidios) pero 20 campos de impacto en COMÚN --
se normaliza solo a esos campos comunes, no se intenta reconciliar el
detalle de ayuda entre ambos (sería inventar equivalencias que la fuente
no garantiza).

Recarga completa por fuente, SIN dejar nunca la fuente vacía o parcial (#1016). Antes se borraba la fuente y después
se descargaba: un fallo de red, de parseo o de inserción a mitad dejaba la tabla incompleta. Ahora:

  1. Descarga y normaliza la fuente COMPLETA en memoria (~42.000 filas). Compara el total con el conteo que reporta
     datos.gov.co. Si algo falla aquí, la tabla no se tocó.
  2. Si la carga nueva tiene menos del 90 % de las filas activas, se detiene (use --forzar para aceptarlo).
  3. Inserta las filas con una etiqueta temporal "<fuente> [carga <id>]" y verifica el conteo en la base.
  4. Intercambio: la carga activa pasa a "<fuente> [anterior <id>]" y la temporal pasa a "<fuente>" (dos UPDATE de
     una sola sentencia). Si el segundo falla, se revierte el primero.
  5. Solo entonces borra la carga anterior.
Si falla 3 o 4, la carga temporal se borra y la activa queda como estaba.

Límite: no es una transacción única. Entre 3 y 5 la tabla tiene filas con etiquetas temporales; las lecturas que
filtran por `fuente` no las ven, las que leen toda la tabla sí. No corra análisis durante la recarga.
Cada ejecución escribe un manifiesto en manifiestos/<id>.json (fuente, páginas, filas, sin DIVIPOLA, sha256).

Uso: python cargar_ungrd_emergencias.py [--forzar]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
TABLA = "ungrd_emergencias"
BASE_URL = "https://www.datos.gov.co/resource"
_TIMEOUT = 60.0
_PAGINA = 5000
_LOTE = 1000
CAIDA_MAXIMA = 0.10          # más del 10 % de filas menos que la carga activa → detener sin --forzar
DIR_MANIFIESTOS = Path(__file__).resolve().parent / "manifiestos"

# Fuentes: (etiqueta, resource_id, nombre del campo de código DIVIPOLA en
# ESE dataset -- difiere entre los dos, ver investigación en el issue #21)
_FUENTES = (
    ("UNGRD 2019-2022", "wwkg-r6te", "divipola"),
    ("UNGRD 2023-2024", "rgre-6ak4", "codificaci_n_segun_divipola"),
)

# Los 20 campos de impacto reales que SÍ son consistentes entre ambos
# datasets (verificado comparando columnas antes de escribir este loader).
_CAMPOS_COMUNES = (
    "fecha,departamento,municipio,evento,fallecidos,heridos,desaparecidos,"
    "personas,familias,viviendas_destruidas,viviendas_averiadas,"
    "vias_averiadas,puentes_vehiculares,puentes_peatonales,acueducto,"
    "alcantarillado,centros_de_salud,centros_educativos,"
    "centros_comunitarios,hectareas,otros_afectacion"
)
_ENTEROS = ("fallecidos", "heridos", "desaparecidos", "personas", "familias", "viviendas_destruidas",
            "viviendas_averiadas", "vias_averiadas", "puentes_vehiculares", "puentes_peatonales", "acueducto",
            "alcantarillado", "centros_de_salud", "centros_educativos", "centros_comunitarios")


class RecargaAbortada(RuntimeError):
    """La recarga se detuvo sin modificar la carga activa (o después de restaurarla)."""


def _parsear_int(valor) -> int | None:
    try:
        return int(float(valor))
    except (TypeError, ValueError):
        return None


def _parsear_float(valor) -> float | None:
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def normalizar(r: dict, resolver_divipola) -> dict:
    """Una fila de datos.gov.co a la forma de la tabla, sin la columna `fuente` (la pone la recarga)."""
    codigo_municipio = None
    codigo_crudo = r.get("divipola_codigo")
    if codigo_crudo and str(codigo_crudo).strip() not in ("0", ""):
        registro = resolver_divipola(codigo_crudo)
        if registro:
            codigo_municipio = registro["codigo_municipio"]
    fila = {"fecha": (r.get("fecha") or "")[:10] or None, "departamento": r.get("departamento"),
            "municipio": r.get("municipio"), "codigo_municipio": codigo_municipio, "evento": r.get("evento")}
    fila.update({k: _parsear_int(r.get(k)) for k in _ENTEROS})
    fila["hectareas"] = _parsear_float(r.get("hectareas"))
    fila["otros_afectacion"] = r.get("otros_afectacion")
    return fila


def descargar_fuente(client, resource_id: str, campo_divipola: str, resolver_divipola) -> tuple[list[dict], dict]:
    """Descarga y normaliza la fuente completa. No toca la base. Lanza RecargaAbortada si el total no cuadra."""
    esperado_resp = client.get(f"{BASE_URL}/{resource_id}.json", params={"$select": "count(*) as n"})
    esperado_resp.raise_for_status()
    esperado = int(esperado_resp.json()[0]["n"])
    filas, paginas, offset = [], 0, 0
    while True:
        resp = client.get(f"{BASE_URL}/{resource_id}.json", params={
            "$select": f"{_CAMPOS_COMUNES},{campo_divipola} as divipola_codigo",
            "$limit": _PAGINA, "$offset": offset, "$order": ":id"})          # orden estable entre páginas
        resp.raise_for_status()
        pagina = resp.json()
        if not isinstance(pagina, list):
            raise RecargaAbortada(f"{resource_id}: respuesta inesperada en offset {offset}")
        paginas += 1
        filas += [normalizar(r, resolver_divipola) for r in pagina]
        if len(pagina) < _PAGINA:
            break
        offset += _PAGINA
    if len(filas) != esperado:
        raise RecargaAbortada(f"{resource_id}: se recibieron {len(filas)} filas y la fuente reporta {esperado}")
    huella = hashlib.sha256(json.dumps(filas, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    manifiesto = {"resource_id": resource_id, "paginas": paginas, "filas_esperadas": esperado,
                  "filas_recibidas": len(filas), "sin_divipola": sum(f["codigo_municipio"] is None for f in filas),
                  "sha256_filas_normalizadas": huella}
    return filas, manifiesto


def _contar(sb, fuente: str) -> int:
    return sb.table(TABLA).select("*", count="exact", head=True).eq("fuente", fuente).execute().count or 0


def recargar_fuente(sb, etiqueta: str, filas: list[dict], id_carga: str, *, forzar: bool = False) -> dict:
    """Reemplaza las filas de `etiqueta` por `filas` sin dejar nunca la fuente vacía o parcial (#1016)."""
    if not filas:
        raise RecargaAbortada(f"{etiqueta}: la carga nueva no tiene filas; la activa se conserva")
    activas = _contar(sb, etiqueta)
    if activas and len(filas) < (1 - CAIDA_MAXIMA) * activas and not forzar:
        raise RecargaAbortada(f"{etiqueta}: la carga nueva tiene {len(filas)} filas y la activa {activas} "
                              f"(caída > {CAIDA_MAXIMA:.0%}). Revise la fuente o use --forzar.")
    temporal = f"{etiqueta} [carga {id_carga}]"
    anterior = f"{etiqueta} [anterior {id_carga}]"

    def _limpiar_temporal():
        sb.table(TABLA).delete().eq("fuente", temporal).execute()

    try:
        for i in range(0, len(filas), _LOTE):
            sb.table(TABLA).insert([{**f, "fuente": temporal} for f in filas[i:i + _LOTE]]).execute()
        en_base = _contar(sb, temporal)
        if en_base != len(filas):
            raise RecargaAbortada(f"{etiqueta}: la base tiene {en_base} filas temporales y se insertaron {len(filas)}")
    except Exception:
        _limpiar_temporal()
        raise

    sb.table(TABLA).update({"fuente": anterior}).eq("fuente", etiqueta).execute()
    try:
        sb.table(TABLA).update({"fuente": etiqueta}).eq("fuente", temporal).execute()
    except Exception:
        sb.table(TABLA).update({"fuente": etiqueta}).eq("fuente", anterior).execute()      # restaurar la activa
        _limpiar_temporal()
        raise
    sb.table(TABLA).delete().eq("fuente", anterior).execute()
    return {"fuente": etiqueta, "filas_anteriores": activas, "filas_nuevas": len(filas)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--forzar", action="store_true", help=f"aceptar una caída de filas mayor al {CAIDA_MAXIMA:.0%}")
    a = ap.parse_args()

    import httpx
    from dotenv import load_dotenv
    load_dotenv(PROJECT_ROOT / "apps" / "api" / ".env")
    sys.path.insert(0, str(PROJECT_ROOT / "packages" / "construdata"))
    import divipola
    from supabase import create_client

    sb = create_client(os.environ["SUPABASE_URL"], os.environ.get("SUPABASE_SERVICE_KEY")
                       or os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or os.environ["SUPABASE_KEY"])
    id_carga = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    manifiesto = {"id_carga": id_carga, "fuentes": []}

    # 1. Descargar TODO antes de tocar la base: un fallo aquí no modifica nada.
    descargas = []
    with httpx.Client(timeout=_TIMEOUT) as client:
        for etiqueta, resource_id, campo in _FUENTES:
            print(f"Descargando {etiqueta} ({resource_id})...")
            filas, m = descargar_fuente(client, resource_id, campo, divipola.resolver_por_codigo)
            print(f"  {m['filas_recibidas']} filas en {m['paginas']} páginas (sin DIVIPOLA: {m['sin_divipola']})")
            descargas.append((etiqueta, filas, m))

    # 2. Reemplazo por fuente, conservando la activa ante cualquier fallo.
    for etiqueta, filas, m in descargas:
        r = recargar_fuente(sb, etiqueta, filas, id_carga, forzar=a.forzar)
        print(f"OK {etiqueta}: {r['filas_anteriores']} → {r['filas_nuevas']} filas")
        manifiesto["fuentes"].append({"fuente": etiqueta, **m, **r})

    DIR_MANIFIESTOS.mkdir(exist_ok=True)
    (DIR_MANIFIESTOS / f"{id_carga}.json").write_text(json.dumps(manifiesto, ensure_ascii=False, indent=1),
                                                      encoding="utf-8")
    print(f"\nManifiesto: {DIR_MANIFIESTOS / (id_carga + '.json')}")


if __name__ == "__main__":
    inicio = time.time()
    main()
    print(f"\nTiempo total: {time.time() - inicio:.0f}s")
