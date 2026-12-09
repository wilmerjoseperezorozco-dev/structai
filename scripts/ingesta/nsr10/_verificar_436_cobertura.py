"""Actualiza el manifiesto #436 contra secciones realmente presentes en Supabase.

Uso: python _verificar_436_cobertura.py --env <apps/api/.env>
No almacena credenciales ni texto normativo en el repositorio.
"""
from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


MANIFIESTO = Path(__file__).resolve().parents[3] / "docs/evaluacion/nsr10_79_manifiesto_2026-12-08.json"
PADRES_ADICIONALES = {"K.4.3.9.4", "K.4.3.9.10"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", required=True, type=Path)
    args = ap.parse_args()
    if not args.env.is_file():
        raise ValueError("No existe el archivo .env autorizado")
    from dotenv import load_dotenv
    from supabase import create_client

    load_dotenv(args.env)
    sb = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    datos = json.loads(MANIFIESTO.read_text(encoding="utf-8"))
    numerales = [d["numeral"] for d in datos]
    vivos: dict[str, list[str]] = {}
    for i in range(0, len(numerales), 25):
        r = sb.table("nsr10_chunks").select("id,seccion").in_("seccion", numerales[i:i+25]).execute().data
        for fila in r:
            vivos.setdefault(fila["seccion"], []).append(fila["id"])
    corte = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for d in datos:
        ids = sorted(vivos.get(d["numeral"], []))
        d["cobertura_viva"] = "seccion_exacta_en_supabase" if ids else "sin_seccion_exacta_en_supabase"
        d["chunks_vivos"] = len(ids)
        if d["numeral"] in PADRES_ADICIONALES:
            d["estado"] = "rotulo_padre_sin_chunk_independiente"
        if ids:
            d["estado_operativo"] = "ingestado_verificado"
        elif d["estado"] == "rotulo_padre_sin_chunk_independiente":
            hijos = sb.table("nsr10_chunks").select("id", count="exact", head=True).like(
                "seccion", d["numeral"] + ".%"
            ).execute().count or 0
            d["chunks_hijos_vivos"] = hijos
            d["estado_operativo"] = "rotulo_padre_resuelto_por_hijos" if hijos else "rotulo_padre_sin_hijos"
        elif d["estado"] == "suprimido_decreto_945_2017":
            d["estado_operativo"] = "suprimido_no_ingestar"
        elif d["numeral"].startswith("K.4.3.9."):
            d["estado_operativo"] = "pendiente_cotejo_tabla_figura"
        else:
            d["estado_operativo"] = d["estado"]
        d["verificado_utc"] = corte
    MANIFIESTO.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"corte_utc": corte, "numerales_con_seccion": len(vivos),
                      "chunks": sum(map(len, vivos.values())),
                      "sin_seccion_por_estado": dict(Counter(d["estado_operativo"] for d in datos if not d["chunks_vivos"]))},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
