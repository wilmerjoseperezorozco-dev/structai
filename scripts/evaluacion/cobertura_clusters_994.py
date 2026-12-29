"""Cobertura real del IC 95 % de `bootstrap_por_cluster` según el número de clústeres (#994).

Simula y_ij = u_j + e_ij con media 0 y correlación intraclase ICC, clústeres iguales o desiguales, y cuenta cuántas veces
el intervalo percentil contiene la media verdadera. Uso: python scripts/evaluacion/cobertura_clusters_994.py
Salida: cobertura_clusters_994.json. Con 2000 réplicas el error estándar de una cobertura de 0,95 es 0,005.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

REPLICAS, REMUESTREOS = 2000, 999


def cobertura(k: int, tamanos: np.ndarray, icc: float, rng: np.random.Generator) -> float:
    """Misma cuenta que bootstrap_por_cluster (sumas y conteos por clúster), vectorizada sobre las réplicas."""
    u = rng.normal(0, np.sqrt(icc), (REPLICAS, k))
    medias = u + rng.normal(0, 1, (REPLICAS, k)) * np.sqrt((1 - icc) / tamanos)
    sumas = medias * tamanos
    dentro = 0
    for s in sumas:
        idx = rng.integers(0, k, (REMUESTREOS, k))
        lo, hi = np.quantile(s[idx].sum(1) / tamanos[idx].sum(1), [0.025, 0.975])
        dentro += lo <= 0.0 <= hi
    return dentro / REPLICAS


def main() -> None:
    rng = np.random.default_rng(20261225)
    filas = []
    for k in (2, 3, 5, 8, 10, 15, 20, 30, 50):
        for forma in ("iguales", "desiguales"):
            t = np.full(k, 20.0) if forma == "iguales" else np.round(np.geomspace(5, 80, k))
            for icc in (0.05, 0.3):
                filas.append({"clusters": k, "tamanos": forma, "icc": icc, "cobertura": round(cobertura(k, t, icc, rng), 4)})
        print(k, [f["cobertura"] for f in filas[-4:]], flush=True)
    Path(__file__).with_suffix(".json").write_text(json.dumps(
        {"nominal": 0.95, "replicas": REPLICAS, "remuestreos": REMUESTREOS, "resultados": filas}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
