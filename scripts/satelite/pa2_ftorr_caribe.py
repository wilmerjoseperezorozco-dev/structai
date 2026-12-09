"""P-A2 (#629): fracción del área municipal en microcuencas torrenciales (F_torr) para los 195 municipios del Caribe.

Definición fijada en PRERREGISTRO_PA2_ARROYOS_629.md:
- Copernicus DSM GLO-30 leído por red (sin guardar rásteres) sobre el rectángulo del municipio ampliado 15 km;
- relleno de depresiones y direcciones D8 (pysheds);
- salida = celda de cauce (acumulación ≥ 2 km²) cuya celda siguiente aguas abajo tiene acumulación > 100 km², es mar
  (cota ≤ 0,5 m), es nodata o queda fuera del recorte;
- microcuenca = captación de la salida (2–100 km², sin solapes); Tc Kirpich = 0,0195·L^0,77·S^−0,385 (min);
- torrencial si pendiente media ≥ 5 % y Tc ≤ 120 min; F_torr = celdas del polígono en microcuencas torrenciales / celdas.

La captación de cada celda se resuelve con salto de punteros (pointer jumping) sobre el grafo D8: cada celda apunta
aguas abajo y las salidas se apuntan a sí mismas; tras ⌈log2(n)⌉ saltos cada celda conoce su salida y su distancia.

Uso (venv geo):  python -I scripts/satelite/pa2_ftorr_caribe.py   -> _cache/ftorr/<código>.json y pa2_ftorr_caribe.json
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import rasterio
from rasterio import features
from rasterio.merge import merge
from shapely.geometry import shape

if not hasattr(np, "in1d"):                    # pysheds 0.3 usa np.in1d, retirado en NumPy 2.4
    np.in1d = np.isin
from pysheds.grid import Grid  # noqa: E402

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from extraer_dem_poligonos import DEPTOS_CARIBE, hrefs_dem, poligonos  # noqa: E402

CACHE = AQUI / "_cache" / "ftorr"
SALIDA = AQUI / "pa2_ftorr_caribe.json"
BUFFER_KM = 15.0
A_MIN, A_MAX = 2.0, 100.0
PEND_MIN, TC_MAX = 5.0, 120.0
COTA_MAR = 0.5
M_GRADO = 111_320.0
# pysheds dirmap por defecto: N, NE, E, SE, S, SW, W, NW
DIRMAP = (64, 128, 1, 2, 4, 8, 16, 32)
DESP = {64: (-1, 0), 128: (-1, 1), 1: (0, 1), 2: (1, 1), 4: (1, 0), 8: (1, -1), 16: (0, -1), 32: (-1, -1)}


def kirpich_min(L_m, S):
    return 0.0195 * np.power(L_m, 0.77) * np.power(np.maximum(S, 1e-4), -0.385)


def dem_recorte(geom):
    minx, miny, maxx, maxy = shape(geom).bounds
    lat = (miny + maxy) / 2
    bx, by = BUFFER_KM * 1000 / (M_GRADO * math.cos(math.radians(lat))), BUFFER_KM * 1000 / M_GRADO
    bbox = [minx - bx, miny - by, maxx + bx, maxy + by]
    hs = hrefs_dem(bbox)
    with rasterio.Env(GDAL_HTTP_TIMEOUT=60, GDAL_HTTP_MAX_RETRY=4, GDAL_HTTP_RETRY_DELAY=3, GDAL_HTTP_CONNECTTIMEOUT=20):
        ds = [rasterio.open(h) for h in hs]
        try:
            z, tr = merge(ds, bounds=tuple(bbox), nodata=np.nan)
        finally:
            for d in ds:
                d.close()
    return z[0].astype("float64"), tr, lat


def ftorr(geom, tmp: Path) -> dict:
    z, tr, lat = dem_recorte(geom)
    nrow, ncol = z.shape
    dx = abs(tr.a) * M_GRADO * math.cos(math.radians(lat))
    dy = abs(tr.e) * M_GRADO
    celda_km2 = dx * dy / 1e6
    nodata = np.isnan(z)
    mar = (~nodata) & (z <= COTA_MAR)
    zz = np.where(nodata, -9999.0, z)
    with rasterio.open(tmp, "w", driver="GTiff", height=nrow, width=ncol, count=1, dtype="float64",
                       crs="EPSG:4326", transform=tr, nodata=-9999.0) as w:
        w.write(zz, 1)
    grid = Grid.from_raster(str(tmp))
    dem = grid.read_raster(str(tmp))
    rell = grid.resolve_flats(grid.fill_depressions(grid.fill_pits(dem)))
    fd = np.asarray(grid.flowdir(rell, dirmap=DIRMAP))
    acc = np.asarray(grid.accumulation(grid.flowdir(rell, dirmap=DIRMAP), dirmap=DIRMAP)) * celda_km2

    n = nrow * ncol
    idx = np.arange(n).reshape(nrow, ncol)
    abajo = idx.copy()
    paso = np.zeros((nrow, ncol))
    for code, (di, dj) in DESP.items():
        sel = fd == code
        ii, jj = np.nonzero(sel)
        ti, tj = ii + di, jj + dj
        dentro = (ti >= 0) & (ti < nrow) & (tj >= 0) & (tj < ncol)
        abajo[ii[dentro], jj[dentro]] = idx[ti[dentro], tj[dentro]]
        paso[ii[dentro], jj[dentro]] = math.hypot(di * dy, dj * dx)
    sin_abajo = abajo == idx                       # bordes, nodata y celdas sin dirección
    abajo_f, acc_f = abajo.ravel(), acc.ravel()
    tierra = (~nodata & ~mar).ravel()
    salida = tierra & (acc_f >= A_MIN) & (
        sin_abajo.ravel() | (acc_f[abajo_f] > A_MAX) | mar.ravel()[abajo_f] | nodata.ravel()[abajo_f])
    p = np.where(salida | sin_abajo.ravel() | ~tierra, np.arange(n), abajo_f)
    w = np.where(p == np.arange(n), 0.0, paso.ravel())
    for _ in range(int(math.ceil(math.log2(n))) + 1):   # salto de punteros
        w = w + w[p]
        p = p[p]
    en_micro = tierra & salida[p]
    lbl = np.where(en_micro, p, -1)

    pend = np.hypot(*np.gradient(np.where(nodata, np.nanmean(z), z), dy, dx)) * 100.0
    zf, pf = z.ravel(), pend.ravel()
    ids, inv = np.unique(lbl[en_micro], return_inverse=True)
    area = np.bincount(inv) * celda_km2
    pend_media = np.bincount(inv, weights=pf[en_micro]) / np.bincount(inv)
    dist = w[en_micro]
    L = np.zeros(len(ids))
    np.maximum.at(L, inv, dist)
    lejos = dist >= L[inv] - 1e-6
    z_lejos = np.full(len(ids), -np.inf)
    np.maximum.at(z_lejos, inv[lejos], zf[en_micro][lejos])
    S = (z_lejos - zf[ids]) / np.maximum(L, 1.0)
    tc = kirpich_min(np.maximum(L, 1.0), S)
    torr = (area >= A_MIN) & (area <= A_MAX) & (pend_media >= PEND_MIN) & (tc <= TC_MAX)

    mask = features.geometry_mask([geom], out_shape=z.shape, transform=tr, invert=True).ravel() & ~nodata.ravel()
    celdas_torr = np.zeros(n, bool)
    celdas_torr[np.nonzero(en_micro)[0][torr[inv]]] = True
    return {
        "n_celdas_poligono": int(mask.sum()),
        "F_torr": float((celdas_torr & mask).sum() / max(mask.sum(), 1)),
        "frac_en_microcuencas": float((en_micro & mask).sum() / max(mask.sum(), 1)),
        "n_microcuencas_recorte": int(len(ids)), "n_torrenciales_recorte": int(torr.sum()),
        "resolucion_m": round(dy, 1), "celdas_recorte": int(n),
    }


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    CACHE.mkdir(parents=True, exist_ok=True)
    codigos = {m["codigo"] for m in json.loads((AQUI / "dem_poligonos_caribe.json").read_text(encoding="utf-8"))["municipios"]}
    feats = {f["properties"]["CODIGO"]: f for d in DEPTOS_CARIBE for f in poligonos(d)}
    faltan = sorted(codigos - set(feats))
    if faltan:
        print("sin polígono:", faltan)
    t0 = time.time()
    for k, cod in enumerate(sorted(codigos & set(feats)), 1):
        dest = CACHE / f"{cod}.json"
        if dest.exists():
            continue
        try:
            r = ftorr(feats[cod]["geometry"], CACHE / "_dem.tif")
            r["codigo"] = cod
            dest.write_text(json.dumps(r), encoding="utf-8")
            print(f"{k}/{len(codigos)} {cod} F_torr={r['F_torr']:.3f} celdas={r['celdas_recorte']} {time.time() - t0:.0f}s", flush=True)
        except Exception as e:                    # se registra y se sigue; se reintenta en la siguiente corrida
            print(f"{k}/{len(codigos)} {cod} ERROR {type(e).__name__}: {e}", flush=True)
    res = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(CACHE.glob("[0-9]*.json"))]
    SALIDA.write_text(json.dumps({"prerregistro": "scripts/satelite/PRERREGISTRO_PA2_ARROYOS_629.md",
                                  "fuente": "Copernicus DSM GLO-30 (lectura por red) + polígonos IGAC (ANH)",
                                  "n": len(res), "municipios": res}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("listo", len(res), "de", len(codigos))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
