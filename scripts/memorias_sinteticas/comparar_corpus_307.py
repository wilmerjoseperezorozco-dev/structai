"""#307: qué cambió entre el corpus de noviembre y el de diciembre de 2026. Descriptivo, sin hipótesis.

Uso:  python scripts/memorias_sinteticas/comparar_corpus_307.py [--salida JSON]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
D = RAIZ / "data" / "memorias_sinteticas"
ENTRADAS = ("N", "vanos_x", "vanos_y", "Lx_m", "Ly_m", "hp_m", "aa", "av", "perfil", "uso", "L_kpa", "D_kpa", "fc_mpa", "zona")
MEDIDAS = ("y_costo_cop_m2", "y_acero_kg_m2", "y_concreto_m3_m2", "y_uso_deriva")


def leer(ruta: Path) -> dict[str, dict]:
    with ruta.open(encoding="utf-8") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def comparar(antes: dict[str, dict], ahora: dict[str, dict]) -> dict:
    """Solo tiene sentido con los mismos casos: exige ids y entradas iguales."""
    if antes.keys() != ahora.keys():
        raise ValueError("Los dos corpus no tienen los mismos casos")
    distintos = [i for i in antes if any(antes[i][k] != ahora[i][k] for k in ENTRADAS)]
    if distintos:
        raise ValueError(f"{len(distintos)} casos cambiaron de entradas, p. ej. {distintos[0]}")
    pares = [i for i in antes if antes[i]["estado"] == ahora[i]["estado"] == "ok"]

    def cambios(ids: list[str]) -> dict:
        out: dict = {"n": len(ids)}
        for m in MEDIDAS:
            r = np.array([float(ahora[i][m]) / float(antes[i][m]) - 1 for i in ids]) * 100
            out[m] = {"mediana_pct": round(float(np.median(r)), 2), "p10": round(float(np.percentile(r, 10)), 2),
                      "p90": round(float(np.percentile(r, 90)), 2)} if len(r) else None
        out["misma_seccion"] = sum(all(antes[i][k] == ahora[i][k] for k in antes[i] if k.endswith("_mm")) for i in ids)
        return out
    return {"casos": len(antes), "estados": {f"{a} -> {b}": n for (a, b), n in
                                             sorted(Counter((antes[i]["estado"], ahora[i]["estado"]) for i in antes).items())},
            "todos": cambios(pares), "por_zona": {z: cambios([i for i in pares if antes[i]["zona"] == z])
                                                  for z in sorted({antes[i]["zona"] for i in pares})}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--antes", type=Path, default=D / "corpus.csv")
    ap.add_argument("--ahora", type=Path, default=D / "corpus_2026_12" / "corpus.csv")
    ap.add_argument("--salida", type=Path, default=D / "corpus_2026_12" / "comparacion_noviembre.json")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    r = comparar(leer(a.antes), leer(a.ahora))
    a.salida.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(r, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
