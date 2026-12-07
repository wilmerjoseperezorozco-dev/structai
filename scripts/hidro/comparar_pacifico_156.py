"""Compare D8 drainage at 1″ and 3″ on a common, natively stitched local DEM."""
import argparse
import csv
import json
import math
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import rasterio
from rasterio.transform import Affine
from rasterio.windows import Window
from scipy.ndimage import binary_dilation

from delinear_cuencas_156 import METERS_PER_DEGREE, tile_inventory, window


PACIFICO = (
    "0054017030", "0054027020", "0054027030", "0054027040", "0054057010", "0054097010",
)
ARC = 1 / 3600
RADIO_KM = 80


def lattice(lat, lon, extra_east_km=0, extra_north_km=0):
    dy = RADIO_KM * 1000 / METERS_PER_DEGREE
    dx = dy / math.cos(math.radians(lat))
    # The GLO-30 PixelIsPoint samples lie at whole arc seconds. The true
    # GDAL pixel edges lie half a sample outward. Keep the same phase.
    left = math.floor(((lon-dx)*3600 + .5) / 3) * 3 - .5
    extra_east = dx * extra_east_km / RADIO_KM
    extra_north = dy * extra_north_km / RADIO_KM
    right = math.ceil(((lon+dx+extra_east)*3600 + .5) / 3) * 3 - .5
    bottom = math.floor(((lat-dy)*3600 - .5) / 3) * 3 + .5
    top = math.ceil(((lat+dy+extra_north)*3600 - .5) / 3) * 3 + .5
    return Affine(ARC, 0, left*ARC, 0, -ARC, top*ARC), int(top-bottom), int(right-left)


def native_mosaic(tiles, lat, lon, extra_east_km=0, extra_north_km=0):
    grid, height, width = lattice(lat, lon, extra_east_km, extra_north_km)
    west, north = grid * (0, 0)
    east, south = grid * (width, height)
    dem = np.full((height, width), np.nan, dtype=np.float32)
    used = []
    step = .5 * ARC
    for (y, x), path in sorted(tiles.items()):
        if x-step >= east or x+1-step <= west or y+step >= north or y+1+step <= south:
            continue
        with rasterio.open(path) as src:
            dx, dy = ~grid * (src.transform.c, src.transform.f)
            ix, iy = round(dx), round(dy)
            if (src.crs.to_epsg() != 4326 or src.transform.b != 0 or src.transform.d != 0
                    or abs(src.transform.a - ARC) > 1e-10 or abs(src.transform.e + ARC) > 1e-10
                    or max(abs(dx-ix), abs(dy-iy)) > 1e-6):
                raise ValueError(f"Tesela fuera de la rejilla nativa: {path.name}")
            x0, y0 = max(0, ix), max(0, iy)
            x1, y1 = min(width, ix+src.width), min(height, iy+src.height)
            if x1 <= x0 or y1 <= y0:
                continue
            data = src.read(1, window=Window(x0-ix, y0-iy, x1-x0, y1-y0),
                            masked=True, out_dtype="float32").filled(np.nan)
            existing = dem[y0:y1, x0:x1]
            valid = np.isfinite(data)
            if np.any(np.isfinite(existing) & valid & (data != existing)):
                raise ValueError(f"Conflicto de elevación en el solape: {path.name}")
            existing[valid] = data[valid]
            used.append(path.name)
    return dem, grid, used


def summary(dem, transform, pixels, source, border_width):
    if source["status"] != "delineada":
        return {"estado": source["status"]}
    mask = np.memmap(pixels, mode="r", dtype=np.uint8, shape=dem.shape)
    row_count = mask.sum(axis=1)
    if int(row_count.sum()) != source["count"]:
        raise ValueError("Máscara incompatible con el área acumulada")
    latitudes = transform.f + (np.arange(dem.shape[0]) + .5) * transform.e
    cell_area = transform.a * abs(transform.e) * METERS_PER_DEGREE**2 / 1e6
    area = float(cell_area * (np.cos(np.radians(latitudes)) @ row_count))
    n = border_width
    edge = int(mask[:n, :].sum() + mask[-n:, :].sum()
               + mask[n:-n, :n].sum() + mask[n:-n, -n:].sum())
    holes = ~np.isfinite(dem)
    near_hole = int(mask[binary_dilation(holes, structure=np.ones((3, 3), bool),
                    iterations=n, border_value=0)].sum()) if holes.any() else 0
    return {"estado": source["status"], "area_km2": area, "celdas": source["count"],
            "ajuste_m": source["distance"], "celdas_franja_borde": edge,
            "celdas_franja_nodata": near_hole}


def route(dem, grid, lat, lon, scratch, border_width, anchor=None, allowed_cells=None):
    col, row = ~grid * (lon, lat)
    config = {"width": dem.shape[1], "height": dem.shape[0], "originRow": row-.5,
              "originCol": col-.5, "dy": -grid.e * METERS_PER_DEGREE,
              "dx": grid.a * METERS_PER_DEGREE * math.cos(math.radians(lat)), "anchor": anchor,
              "allowedCells": allowed_cells}
    model, raster, mask = (scratch / file for file in ("window.json", "window.f32", "mask.bin"))
    model.write_text(json.dumps(config), encoding="utf-8")
    np.asarray(dem, dtype="<f4").tofile(raster)
    kernel = Path(__file__).with_name("flujo_d8_156.cjs")
    run = subprocess.run(["node", str(kernel), str(model), str(raster), str(mask)],
                         capture_output=True, text=True)
    if run.returncode:
        raise RuntimeError(run.stderr)
    flows = json.loads(run.stdout)
    free = summary(dem, grid, mask, flows, border_width)
    fixed = (summary(dem, grid, mask.with_name(mask.name+".anchor"), flows["anchor"], border_width)
             if anchor else None)
    return flows, free, fixed


def compare(tiles, station, scratch):
    lat, lon = float(station["latitud"]), float(station["longitud"])
    old, _ = window(tiles, lat, lon, RADIO_KM)
    old_missing = ~np.isfinite(old)
    gaps_old = int(old_missing.sum())
    old_perimeter = int(old_missing[0].sum() + old_missing[-1].sum()
                        + old_missing[1:-1, 0].sum() + old_missing[1:-1, -1].sum())
    del old, old_missing
    native, fine_grid, used = native_mosaic(tiles, lat, lon)
    nh, nw = native.shape
    if nh % 3 or nw % 3:
        raise ValueError("La extensión del mosaico no admite agregación exacta")
    gaps_fine = int(np.count_nonzero(~np.isfinite(native)))
    coarse = native.reshape(nh//3, 3, nw//3, 3).mean(axis=(1, 3))
    gaps_coarse = int(np.count_nonzero(~np.isfinite(coarse)))
    coarse_grid = fine_grid * Affine.scale(3)
    reference, r3, _ = route(coarse, coarse_grid, lat, lon, scratch, 4)
    anchor = ({"row": reference["row"]*3+1, "col": reference["col"]*3+1}
              if reference["status"] == "delineada" else None)
    flows, r1, fixed = route(native, fine_grid, lat, lon, scratch, 12, anchor)
    differences, flags = {}, []
    if gaps_fine or gaps_coarse:
        flags.append("mosaico_con_nodata")
    for name, result in (("3s", r3), ("1s_libre", r1), ("1s_homologada", fixed)):
        if not result or result["estado"] != "delineada":
            flags.append(f"sin_salida_{name}")
            continue
        if result["celdas_franja_borde"]:
            flags.append(f"toca_borde_{name}")
        if result["celdas_franja_nodata"]:
            flags.append(f"toca_nodata_{name}")
        if result["area_km2"] < 5:
            flags.append(f"area_menor_5km2_{name}")
        if name != "3s" and "area_km2" in r3:
            delta = abs(r3["area_km2"] - result["area_km2"]) / result["area_km2"]
            differences[name] = delta
            if delta >= .10:
                flags.append(f"cambio_area_ge_10pct_{name}")
    if flows.get("linkM") is None:
        flags.append("tramo_no_homologado")
    return {"codigo": station["codigo"], "mosaico": {"teselas": used,
             "nodata_3s_previo": gaps_old, "nodata_3s_previo_en_perimetro": old_perimeter,
             "nodata_1s_reconstruido": gaps_fine,
             "nodata_3s_reconstruido": gaps_coarse, "dimensiones_1s": [nh, nw]},
            "r3": r3, "r1_libre": r1, "r1_homologada": fixed,
            "distancia_tramo_d8_m": flows.get("linkM"), "diferencia_relativa_area": differences,
            "recuperable_geometricamente": not flags, "motivos": flags}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogo", type=Path, required=True)
    parser.add_argument("--teselas", type=Path, required=True)
    parser.add_argument("--salida", type=Path, required=True)
    args = parser.parse_args()
    with args.catalogo.open(encoding="utf-8-sig", newline="") as file:
        stations = {r["codigo"]: r for r in csv.DictReader(file) if r["codigo"] in PACIFICO}
    if set(stations) != set(PACIFICO):
        raise ValueError("El catálogo no reproduce los seis códigos del Pacífico")
    rows = []
    tiles = tile_inventory(args.teselas)
    with tempfile.TemporaryDirectory(prefix="pacifico156-") as folder:
        for code in PACIFICO:
            row = compare(tiles, stations[code], Path(folder))
            rows.append(row)
            args.salida.write_text(json.dumps(rows, ensure_ascii=False, indent=2)+"\n",
                                   encoding="utf-8")
            print(code, row["tejido"]["nodata_3s_previo"], row["motivos"], flush=True)


if __name__ == "__main__":
    main()
