"""Revisión posterior al resultado (no cambia el veredicto): ¿es coherente la lluvia y por qué cambia la ventaja con nuestra media?

Uso: python lluvia_maxima_exploratorio.py CATALOGO.csv CARPETA_Q_MX_A CARPETA_HYDROMET
"""
import json
import sys
from pathlib import Path

import lluvia_maxima_colombia as lm
import numpy as np


def main(catalogo, carpeta, hydromet):
    ll, dias = {}, {}
    for p in Path(hydromet).rglob("Hydromet_data_*.txt"):
        f, mm = lm.leer_lluvia(p)
        c = p.stem.split("_")[-1].zfill(10)
        ll[c], dias[c] = lm.resumir_lluvia(f, mm), len(f)
    d = lm.base(catalogo, carpeta, [c for c, v in ll.items() if v])
    d["media"], d["maxima"] = np.array([ll[c] for c in d["codigo"]]).T
    L = {k: np.log(d[k]) for k in ("lluvia", "media", "maxima", "area")}
    y = np.log(d["q"][lm.T0])
    razon = d["media"] / d["lluvia"]
    bloque, entrena = lm.ic.particion(d)
    e = lm.errores(d, y, entrena)
    R = {"lluvia_camels_sobre_nuestra": [float(x) for x in np.quantile(razon, [0, .05, .5, .95, 1])], "difieren_mas_de_30_por_ciento": int((abs(np.log(razon)) > np.log(1.3)).sum()),
         "maximo_diario_mm": [float(x) for x in np.quantile(d["maxima"], [0, .05, .5, .95, 1])], "correlacion_nuestra_media_y_camels": float(np.corrcoef(L["lluvia"], L["media"])[0, 1]),
         "anios_de_registro": [float(x) for x in np.quantile([dias[c] / 365.25 for c in d["codigo"]], [0, .5, 1])], "por_region": {}, "por_area": {}}
    for g in ("Andina", "Pacifica"):
        m = d["region"] == g
        R["por_region"][g] = lm.comparar({k: v[m] for k, v in e.items()}, bloque[m], "maxima", "media")
    q = np.quantile(d["area"], [1 / 3, 2 / 3])
    for n, m in (("baja", d["area"] <= q[0]), ("media", (d["area"] > q[0]) & (d["area"] <= q[1])), ("alta", d["area"] > q[1])):
        R["por_area"][n] = lm.comparar({k: v[m] for k, v in e.items()}, bloque[m], "maxima", "media")
    (lm.AQUI / "lluvia_maxima_exploratorio.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(R, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:4])
