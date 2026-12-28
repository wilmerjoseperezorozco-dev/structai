"""Evalúa los factores F0 a F4 del prerregistro. Lee la copia local de la base (no se versiona).

Uso: python -X utf8 evaluar.py CARPETA_PARQUET
"""
import json
import math
import sys
from pathlib import Path
from statistics import median

import polars as pl

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[2]
sys.path.insert(0, str(AQUI))
from indices import factor_grupo, factor_insumo  # noqa: E402
from parejas import IAD, MERCADO  # noqa: E402


def cargar(carpeta):
    q = pl.read_parquet(f"{carpeta}/apu_insumos_referencia.parquet").filter(pl.col("precio_unitario_real") > 0)
    viejo = q.filter(pl.col("tipo_fuente") == "catalogo_structai")
    invias = q.filter(pl.col("tipo_fuente") == "invias_regional")
    iad = pl.read_parquet(f"{carpeta}/apu_precios_nacional_detalle.parquet").filter(pl.col("precio_valido") & ~pl.col("precio_sospechoso").fill_null(False))
    fuentes = json.loads((RAIZ / "packages/motor-apu/data/precios_fuentes.json").read_text(encoding="utf-8"))
    fuentes = {**fuentes["actualizados"], **fuentes["confirmados"]}
    p18 = lambda nombres: median(x for n in nombres for x in viejo.filter(pl.col("insumo") == n)["precio_unitario_real"].unique().to_list())
    def p26(origen):
        tipo, clave = origen
        if tipo == "fuentes":
            return math.exp(median(math.log(f["precio_cop"]) for f in fuentes[clave] if "catálogo" not in f["fuente"]))
        return invias.filter(pl.col("insumo") == clave)["precio_unitario_real"].median()
    filas = {"A": [], "B": []}
    for conjunto, lista, precio in (("A", IAD, lambda n: iad.filter(pl.col("item_no") == n)["precio_sin_iva"].median()), ("B", MERCADO, p26)):
        for nombres, ref, familia, indice, k in lista:
            try:
                viejo_, nuevo = p18(nombres), precio(ref)
            except Exception as e:                              # pareja sin precio: se declara, no se rellena
                print("SIN PRECIO", conjunto, nombres[0], ref, type(e).__name__)
                continue
            if nuevo is None:
                print("SIN PRECIO", conjunto, nombres[0], ref)
                continue
            filas[conjunto].append((nombres[0], familia, indice, nuevo / (viejo_ * k)))
    return filas


def errores(filas, aprende):
    """|ln(obs/pred)| por candidato; el nivel de F4 se aprende de `aprende` sin la familia evaluada."""
    grupo = lambda i: i if i in ("Equipo", "Mano de obra") else "Materiales"
    out = {k: [] for k in ("F0", "F1", "F2", "F3g", "F3", "F4")}
    for _, fam, ind, obs in filas:
        c = math.exp(median(math.log(o / factor_insumo(i)) for _, f, i, o in aprende if f != fam))
        pred = {"F0": 1.0, "F1": 1.82, "F2": factor_grupo("Total"), "F3g": factor_grupo(grupo(ind)), "F3": factor_insumo(ind), "F4": factor_insumo(ind) * c}
        for k, v in pred.items():
            out[k].append(math.log(obs / v))
    return out


def cuantil(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, math.ceil(q * (len(xs) + 1)) - 1)]


if __name__ == "__main__":
    f = cargar(sys.argv[1])
    for g in ("Total", "Materiales", "Mano de obra", "Equipo"):
        print(g, round(factor_grupo(g), 3))
    for i in ("Cemento", "Acero corrugado", "Malla", "Alambre", "Concreto común", "Elementos metálicos", "Formaleta y accesorios", "Oficial", "Ayudante", "Maestro"):
        print("  ", i, round(factor_insumo(i), 3))
    for c in ("B", "A"):
        obs = [x[3] for x in f[c]]
        print(f"\n== {c}: {len(obs)} parejas, {len({x[1] for x in f[c]})} familias; cociente observado: mediana {median(obs):.2f}, p10 {cuantil(obs, .1):.2f}, p90 {cuantil(obs, .9):.2f}")
        for k, e in errores(f[c], f["B"]).items():
            print(f"  {k:4s} error mediano {median(map(abs, e)):.3f}  sesgo {math.exp(median(e)):.2f}  p80 |e| {cuantil(list(map(abs, e)), .8):.3f}")
    for k in ("F1", "F2", "F3", "F4"):
        e = errores(f["B"], f["B"])[k]
        fam = [x[1] for x in f["B"]]
        dentro = [abs(v) <= cuantil([abs(w) for w, g in zip(e, fam) if g != fa], .8) for v, fa in zip(e, fam)]
        r = cuantil(list(map(abs, e)), .8)
        ea = errores(f["A"], f["B"])[k]
        print(f"rango 80 % {k}: ×/÷ {math.exp(r):.2f}; cobertura B sin su familia {sum(dentro)}/{len(dentro)}; en A {sum(abs(v) <= r for v in ea)}/{len(ea)}")
    import random
    fams = sorted({x[1] for x in f["B"]})
    rng, gana = random.Random(2018), {"F1": [], "F2": [], "F3": []}
    for _ in range(4000):
        m = [x for i, fam in enumerate(rng.choices(fams, k=len(fams))) for x in ((n, f"{fam}", ind, o) for n, fa, ind, o in f["B"] if fa == fam)]
        if len({x[1] for x in m}) < 3:
            continue
        e = errores(m, m)
        for k in gana:
            gana[k].append(median(map(abs, e[k])) - median(map(abs, e["F4"])))
    for k, v in gana.items():
        print(f"ventaja de F4 sobre {k}: mediana {median(v):.3f}, 90 % [{cuantil(v, .05):.3f}; {cuantil(v, .95):.3f}], F4 mejor en {sum(x > 0 for x in v) / len(v):.0%}")
    print("c =", round(math.exp(median(math.log(o / factor_insumo(i)) for _, _, i, o in f["B"])), 3))
    for c in ("B", "A"):
        print("\n", c, *[f"{n[:38]} | {i[:12]} | {o:.2f}" for n, _, i, o in f[c]], sep="\n   ")
