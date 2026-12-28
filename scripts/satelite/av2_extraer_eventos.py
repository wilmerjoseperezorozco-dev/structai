"""Teoría A-v2 (#631): extrae los eventos rápidos de la UNGRD tal como dice el prerregistro (solo lectura).

Pares municipio-día DISTINTOS con evento en {CRECIENTE SUBITA, AVENIDA TORRENCIAL}, 2019-01-01 a 2024-12-31.
La comparación del evento se hace en mayúsculas: la tabla trae 6 filas escritas «Creciente Subita» (misma categoría,
otra capitalización; ya estaba listada como variante en _datos_caribe.EVENTOS_INUNDACION). Se reporta cuántos pares
agrega esa normalización.

Uso (venv geo):  python -I scripts/satelite/av2_extraer_eventos.py RUTA/apps/api/.env
Salida: scripts/satelite/av2_eventos_rapidas.csv (+ SHA-256 impreso). Las credenciales no se imprimen.
"""
from __future__ import annotations

import csv
import hashlib
import sys
from pathlib import Path

from dotenv import dotenv_values
from supabase import create_client

AQUI = Path(__file__).resolve().parent
DESTINO = AQUI / "av2_eventos_rapidas.csv"
EVENTOS = {"CRECIENTE SUBITA", "AVENIDA TORRENCIAL"}


def main(ruta_env: str) -> None:
    env = dotenv_values(ruta_env)
    sb = create_client(env["SUPABASE_URL"], env.get("SUPABASE_SERVICE_KEY") or env["SUPABASE_KEY"])
    filas, ini = [], 0
    while True:
        pag = (sb.table("ungrd_emergencias").select("codigo_municipio,fecha,evento")
               .gte("fecha", "2019-01-01").lte("fecha", "2024-12-31").order("id")
               .range(ini, ini + 999).execute().data or [])
        filas.extend(pag)
        if len(pag) < 1000:
            break
        ini += 1000
    pares, pares_literal = set(), set()
    for f in filas:
        ev = (f["evento"] or "").strip()
        if ev.upper() in EVENTOS and f["codigo_municipio"] and f["fecha"]:
            par = (f["codigo_municipio"].zfill(5), f["fecha"][:10])
            pares.add(par)
            if ev in EVENTOS:
                pares_literal.add(par)
    with open(DESTINO, "w", encoding="utf-8", newline="\n") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["codigo_municipio", "fecha"])
        w.writerows(sorted(pares))
    sha = hashlib.sha256(DESTINO.read_bytes()).hexdigest()
    print(f"filas 2019-2024 leídas: {len(filas)}; pares municipio-día: {len(pares)} "
          f"(literal sin normalizar: {len(pares_literal)}; agrega la normalización: {len(pares - pares_literal)})")
    print(f"{DESTINO.name} SHA-256 {sha}")


if __name__ == "__main__":
    main(sys.argv[1])
