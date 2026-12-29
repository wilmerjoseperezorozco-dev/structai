"""Validate two Pacific candidates and extend four outlets fixed to the San Juan."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import math
from pathlib import Path
import tempfile

import numpy as np
from affine import Affine
from shapely.geometry import Point

from comparar_pacifico_156 import PACIFICO, native_mosaic, route
from delinear_cuencas_156 import METERS_PER_DEGREE, delineate, tile_inventory
from verificar_cauces_156 import SGC, check_station, fetch_layer, lookup, normalize, project


VALIDAR = {"0054027020", "0054027040"}
EXTENSION_NORTE = {"0054097010": 40}
RADIOS = (0, 500, 1500)


def reference(network, grid, row, col, lon, lat):
    x, y = grid * (col + .5, row + .5)
    match, _ = lookup(network, project(Point(x, y), lon, lat))
    return match


def recognized(match, expected):
    return match.get("estado_red") == "identificado" and normalize(match.get("nombre_red")) == expected


def candidates(network, grid, dims, lon, lat, expected, footprint=None):
    if footprint is None:
        col, row = ~grid * (lon, lat)
        radius_y = 1500 / (METERS_PER_DEGREE * abs(grid.e))
        radius_x = 1500 / (METERS_PER_DEGREE * grid.a * math.cos(math.radians(lat)))
        rows = range(math.floor(row-radius_y), math.ceil(row+radius_y)+1)
        cols = range(math.floor(col-radius_x), math.ceil(col+radius_x)+1)
    else:
        rows, cols = footprint
    height, width = dims
    return [r * width + c for r in rows for c in cols if 0 <= r < height and 0 <= c < width
            and recognized(reference(network, grid, r, c, lon, lat), expected)]


def model_outlet(network, grid, flow, lon, lat):
    if flow["status"] != "delineada":
        return {"estado_red": "sin_salida"}
    return reference(network, grid, flow["row"], flow["col"], lon, lat)


def coarse_from(native, transform):
    h, w = native.shape
    return native.reshape(h//3, 3, w//3, 3).mean(axis=(1, 3)), transform * Affine.scale(3)


def validate(station, lon, lat, tiles, network, futures, scratch):
    native, fine_grid, _ = native_mosaic(tiles, lat, lon)
    coarse, coarse_grid = coarse_from(native, fine_grid)
    base_runs = []
    for radius in RADIOS:
        result = delineate(tiles, lat, lon, station["codigo"], 80, scratch, None,
                           radius, (coarse, coarse_grid))
        result["radio_ajuste_m"] = radius
        base_runs.append(result)
    audit = check_station(station, lon, lat, base_runs, futures)
    initial, r3, _ = route(coarse, coarse_grid, lat, lon, scratch, 4)
    anchor = {"row": initial["row"]*3+1, "col": initial["col"]*3+1}
    new, r1, fixed = route(native, fine_grid, lat, lon, scratch, 12, anchor)
    labels = {"3s": model_outlet(network, coarse_grid, initial, lon, lat),
              "1s_libre": model_outlet(network, fine_grid, new, lon, lat),
              "1s_homologada": model_outlet(network, fine_grid, new["anchor"], lon, lat)}
    expected = normalize(station["corriente"])
    audit["salidas_resolucion"] = labels
    audit["areas_resolucion_km2"] = {"3s": r3.get("area_km2"), "1s_libre": r1.get("area_km2"),
                                    "1s_homologada": fixed.get("area_km2")}
    if any(not recognized(label, expected) for label in labels.values()):
        audit["motivos"].append("identificacion_inequivoca_falta_en_comparacion_1s_3s")
    audit["admitida_537"] = not audit["motivos"]
    return audit


def expansion(station, lon, lat, tiles, network, scratch):
    code, expected = station["codigo"], normalize(station["corriente"])
    east, north = 80, EXTENSION_NORTE.get(code, 0)
    result = {"codigo": code, "corriente_ideam": station["corriente"],
              "km_adicionales_este_norte": [east, north], "recuperable_geometricamente": False,
              "motivos": []}
    original, native_grid, _ = native_mosaic(tiles, lat, lon)
    base, base_grid = coarse_from(original, native_grid)
    del original
    allowed = candidates(network, base_grid, base.shape, lon, lat, expected)
    if not allowed:
        result["motivos"].append("sin_celda_3s_identificada_en_cauce_oficial")
        return result
    reference_flow, ref_area, _ = route(base, base_grid, lat, lon, scratch, 4, allowed_cells=allowed)
    del base
    if reference_flow["status"] != "delineada":
        result["motivos"].append("sin_salida_acumulada_en_cauce_oficial")
        return result
    # This location is frozen before reading or routing the expanded DEM.
    x, y = base_grid * (reference_flow["col"]+.5, reference_flow["row"]+.5)
    result["area_base_80km_km2"] = ref_area["area_km2"]
    result["red_salida_fijada"] = model_outlet(network, base_grid, reference_flow, lon, lat)
    native, fine_grid, used = native_mosaic(tiles, lat, lon, east, north)
    coarse, coarse_grid = coarse_from(native, fine_grid)
    result["teselas_locales"] = used
    result["dimensiones_rejilla_1s"] = list(native.shape)
    if not np.isfinite(native).all():
        result["motivos"].append("relieve_ampliado_incompleto")
        return result
    col3, row3 = ~coarse_grid * (x, y)
    col, row = math.floor(col3), math.floor(row3)
    pos = coarse_grid * (col+.5, row+.5)
    if max(abs(pos[0]-x), abs(pos[1]-y)) > 1e-8:
        raise ValueError("La salida fijada cambió de fase al ampliar")
    flow3, area3, _ = route(coarse, coarse_grid, lat, lon, scratch, 4,
                             allowed_cells=[row*coarse.shape[1]+col])
    footprint = (range(row*3, row*3+3), range(col*3, col*3+3))
    allowed = candidates(network, fine_grid, native.shape, lon, lat, expected, footprint)
    if not allowed:
        result["motivos"].append("sin_celda_nativa_homologada_en_cauce_oficial")
        result["r3"] = area3
        return result
    flow1, area1, _ = route(native, fine_grid, lat, lon, scratch, 12, allowed_cells=allowed)
    for key, grid, flow, area in (("r3", coarse_grid, flow3, area3),
                                   ("r1_homologada", fine_grid, flow1, area1)):
        result[key] = area
        result[key]["red"] = model_outlet(network, grid, flow, lon, lat)
        if not recognized(result[key]["red"], expected):
            result["motivos"].append(f"{key}_sin_confirmacion_cartografica")
        if area.get("celdas_franja_borde", 1) or area.get("celdas_franja_nodata", 1):
            result["motivos"].append(f"{key}_borde_o_nodata")
        if area.get("area_km2", 0) < 5:
            result["motivos"].append(f"{key}_area_menor_5_km2")
    if "area_km2" in area1 and "area_km2" in area3:
        delta = abs(area3["area_km2"] - area1["area_km2"]) / area1["area_km2"]
        result["variacion_relativa_area"] = delta
        if delta >= .10:
            result["motivos"].append("cambio_area_ge_10pct")
    result["recuperable_geometricamente"] = not result["motivos"]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogo", type=Path, required=True)
    parser.add_argument("--teselas", type=Path, required=True)
    parser.add_argument("--salida", type=Path, required=True)
    args = parser.parse_args()
    with args.catalogo.open(encoding="utf-8-sig", newline="") as file:
        stations = {r["codigo"]: r for r in csv.DictReader(file) if r["codigo"] in PACIFICO}
    if set(stations) != set(PACIFICO):
        raise ValueError("Los códigos no corresponden al prerregistro")
    tiles = tile_inventory(args.teselas)
    results = {"verificacion_cartografica": [], "ampliacion": []}
    with tempfile.TemporaryDirectory(prefix="pacificoampliado-") as folder, ThreadPoolExecutor(max_workers=8) as pool:
        futures = {code: {layer: pool.submit(fetch_layer, SGC, layer,
                        float(s["longitud"]), float(s["latitud"])) for layer in (3, 5)}
                   for code, s in stations.items()}
        for code in sorted(PACIFICO, key=lambda s: (s not in VALIDAR, s)):
            s = stations[code]
            lon, lat = float(s["longitud"]), float(s["latitud"])
            network, errors = [], {}
            for layer, future in futures[code].items():
                try:
                    network.extend(future.result())
                except (OSError, ValueError) as exc:
                    errors[layer] = str(exc)
            group = "verificacion_cartografica" if code in VALIDAR else "ampliacion"
            if errors:
                row = {"codigo": code, "motivos": ["consulta_red_incompleta"], "errores": errors}
            elif code in VALIDAR:
                row = validate(s, lon, lat, tiles, network, futures[code], Path(folder))
            else:
                row = expansion(s, lon, lat, tiles, network, Path(folder))
            results[group].append(row)
            args.salida.write_text(json.dumps(results, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
            print(code, row["motivos"], flush=True)


if __name__ == "__main__":
    main()
