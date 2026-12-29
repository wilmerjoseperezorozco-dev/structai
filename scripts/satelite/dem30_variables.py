"""#350 fase 1: pendiente, curvatura y elevación a 30 m (Copernicus GLO-30 completo, sin agregar) en los puntos de la
muestra de susceptibilidad. Mismas fórmulas que muestrear_susceptibilidad.py (que agrega a ~90 m).

Uso (entorno geo): python -I dem30_variables.py <susceptibilidad_muestras_wc.csv> <dir_teselas_30m> <salida.csv>
Salida: columnas fila (índice en la muestra), elev30, pend30, curv30. Puntos sin tesela o en el borde quedan fuera.

Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided
under COPERNICUS by the European Union and ESA; all rights reserved.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

M_GRADO = 111_320.0


def variables_tesela(ruta: Path, lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
    with rasterio.open(ruta) as ds:
        z = ds.read(1).astype("float64")
        tr = ds.transform
        nod = ds.nodata
    if nod is not None:
        z[z == nod] = np.nan
    h, w = z.shape
    dy = M_GRADO * abs(tr.e)
    lat_c = tr.f + tr.e * h / 2
    dx = M_GRADO * tr.a * math.cos(math.radians(lat_c))
    gy, gx = np.gradient(z, dy, dx)
    pend = np.hypot(gx, gy) * 100.0
    lap = np.full_like(z, np.nan)
    lap[1:-1, 1:-1] = ((z[:-2, 1:-1] + z[2:, 1:-1]) / dy**2 + (z[1:-1, :-2] + z[1:-1, 2:]) / dx**2
                       - 2 * z[1:-1, 1:-1] * (1 / dy**2 + 1 / dx**2))
    col, row = ~tr * (lon, lat)
    r, c = np.floor(row).astype(int), np.floor(col).astype(int)
    out = np.full((len(lon), 3), np.nan)
    ok = (r >= 1) & (r < h - 1) & (c >= 1) & (c < w - 1)
    out[ok, 0] = z[r[ok], c[ok]]
    out[ok, 1] = pend[r[ok], c[ok]]
    out[ok, 2] = lap[r[ok], c[ok]] * 100.0
    return out


def main(muestras: str, dir_teselas: str, salida: str):
    sys.stdout.reconfigure(encoding="utf-8")
    df = pd.read_csv(muestras, dtype={"mun": str})
    la, lo = np.floor(df.lat).astype(int), np.floor(df.lon).astype(int)
    nombres = [f"Copernicus_DSM_COG_10_{'N' if a >= 0 else 'S'}{abs(a):02d}_00_{'E' if b >= 0 else 'W'}{abs(b):03d}_00_DEM"
               for a, b in zip(la, lo)]
    df["_tesela"] = nombres
    filas = []
    grupos = df.groupby("_tesela").groups
    for k, (n, idx) in enumerate(sorted(grupos.items())):
        ruta = Path(dir_teselas) / f"{n}.tif"
        if not ruta.exists():
            continue
        idx = np.asarray(idx)
        v = variables_tesela(ruta, df.lon.to_numpy()[idx], df.lat.to_numpy()[idx])
        filas.append(pd.DataFrame({"fila": idx, "elev30": v[:, 0], "pend30": v[:, 1], "curv30": v[:, 2]}))
        if k % 10 == 9:
            print(f"  teselas {k + 1}/{len(grupos)}", flush=True)
    out = pd.concat(filas).dropna()
    out.to_csv(salida, index=False)
    print(f"Puntos con variables a 30 m: {len(out)} de {len(df)}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
