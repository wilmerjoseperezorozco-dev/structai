"""Publish generalized polygons from the local r80 masks, keeping their coverage flags."""
import argparse
import json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import shapes
from shapely import make_valid, set_precision
from shapely.geometry import mapping, shape
from shapely.ops import unary_union


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("masks", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    features = []
    results = json.loads(args.results.read_text(encoding="utf-8"))
    for row in results["resultados"]:
        run = row["ventanas"][-1]
        if run["estado"] != "delineada":
            continue
        with rasterio.open(args.masks / f'{row["codigo"]}_r80.tif') as raster:
            matrix = raster.read(1)
            if np.count_nonzero(matrix) != run["celdas"] or raster.crs.to_epsg() != 4326:
                raise ValueError(f'Máscara incompatible para {row["codigo"]}')
            polygons = [make_valid(shape(geom)) for geom, _ in
                        shapes(matrix, mask=matrix > 0, transform=raster.transform)]
        geom = set_precision(unary_union(polygons).simplify(.001, preserve_topology=True), .001)
        if geom.is_empty or not geom.is_valid or geom.geom_type not in {"Polygon", "MultiPolygon"}:
            raise ValueError(f'Geometría generalizada inválida para {row["codigo"]}')
        features.append({"type": "Feature", "properties": {
            "codigo": row["codigo"], "area_hidrografica": row["area_hidrografica"],
            "area_modelada_km2": round(run["area_km2"], 3),
            "cobertura_interna_candidata": row["cobertura_interna_candidata"],
            "motivos": row["motivos"],
        }, "geometry": mapping(geom)})
    args.output.write_text(json.dumps({"type": "FeatureCollection", "features": features,
        "attribution": "produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved",
    }, ensure_ascii=False, separators=(",", ":"))+"\n", encoding="utf-8")
    print(f"{len(features)} polígonos verificados y exportados")


if __name__ == "__main__":
    main()
