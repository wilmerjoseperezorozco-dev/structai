"""Contrastes de EN17, EN19, EN20 y EN22 y descripción de EN21 (La Mojana).

Protocolo congelado: docs/investigacion/PREREGISTRO_MOJANA_SATELITE_2026-12.md
Uso: python mojana_satelite_analisis.py DIR_SATELITE DIR_IDEAM
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import date, datetime
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
S, I = Path(sys.argv[1]), Path(sys.argv[2])
B, SEMILLA = 4000, 20261223
FIN_ANTES, INI_DESPUES = date(2021, 7, 31).toordinal(), date(2021, 9, 1).toordinal()


def filas(n) -> list:
    with open(S / f"{n}.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def nivel(est) -> dict:
    with open(I / f"{est}-NV_MEDIA_D.csv", encoding="utf-8-sig") as f:
        return {date.fromisoformat(r["fechaObservacion"][:10]).toordinal(): float(r["valorObservado"]) / 100 for r in csv.DictReader(f) if r["valorObservado"]}


def d(s) -> int:
    return date.fromisoformat(s[:10]).toordinal()


def ref(niv, p) -> float:
    return float(np.percentile([v for k, v in niv.items() if date(2015, 1, 1).toordinal() <= k <= date(2019, 12, 31).toordinal()], p))


def coef(X, y, k, rng) -> dict:
    def aj(i):
        return np.linalg.lstsq(X[i], y[i], rcond=None)[0][k]
    n = len(y)
    g = X[:, k] > 0
    a, b = np.flatnonzero(g), np.flatnonzero(~g)
    bs = np.array([aj(np.concatenate([rng.choice(a, len(a)), rng.choice(b, len(b))])) for _ in range(B)])
    c = aj(np.arange(n))
    return {"d": float(c), "ic95": np.percentile(bs, [2.5, 97.5]).tolist(), "p": float(min(1, 2 * (1 + min((bs <= 0).sum(), (bs >= 0).sum())) / (B + 1)))}


def en19(rng) -> dict:
    sal = {}
    for nom, est in (("varas", "0025027200"), ("achi", "0025027160"), ("margento", "0025027050")):
        nv = nivel(est)
        f = {}
        for r in filas(f"en19_{nom}"):                       # una escena por día
            if d(r["fecha"]) in nv:
                f.setdefault(d(r["fecha"]), []).append((float(r["ancho_m"]), float(r["arena_m"])))
        t = np.array(sorted(f))
        h, w, ar = np.array([nv[k] for k in t]), np.array([np.mean([x[0] for x in f[k]]) for k in t]), np.array([np.mean([x[1] for x in f[k]]) for k in t])
        an, de = t <= FIN_ANTES, t >= INI_DESPUES
        bajo = h <= ref(nv, 50)
        res = {"escenas_con_nivel": len(t)}
        if (an & bajo).sum() and (de & bajo).sum():
            lo, hi = max(h[an & bajo].min(), h[de & bajo].min()), min(h[an & bajo].max(), h[de & bajo].max())
            u = (an | de) & bajo & (h >= lo) & (h <= hi)
            res |= {"n_antes": int((u & an).sum()), "n_despues": int((u & de).sum()), "rango_m": [float(lo), float(hi)]}
            if min(res["n_antes"], res["n_despues"]) >= 4:
                X = np.column_stack([np.ones(u.sum()), h[u] - h[u].mean(), (h[u] - h[u].mean()) ** 2, de[u].astype(float)])
                m = float(w[u].mean())
                res |= {"ancho_medio_m": m, "ancho": coef(X, w[u], 3, rng), "arena": coef(X, ar[u], 3, rng), "arena_media_m": float(ar[u].mean())}
                res["cambio_pct"] = 100 * res["ancho"]["d"] / m
        sal[nom] = res
    ok = [k for k in ("varas", "achi") if sal[k].get("n_antes", 0) >= 10 and sal[k].get("n_despues", 0) >= 10]
    if not ok or "ancho" not in sal["margento"]:
        sal["veredicto"] = "NO_EVALUABLE"
        return sal
    ps = sorted(ok, key=lambda k: sal[k]["ancho"]["p"])
    prev = 0.0
    for i, k in enumerate(ps):
        prev = max(prev, min(1.0, (len(ps) - i) * sal[k]["ancho"]["p"]))
        sal[k]["p_holm"] = prev
    c = abs(sal["margento"]["cambio_pct"])
    pasa = [k for k in ok if abs(sal[k]["cambio_pct"]) >= 5 and np.prod(sal[k]["ancho"]["ic95"]) > 0 and sal[k]["p_holm"] < 0.05 and abs(sal[k]["cambio_pct"]) > c]
    sal["pasan"] = pasa
    sal["veredicto"] = "CONFIRMADA" if pasa else "NO_CONFIRMADA"
    return sal


def en20(rng) -> dict:
    lf, mg = nivel("0025027270"), nivel("0025027680")
    p50 = ref(lf, 50)
    datos: dict = {}
    F = filas("en20")                                        # valido_pct es sobre el rectángulo: la cobertura se mide contra la mediana de la zona
    tipico = {z: np.median([int(r["n"]) for r in F if r["zona"] == z]) for z in {r["zona"] for r in F}}
    for r in F:
        if int(r["n"]) >= 0.98 * tipico[r["zona"]]:
            datos.setdefault(r["zona"], {}).setdefault(d(r["fecha"]), []).append((float(r["frac_agua"]), int(r["n"])))
    tes = [z for z in sorted(datos) if z.startswith("interior_")]
    mx = max(len(datos[z]) for z in tes)
    cubiertas = [z for z in tes if len(datos[z]) >= 0.8 * mx]     # los cuadros que la órbita cubre siempre
    comunes = set.intersection(*(set(datos[z]) for z in cubiertas))
    datos["interior"] = {t: [(float(np.average([datos[z][t][0][0] for z in cubiertas], weights=[datos[z][t][0][1] for z in cubiertas])), 1)] for t in comunes}
    sal = {"teselas_interior": cubiertas}
    for z in ("guaranda", "guaranda_occidente", "achi", "achi_occidente", "interior"):
        t = np.array(sorted(k for k in datos[z] if k - 1 in lf and k in mg and (k <= FIN_ANTES or k >= INI_DESPUES)))
        x, m = np.array([lf[k - 1] for k in t]), np.array([mg[k] for k in t])
        y = np.array([np.mean([v[0] for v in datos[z][k]]) for k in t]) * 100
        de = t >= INI_DESPUES
        u = x >= p50
        if min((u & de).sum(), (u & ~de).sum()) < 5:
            sal[z] = {"n_antes": int((u & ~de).sum()), "n_despues": int((u & de).sum())}
            continue
        lo, hi = max(x[u & de].min(), x[u & ~de].min()), min(x[u & de].max(), x[u & ~de].max())
        u &= (x >= lo) & (x <= hi)
        q = x[u] - x[u].mean()
        X = np.column_stack([np.ones(u.sum()), q, q ** 2, m[u] - m[u].mean(), de[u].astype(float)])
        sal[z] = {"n_antes": int((u & ~de).sum()), "n_despues": int((u & de).sum()), "media_antes_pct": float(y[u & ~de].mean()), "media_despues_pct": float(y[u & de].mean()), "puntos": coef(X, y[u], 4, rng)}
    return sal


def en17(rng) -> dict:
    F = filas("en17")
    sal, ef = {}, {}
    for c in sorted({r["cienaga"] for r in F}):
        sal[c] = {}
        for an in ("t_0_1", "t_1_3"):
            g = [r for r in F if r["cienaga"] == c and r[an] and r["t_5_15"]]
            w = np.array([float(r["frac_agua"]) for r in g])
            y = np.array([float(r[an]) - float(r["t_5_15"]) for r in g])
            mes, a = np.array([int(r["fecha"][5:7]) for r in g]), np.array([int(r["fecha"][:4]) for r in g])
            M = np.column_stack([(mes == k).astype(float) for k in range(1, 13)] + [w])
            dw = float(np.percentile(w, 90) - np.percentile(w, 10))

            def aj(i, M=M, y=y):
                return np.linalg.lstsq(M[i], y[i], rcond=None)[0][-1]
            idx = {k: np.flatnonzero(a == k) for k in np.unique(a)}
            ks = np.array(list(idx))
            bs = np.array([-dw * aj(np.concatenate([idx[k] for k in rng.choice(ks, len(ks))])) for _ in range(1000)])
            ef[c, an] = bs
            sal[c][an] = {"n": len(g), "agua_p10_p90": [float(np.percentile(w, 10)), float(np.percentile(w, 90))], "calor_c": float(-dw * aj(np.arange(len(g)))), "ic95": np.percentile(bs, [2.5, 97.5]).tolist()}
    cs = sorted(sal)
    for an in ("t_0_1", "t_1_3"):
        med = np.median([ef[c, an] for c in cs], axis=0)
        sal[f"mediana_{an}"] = {"calor_c": float(np.median([sal[c][an]["calor_c"] for c in cs])), "ic95": np.percentile(med, [2.5, 97.5]).tolist()}
    m = sal["mediana_t_0_1"]
    sal["veredicto"] = "CONFIRMADA" if m["calor_c"] >= 1 and m["ic95"][0] > 0 else "NO_CONFIRMADA"
    return sal


def en21() -> dict:
    lv = nivel("0025027200")
    sal, W = {}, {}
    for r in filas("en21"):
        try:
            w, q = float(r["wse"]), int(float(r["calidad"]))
        except ValueError:
            continue
        if w < -1000 or q > 1 or not r["fecha"][:4].isdigit():
            continue
        W.setdefault(r["tramo"], {})[r["fecha"][:10]] = (w, float(r["pendiente"] or "nan"), float(r["ancho"] or "nan"))
    for t in sorted(W):
        v = np.array(list(W[t].values()))
        v[np.abs(v) > 1e6] = np.nan
        sal[t] = {"n": len(v), "nivel_mediano_m": float(np.nanmedian(v[:, 0])), "pendiente_cm_km": float(np.nanmedian(v[:, 1]) * 1e5), "ancho_mediano_m": float(np.nanmedian(v[:, 2]))}
    k = [f for f in W.get("61204300081", {}) if d(f) in lv]
    if len(k) >= 8:                                          # ¿la mira de Las Varas cambió de cero desde 2023?
        dif = np.array([W["61204300081"][f][0] - lv[d(f)] for f in k])
        a = np.array([d(f) for f in k]) / 365.25
        c = np.polyfit(a - a.mean(), dif, 1)
        sal["mira_las_varas"] = {"n": len(k), "cero_mediano_m": float(np.median(dif)), "dispersion_m": float(np.percentile(np.abs(dif - np.median(dif)), 68)), "deriva_m_por_ano": float(c[0])}
    pares = {}
    for cau, sj in (("61204300111", "61202000161"), ("61204300101", "61202000161"), ("61204300081", "61202000151"), ("61204300071", "61202000141")):
        x = []
        for f, v in W.get(cau, {}).items():
            c = [u for g, u in W.get(sj, {}).items() if abs(d(g) - d(f)) <= 2]
            if c:
                x.append(v[0] - c[0][0])
        if x:
            pares[f"{cau}-{sj}"] = {"n": len(x), "caida_mediana_m": float(np.median(x)), "min_max": [float(min(x)), float(max(x))]}
    sal["cauca_menos_san_jorge"] = pares
    return sal


def en22(rng) -> dict:
    sal = {}
    for nom, est in (("varas", "0025027200"), ("achi", "0025027160"), ("margento", "0025027050")):
        nv, f = nivel(est), {}
        for r in filas(f"en22_{nom}"):
            if d(r["fecha"]) in nv:
                f.setdefault(d(r["fecha"]), []).append(float(r["ancho_m"]))
        t = np.array(sorted(f))
        h, w = np.array([nv[k] for k in t]), np.array([np.mean(f[k]) for k in t])
        an, de, bajo = t <= FIN_ANTES, t >= INI_DESPUES, h <= ref(nv, 50)
        lo, hi = max(h[an & bajo].min(), h[de & bajo].min()), min(h[an & bajo].max(), h[de & bajo].max())
        u = (an | de) & bajo & (h >= lo) & (h <= hi)
        q = h[u] - h[u].mean()
        X, y, g = np.column_stack([np.ones(u.sum()), q, q ** 2, de[u].astype(float)]), w[u], de[u]
        mes = np.array([date.fromordinal(int(k)).year * 12 + date.fromordinal(int(k)).month for k in t[u]])
        blo = [[np.flatnonzero((mes == m) & (g == s)) for m in np.unique(mes[g == s])] for s in (False, True)]
        c = float(np.linalg.lstsq(X, y, rcond=None)[0][3])
        bs = []
        for _ in range(B):
            i = np.concatenate([b[k] for b in blo for k in rng.integers(0, len(b), len(b))])
            bs.append(np.linalg.lstsq(X[i], y[i], rcond=None)[0][3])
        bs = np.array(bs)
        sal[nom] = {"n_antes": int((~g).sum()), "n_despues": int(g.sum()), "rango_m": [float(lo), float(hi)], "ancho_medio_m": float(y.mean()), "d_m": c, "ic95_m": np.percentile(bs, [2.5, 97.5]).tolist(),
                    "cambio_pct": 100 * c / float(y.mean()), "p": float(min(1, 2 * (1 + min((bs <= 0).sum(), (bs >= 0).sum())) / (B + 1)))}
    if min(min(v["n_antes"], v["n_despues"]) for v in sal.values()) < 10:
        return sal | {"veredicto": "NO_EVALUABLE"}
    a, b = sorted(("varas", "achi"), key=lambda k: sal[k]["p"])
    sal[a]["p_holm"] = min(1.0, 2 * sal[a]["p"])
    sal[b]["p_holm"] = max(sal[a]["p_holm"], sal[b]["p"])
    pasa = [k for k in (a, b) if abs(sal[k]["cambio_pct"]) >= 5 and np.prod(sal[k]["ic95_m"]) > 0 and sal[k]["p_holm"] < 0.05 and abs(sal[k]["cambio_pct"]) > abs(sal["margento"]["cambio_pct"])]
    return sal | {"pasan": pasa, "veredicto": "CONFIRMADA" if pasa else "NO_CONFIRMADA"}


def main() -> None:
    rng = np.random.default_rng(SEMILLA)
    r = {"EN19": en19(rng), "EN20": en20(rng), "EN17": en17(rng), "EN21": en21(), "EN22": en22(np.random.default_rng(SEMILLA)), "calculado": datetime.now().date().isoformat()}
    (AQUI / "mojana_satelite_resultados.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
