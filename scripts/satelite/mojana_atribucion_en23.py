"""EN23: ¿el agua de más en La Mojana viene de la lluvia o del San Jorge?

Protocolo congelado: docs/investigacion/PREREGISTRO_MOJANA_ATRIBUCION_2026-12.md
Uso: python mojana_atribucion_en23.py {extraer|contrastar} DIR_SATELITE DIR_IDEAM
"""
from __future__ import annotations

import csv
import json
import math
import os
import sys
import time
import urllib.parse
from calendar import monthrange
from datetime import date
from pathlib import Path

import numpy as np

CHIRPS = "/vsicurl/https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/global/cogs/chirps-v3.0.{a}.{m:02d}.cog"
ZONAS = {"mojana": (-75.2, 8.1, -74.5, 8.9), "san_jorge": (-76.0, 7.3, -75.1, 8.4)}
AYAPEL = (-75.18, 8.20, -74.97, 8.47)
MODO, S, I = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
FIN_ANTES, INI_DESPUES, FALSA = date(2021, 7, 31).toordinal(), date(2021, 9, 1).toordinal(), date(2018, 1, 1).toordinal()
B, SEMILLA = 4000, 20261224


def extraer() -> None:
    os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="0")
    import rasterio
    from rasterio.windows import from_bounds

    sal = S / "en23_lluvia.csv"                               # reanudable: una conexión y pausas, el servidor limita el ritmo
    F = {}
    if sal.exists():
        with open(sal, encoding="utf-8") as g:
            F = {(int(r["ano"]), int(r["mes"])): (r["mojana"], r["san_jorge"]) for r in csv.DictReader(g)}
    falta = [(a, m) for a in range(2014, 2027) for m in range(1, 13) if (a, m) not in F]
    sin = []
    for a, m in falta:
        for i in range(6):
            try:
                with rasterio.open(CHIRPS.format(a=a, m=m)) as r:
                    F[a, m] = tuple(round(float(z[z >= 0].mean()), 2) for z in (r.read(1, window=from_bounds(*b, r.transform).round_offsets().round_lengths()) for b in ZONAS.values()))
                break
            except rasterio.errors.RasterioIOError as e:
                if "404" in str(e):
                    sin.append((a, m))
                    break
                time.sleep(30 * (i + 1))
        else:
            raise RuntimeError(f"lluvia {a}-{m}: el servidor no respondió")
        with open(sal, "w", newline="") as g:
            w = csv.writer(g)
            w.writerow(["ano", "mes", *ZONAS])
            w.writerows((*k, *F[k]) for k in sorted(F))
        time.sleep(1)
    print("meses sin publicar:", sin, flush=True)
    # Ayapel, con las mismas funciones de EN20
    sys.argv = ["x", "en23", str(S), str(I)]
    sys.path.insert(0, str(Path(__file__).parent))
    import mojana_satelite_extraer as m
    from shapely.geometry import box, mapping, shape
    zona = box(*AYAPEL)
    its = [i for i in m.stac("sentinel-1-rtc", "2014-10-01/2026-12-20", list(AYAPEL)) if "vv" in i["assets"] and shape(i["geometry"]).contains(zona)]
    orb, alto = m._orbita(its, "2021-08-27"), m._dias("0025027270", 1, 1)
    sel = [i for i in its if i["properties"]["sat:relative_orbit"] == orb and i["properties"]["datetime"][:10] in alto]

    def f(it):
        q = urllib.parse.urlencode({"collection": "sentinel-1-rtc", "item": it["id"], "assets": "vv", "asset_as_band": "true", "expression": f"where(vv<{10 ** -1.8:.6f},1,0)", "max_size": 2048})
        r = m.urllib.request.urlopen(m.urllib.request.Request(f"{m.PC}/data/v1/item/statistics?{q}", json.dumps({"type": "Feature", "properties": {}, "geometry": mapping(zona)}).encode(), {"Content-Type": "application/json"}), timeout=60)
        s = next(iter(json.load(r)["properties"]["statistics"].values()))
        return [(it["properties"]["datetime"][:10], "ayapel", round(s["mean"], 5), int(s["valid_pixels"]))]
    m.correr(f, sel, "en23_ayapel", ["fecha", "zona", "frac_agua", "n"])


def nivel(est) -> dict:
    with open(I / f"{est}-NV_MEDIA_D.csv", encoding="utf-8-sig") as f:
        return {date.fromisoformat(r["fechaObservacion"][:10]).toordinal(): float(r["valorObservado"]) / 100 for r in csv.DictReader(f) if r["valorObservado"]}


def agua(nombre, zonas) -> dict:
    d: dict = {}
    with open(S / nombre, encoding="utf-8") as f:
        F = [r for r in csv.DictReader(f) if r["zona"] in zonas]
    tip = {z: np.median([int(r["n"]) for r in F if r["zona"] == z]) for z in zonas}
    for r in F:
        if int(r["n"]) >= 0.98 * tip[r["zona"]]:
            d.setdefault(date.fromisoformat(r["fecha"]).toordinal(), {})[r["zona"]] = 100 * float(r["frac_agua"])
    return {k: float(np.mean(list(v.values()))) for k, v in d.items() if len(v) == len(zonas)}


def contrastar() -> dict:
    lf, mg, sj = nivel("0025027270"), nivel("0025027680"), nivel("0025027070")
    p50 = np.percentile([v for k, v in lf.items() if 2015 <= date.fromordinal(k).year <= 2019], 50)
    with open(S / "en23_lluvia.csv", encoding="utf-8") as f:
        P = {(int(r["ano"]), int(r["mes"])): (float(r["mojana"]), float(r["san_jorge"])) for r in csv.DictReader(f)}

    def lluvia(k):
        f, s = date.fromordinal(k), np.zeros(2)
        for atras, peso in ((0, f.day / monthrange(f.year, f.month)[1]), (1, 1.0), (2, 1.0)):
            a, m = divmod(f.year * 12 + f.month - 1 - atras, 12)
            if (a, m + 1) not in P:
                return None
            s += peso * np.array(P[a, m + 1])
        return s

    def matriz(serie):
        X, y, t = [], [], []
        for k in sorted(serie):
            v = [sj[k - j] for j in range(1, 16) if k - j in sj]
            r = lluvia(k)
            if k - 1 not in lf or lf[k - 1] < p50 or k not in mg or len(v) < 10 or r is None or FIN_ANTES < k < INI_DESPUES:
                continue
            X.append([lf[k - 1], mg[k], np.mean(v), *r])
            y.append(serie[k])
            t.append(k)
        return np.array(X), np.array(y), np.array(t)

    def efecto(X, y, t, corte, rng):
        g = t >= corte
        f = [date.fromordinal(int(k)) for k in t]
        mes = np.array([k.year * 12 + k.month for k in f])
        w = np.array([[math.cos(2 * math.pi * k.month / 12), math.sin(2 * math.pi * k.month / 12)] for k in f])
        Z = (X - X.mean(0)) / X.std(0)
        M = np.column_stack([np.ones(len(t)), Z, Z[:, 0] ** 2, Z[:, 2] ** 2, w, g.astype(float)])
        blo = [[np.flatnonzero((mes == k) & z) for k in np.unique(mes[z])] for z in (~g, g)]
        bs = []
        for _ in range(B):
            i = np.concatenate([b[j] for b in blo for j in rng.integers(0, len(b), len(b))])
            bs.append(np.linalg.lstsq(M[i], y[i], rcond=None)[0][-1])
        c = np.linalg.lstsq(M, y, rcond=None)[0]
        return {"n_antes": int((~g).sum()), "n_despues": int(g.sum()), "puntos": float(c[-1]), "ic95": np.percentile(bs, [2.5, 97.5]).tolist(),
                "coef_por_desviacion": dict(zip(("las_flores", "magangue", "san_jorge", "lluvia_mojana", "lluvia_san_jorge"), c[1:6].tolist()))}

    rng = np.random.default_rng(SEMILLA)
    X, y, t = matriz(agua("en20.csv", ("interior_2", "interior_3")))
    real = efecto(X, y, t, INI_DESPUES, rng)
    a = t <= FIN_ANTES
    falso = efecto(X[a], y[a], t[a], FALSA, rng)
    A, D = X[a], X[~a]
    dentro = {n: float(np.mean((D[:, j] >= A[:, j].min()) & (D[:, j] <= A[:, j].max()))) for j, n in enumerate(real["coef_por_desviacion"])}
    r1 = real["puntos"] >= 2 and real["ic95"][0] > 0
    r2 = abs(falso["puntos"]) < real["puntos"] / 2
    r3 = min(dentro.values()) >= 0.8
    medias = {n: [float(A[:, j].mean()), float(D[:, j].mean())] for j, n in enumerate(real["coef_por_desviacion"])}
    return {"interior": real, "rotura_falsa_2018": falso, "dias_en_rango": dentro, "medias_antes_despues": medias, "reglas": [bool(r1), bool(r2), bool(r3)],
            "veredicto": "NO_CONFIRMADA" if not r1 else "CONFIRMADA" if r2 and r3 else "NO_CONCLUYENTE",
            "ayapel_control": efecto(*matriz(agua("en23_ayapel.csv", ("ayapel",))), INI_DESPUES, rng)}


if __name__ == "__main__":
    if MODO == "extraer":
        extraer()
    else:
        r = contrastar()
        (Path(__file__).parent / "mojana_atribucion_en23.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(r, ensure_ascii=False, indent=1))
