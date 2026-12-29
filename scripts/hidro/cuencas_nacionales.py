"""Área y lluvia de la cuenca de cada estación con drenaje continental, sin cortes por departamento (#1568).

Preregistro: docs/investigacion/PREREGISTRO_CUENCAS_NACIONALES_2026-12.md (con las atribuciones de HydroSHEDS y CAMELS-COL).
Uso: python cuencas_nacionales.py DIR15S.tif CAMELS_AREAS.csv CATALOGO.csv MEDIOS.csv LLUVIA.npz
No lee crecientes: del archivo de frecuencias solo toma código, departamento, años y representatividad. Salida: cuencas_nacionales.csv
"""
from __future__ import annotations

import csv
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1] / "packages" / "contrato-motor"))

VENTANA = (-80.0, -5.0, -66.0, 13.0)      # oeste, sur, este, norte
RADIO_KM, PENALIZACION_KM = 5.0, 0.25
AREA_MIN, AREA_MAX, MARGEN = 5.0, 20_000.0, 1.5
D8 = {1: (0, 1), 2: (1, 1), 4: (1, 0), 8: (1, -1), 16: (0, -1), 32: (-1, -1), 64: (-1, 0), 128: (-1, 1)}
REGION = {}
for _r, _ds in {"Caribe": "ATLANTICO BOLIVAR CESAR CORDOBA LA_GUAJIRA MAGDALENA SUCRE",
                "Andina": "ANTIOQUIA BOGOTA BOYACA CALDAS CUNDINAMARCA HUILA NORTE_DE_SANTANDER QUINDIO RISARALDA SANTANDER TOLIMA",
                "Pacifica": "CAUCA CHOCO NARINO VALLE_DEL_CAUCA", "Orinoquia": "ARAUCA CASANARE META VICHADA",
                "Amazonia": "AMAZONAS CAQUETA GUAINIA GUAVIARE PUTUMAYO VAUPES"}.items():
    REGION.update({d.replace("_", " "): _r for d in _ds.split()})


def tamano_celda(lat):
    """(alto, ancho) en km de un grado a la latitud dada (serie del elipsoide WGS84)."""
    f = np.radians(lat)
    return (111132.954 - 559.822 * np.cos(2 * f) + 1.175 * np.cos(4 * f)) / 1000, (111412.84 * np.cos(f) - 93.5 * np.cos(3 * f)) / 1000


def acumular(dirs, *pesos):
    """Suma aguas abajo cada matriz de `pesos` por D8 (códigos ESRI; 0 = salida, 255 = sin dato). Incluye la propia celda."""
    nr, nc = dirs.shape
    n = nr * nc
    d = dirs.ravel()
    hacia = np.full(n, -1, dtype=np.int64)
    fila, col = np.divmod(np.arange(n), nc)
    for cod, (di, dj) in D8.items():
        m = d == cod
        f, c = fila[m] + di, col[m] + dj
        ok = (f >= 0) & (f < nr) & (c >= 0) & (c < nc)
        hacia[np.nonzero(m)[0][ok]] = f[ok] * nc + c[ok]
    hacia[(hacia >= 0) & (d[hacia] == 255)] = -1
    grado = np.bincount(hacia[hacia >= 0], minlength=n)
    total = [np.where(d == 255, 0.0, np.asarray(p, dtype=float).ravel()) for p in pesos]
    frente = np.nonzero(grado == 0)[0]
    while len(frente):                     # por oleadas: una celda avanza cuando ya recibió todo lo de arriba
        frente = frente[hacia[frente] >= 0]
        sig = hacia[frente]
        for t in total:
            np.add.at(t, sig, t[frente])
        np.subtract.at(grado, sig, 1)
        sig = np.unique(sig)
        frente = sig[grado[sig] == 0]
    if (grado > 0).any():                  # cada celda de un ciclo espera a la otra y su área queda sin sumar (#1568)
        raise ValueError(f"La dirección de flujo tiene ciclos: {int((grado > 0).sum())} celdas no se pudieron acumular")
    return [t.reshape(nr, nc) for t in total]


def ubicar(area, dist_km, radio=RADIO_KM, penalizacion=PENALIZACION_KM):
    """Índice de la celda que maximiza ln(área) − distancia/penalización dentro del radio; None si no hay ninguna (#1568)."""
    area, dist_km = np.asarray(area, float), np.asarray(dist_km, float)
    if not ((dist_km <= radio) & (area > 0)).any():
        return None
    return int(np.argmax(np.where((dist_km <= radio) & (area > 0), np.log(np.maximum(area, 1e-9)) - dist_km / penalizacion, -np.inf)))


def rio_repartido(corriente, depto):
    """Brazos y canales: el río se divide y el área de cuenca no representa su caudal."""
    c = (corriente or "").upper()
    return bool(re.search(r"BRAZO|CANAL|LOBA|MOMPOX|CHICAGUA", c) or (depto == "BOLIVAR" and "CAÑO" in c))


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def delinear(ruta_dir, ruta_camels, ruta_cat, ruta_medios, ruta_lluvia, estaciones):
    """Una fila por estación de `estaciones` (codigo, depto, conjunto) que esté en el catálogo."""
    import rasterio
    from contrato_motor.balance_hidrico import escorrentia_mm
    from rasterio.windows import from_bounds
    with rasterio.open(ruta_dir) as r:
        w = from_bounds(*VENTANA, r.transform).round_offsets().round_lengths()
        dirs, tr = r.read(1, window=w), r.window_transform(w)
    h = tr.a
    lat, lon = tr.f - h * (np.arange(dirs.shape[0]) + 0.5), tr.c + h * (np.arange(dirs.shape[1]) + 0.5)
    alto, ancho = tamano_celda(lat)
    celda = np.repeat((alto * ancho * h * h)[:, None], len(lon), axis=1)
    ll = np.load(ruta_lluvia)
    t = ll["transform"]
    f, c = np.floor((lat - t[5]) / t[4]).astype(int), np.floor((lon - t[2]) / t[0]).astype(int)
    P = np.full(dirs.shape, np.nan)
    fo, co = (f >= 0) & (f < ll["mm"].shape[0]), (c >= 0) & (c < ll["mm"].shape[1])
    P[np.ix_(fo, co)] = ll["mm"][np.ix_(f[fo], c[co])]
    con = np.isfinite(P)
    area, area_p, vol = acumular(dirs, celda, celda * con, celda * np.where(con, P, 0.0))
    camels = {r["codigo"]: float(r["area_km2"]) for r in leer(ruta_camels)}
    cat = {r["codigo"]: r for r in leer(ruta_cat)}
    qm = {r["codigo"]: float(r["q_medio_m3s"]) for r in leer(ruta_medios) if int(r["meses"]) == 12}
    filas = []
    for e in sorted((e for e in estaciones if e["codigo"] in cat), key=lambda e: e["codigo"]):
        k, est = e["codigo"], cat[e["codigo"]]
        la, lo = float(est["latitud"]), float(est["longitud"])
        i, j, m = int((tr.f - la) / h), int((lo - tr.c) / h), int(RADIO_KM / 0.4) + 2
        fila = {"codigo": k, "region": REGION[e["depto"]], "conjunto": e["conjunto"]}
        if not (m <= i < dirs.shape[0] - m and m <= j < dirs.shape[1] - m):
            filas.append({**fila, "motivo_exclusion": "fuera_de_ventana"})
            continue
        s = np.s_[i - m:i + m + 1, j - m:j + m + 1]
        a, b = tamano_celda(la)
        dist = np.hypot((lat[s[0]][:, None] - la) * a, (lon[s[1]][None, :] - lo) * b)
        x = ubicar(area[s].ravel(), dist.ravel())
        if x is None:
            filas.append({**fila, "motivo_exclusion": "sin_cauce_cerca"})
            continue
        auto, ap, v = area[s].ravel()[x], area_p[s].ravel()[x], vol[s].ravel()[x]
        final = camels.get(k, auto)
        lluvia = v / ap if ap >= 0.95 * auto else math.nan
        esc = escorrentia_mm(qm[k], final) if k in qm else math.nan
        motivo = ("rio_repartido" if rio_repartido(est["corriente"], e["depto"]) else "area_menor_5km2" if final < AREA_MIN else
                  "area_mayor_20000km2" if final > AREA_MAX else "sin_lluvia_o_caudal_medio" if not math.isfinite(lluvia * esc) else
                  "no_cuadra_con_lluvia" if esc > MARGEN * lluvia else "")
        filas.append({**fila, "metodo": "camels_col" if k in camels else "hydrosheds", "area_km2": f"{final:.2f}", "area_auto_km2": f"{auto:.2f}",
                      "dist_km": f"{dist.ravel()[x]:.2f}", "lluvia_mm": f"{lluvia:.0f}", "escorrentia_mm": f"{esc:.0f}", "motivo_exclusion": motivo})
    return filas


def guardar(filas, ruta):
    campos = ["codigo", "region", "conjunto", "metodo", "area_km2", "area_auto_km2", "dist_km", "lluvia_mm", "escorrentia_mm", "motivo_exclusion"]
    with open(ruta, "w", encoding="utf-8", newline="") as g:
        wr = csv.DictWriter(g, campos, lineterminator="\n")
        wr.writeheader()
        wr.writerows(filas)
    from collections import Counter
    for (conj, mot), n in sorted(Counter((r["conjunto"], r["motivo_exclusion"]) for r in filas).items()):
        print(conj, mot or "UTILIZABLE", n, dict(Counter(r["region"] for r in filas if (r["conjunto"], r["motivo_exclusion"]) == (conj, mot))))


def main(*rutas):
    fq = json.loads((AQUI.parent / "satelite" / "frecuencia_crecientes_ideam.json").read_text(encoding="utf-8"))
    guardar(delinear(*rutas, [{**e, "conjunto": "calibracion" if e["rep"] <= 0.10 else "aparte"} for e in fq if e["n"] >= 30]), AQUI / "cuencas_nacionales.csv")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:6])
