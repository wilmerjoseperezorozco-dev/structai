"""Exploratorio, posterior al resultado: ¿el descenso aguas abajo empieza el día de la rotura y cede cuando el dique estuvo en obra?

No cambia ningún veredicto. Uso: python mojana_post2021_exploratorio.py DIR
"""
import json
import sys
from pathlib import Path

import numpy as np

import mojana_post2021 as m

d = Path(sys.argv[1])
MARG = "0025027050"
h = {e: m.leer(d, e, "NV_MEDIA_D") / 100 for e in (m.LF, m.LV, m.ACHI, m.MAG, MARG)}


def delta(y, x, z, r=1):
    X = np.full(m.N, np.nan)
    X[r:] = x[:m.N - r]
    M = np.column_stack([np.ones(m.N), X, X ** 2, z])
    ok = m.en("entrena") & np.isfinite(M).all(1) & np.isfinite(y)
    return M @ np.linalg.lstsq(M[ok], y[ok], rcond=None)[0] - y


S = {"varas_por_flores": delta(h[m.LV], h[m.LF], h[m.MAG]), "achi_por_flores": delta(h[m.ACHI], h[m.LF], h[m.MAG]),
     "varas_por_margento": delta(h[m.LV], h[MARG], h[m.MAG]), "achi_por_margento": delta(h[m.ACHI], h[MARG], h[m.MAG]),
     "control_flores_por_margento": delta(h[m.LF], h[MARG], h[m.MAG])}
sal = {"mensual_m": {}, "diario_2021_m": {}}
for k, x in S.items():
    sal["mensual_m"][k] = {f"{a}-{t}": round(float(np.nanmedian(v)), 2) for a in range(2020, 2027) for t in (1, 2, 3, 4)
                           if np.isfinite(v := x[(m.MES // 3) == a * 4 + t - 1]).sum() >= 20}
    a = m.dia(2021, 8, 20)
    sal["diario_2021_m"][k] = [round(float(v), 2) for v in x[a:a + 30]]
(m.AQUI / "mojana_post2021_exploratorio.json").write_text(json.dumps(sal, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
for k in S:
    print(k, sal["mensual_m"][k], "\n  desde 20-ago-2021:", sal["diario_2021_m"][k])
