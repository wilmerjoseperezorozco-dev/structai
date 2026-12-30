"""Exploración posterior a la prueba de Chile: de dónde sale la ventaja y por qué falló H3. No confirma nada.

Uso: python chile_exploratorio.py CARPETA_CAMELS_CL
Informe: docs/investigacion/RESULTADOS_CONFIABILIDAD_CHILE.md
"""
from __future__ import annotations

import json
import sys

import chile_confiabilidad as cc
import numpy as np

LAMBDAS, ALCANCE_KM, CAMPOS = (0.05, 0.1, 0.2, 0.3, 0.4, 0.6), 300.0, 6


def campo(D, rng, alcance=ALCANCE_KM):
    """Campo normal con correlación exp(-d/alcance): un error que se parece entre vecinos."""
    return np.linalg.cholesky(np.exp(-D / alcance) + 1e-8 * np.eye(len(D))) @ rng.normal(size=len(D))


def con_error(x, lam, error):
    """x con un error de la forma dada y confiabilidad `lam`; con 0 queda solo el error."""
    e = (error - error.mean()) / error.std()
    return e if lam == 0 else x + e * x.std() * np.sqrt(1 / lam - 1)


def main(carpeta):
    from ic90_regional import distancias_km
    d = cc.leer_cuencas(carpeta)
    V = cc.versiones(d)
    y, _ = cc.crecientes_chile(carpeta, d["id"])
    ok = np.isfinite(y)
    d, y = {k: (v[:, ok] if k == "tmpa_diaria" else v[ok]) for k, v in d.items()}, y[ok]
    V = {k: (x[ok], lam) for k, (x, lam) in V.items()}
    R, util = {}, {k: v for k, v in V.items() if v[1] >= 0.5}
    s = cc.correr(d, y, util, 400)
    R["solo_las_10_utiles"] = {n: {"previa_menos_siempre": 100 * float(((s[n]["suma"]["previa"] - s[n]["suma"]["siempre"]) / np.maximum(s[n]["cuenta"], 1)).sum()
                                                                      / (s[n]["suma"]["area"] / np.maximum(s[n]["cuenta"], 1)).sum())} for n in cc.TAMANOS}
    D, rng, ref = distancias_km(d["gauge_lat"], d["gauge_lon"]), np.random.default_rng(cc.SEMILLA + 9), V["cr2met"][0]
    W = {f"{t}|{lam}|{j}": (con_error(ref, lam, campo(D, rng) if t == "vecinos" else rng.normal(size=len(y))), lam) for t in ("suelto", "vecinos") for lam in (0.0, *LAMBDAS) for j in range(CAMPOS)}
    s = cc.correr(d, y, W, 150)
    R["error"] = []
    for n in cc.TAMANOS:
        w = np.maximum(s[n]["cuenta"], 1)
        g = {k: 100 * (1 - (e2 / w).sum() / (e1 / w).sum()) for k, (e1, e2) in s[n]["por_v"].items()}
        for t in ("suelto", "vecinos"):
            for lam in (0.0, *LAMBDAS):
                R["error"].append({"n": n, "error": t, "lambda": lam, "ganancia": float(np.mean([g[f"{t}|{lam}|{j}"] for j in range(CAMPOS)]))})
    (cc.AQUI / "chile_exploratorio_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(R["solo_las_10_utiles"]))
    for n in cc.TAMANOS:
        for t in ("suelto", "vecinos"):
            print(n, t, [(f["lambda"], round(f["ganancia"], 1)) for f in R["error"] if f["n"] == n and f["error"] == t])
    r2 = 0.722
    print("umbral de λ con R² de Chile", {n: round((1 - (n - 4) / (n - 3)) / r2, 3) for n in cc.TAMANOS}, "con el de Colombia", {n: round((1 / (n - 3)) / cc.R2_COLOMBIA, 2) for n in cc.TAMANOS})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1])
