"""Cambio de signo entre zonas, en Estados Unidos (compañero de brasil_confiabilidad.py, mismo preregistro).

  python eeuu_confiabilidad.py versiones CARPETA    (no lee caudales)
  python eeuu_confiabilidad.py simular CARPETA EXPONENTE REPETICIONES SEMILLA CAMPO SIGNO
  python eeuu_confiabilidad.py bajar CARPETA        (picos anuales del USGS, uno por estación)
  python eeuu_confiabilidad.py probar CARPETA       (lee los picos; una sola vez)
Datos: CAMELS 1.2 (Newman y otros 2015; Addor y otros 2017), doi:10.5281/zenodo.15529996, CC BY 4.0; picos: USGS NWIS, dominio público.
"""
from __future__ import annotations

import csv
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import brasil_confiabilidad as bc
import chile_confiabilidad as cc
import numpy as np

LAMBDA_DAYMET = 0.95                 # supuesto: aquí no hay tres productos para la colocación triple
DISTANCIAS = (50, 100, 200, 300, 450, 600, 800, 1000, 1300, 1600, 2000, 2500)
NIEVE_MAX, SEMILLA, PIE3 = 0.30, 15529996, 0.028316846592
URL = "https://nwis.waterdata.usgs.gov/nwis/peak?site_no={}&agency_cd=USGS&format=rdb"


def leer_cuencas(carpeta):
    def t(n):
        return {f["gauge_id"]: f for f in csv.DictReader(open(Path(carpeta) / f"camels_{n}.txt", encoding="utf-8"), delimiter=";")}
    c, g = t("clim"), t("topo")
    ids = [i for i in g if float(c[i]["frac_snow"]) <= NIEVE_MAX]
    d = {"id": np.array(ids), "area": np.array([float(g[i]["area_gages2"]) for i in ids]), "gauge_lat": np.array([float(g[i]["gauge_lat"]) for i in ids]),
         "gauge_lon": np.array([float(g[i]["gauge_lon"]) for i in ids]), "lluvia": np.array([float(c[i]["p_mean"]) for i in ids])}
    d["bloque"] = (np.floor(d["gauge_lat"] / bc.CELDA) * 1000 + np.floor(d["gauge_lon"] / bc.CELDA)).astype(int)
    return d


def versiones(d):
    from ic90_regional import distancias_km
    rng, a, ref, D = np.random.default_rng(SEMILLA), np.log(d["area"]), np.log(d["lluvia"]), distancias_km(d["gauge_lat"], d["gauge_lon"])
    v = {"daymet": ref} | {f"a_{km}_km": ref[np.abs(D - km).argmin(1)] for km in DISTANCIAS} | {b: rng.permutation(ref) for b in bc.BARAJADAS}
    r0, sal = cc.residuo(ref, a), {}
    for k, x in v.items():
        r = float(np.corrcoef(cc.residuo(x, a), r0)[0, 1])
        sal[k] = (x, LAMBDA_DAYMET if k == "daymet" else 0.0 if k in bc.BARAJADAS or r < 0 else LAMBDA_DAYMET * r * r)
    return sal


def lejanas(V):
    """Lluvias de otro lugar con confiabilidad de 0,10 o menos."""
    return tuple(k for k, (_, lam) in V.items() if k.startswith("a_") and lam <= 0.10)


def bajar(carpeta, ids):
    c = Path(carpeta) / "picos"
    c.mkdir(exist_ok=True)
    def uno(i):
        f = c / f"{i}.rdb"
        for k in range(4):
            if f.exists() and f.stat().st_size > 500:
                return True
            try:
                f.write_bytes(urllib.request.urlopen(URL.format(i), timeout=40).read())
            except OSError:
                time.sleep(2 + 3 * k)
        return f.exists() and f.stat().st_size > 500
    with ThreadPoolExecutor(4) as e:
        print("picos bajados", sum(e.map(uno, ids)), "de", len(ids))


def crecientes(carpeta, ids):
    """ln del pico instantáneo de 10 años (m³/s) con GEV; años desde 1950, sin rotura de presa (3) ni regulación (6)."""
    from gev_anual import ajustar_gev, q_gev
    out, motivo = np.full(len(ids), np.nan), {"pocos_anios": 0, "ajuste_invalido": 0}
    for j, i in enumerate(ids):
        L = [x.split("\t") for x in open(Path(carpeta) / "picos" / f"{i}.rdb", encoding="utf-8", errors="replace").read().split("\n") if x and x[0] != "#"]
        por = {}
        for f in L[2:]:
            r = dict(zip(L[0], f))
            q, cod = r.get("peak_va", ""), {x.strip() for x in r.get("peak_cd", "").split(",")}
            if q and r["peak_dt"][:4] >= "1950" and not cod & {"3", "6"} and float(q) > 0:
                por[r["peak_dt"]] = float(q) * PIE3
        s = np.array(list(por.values()))
        if len(s) < cc.MIN_ANIOS:
            motivo["pocos_anios"] += 1
            continue
        q = float(q_gev(ajustar_gev(s), 10))
        if np.isfinite(q) and 0.2 * s.max() < q < 5 * s.max():
            out[j] = np.log(q)
        else:
            motivo["ajuste_invalido"] += 1
    return out, motivo


def main(modo, carpeta, *resto):
    d = leer_cuencas(carpeta)
    if modo == "bajar":
        return bajar(carpeta, d["id"])
    V, a = versiones(d), np.log(d["area"])
    r2p, lej = bc.r2_previsto(V["daymet"][0], a), lejanas(V)
    print("cuencas", len(a), "celdas", len(np.unique(d["bloque"])), "R² previsto", round(r2p, 3), "lejanas", lej)
    if modo == "versiones":
        print({k: round(v[1], 2) for k, v in V.items()}, "posibles", [len(p) for _, p, _ in bc.particiones(d, 12)])
    elif modo == "simular":
        beta, k, s0, sd_campo, signo = float(resto[0]), int(resto[1]), int(resto[2]), float(resto[3]), float(resto[4])
        from ic90_regional import distancias_km
        raiz = np.linalg.cholesky(np.exp(-distancias_km(d["gauge_lat"], d["gauge_lon"]) / 1000) + 1e-8 * np.eye(len(a)))
        este = np.where(d["gauge_lon"] > np.median(d["gauge_lon"]), 1.0, -1.0)
        for s in range(s0, s0 + k):
            rng = np.random.default_rng(s)
            g, i = np.unique(d["bloque"], return_inverse=True)
            y = -1 + 0.8 * a + beta * V["daymet"][0] + rng.normal(0, 0.35, len(g))[i] + rng.normal(0, 0.75, len(i)) + sd_campo * raiz @ rng.normal(size=len(i))
            y += signo * este * cc.residuo(V["a_1300_km"][0], a)
            R = bc.resumir(d, y, V, bc.correr(d, y, V, r2p, 200), r2p, "daymet", lej)
            P = R["por_n"]
            print(json.dumps({"beta": beta, "cambio": f"campo {sd_campo} signo {signo}", "r2": round(R["r2_parcial_referencia"], 3), **R["veredictos"], "desv": [round(P[n]["desvio_medio_formula"], 3) for n in bc.TAMANOS],
                              "g": {n: {r: round(100 * v, 1) for r, v in P[n]["ganancia"].items()} for n in bc.TAMANOS}, "lej": [round(100 * x, 1) for x in (P[100]["lejanas_menos_barajadas"]["valor"], P[100]["lejanas_menos_barajadas"]["ic95"][1])],
                              "sup": {n: {r: round(100 * v["ic95"][1], 1) for r, v in P[n]["previa_menos"].items()} for n in bc.DECIDEN},
                              "est": {n: {r: round(100 * v["ic95"][1], 1) for r, v in P[n]["estable_menos"].items()} for n in bc.ESTABLES}}), flush=True)
    else:
        y, motivo = crecientes(carpeta, d["id"])
        ok = np.isfinite(y)
        d, V = {k: v[ok] for k, v in d.items()}, {k: (x[ok], lam) for k, (x, lam) in V.items()}
        R = {"excluidas": motivo, "lejanas": lej, **bc.resumir(d, y[ok], V, bc.correr(d, y[ok], V, r2p), r2p, "daymet", lej)}
        (cc.AQUI / "eeuu_confiabilidad_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps(R["veredictos"]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:])
