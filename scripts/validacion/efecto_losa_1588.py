"""Cuánto cambian los diseños del corpus al repartir bien la losa (#1588). EXPLORATORIO: descriptivo, sin hipótesis.

Vuelve a verificar, con las mismas secciones, una muestra al azar de edificios que cumplían. El motor se toma de `--motor`
(otra copia del repositorio sirve para medir el código anterior).
Uso: python -X utf8 scripts/validacion/efecto_losa_1588.py --salida antes.json --motor RUTA [--losa una_x una_y]
"""
import argparse
import csv
import json
import random
import sys
from multiprocessing import Pool
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]


def _iniciar(motor: str):
    global de, f3
    sys.path[:0] = [str(Path(motor) / "packages" / "orquestador"), str(RAIZ / "scripts" / "memorias_sinteticas")]
    from src import diseno_edificio_3d
    import confiabilidad_f3
    de, f3 = diseno_edificio_3d, confiabilidad_f3


def _uno(arg):
    import dataclasses
    fila, losas = arg
    p = f3._proyecto(de, fila)
    out = {"id": fila["id"], "aa": float(fila["aa"])}
    for losa in losas:
        inf = de.disenar_edificio(p if losa == "sin_declarar" else dataclasses.replace(p, losa=losa))
        out[losa] = {"cumple": inf.cumple, "fallas_viga": sum("Vigas" in f for f in inf.fallas),
                     "M_neg": max(v["demanda"]["M_neg_apoyo"] for v in inf.vigas),
                     "M_pos": max(v["demanda"]["M_pos_vano"] for v in inf.vigas),
                     "acero_kg": inf.cantidades["acero_kg"] if inf.cumple else None}
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--motor", default=str(RAIZ))
    ap.add_argument("--losa", nargs="*", default=[])
    ap.add_argument("--n", type=int, default=240)
    ap.add_argument("--procesos", type=int, default=4)
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    with open(RAIZ / "data" / "memorias_sinteticas" / "corpus_2026_12" / "corpus.csv", encoding="utf-8") as f:
        filas = [r for r in csv.DictReader(f) if r["estado"] == "ok"]
    muestra = random.Random(1588).sample(filas, a.n)
    with Pool(a.procesos, _iniciar, (a.motor,)) as pool:
        r = pool.map(_uno, [(x, ["sin_declarar", *a.losa]) for x in muestra], chunksize=4)
    Path(a.salida).write_text(json.dumps(r, indent=0) + "\n", encoding="utf-8", newline="\n")
