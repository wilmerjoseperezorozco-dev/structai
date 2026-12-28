"""Reconstruye las constantes del motor graduado motor-aquai/src/caudal_regional.py (B0 de #151).

Usa solo archivos versionados: scripts/satelite/frecuencia_crecientes_ideam.json y scripts/hidro/cuencas_estaciones.csv,
con los mismos filtros de regionalizacion_validacion.py (rep ≤ 0,10, n ≥ 30, variante r1500, sin motivo de exclusión).
Uso: python scripts/hidro/caudal_especifico_b0.py   → imprime q_T, r5 y r95 por periodo y verifica que haya 257 estaciones.
"""
import csv
import json
import math
import statistics
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def percentil(xs, p):
    xs = sorted(xs)
    k = (len(xs) - 1) * p / 100
    f, c = math.floor(k), math.ceil(k)
    return xs[f] if f == c else xs[f] + (xs[c] - xs[f]) * (k - f)


def main():
    fq = {e["codigo"]: e for e in json.loads((AQUI.parent / "satelite" / "frecuencia_crecientes_ideam.json").read_text(encoding="utf-8"))
          if e["rep"] <= 0.10 and e["n"] >= 30}
    with open(AQUI / "cuencas_estaciones.csv", encoding="utf-8") as f:
        filas = [r for r in csv.DictReader(f) if r["variante"] == "r1500" and not r["motivo_exclusion"] and r["codigo"] in fq]
    assert len(filas) == 257, len(filas)
    for T in (2, 5, 10, 25, 50):
        Q = [float(fq[r["codigo"]]["q_gev"][str(T)]) for r in filas]
        A = [float(r["area_km2"]) for r in filas]
        q = statistics.median(qq / a for qq, a in zip(Q, A))
        res = [math.log(qq / (q * a)) for qq, a in zip(Q, A)]
        print(f"T={T}: q={q!r} r5={percentil(res, 5)!r} r95={percentil(res, 95)!r}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
