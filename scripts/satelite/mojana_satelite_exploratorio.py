"""Exploratorio: caída de nivel Cauca - San Jorge (SWOT) y solidez de EN20. No contrasta ninguna hipótesis.

Uso: python mojana_satelite_exploratorio.py DIR_SATELITE DIR_IDEAM
"""
import json
import math
from datetime import date
from pathlib import Path

import numpy as np
from mojana_satelite_analisis import FIN_ANTES, INI_DESPUES, S, d, filas, nivel, ref

PARES = (("61204300111", "61202000171"), ("61204300101", "61202000161"), ("61204300091", "61202000161"), ("61204300081", "61202000151"), ("61204300071", "61202000141"), ("61204300061", "61202000131"))


def interior() -> dict:
    """EN20 en el interior: por período y remuestreando meses completos (las fechas seguidas se parecen)."""
    lf, mg = nivel("0025027270"), nivel("0025027680")
    D: dict = {}
    for r in filas("en20"):
        if r["zona"] in ("interior_2", "interior_3"):
            D.setdefault(d(r["fecha"]), {})[r["zona"]] = 100 * float(r["frac_agua"])
    t = np.array(sorted(k for k, v in D.items() if len(v) == 2 and k - 1 in lf and k in mg and lf[k - 1] >= ref(lf, 50)))
    y, x, m = (np.array(v) for v in ([np.mean(list(D[k].values())) for k in t], [lf[k - 1] for k in t], [mg[k] for k in t]))
    f = [date.fromordinal(int(k)) for k in t]
    mes, est = np.array([k.year * 12 + k.month for k in f]), np.array([[math.cos(2 * math.pi * k.month / 12), math.sin(2 * math.pi * k.month / 12)] for k in f])
    rng, sal = np.random.default_rng(20261223), {}
    for nom, a, b in (("todo", INI_DESPUES, 10**7), ("sep 2021 - dic 2022 (La Niña)", INI_DESPUES, date(2022, 12, 31).toordinal()), ("2023 - 5 may 2024", date(2023, 1, 1).toordinal(), date(2024, 5, 5).toordinal()), ("desde 6 may 2024", date(2024, 5, 6).toordinal(), 10**7)):
        g = (t >= a) & (t <= b)
        u = g | (t <= FIN_ANTES)
        X = np.column_stack([np.ones(len(t)), x, x**2, m, est, g.astype(float)])
        ba, bd = ([np.flatnonzero((mes == k) & z) for k in np.unique(mes[z])] for z in (t <= FIN_ANTES, g))
        bs = []
        for _ in range(2000):
            i = np.concatenate([z[k] for z in (ba, bd) for k in rng.integers(0, len(z), len(z))])
            bs.append(np.linalg.lstsq(X[i], y[i], rcond=None)[0][-1])
        sal[nom] = {"n_despues": int(g.sum()), "puntos": round(float(np.linalg.lstsq(X[u], y[u], rcond=None)[0][-1]), 2), "ic95": np.percentile(bs, [2.5, 97.5]).round(2).tolist()}
    return sal | {"media_por_ano_pct": {int(a): round(float(y[[k.year == a for k in f]].mean()), 2) for a in sorted({k.year for k in f})}}


def main() -> None:
    F = {str(f["attributes"]["reach_id"]): f for f in json.loads((S / "sword.json").read_text())}
    W: dict = {}
    for r in filas("en21"):
        try:
            w, s, q = float(r["wse"]), float(r["pendiente"]), int(float(r["calidad"]))
        except ValueError:
            continue
        if w > -1000 and q <= 1 and r["fecha"][:4].isdigit():
            W.setdefault(r["tramo"], []).append((d(r["fecha"]), w, s if abs(s) < 1 else np.nan))

    def medio(i):
        p = max(F[i]["geometry"]["paths"], key=len)
        return p[len(p) // 2]
    sal = []
    for c, j in PARES:
        a, b = sorted(W[c]), sorted(W[j])
        tb, wb = np.array([x[0] for x in b]), np.array([x[1] for x in b])
        x = [(w - np.interp(t, tb, wb), s) for t, w, s in a if tb[0] <= t <= tb[-1] and np.abs(tb - t).min() <= 11]
        (xa, ya), (xb, yb) = medio(c), medio(j)
        km = math.hypot((xa - xb) * 111.32 * math.cos(math.radians(8.4)), (ya - yb) * 110.6)
        caida, prop = float(np.median([v[0] for v in x])), float(np.nanmedian([v[1] for v in x])) * 1e5
        sal.append({"cauca": c, "san_jorge": j, "lat_cauca": round(ya, 3), "n": len(x), "distancia_km": round(km, 1), "caida_m": round(caida, 2), "p10_p90_m": [round(float(v), 2) for v in np.percentile([v[0] for v in x], [10, 90])],
                    "pendiente_lateral_cm_km": round(100 * caida / km, 1), "pendiente_cauca_cm_km": round(prop, 1), "razon": round(100 * caida / km / prop, 2)})
    (Path(__file__).parent / "mojana_satelite_exploratorio.json").write_text(json.dumps({"caida_swot": sal, "interior_en20": (inte := interior())}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(inte, ensure_ascii=False))


if __name__ == "__main__":
    main()
