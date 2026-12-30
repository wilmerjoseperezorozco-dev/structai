"""Picos anuales del USGS por lotes (API OGC), guardados con el formato que lee eeuu_confiabilidad.py.

Reemplaza a `eeuu_confiabilidad.py bajar`, que pedía estación por estación y era muy lento. Mismos datos, otra puerta de entrada.
Uso: python eeuu_bajar_picos.py CARPETA_CAMELS_US
"""
import collections
import json
import sys
import time
import urllib.request
from pathlib import Path

import eeuu_confiabilidad as eu

URL = "https://api.waterdata.usgs.gov/ogcapi/v0/collections/peaks/items?f=json&skipGeometry=true&parameter_code=00060&limit=10000&properties=monitoring_location_id,value,time,water_year,qualifier&monitoring_location_id="


def codigo(calificadores):
    """Códigos del formato viejo que usa el filtro: 3 = rotura de presa, 6 = regulado o desviado."""
    t = " ".join(calificadores or []).upper().replace("_", "").replace(" ", "")
    return ",".join(["3"] * ("DAMFAIL" in t) + ["6"] * ("REGULATED" in t and "UNKNOWN" not in t))


def main(carpeta):
    ids = list(eu.leer_cuencas(carpeta)["id"])
    c, por, vistos = Path(carpeta) / "picos", collections.defaultdict(list), collections.Counter()
    c.mkdir(exist_ok=True)
    for i in range(0, len(ids), 40):
        lote = ids[i:i + 40]
        j = json.load(urllib.request.urlopen(URL + ",".join("USGS-" + x for x in lote), timeout=90))
        assert j["numberReturned"] < 10_000, "lote incompleto"
        for f in j["features"]:
            p = f["properties"]
            vistos.update(p["qualifier"] or ["ninguno"])
            por[p["monitoring_location_id"][5:]].append((p["time"] or f"{p['water_year']}-00-00", p["value"] or "", codigo(p["qualifier"])))
        time.sleep(1)
    for x in ids:
        filas = ["agency_cd\tsite_no\tpeak_dt\tpeak_va\tpeak_cd", "5s\t15s\t10d\t8s\t33s"] + [f"USGS\t{x}\t{a}\t{b}\t{q}" for a, b, q in sorted(por[x])]
        (c / f"{x}.rdb").write_text("\n".join(filas) + "\n", encoding="utf-8")
    print(len(ids), "estaciones;", sum(map(len, por.values())), "picos; sin datos:", sum(not por[x] for x in ids))
    print(dict(vistos))


if __name__ == "__main__":
    main(sys.argv[1])
