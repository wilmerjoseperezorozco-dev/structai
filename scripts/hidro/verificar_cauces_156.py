"""Contraste de las siete salidas candidatas con cartografía independiente del IGAC."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import math
from pathlib import Path
import re
import tempfile
import unicodedata
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from shapely import make_valid
from shapely.affinity import affine_transform
from shapely.geometry import Point, shape

from delinear_cuencas_156 import METERS_PER_DEGREE, delineate, tile_inventory, window


IGAC = "https://mapas.igac.gov.co/server/rest/services/carto/carto25000colombia2017/MapServer"
SGC = "https://srvags.sgc.gov.co/arcprod/rest/services/Hosted/CartografiaBase/FeatureServer"
NETWORKS = {"igac": (IGAC, (21, 22, 31, 32)), "sgc": (SGC, (3, 5))}
RADII = (0, 500, 1500)
# Some double-bank features extend far outside the query envelope. ArcGIS
# returns the whole feature. This limit applies only to in-memory API reads.
MAX_BYTES = 2 * 1024 * 1024


def normalize(name):
    name = unicodedata.normalize("NFKD", name or "")
    name = "".join(c for c in name if not unicodedata.combining(c)).casefold()
    name = " ".join(re.findall(r"\w+", name))
    name = re.sub(r"^(rio|cano|quebrada)\s+", "", name)
    return "" if name in {"sin nombre", "no tiene", "no registra", "n a", "null"} else name


def project(geom, lon, lat):
    mx = METERS_PER_DEGREE * math.cos(math.radians(lat))
    my = METERS_PER_DEGREE
    return affine_transform(geom, (mx, 0, 0, my, -lon * mx, -lat * my))


def fetch_layer(endpoint, layer, lon, lat):
    dx, dy = .017 / math.cos(math.radians(lat)), .017
    params = {
        "f": "geojson", "where": "1=1", "outFields":
            "objectid,nombre_geografico" if endpoint == SGC else "OBJECTID,NOMBRE_GEOGRAFICO",
        "geometry": f"{lon-dx},{lat-dy},{lon+dx},{lat+dy}", "geometryType": "esriGeometryEnvelope",
        "inSR": 4326, "outSR": 4326, "spatialRel": "esriSpatialRelIntersects",
        "geometryPrecision": 6, "maxAllowableOffset": .00003, "returnGeometry": "true",
    }
    request = Request(f"{endpoint}/{layer}/query?{urlencode(params)}", headers={"Accept-Encoding": "identity"})
    with urlopen(request, timeout=22) as response:
        raw = response.read(MAX_BYTES)
    if len(raw) >= MAX_BYTES:
        raise ValueError(f"Capa {layer}: respuesta excede el límite")
    value = json.loads(raw)
    if value.get("type") != "FeatureCollection" or value.get("exceededTransferLimit") or (value.get("properties") or {}).get("exceededTransferLimit"):
        raise ValueError(f"Capa {layer}: respuesta no utilizable o truncada: {value.get('error', '')}")
    network = []
    for f in value["features"]:
        if not f.get("geometry"):
            raise ValueError(f"Capa {layer}: elemento sin geometría")
        attrs = {k.upper(): v for k, v in f["properties"].items()}
        label = str(attrs.get("NOMBRE_GEOGRAFICO") or "").strip()
        geom = make_valid(project(shape(f["geometry"]), lon, lat))
        if geom.is_empty:
            raise ValueError(f"Capa {layer}: elemento con geometría vacía")
        network.append((label, normalize(label), geom, layer, attrs.get("OBJECTID")))
    return network


def lookup(network, point):
    ordered = sorted((row[2].distance(point), i) for i, row in enumerate(network))
    if not ordered or ordered[0][0] > 150:
        return {"estado_red": "sin_geometria_a_150m"}, None
    distance, index = ordered[0]
    name, key, _, layer, oid = network[index]
    alternatives = [network[j][0] or "(sin nombre)" for d, j in ordered[1:]
                    if d - distance < 50 and network[j][1] != key]
    return {"estado_red": "nombre_ambiguo" if alternatives else ("identificado" if key else "sin_nombre"),
            "nombre_red": name, "distancia_red_m": round(distance, 1), "capa": layer,
            "objectid": oid, "alternativas": sorted(set(alternatives))}, index


def same_component(network, first, last):
    name = network[first][1]
    if not name or network[last][1] != name:
        return False
    unvisited = {i for i, row in enumerate(network) if row[1] == name} - {first}
    pending = [first]
    while pending:
        i = pending.pop()
        if i == last:
            return True
        neighbors = {j for j in unvisited if network[i][2].distance(network[j][2]) <= 50}
        unvisited -= neighbors
        pending.extend(neighbors)
    return False


def local_runs(stations, tiles):
    with tempfile.TemporaryDirectory(prefix="cauces156-") as tmp:
        for row in stations:
            lon, lat = float(row["longitud"]), float(row["latitud"])
            code = row["codigo"]
            dem = window(tiles, lat, lon, 80)
            runs = [delineate(tiles, lat, lon, code, 80, Path(tmp), None, radius, dem)
                    for radius in RADII]
            for radius, run in zip(RADII, runs):
                run["radio_ajuste_m"] = radius
            yield row, lon, lat, runs


def check_station(row, lon, lat, runs, futures):
    counts, errors, network = {}, {}, []
    for layer, future in futures.items():
        try:
            features = future.result()
        except (OSError, ValueError) as exc:
            errors[layer] = str(exc)
            continue
        counts[layer] = len(features)
        network.extend(features)
    selected = {}
    for run in runs:
        x, y = run.pop("_salida_lon", None), run.pop("_salida_lat", None)
        run.pop("salida_x", None)
        run.pop("salida_y", None)
        if x is not None:
            info, idx = lookup(network, project(Point(x, y), lon, lat))
            run.update(info)
            if idx is not None:
                selected[run["radio_ajuste_m"]] = idx
    a500, a1500 = runs[1].get("area_km2"), runs[2].get("area_km2")
    variation = abs(a500 - a1500) / a1500 if a500 is not None and a1500 else None
    linked = same_component(network, selected[500], selected[1500]) if {500, 1500} <= selected.keys() else None
    reasons = []
    if errors:
        reasons.append("consulta_red_incompleta")
    if any(run.get("estado_red") != "identificado" for run in runs):
        reasons.append("cauce_no_identificado_sin_ambiguedad_en_los_tres_radios")
    if any(run.get("nombre_red") and normalize(run["nombre_red"]) != normalize(row["corriente"]) for run in runs):
        reasons.append("nombre_red_distinto_al_ideam")
    if linked is not True:
        reasons.append("misma_componente_no_demostrada")
    if variation is None or variation >= .10:
        reasons.append("area_500_1500_no_cumple")
    if any(run.get("celdas_cerca_borde_nodata", 1) or run.get("area_km2", 0) < 5 for run in runs[1:]):
        reasons.append("borde_nodata_o_area_menor_en_500_1500")
    return {"codigo": row["codigo"], "corriente_ideam": row["corriente"],
            "variacion_relativa_area": variation, "misma_componente_500_1500": linked,
            "admitida_537": not reasons, "motivos": reasons, "capas_conteos": counts,
            "errores_consulta": errors, "radios": runs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogo", type=Path, required=True)
    parser.add_argument("--teselas", type=Path, required=True)
    parser.add_argument("--piloto", type=Path, required=True)
    parser.add_argument("--salida", type=Path, required=True)
    parser.add_argument("--red", choices=NETWORKS, default="igac")
    args = parser.parse_args()
    pilot = json.loads(args.piloto.read_text(encoding="utf-8"))
    codes = {row["codigo"] for row in pilot["resultados"] if row["cobertura_interna_candidata"]}
    with args.catalogo.open(encoding="utf-8-sig", newline="") as file:
        stations = [r for r in csv.DictReader(file) if r["codigo"] in codes]
    if len(stations) != 7 or {r["codigo"] for r in stations} != codes:
        raise ValueError("La selección no coincide con las siete candidatas registradas")
    results = []
    endpoint, layers = NETWORKS[args.red]
    with ThreadPoolExecutor(max_workers=8) as pool:
        queries = {r["codigo"]: {layer: pool.submit(fetch_layer, endpoint, layer,
                    float(r["longitud"]), float(r["latitud"])) for layer in layers} for r in stations}
        for row, lon, lat, runs in local_runs(stations, tile_inventory(args.teselas)):
            result = check_station(row, lon, lat, runs, queries[row["codigo"]])
            results.append(result)
            print(row["codigo"], result["motivos"], flush=True)
    args.salida.write_text(json.dumps({"red": endpoint, "capas": layers, "resultados": results},
                                     ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
