"""Reparto de la lluvia anual de cada cuenca en los doce meses, para el estimador de caudal mínimo.

Usa solo datos ya versionados o descargados: la lluvia mensual municipal de CHIRPS v3 (1981-2018), la cabecera de cada municipio y el drenaje de HydroSHEDS.
La fracción de lluvia de cada mes se interpola entre municipios y se promedia sobre la cuenca aguas arriba de la estación; luego multiplica su lluvia anual.
No lee caudales. Uso: python lluvia_mensual_cuencas.py DIR15S.tif CATALOGO.csv      Salida: lluvia_mensual_cuencas.csv
"""
from __future__ import annotations

import csv
import json
import sys

import cuencas_nacionales as cn
import numpy as np

VECINOS, SATELITE = 8, cn.AQUI.parent / "satelite"


def fracciones_municipales():
    """(lon, lat, fracción de la lluvia anual por mes) de cada municipio."""
    d = json.loads((SATELITE / "chirps_mensual_colombia_1981_2018.json").read_text(encoding="utf-8"))
    mes = np.array([int(m[5:]) for m in d["meses"]])
    pos = {r["divipola"]: (float(r["lon"]), float(r["lat"])) for r in cn.leer(cn.AQUI.parents[1] / "data" / "viento" / "v_municipio.csv") if r["lon"]}
    cod = [c for c in d["municipios"] if c in pos and None not in d["municipios"][c]["precip_mm"]]
    P = np.array([d["municipios"][c]["precip_mm"] for c in cod], float)
    m = np.stack([np.nanmean(P[:, mes == k], 1) for k in range(1, 13)], 1)
    return np.array([pos[c] for c in cod]), m / m.sum(1, keepdims=True)


def main(ruta_dir, ruta_cat):
    import rasterio
    from rasterio.windows import from_bounds
    from scipy.spatial import cKDTree
    with rasterio.open(ruta_dir) as r:
        w = from_bounds(*cn.VENTANA, r.transform).round_offsets().round_lengths()
        dirs, tr = r.read(1, window=w), r.window_transform(w)
    h = tr.a
    lat, lon = tr.f - h * (np.arange(dirs.shape[0]) + 0.5), tr.c + h * (np.arange(dirs.shape[1]) + 0.5)
    alto, ancho = cn.tamano_celda(lat)
    celda = np.repeat((alto * ancho * h * h)[:, None], len(lon), axis=1)
    xy, f = fracciones_municipales()
    k = 12                                              # malla de 0,05°, como CHIRPS
    gla, glo = lat[k // 2::k], lon[k // 2::k]
    G = np.stack(np.meshgrid(glo, gla), -1).reshape(-1, 2)
    dist, i = cKDTree(xy).query(G, VECINOS)
    p = 1 / np.maximum(dist, 0.02) ** 2
    F = ((f[i] * p[:, :, None]).sum(1) / p.sum(1)[:, None]).reshape(len(gla), len(glo), 12)
    a, b = np.minimum(np.arange(len(lat)) // k, len(gla) - 1), np.minimum(np.arange(len(lon)) // k, len(glo) - 1)
    area, *vol = cn.acumular(dirs, celda, *(celda * F[:, :, m][np.ix_(a, b)] for m in range(12)))
    cat = {r["codigo"]: r for r in cn.leer(ruta_cat)}
    filas = []
    for r in sorted((r for n in ("cuencas_nacionales.csv", "cuencas_sin_usar.csv") for r in cn.leer(cn.AQUI / n)), key=lambda r: r["codigo"]):
        if not r["lluvia_mm"] or r["lluvia_mm"] == "nan":
            continue
        la, lo = (float(cat[r["codigo"]][c]) for c in ("latitud", "longitud"))
        i, j, m = int((tr.f - la) / h), int((lo - tr.c) / h), int(cn.RADIO_KM / 0.4) + 2
        s = np.s_[i - m:i + m + 1, j - m:j + m + 1]
        y, x = cn.tamano_celda(la)
        n = cn.ubicar(area[s].ravel(), np.hypot((lat[s[0]][:, None] - la) * y, (lon[s[1]][None, :] - lo) * x).ravel())
        c = np.array([v[s].ravel()[n] for v in vol]) / area[s].ravel()[n]
        filas.append([r["codigo"], *(f"{v:.1f}" for v in c / c.sum() * float(r["lluvia_mm"]))])
    with open(cn.AQUI / "lluvia_mensual_cuencas.csv", "w", encoding="utf-8", newline="") as g:
        e = csv.writer(g, lineterminator="\n")
        e.writerow(["codigo", *(f"mm_{m:02d}" for m in range(1, 13))])
        e.writerows(filas)
    print(len(filas), "cuencas;", len(xy), "municipios")


if __name__ == "__main__":
    main(*sys.argv[1:3])
