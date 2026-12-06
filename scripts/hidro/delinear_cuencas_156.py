"""Offline DEM coverage pilot for IDEAM stations (#156). Requires rasterio, NumPy, SciPy and Node.js."""
import argparse
import collections
from contextlib import ExitStack
import csv
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np
from rasterio import open as open_raster
from rasterio.enums import Resampling
from rasterio.merge import merge
from scipy.ndimage import binary_erosion


RESOLUTION = 1 / 1200
METERS_PER_DEGREE = 111195.0
RADII_KM = (40, 80)
TILE_NAME = re.compile(r"Copernicus_DSM_COG_10_([NS])(\d+)_00_([EW])(\d+)_00_DEM\.tif")


def tile_inventory(directory):
    tiles = {}
    for path in directory.glob("*.tif"):
        match = TILE_NAME.fullmatch(path.name)
        if match:
            ns, latitude, ew, longitude = match.groups()
            key = (int(latitude) * (1 if ns == "N" else -1),
                   int(longitude) * (1 if ew == "E" else -1))
            tiles[key] = path
    return tiles


def candidate_stations(catalogue, tiles):
    with catalogue.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            if row["revision_catalogo"] != "Campos disponibles":
                continue
            lat, lon = float(row["latitud"]), float(row["longitud"])
            home = {(i, j) for i in range(math.floor(lat - .015), math.floor(lat + .015) + 1)
                           for j in range(math.floor(lon - .015), math.floor(lon + .015) + 1)}
            if home <= tiles.keys():
                yield row, lat, lon


def window(tiles, lat, lon, radius):
    dx_deg = radius * 1000 / (METERS_PER_DEGREE * math.cos(math.radians(lat)))
    dy_deg = radius * 1000 / METERS_PER_DEGREE
    bounds = (lon - dx_deg, lat - dy_deg, lon + dx_deg, lat + dy_deg)
    left, bottom, right, top = bounds
    candidates = [path for (y, x), path in sorted(tiles.items())
                  if x < right and x + 1 > left and y < top and y + 1 > bottom]
    with ExitStack() as stack:
        sources = [stack.enter_context(open_raster(path)) for path in candidates]
        raster, transform = merge(sources, bounds=bounds, res=RESOLUTION,
                                  dtype="float32", nodata=np.nan,
                                  target_aligned_pixels=True, resampling=Resampling.average)
    z = raster[0]
    if transform.b != 0 or transform.d != 0:
        raise ValueError("Se esperaba una rejilla geográfica sin rotación")
    return z, transform


def delineate(tiles, lat, lon, code, radius, workspace, mask_dir, search_radius=1500,
              dem_window=None):
    dem, transform = dem_window if dem_window is not None else window(tiles, lat, lon, radius)
    width, height = dem.shape[1], dem.shape[0]
    col, row = ~transform * (lon, lat)
    dy = abs(transform.e) * METERS_PER_DEGREE
    dx = transform.a * METERS_PER_DEGREE * math.cos(math.radians(lat))
    config = workspace / "window.json"
    raster = workspace / "window.f32"
    mask_path = workspace / "mask.bin"
    config.write_text(json.dumps(dict(width=width, height=height, originRow=row-.5,
                                      originCol=col-.5, dy=dy, dx=dx,
                                      searchRadius=search_radius)), encoding="utf-8")
    np.asarray(dem, dtype="<f4").tofile(raster)
    kernel = Path(__file__).with_name("flujo_d8_156.cjs")
    result = subprocess.run(["node", str(kernel), str(config), str(raster), str(mask_path)],
                            check=True, capture_output=True, text=True)
    flow = json.loads(result.stdout)
    fields = {"radio_km": radius, "estado": flow["status"]}
    if flow["status"] != "delineada":
        return fields
    mask = np.fromfile(mask_path, dtype=np.uint8).reshape(dem.shape).astype(bool)
    rr, cc = mask.nonzero()
    # Integrate the area of geographic cells by latitude.
    latitudes = transform.f + (rr + .5) * transform.e
    cell_area_base = transform.a * abs(transform.e) * METERS_PER_DEGREE**2 / 1e6
    area = float(cell_area_base * np.cos(np.radians(latitudes)).sum())
    # Four cells of distance are required. Dilation includes diagonal contacts.
    interior = binary_erosion(np.isfinite(dem), structure=np.ones((3, 3), bool),
                              iterations=4, border_value=0)
    edge_near = int(np.count_nonzero(mask & ~interior))
    out_lon, out_lat = transform * (flow["col"] + .5, flow["row"] + .5)
    fields.update(area_km2=area, celdas=flow["count"], celdas_cerca_borde_nodata=edge_near,
                  distancia_ajuste_m=flow["distance"], elevacion_ajuste_m=flow["elevation"],
                  salida_x=round(out_lon / RESOLUTION), salida_y=round(out_lat / RESOLUTION),
                  _salida_lon=out_lon, _salida_lat=out_lat)
    if mask_dir:
        mask_dir.mkdir(parents=True, exist_ok=True)
        cropped = mask[rr.min():rr.max()+1, cc.min():cc.max()+1]
        origin = transform * (int(cc.min()), int(rr.min()))
        with open_raster(mask_dir / f"{code}_r{radius}.tif", "w", driver="GTiff",
                         height=cropped.shape[0], width=cropped.shape[1], count=1,
                         dtype="uint8", crs="EPSG:4326", nodata=0, compress="deflate",
                         transform=type(transform)(transform.a, 0, origin[0], 0, transform.e, origin[1])) as file:
            file.write(cropped.astype("uint8"), 1)
    return fields


def assess(small, large):
    if any(r["estado"] != "delineada" for r in (small, large)):
        return ["sin_salida_en_alguna_ventana"], None
    relative = abs(small["area_km2"] - large["area_km2"]) / large["area_km2"]
    reasons = []
    if any(r["celdas_cerca_borde_nodata"] for r in (small, large)):
        reasons.append("borde_o_nodata")
    if max(abs(small[key] - large[key]) for key in ("salida_x", "salida_y")) > 2:
        reasons.append("cambio_de_salida")
    if relative > .05:
        reasons.append("area_inestable")
    if min(small["area_km2"], large["area_km2"]) < 5:
        reasons.append("area_menor_5_km2")
    return reasons, relative


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogo", type=Path, required=True)
    parser.add_argument("--teselas", type=Path, required=True)
    parser.add_argument("--resultados", type=Path, required=True)
    parser.add_argument("--mascaras", type=Path)
    args = parser.parse_args()
    tiles = tile_inventory(args.teselas)
    stations = list(candidate_stations(args.catalogo, tiles))
    if len(stations) != 26 or len({s[0]["codigo"] for s in stations}) != 26:
        raise ValueError("El inventario no reproduce las 26 estaciones prerregistradas")
    rows = []
    areas = collections.defaultdict(collections.Counter)
    with tempfile.TemporaryDirectory(prefix="delineacion156-") as tmp:
        for station, lat, lon in stations:
            code, basin = station["codigo"], station["area_hidrografica"]
            runs = [delineate(tiles, lat, lon, code, radius, Path(tmp), args.mascaras)
                    for radius in RADII_KM]
            reasons, relative = assess(*runs)
            record = {"codigo": code, "area_hidrografica": basin,
                      "cobertura_interna_candidata": not reasons, "motivos": reasons,
                      "diferencia_relativa_area": relative, "ventanas": runs}
            # Excluir índices de ubicación derivados en la salida publicable.
            for run in runs:
                for key in ("salida_x", "salida_y", "_salida_lon", "_salida_lat"):
                    run.pop(key, None)
            rows.append(record)
            areas[basin]["total"] += 1
            areas[basin]["candidatas"] += not reasons
            print(f"{code} {basin}: {', '.join(reasons) or 'candidata'}", flush=True)
    result = {"resolucion_segundos_arco": 3, "teselas_locales": len(tiles),
              "estaciones": len(rows), "candidatas": sum(r["cobertura_interna_candidata"] for r in rows),
              "areas": {k: dict(v) for k, v in areas.items()}, "resultados": rows}
    args.resultados.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
