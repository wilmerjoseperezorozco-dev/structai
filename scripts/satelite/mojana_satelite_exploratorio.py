"""Exploratorio: caída de nivel entre el Cauca y el San Jorge con SWOT. No contrasta ninguna hipótesis.

Uso: python mojana_satelite_exploratorio.py DIR_SATELITE DIR_IDEAM
"""
import json
import math
from pathlib import Path

import numpy as np
from mojana_satelite_analisis import S, d, filas

PARES = (("61204300111", "61202000171"), ("61204300101", "61202000161"), ("61204300091", "61202000161"), ("61204300081", "61202000151"), ("61204300071", "61202000141"), ("61204300061", "61202000131"))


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
    (Path(__file__).parent / "mojana_satelite_exploratorio.json").write_text(json.dumps(sal, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for x in sal:
        print(x)


if __name__ == "__main__":
    main()
