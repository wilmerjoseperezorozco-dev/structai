"""#307, puerta Q3: el estimador corregido contra muestreo direccional en columnas al azar del corpus nuevo.

Uso:  python scripts/memorias_sinteticas/verificar_columnas_307.py --corpus CSV --salida JSON [--hilos 8]
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import csv
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import confiabilidad_f3b as f3b  # noqa: E402

SEMILLA = 3072
N_COLUMNAS = 200
N_DIRECCIONES = 100_000
TOL, FRACCION = 0.10, 0.95
VAR = f3b.VARIANTES["central"]


def una_columna(c: dict) -> dict | None:
    """Una columna al azar del edificio, entre las que quedan bajo el techo de β. None si no hay."""
    fila, elementos = f3b.elementos_de(c)
    cols = [(i, g) for i, (g, tipo, _) in enumerate(elementos) if tipo == "columna"]
    if fila["estado"] != "ok" or not cols:
        return None
    for k in np.random.default_rng([SEMILLA, int(c["id"])]).permutation(len(cols)):
        i, g = cols[k]
        r = f3b._beta_elemento_2(g, VAR, np.random.default_rng([SEMILLA, int(c["id"]), i]))
        if r["techo"]:
            continue
        pf, cov = f3b.e2.direccional(lambda u: g(f3b._x_de_u(VAR, u)), len(f3b.VARS), N_DIRECCIONES,
                                     np.random.default_rng([SEMILLA, int(c["id"]), i, 1]))
        return {"id": c["id"], "elem": i, "beta": r["beta"], "cov": r["cov"], "form": r["form"],
                "beta_direccional": float(-f3b.ndtri(pf)) if pf > 0 else None, "cov_direccional": cov if pf > 0 else None}
    return None


def puerta(filas: list[dict]) -> dict:
    """Sin β direccional cuenta como desacuerdo."""
    d = [abs(f["beta"] - f["beta_direccional"]) if f["beta_direccional"] is not None else float("inf") for f in filas]
    fr = sum(x <= TOL for x in d) / len(d) if d else 0.0
    fin = [x for x in d if x != float("inf")]
    return {"n": len(d), "frac_dif_hasta_0_10": fr, "mediana_dif": float(np.median(fin)) if fin else None, "max_dif": max(fin, default=None),
            "sin_direccional": len(d) - len(fin), "cumple": len(d) >= 100 and fr >= FRACCION}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", type=Path, required=True)
    ap.add_argument("--salida", type=Path, required=True)
    ap.add_argument("--hilos", type=int, default=8)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    with a.corpus.open(encoding="utf-8") as f:
        casos = sorted((r for r in csv.DictReader(f) if r["estado"] == "ok"), key=lambda r: int(r["id"]))
    orden = np.random.default_rng(SEMILLA).permutation(len(casos))
    filas: list[dict] = []
    with Pool(a.hilos) as pool:
        for r in pool.imap(una_columna, [casos[k] for k in orden]):
            if r is not None:
                filas.append(r)
            if len(filas) == N_COLUMNAS:
                pool.terminate()
                break
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(json.dumps({**puerta(filas), "columnas": filas}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print({k: v for k, v in puerta(filas).items()})


if __name__ == "__main__":
    main()
