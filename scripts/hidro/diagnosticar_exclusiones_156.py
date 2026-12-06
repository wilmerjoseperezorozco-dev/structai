"""Separate exterior window contact from proximity to holes in the local relief."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
import rasterio
from scipy.ndimage import binary_dilation

from delinear_cuencas_156 import tile_inventory, window


def diagnose(tiles, masks, code, lat, lon, run):
    radius = run["radio_km"]
    dem, transform = window(tiles, lat, lon, radius)
    with rasterio.open(masks / f"{code}_r{radius}.tif") as file:
        col, row = ~transform * (file.transform.c, file.transform.f)
        if max(abs(col-round(col)), abs(row-round(row))) > 1e-6:
            raise ValueError(f"{code}: máscara desalineada")
        rr, cc = np.nonzero(file.read(1))
    rr, cc = rr + round(row), cc + round(col)
    if len(rr) != run["celdas"] or (rr.min() < 0 or cc.min() < 0 or
            rr.max() >= dem.shape[0] or cc.max() >= dem.shape[1]):
        raise ValueError(f"{code}: máscara incompatible con su DEM")
    outer = (rr < 4) | (cc < 4) | (rr >= dem.shape[0]-4) | (cc >= dem.shape[1]-4)
    holes = binary_dilation(~np.isfinite(dem), structure=np.ones((3, 3), bool),
                            iterations=4, border_value=0)[rr, cc]
    if np.count_nonzero(outer | holes) != run["celdas_cerca_borde_nodata"]:
        raise ValueError(f"{code}: el diagnóstico difiere del filtro original")
    return {"radio_km": radius, "celdas_cerca_borde_exterior": int(outer.sum()),
            "celdas_cerca_nodata_interno": int(holes.sum()), "area_km2": run["area_km2"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogo", type=Path, required=True)
    parser.add_argument("--teselas", type=Path, required=True)
    parser.add_argument("--piloto", type=Path, required=True)
    parser.add_argument("--mascaras", type=Path, required=True)
    parser.add_argument("--salida", type=Path, required=True)
    args = parser.parse_args()
    with args.catalogo.open(encoding="utf-8-sig", newline="") as file:
        catalogue = {r["codigo"]: r for r in csv.DictReader(file)}
    pilot = json.loads(args.piloto.read_text(encoding="utf-8"))
    tiles = tile_inventory(args.teselas)
    rows = []
    for row in pilot["resultados"]:
        if row["cobertura_interna_candidata"]:
            continue
        code = row["codigo"]
        cat = catalogue[code]
        windows = [diagnose(tiles, args.mascaras, code, float(cat["latitud"]),
                            float(cat["longitud"]), run) for run in row["ventanas"]]
        rows.append({"codigo": code, "area_hidrografica": row["area_hidrografica"],
                     "motivos_originales": row["motivos"], "ventanas": windows})
        print(code, windows, flush=True)
    args.salida.write_text(json.dumps(rows, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
