"""Inventario de microcuencas de arroyos de la franja costera del Atlántico a partir del DEM (épica de arroyos).

Descriptivo, sin hipótesis. Usa Copernicus DSM GLO-30 (teselas locales en dev/descargas/copernicus_dem) y pysheds:
relleno de depresiones, direcciones D8, acumulación, red de drenaje (área ≥ UMBRAL_KM2) y delimitación de la
cuenca de cada desembocadura (mar Caribe o ciénaga de Mallorquín, celdas con cota ≤ 0,5 m) con área ≥ AREA_MIN_KM2.

Por microcuenca: área, longitud del cauce principal, desnivel, pendiente media del terreno, pendiente del cauce
(85-10), tiempo de concentración de Kirpich y centroide redondeado a 0,01°.

Limitaciones: es un DSM (edificios y árboles elevan la superficie: en Barranquilla la red urbana no es fiable);
la costa a 30 m no resuelve canales ni alcantarillas; no hay nombres (hace falta cruzar con cartografía oficial
o OSM). Kirpich es un índice de respuesta, no un caudal.

Uso:
  python -I scripts/satelite/inventario_arroyos_atlantico.py --dem-dir C:/Users/wilme/dev/descargas/copernicus_dem
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
import rasterio
from rasterio.merge import merge
if not hasattr(np, "in1d"):                    # pysheds 0.3 usa np.in1d, retirado en NumPy 2.4
    np.in1d = np.isin
from pysheds.grid import Grid  # noqa: E402

AQUI = Path(__file__).resolve().parent
BBOX = (-75.35, 10.55, -74.75, 11.12)          # oeste, sur, este, norte: Bocas de Ceniza a Galerazamba
UMBRAL_KM2 = 0.5
AREA_MIN_KM2 = 2.0
COTA_MAR = 0.5


def cargar(dem_dir: Path):
    teselas = sorted(dem_dir.glob("Copernicus_DSM_COG_10_N1[01]_00_W07[56]_00_DEM.tif"))
    fuentes = [rasterio.open(t) for t in teselas]
    arr, tr = merge(fuentes, bounds=BBOX)
    oeste_cubierto = min(f.bounds.left for f in fuentes)
    return arr[0].astype("float64"), tr, [t.name for t in teselas], oeste_cubierto


def kirpich_min(L_m: float, S: float) -> float:
    return 0.0195 * L_m ** 0.77 * max(S, 1e-4) ** -0.385


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dem-dir", type=Path, required=True)
    ap.add_argument("--drenajes", type=Path, nargs="*", default=[],
                    help="GeoJSON de drenajes del IGAC (1:25.000) para nombrar las microcuencas")
    a = ap.parse_args()
    z, tr, teselas, oeste = cargar(a.dem_dir)
    nrow, ncol = z.shape
    lat0 = BBOX[1] + (BBOX[3] - BBOX[1]) / 2
    dx = abs(tr.a) * 111_320 * math.cos(math.radians(lat0))
    dy = abs(tr.e) * 110_574
    celda_km2 = dx * dy / 1e6
    mar = z <= COTA_MAR
    if oeste > BBOX[0]:                        # columnas sin DEM: fuera del análisis
        sin = int(round((oeste - BBOX[0]) / abs(tr.a)))
        mar[:, :sin] = False
        z[:, :sin] = np.nan

    zz = np.where(np.isnan(z), -9999.0, z)
    tmp = AQUI / "_cache" / "dem_arroyos_atlantico.tif"
    tmp.parent.mkdir(exist_ok=True)
    with rasterio.open(tmp, "w", driver="GTiff", height=nrow, width=ncol, count=1, dtype="float64",
                       crs="EPSG:4326", transform=tr, nodata=-9999.0) as w:
        w.write(zz, 1)
    grid = Grid.from_raster(str(tmp))
    dem = grid.read_raster(str(tmp))
    rell = grid.resolve_flats(grid.fill_depressions(grid.fill_pits(dem)))
    fdir = grid.flowdir(rell)
    acc = grid.accumulation(fdir)
    acc_km2 = np.asarray(acc) * celda_km2

    # desembocaduras: celda de tierra con acumulación ≥ AREA_MIN que drena a una celda de mar
    desp = {64: (-1, 0), 128: (-1, 1), 1: (0, 1), 2: (1, 1), 4: (1, 0), 8: (1, -1), 16: (0, -1), 32: (-1, -1)}
    fd = np.asarray(fdir)
    candidatas = np.argwhere((~mar) & (acc_km2 >= AREA_MIN_KM2) & ~np.isnan(z))
    salidas = []
    for i, j in candidatas:
        d = desp.get(int(fd[i, j]))
        if not d:
            continue
        ii, jj = i + d[0], j + d[1]
        if 0 <= ii < nrow and 0 <= jj < ncol and mar[ii, jj]:
            salidas.append((i, j))
    pend = np.degrees(np.arctan(np.hypot(*np.gradient(np.nan_to_num(z), dy, dx))))
    pend_pct = np.tan(np.radians(pend)) * 100
    nombres, rot = [], np.zeros(z.shape, "int32")     # drenajes con nombre rasterizados (índice + 1)
    if a.drenajes:
        from rasterio.features import rasterize
        formas = []
        for f in a.drenajes:
            for ft in json.loads(f.read_text(encoding="utf-8"))["features"]:
                n = (ft["properties"].get("NOMBRE_GEOGRAFICO") or "").strip()
                if n and n != "<Null>" and ft["geometry"]:
                    if n not in nombres:
                        nombres.append(n)
                    formas.append((ft["geometry"], nombres.index(n) + 1))
        rot = rasterize(formas, out_shape=z.shape, transform=tr, fill=0, all_touched=True, dtype="int32")
    cuencas, usado = [], np.zeros(z.shape, bool)
    for i, j in sorted(salidas, key=lambda p: -acc_km2[p]):
        if usado[i, j]:
            continue
        x, y = tr * (j + 0.5, i + 0.5)
        c = np.asarray(grid.catchment(x=x, y=y, fdir=fdir, xytype="coordinate")).astype(bool)
        c &= ~usado
        area = c.sum() * celda_km2
        if area < AREA_MIN_KM2:
            continue
        usado |= c
        dist = np.asarray(grid.distance_to_outlet(x=x, y=y, fdir=fdir, xytype="coordinate"))
        dist_m = np.where(c, dist, np.nan) * (dx + dy) / 2
        L = float(np.nanmax(dist_m))
        # pendiente media de la ruta de flujo más larga: (cota del punto más lejano − cota de salida) / L
        zc = z[c]
        dz = float(np.nanmax(zc) - z[i, j])
        k = np.unravel_index(np.nanargmax(np.where(c, dist_m, -1.0)), z.shape)
        s_cauce = float((z[k] - z[i, j]) / L) if L > 0 else None
        ii, jj = np.nonzero(c)
        lon_c, lat_c = tr * (jj.mean() + 0.5, ii.mean() + 0.5)
        lon_s, lat_s = x, y
        cuencas.append({
            "id": f"ATL-{len(cuencas) + 1:03d}",
            "desemboca_en": "cota ≤ 0,5 m (mar, ciénaga o Magdalena bajo)",
            "salida_lon": round(float(lon_s), 3), "salida_lat": round(float(lat_s), 3),
            "centroide_lon": round(float(lon_c), 2), "centroide_lat": round(float(lat_c), 2),
            "drenajes_igac": [nombres[k - 1] for k, _ in sorted(
                zip(*np.unique(rot[c][rot[c] > 0], return_counts=True)), key=lambda t: -t[1])[:3]],
            "area_km2": round(float(area), 2),
            "long_cauce_km": round(L / 1000, 2),
            "desnivel_m": round(dz, 1),
            "pend_media_terreno_pct": round(float(np.nanmean(pend_pct[c])), 2),
            "pend_ruta_larga_m_m": None if s_cauce is None else round(s_cauce, 4),
            "tc_kirpich_min": None if not s_cauce or s_cauce <= 0 else round(kirpich_min(L, s_cauce), 0),
            "salida_en_borde_bbox": bool(min(i, j, nrow - 1 - i, ncol - 1 - j) <= 3),
            "toca_borde_dem": bool(c[:, 0].any() or c[0, :].any() or c[-1, :].any() or c[:, -1].any()
                                   or (oeste > BBOX[0] and c[:, int(round((oeste - BBOX[0]) / abs(tr.a)))].any())),
        })
    out = {
        "aviso": "DESCRIPTIVO: inventario derivado de un DSM de 30 m; no es una zonificación de amenaza ni sustituye estudios hidrológicos.",
        "fuente": "Copernicus DSM GLO-30; teselas " + ", ".join(teselas),
        "bbox": BBOX, "oeste_cubierto": round(oeste, 4),
        "umbral_red_km2": UMBRAL_KM2, "area_min_km2": AREA_MIN_KM2, "cota_mar_m": COTA_MAR,
        "drenajes": [f.name for f in a.drenajes],
        "nota_nombres": "drenajes_igac: nombres de la cartografía IGAC 1:25.000 (carto25000colombia2017) con más celdas dentro de la microcuenca; cobertura parcial y fechas variables.",
        "n": len(cuencas), "cuencas": cuencas,
    }
    (AQUI / "inventario_arroyos_atlantico.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(cuencas), "microcuencas; oeste cubierto", round(oeste, 3))
    for c in sorted(cuencas, key=lambda c: -c["area_km2"])[:15]:
        print(c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
