"""#334: re-correr #324 con la búsqueda de columna extendida (PASOS_EXTRA mínimo + paciencia) y comparar con #324.

Misma población (25 edificios, grupos falla/cambia de #324) y mismos brazos (sin_viento, W36D). La referencia es
data/memorias_sinteticas/f1_324/brazos.csv, generada con PASOS_EXTRA = 4 sin extensión.
Ver docs/memoria_calculo/PRERREGISTRO_334_BUSQUEDA_EXTENDIDA.md.

Uso:  python -I scripts/memorias_sinteticas/viento_334.py [--piloto 1] [--hilos 6] [--hasta 22:45]
Salida: data/memorias_sinteticas/f1_334/{brazos.csv, resultados_334.json}
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import csv
import dataclasses
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import confiabilidad_f3 as f3  # noqa: E402

RAIZ = f3.RAIZ
DATOS = RAIZ / "data" / "memorias_sinteticas"
BRAZOS = ("sin_viento", "W36D")
CAMPOS = ["id", "grupo", "brazo", "N", "h_m", "estado", "encontrado", "c_inferior_mm", "c_superior_mm", "b_viga_mm",
          "h_viga_mm", "costo_cop", "evaluaciones_diseno", "pasos_sobre_deriva", "hd_incompletos", "hd_total",
          "motivo", "segundos"]


def referencia() -> dict[tuple[str, str], dict]:
    with (DATOS / "f1_324" / "brazos.csv").open(encoding="utf-8") as f:
        return {(r["id"], r["brazo"]): r for r in csv.DictReader(f)}


def evaluar(t: dict) -> dict:
    sys.path.insert(0, str(RAIZ / "packages" / "orquestador"))
    from src import diseno_edificio_3d as de, optimizar_edificio_3d as op
    t0 = time.time()
    base = f3._proyecto(de, t)
    if t["brazo"] == "W36D":
        base = dataclasses.replace(base, viento=de.VientoB6(v_m_s=36.0, exposicion="D"))
    fila = {"id": t["id"], "grupo": t["grupo"], "brazo": t["brazo"], "N": t["N"], "h_m": int(t["N"]) * float(t["hp_m"])}
    try:
        r = op.optimizar(base)
    except Exception as ex:                                            # noqa: BLE001
        return {**fila, "estado": f"error: {type(ex).__name__}: {ex}"[:200], "segundos": round(time.time() - t0, 1)}
    fila |= {"estado": "ok", "encontrado": r.mejor is not None, "evaluaciones_diseno": r.evaluaciones_diseno,
             "hd_incompletos": sum(bool(c.get("busqueda_incompleta")) for c in r.candidatos),
             "hd_total": len(r.candidatos), "motivo": r.motivo_sin_solucion[:200], "segundos": round(time.time() - t0, 1)}
    if r.mejor is not None:
        cand = min((c for c in r.candidatos if c.get("c") is not None), key=lambda c: c["costo_cop"])
        n = int(t["N"])
        fila |= {"c_inferior_mm": cand["c"], "c_superior_mm": max(300.0, cand["c"] - cand["delta"]) if n > 1 else cand["c"],
                 "h_viga_mm": cand["h"], "b_viga_mm": max(300.0, 50.0 * -(-cand["h"] / 2 // 50)),
                 "costo_cop": r.mejor.cantidades["costo_cop"], "pasos_sobre_deriva": cand["pasos_sobre_deriva"]}
        if t["brazo"] == "W36D" and not (r.mejor.viento or {}).get("evaluado"):
            fila["estado"] = "error: el diseño elegido no evaluó viento"
    return fila


def _secc(r: dict) -> tuple:
    return tuple(round(float(r[k])) for k in ("c_inferior_mm", "c_superior_mm", "h_viga_mm"))


def resumir(filas: list[dict]) -> dict:
    ref = referencia()
    nuevo = {(f["id"], f["brazo"]): f for f in filas}
    ok = [k for k, f in nuevo.items() if f["estado"] == "ok" and k in ref and ref[k]["estado"] == "ok"]
    out = {"prerregistro": "docs/memoria_calculo/PRERREGISTRO_334_BUSQUEDA_EXTENDIDA.md",
           "errores": [(f["id"], f["brazo"], f["estado"]) for f in filas if f["estado"] != "ok"]}
    cambios, ahorro = {}, {}
    for k in ok:
        a, b = ref[k], nuevo[k]
        if a["encontrado"] == "True" and b["encontrado"] == "True":
            ahorro[k] = float(b["costo_cop"]) / float(a["costo_cop"]) - 1
            if _secc(a) != _secc(b):
                cambios[f"{k[0]} {k[1]}"] = {"324": _secc(a), "334": _secc(b), "costo_rel": round(ahorro[k], 4)}
    out["P1_mas_caro_que_324"] = [f"{k[0]} {k[1]}" for k, v in ahorro.items() if v > 1e-9]
    out["P2_sin_viento_igual_a_324"] = {"k": sum(1 for k in ok if k[1] == "sin_viento" and f"{k[0]} sin_viento" not in cambios),
                                        "n": sum(1 for k in ok if k[1] == "sin_viento")}
    out["P3_1729_W36D"] = {"secciones": _secc(nuevo[("1729", "W36D")]) if ("1729", "W36D") in nuevo else None,
                           "costo_cop": float(nuevo[("1729", "W36D")]["costo_cop"]) if ("1729", "W36D") in nuevo else None}
    w_mas_barato = [k for k, v in ahorro.items() if k[1] == "W36D" and v < -1e-9]
    out["P4_W36D_mas_baratos"] = {"k": len(w_mas_barato), "ids": [k[0] for k in w_mas_barato]}
    out["P5_mayor_reduccion"] = min(ahorro.values()) if ahorro else None
    # R2 y R4 de #324 re-evaluados con los mismos criterios
    falla = [k[0] for k in ok if k[1] == "W36D" and nuevo[k]["grupo"] == "falla"]
    enc = [i for i in falla if nuevo[(i, "W36D")]["encontrado"] == "True" and nuevo[(i, "sin_viento")]["encontrado"] == "True"]
    sob = np.array([float(nuevo[(i, "W36D")]["costo_cop"]) / float(nuevo[(i, "sin_viento")]["costo_cop"]) - 1 for i in enc])
    out["R1_falla_encontrado"] = {"k": len(enc), "n": len(falla)}
    out["R2_sobrecosto_falla"] = {"mediana": float(np.median(sob)) if len(sob) else None,
                                  "min": float(sob.min()) if len(sob) else None, "max": float(sob.max()) if len(sob) else None}
    out["R4_sube_columna_inferior"] = {"k": sum(float(nuevo[(i, "W36D")]["c_inferior_mm"]) > float(nuevo[(i, "sin_viento")]["c_inferior_mm"]) for i in enc),
                                       "de": len(enc)}
    ev_ref = sum(int(ref[k]["evaluaciones_diseno"]) for k in ok)
    ev_new = sum(int(nuevo[k]["evaluaciones_diseno"]) for k in ok)
    out["P6_evaluaciones"] = {"324": ev_ref, "334": ev_new, "razon": ev_new / ev_ref if ev_ref else None}
    out["P7_corridas_con_hd_incompleto"] = {"k": sum(int(nuevo[k]["hd_incompletos"] or 0) > 0 for k in ok), "n": len(ok)}
    out["cambios_de_seccion"] = cambios
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--piloto", type=int, default=0)
    ap.add_argument("--hilos", type=int, default=6)
    ap.add_argument("--hasta", default=None)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    grupos = {i: r["grupo"] for (i, _), r in referencia().items()}
    with (DATOS / "corpus.csv").open(encoding="utf-8") as f:
        casos = [{**r, "grupo": grupos[r["id"]]} for r in csv.DictReader(f) if r["id"] in grupos]
    print(f"{len(casos)} edificios ({sum(c['grupo'] == 'falla' for c in casos)} fallan)", flush=True)
    if a.piloto:
        casos = [c for c in casos if c["id"] != "1729"][:a.piloto]  # el piloto no mira el caso de P3
    trabajos = sorted(({**c, "brazo": b} for c in casos for b in BRAZOS), key=lambda t: -float(t["segundos"]))
    out = DATOS / "f1_334" / ("piloto" if a.piloto else "")
    out.mkdir(parents=True, exist_ok=True)
    ruta = out / "brazos.csv"
    hechos = set()
    if ruta.exists():
        with ruta.open(encoding="utf-8") as f:
            hechos = {(r["id"], r["brazo"]) for r in csv.DictReader(f)}
    pend = [t for t in trabajos if (t["id"], t["brazo"]) not in hechos]
    print(f"{len(hechos)} hechos, {len(pend)} pendientes", flush=True)
    t0 = time.time()
    if pend:
        with Pool(a.hilos) as pool, ruta.open("a", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=CAMPOS, extrasaction="ignore")
            if not hechos:
                w.writeheader()
            for k, fila in enumerate(pool.imap_unordered(evaluar, pend, chunksize=1), 1):
                w.writerow(fila)
                f.flush()
                print(f"{k}/{len(pend)} en {time.time() - t0:.0f} s ({fila['id']} {fila['brazo']} {fila['estado'][:30]})", flush=True)
                if a.hasta and time.strftime("%H:%M") >= a.hasta:
                    print("hora límite: se detiene (reanudable)", flush=True)
                    pool.terminate()
                    return
    if a.piloto:
        return
    with ruta.open(encoding="utf-8") as f:
        res = resumir(list(csv.DictReader(f)))
    res["segundos"] = round(time.time() - t0, 1)
    (out / "resultados_334.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "errores"}, ensure_ascii=False)[:4000])


if __name__ == "__main__":
    main()
