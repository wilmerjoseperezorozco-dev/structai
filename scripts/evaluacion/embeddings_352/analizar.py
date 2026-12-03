"""Análisis prerregistrado de #352 sobre resultado_{V,A,B,C}.json.

R1 (cada X frente a V): ΔR@4 en T > 0 con McNemar exacto y Holm sobre las comparaciones (α = 0,05), y en N no se
pierden más de 2 casos que V acertaba. Espacio: descalificada si lleva la base por encima de 450 MB (hoy ~263 MB).
Elección: mayor ΔR@4 entre las que cumplen; si dos están a menos de 0,02, se prefiere C. Si ninguna cumple, nada cambia.
"""
from __future__ import annotations

import json
import sys

import numpy as np

from comun import CORTE, RAIZ, SALIDA, cargar_indice
from opciones import LARGO, ventanas

sys.path.insert(0, str(RAIZ / "packages" / "eval-stats" / "src"))
from estadistica import holm, ic_wilson, mcnemar_exacto  # noqa: E402

ALFA, MAX_PERDIDAS_N, TOPE_MB, BASE_MB = 0.05, 2, 450.0, 263.0
# Bytes por fila en Postgres, estimados: vector(384) = 4·384 + 8; tupla ≈ 60; HNSW medido = 31 MB / 26 808 vectores.
B_VECTOR, B_TUPLA, B_HNSW = 4 * 384 + 8, 60, 31e6 / 26808


def espacio_mb(op: str, idx) -> dict:
    largos600 = [i for i in range(idx.n) if len(idx.contenidos[i] or "") > CORTE]
    if op == "A":
        piezas = [p for i in largos600 for p in ventanas(idx.contenidos[i])]
        extra_filas = len(piezas) - len(largos600)
        bytes_texto = sum(len(p.encode("utf-8")) for p in piezas) - sum(len(idx.contenidos[i].encode("utf-8")) for i in largos600)
        extra = extra_filas * (B_VECTOR + B_TUPLA + B_HNSW) + bytes_texto
        return {"filas_extra": extra_filas, "mb_extra": extra / 1e6}
    if op == "B":
        largos500 = [i for i in range(idx.n) if len(idx.contenidos[i] or "") > LARGO]
        n_v = sum(len(ventanas(idx.contenidos[i])) for i in largos500)
        extra = n_v * (B_VECTOR + B_TUPLA + 16 + B_HNSW)  # tabla aparte de ventanas: vector + id del fragmento
        return {"vectores_extra": n_v, "mb_extra": extra / 1e6}
    return {"mb_extra": 0.0}


def main(opciones: list[str]) -> dict:
    res = {op: json.loads((SALIDA / f"resultado_{op}.json").read_text(encoding="utf-8")) for op in ["V", *opciones]}
    v = res["V"]
    idx = cargar_indice()
    out = {"V": {"t_r4": sum(x["acierto4"] for x in v["t"]) / len(v["t"]), "n_aciertos": sum(x["acierto"] for x in v["n"])}}
    comp, pv = [], []
    for op in opciones:
        r = res[op]
        assert [x["n"] for x in r["t"]] == [x["n"] for x in v["t"]]
        rutas_distintas = [x["n"] for x, y in zip(v["t"], r["t"]) if x["dominio"] != y["dominio"]] + \
                          [y["pregunta"][:40] for x, y in zip(v["n"], r["n"]) if x["dominio"] != y["dominio"]]
        a = [x["acierto4"] for x in v["t"]]
        b = [x["acierto4"] for x in r["t"]]
        mc = mcnemar_exacto(a, b)
        perdidas = [y["pregunta"][:70] for x, y in zip(v["n"], r["n"]) if x["acierto"] and not y["acierto"]]
        ganadas = [y["pregunta"][:70] for x, y in zip(v["n"], r["n"]) if y["acierto"] and not x["acierto"]]
        esp = espacio_mb(op, idx)
        k = sum(b)
        comp.append({"opcion": op, "t_r4": k / len(b), "t_r4_ic95": ic_wilson(k, len(b)), "delta_r4": mc["diff_prop"],
                     "mcnemar": mc, "densa_r4": float(np.mean([x["densa_r4"] for x in r["t"]])),
                     "densa_r20": float(np.mean([x["densa_r20"] for x in r["t"]])),
                     "n_aciertos": sum(y["acierto"] for y in r["n"]), "n_perdidas": perdidas, "n_ganadas": ganadas,
                     "rutas_distintas_a_V": rutas_distintas, "espacio": esp,
                     "base_estimada_mb": BASE_MB + esp["mb_extra"],
                     "latencia_vector_consulta_s": r["latencia_vector_consulta_s"],
                     "segundos_preparacion": r["segundos_preparacion"]})
        pv.append(mc["p"])
    for c, p_holm in zip(comp, holm(pv)):
        c["p_holm"] = p_holm
        c["cumple_r1"] = bool(c["delta_r4"] > 0 and p_holm < ALFA and len(c["n_perdidas"]) <= MAX_PERDIDAS_N)
        c["cumple_espacio"] = c["base_estimada_mb"] <= TOPE_MB
    out["V"].update(densa_r4=float(np.mean([x["densa_r4"] for x in v["t"]])),
                    densa_r20=float(np.mean([x["densa_r20"] for x in v["t"]])),
                    t_r4_ic95=ic_wilson(round(out["V"]["t_r4"] * len(v["t"])), len(v["t"])),
                    latencia_vector_consulta_s=v["latencia_vector_consulta_s"])
    validas = sorted([c for c in comp if c["cumple_r1"] and c["cumple_espacio"]], key=lambda c: -c["delta_r4"])
    eleccion = None
    if validas:
        eleccion = validas[0]["opcion"]
        c_ok = next((c for c in validas if c["opcion"] == "C"), None)
        if c_ok and validas[0]["delta_r4"] - c_ok["delta_r4"] < 0.02:
            eleccion = "C"
    out.update(comparaciones=comp, eleccion=eleccion, opciones_medidas=opciones,
               rutas_por_metodo_V={m: sum(x["metodo_enrutamiento"] == m for x in v["t"]) for m in {x["metodo_enrutamiento"] for x in v["t"]}})
    return out


if __name__ == "__main__":
    r = main(sys.argv[1:])
    (SALIDA / "analisis.json").write_text(json.dumps(r, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(json.dumps({"V": r["V"], "eleccion": r["eleccion"], **{c["opcion"]: {k: c[k] for k in
          ("t_r4", "delta_r4", "p_holm", "n_aciertos", "cumple_r1", "cumple_espacio", "base_estimada_mb", "densa_r4", "densa_r20")}
          | {"n_perdidas": len(c["n_perdidas"]), "rutas_distintas": len(c["rutas_distintas_a_V"])} for c in r["comparaciones"]}},
                     ensure_ascii=False, indent=1, default=float))
