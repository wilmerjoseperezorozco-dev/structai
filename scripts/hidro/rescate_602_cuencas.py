"""#602 (rescate de DVT-REG-B0): cuencas con p90 de pendiente para la calibración (257) y el held-out (rep > 0,10).

Preregistro congelado en el comentario 7526732010 de #602 (2026-12-08), antes de calcular nada de esto.
Reutiliza SIN CAMBIOS la tubería de cuencas_estaciones.py (DEM de 90 m, snap r1500, área ≥ 5 km², margen ≥ 3 celdas);
solo agrega el percentil 90 de la pendiente de la máscara y marca el conjunto de cada estación.

Uso: python scripts/hidro/rescate_602_cuencas.py [deptos separados por coma]
Salida: scripts/hidro/rescate_602_cuencas.csv (se fusiona por departamento, como cuencas_estaciones.py).
No lee caudales: la tabla de salida no tiene Q_T, para no mirar el resultado al delinear.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import cuencas_estaciones as ce  # noqa: E402  (configura rutas, pysheds y la tubería del DEM)

DESTINO = AQUI / "rescate_602_cuencas.csv"
RADIO_M = 1500.0          # variante r1500 de #151
EXTRA_HELDOUT = ["18", "86", "85", "81"]


def estaciones() -> pd.DataFrame:
    """Estaciones con n ≥ 30: calibración (rep ≤ 0,10) y held-out (rep > 0,10). Solo coordenadas, sin caudales."""
    fq = json.loads((AQUI.parent / "satelite" / "frecuencia_crecientes_ideam.json").read_text(encoding="utf-8"))
    conj = {e["codigo"]: ("calibracion" if e["rep"] <= 0.10 else "heldout") for e in fq if e["n"] >= 30}
    sb, filas, ini = ce.dc._sb(), [], 0
    while True:
        p = sb.table("ideam_estaciones_caudal").select("codigo,corriente,latitud,longitud,altitud").range(ini, ini + 999).execute().data
        filas += p
        if len(p) < 1000:
            break
        ini += 1000
    cat = pd.DataFrame(filas).drop_duplicates("codigo").set_index("codigo")
    out = [{"codigo": c, "conjunto": k, "corriente": cat.loc[c, "corriente"], "lat": cat.loc[c, "latitud"],
            "lon": cat.loc[c, "longitud"], "altitud": cat.loc[c, "altitud"]} for c, k in conj.items() if c in cat.index]
    return pd.DataFrame(out).dropna(subset=["lat", "lon"])


def procesar(depto: str, est: pd.DataFrame, lluvia) -> list[dict]:
    from shapely.geometry import Point
    from shapely.ops import unary_union
    from shapely.validation import make_valid
    from pysheds.grid import Grid
    ch = ce.ch
    t0 = time.time()
    pols = ce.dc.poligonos([depto])
    union = unary_union([make_valid(p["geom"]) for p in pols.values()])
    dentro = est[[union.contains(Point(r.lon, r.lat)) for r in est.itertuples()]]
    if dentro.empty:
        return []
    xs = [b for p in pols.values() for b in (p["geom"].bounds[0], p["geom"].bounds[2])]
    ys = [b for p in pols.values() for b in (p["geom"].bounds[1], p["geom"].bounds[3])]
    bbox = [min(xs) - ch.MARGEN, min(ys) - ch.MARGEN, max(xs) + ch.MARGEN, max(ys) + ch.MARGEN]
    f = ch.dem_departamento(depto, bbox)
    grid = Grid.from_raster(str(f))
    dem = grid.read_raster(str(f))
    z = np.array(dem, dtype="float32")
    validas = z != ch.NODATA
    fdir = grid.flowdir(grid.resolve_flats(grid.fill_depressions(grid.fill_pits(dem))))
    acc = np.array(grid.accumulation(fdir), dtype="float32")
    lat0 = (bbox[1] + bbox[3]) / 2
    km2_celda = (ch.RES_GRADOS * ch.M_GRADO) ** 2 * math.cos(math.radians(lat0)) / 1e6
    zz = np.where(validas, z, np.nan)
    dy = ch.RES_GRADOS * ch.M_GRADO
    dzdy, dzdx = np.gradient(zz, dy, dy * math.cos(math.radians(lat0)))
    pend = (100 * np.hypot(dzdx, dzdy)).astype("float32")
    filas = []
    for r in dentro.itertuples():
        fila = {"codigo": r.codigo, "conjunto": r.conjunto, "depto": depto, "corriente": r.corriente}
        col, row = ~grid.affine * (r.lon, r.lat)
        ri, ci = int(math.floor(row)), int(math.floor(col))
        if not (0 <= ri < acc.shape[0] and 0 <= ci < acc.shape[1]):
            filas.append({**fila, "motivo_exclusion": "fuera_dem"})
            continue
        rad = int(math.ceil(RADIO_M / dy))
        r0, r1, c0, c1 = max(0, ri - rad), min(acc.shape[0], ri + rad + 1), max(0, ci - rad), min(acc.shape[1], ci + rad + 1)
        k = np.unravel_index(int(np.argmax(acc[r0:r1, c0:c1])), (r1 - r0, c1 - c0))
        rs, cs = r0 + k[0], c0 + k[1]
        if acc[rs, cs] * km2_celda < ce.AREA_MIN_KM2:
            filas.append({**fila, "motivo_exclusion": "area_menor_5km2"})
            continue
        mascara = np.array(grid.catchment(cs, rs, fdir, xytype="index"), dtype=bool)
        rr, cc = np.nonzero(mascara)
        margen = int(min(rr.min(), cc.min(), mascara.shape[0] - 1 - rr.max(), mascara.shape[1] - 1 - cc.max()))
        if margen < ce.MARGEN_BORDE_CELDAS:
            filas.append({**fila, "motivo_exclusion": "toca_borde_dem"})
            continue
        lon_c, lat_c = grid.affine * (cc + 0.5, rr + 0.5)
        p = pend[rr, cc]
        filas.append({**fila, "area_km2": float(mascara.sum() * km2_celda), "pend_media_pct": float(np.nanmean(p)),
                      "pend_p90_pct": float(np.nanpercentile(p, 90)),
                      "lluvia_media_mm": float(np.nanmean(ce.lluvia_en(np.asarray(lon_c), np.asarray(lat_c), lluvia))),
                      "lat": float(r.lat), "lon": float(r.lon), "motivo_exclusion": ""})
    print(f"  {depto}: {len(filas)} estaciones ({time.time() - t0:.0f}s)", flush=True)
    return filas


def main():
    # Los 21 departamentos de #151 más los del piedemonte oriental donde hay estaciones del held-out (Caquetá, Putumayo,
    # Casanare, Arauca). Las estaciones de calibración de esos departamentos no entran: la calibración son las 257 de #151.
    deptos = sys.argv[1].split(",") if len(sys.argv) > 1 else ce.DEPTOS + EXTRA_HELDOUT
    lluvia = dict(np.load(ce.LLUVIA))
    est = estaciones()
    print(f"Estaciones: {len(est)} ({est['conjunto'].value_counts().to_dict()})", flush=True)
    prev = pd.read_csv(DESTINO, dtype={"codigo": str, "depto": str}) if DESTINO.exists() else pd.DataFrame()
    out = prev[~prev["depto"].isin(deptos)].to_dict("records") if len(prev) else []
    for d in deptos:
        try:
            out.extend(procesar(d, est, lluvia))
        except Exception as ex:
            print(f"  FALLA {d}: {type(ex).__name__}: {str(ex)[:160]}", flush=True)
        pd.DataFrame(out).to_csv(DESTINO, index=False)
    df = pd.DataFrame(out)
    print(df.groupby(["conjunto", "motivo_exclusion"]).size().to_string())


if __name__ == "__main__":
    main()
