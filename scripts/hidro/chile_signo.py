"""Exploración: ¿la regla del cambio de signo habría evitado el daño en Chile, donde nació la idea? No confirma nada.

Uso: python chile_signo.py CARPETA_CAMELS_CL
"""
import json
import sys

import brasil_confiabilidad as bc
import chile_confiabilidad as cc
import numpy as np


def main(carpeta):
    d = cc.leer_cuencas(carpeta)
    V = cc.versiones(d)
    y, _ = cc.crecientes_chile(carpeta, d["id"])
    ok = np.isfinite(y)
    d, y = {k: (v[:, ok] if k == "tmpa_diaria" else v[ok]) for k, v in d.items()}, y[ok]
    V = {k: (x[ok], lam) for k, (x, lam) in V.items()}
    bc.TAMANOS, bc.ESTABLES, bc.BUFFER_KM = (50, 75), (50, 75), cc.BUFFER_KM
    s, R = bc.correr(d, y, V, cc.R2_COLOMBIA, 600), {}
    for n in bc.TAMANOS:
        w = np.maximum(s[n]["cuenta"], 1)
        base = (s[n]["suma"]["area"] / w).sum()
        R[n] = {"ganancia": {r: round(100 * float(1 - (s[n]["suma"][r] / w).sum() / base), 1) for r in bc.REGLAS},
                "versiones": {k: {"lambda": round(V[k][1], 2), "ganancia": round(100 * float(1 - (e2 / w).sum() / (e1 / w).sum()), 1), "veces_marcada": round(s[n]["cambios"][k], 2)} for k, (e1, e2) in s[n]["por_v"].items()}}
    (cc.AQUI / "chile_signo_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for n in R:
        print(n, R[n]["ganancia"])
        print("  ", {k: tuple(v.values()) for k, v in R[n]["versiones"].items()})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1])
