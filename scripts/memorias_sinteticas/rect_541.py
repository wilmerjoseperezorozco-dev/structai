"""#541 F1: columnas rectangulares (brazo B) frente a solo cuadradas (brazo A) en los 25 edificios de #324/#334.

Preregistro: comentario F0 de #541 (2026-12-06) y su enmienda 1 (recargo de +15 % en la formaleta de columnas con
alguna cara ≥ 600 mm, en los dos brazos). Brazo `sin_viento`.

Por qué una sola corrida por edificio basta para los dos brazos:
- La búsqueda de `optimizar` no depende del costo: en cada ruta (h, Δ, forma) toma la primera c que cumple.
  El costo solo elige entre los diseños que cumplen.
- Las rutas cuadradas (forma 1) de la corrida con PROPORCIONES_RECT son las mismas que las de una corrida solo
  cuadrada. Brazo A = mínimo sobre los diseños cuadrados; brazo B = mínimo sobre todos.
- Por lo mismo, recalcular el costo de los mismos diseños con otro recargo (0/10/20 %) o solo con material equivale
  exactamente a re-optimizar con ese costo.
- Para comprobarlo, `--control ID` corre aparte el brazo A solo cuadrado de un edificio y compara.

Uso:  python -I scripts/memorias_sinteticas/rect_541.py [--piloto 1] [--hilos 6] [--hasta 22:45] [--control ID]
Salida: data/memorias_sinteticas/f1_541/{disenos.csv, edificios.csv, resultados_541.json}
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import csv
import dataclasses
import datetime as dt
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
SALIDA = DATOS / "f1_541"
RECARGOS = (0.0, 0.10, 0.15, 0.20)          # 0,15 = costo principal (enmienda 1); el resto, sensibilidad descriptiva
CAMPOS_ED = ["id", "N", "capacidad", "asimetria", "estado", "disenos", "evaluaciones_deriva", "evaluaciones_diseno",
             "segundos"]
CAMPOS_DIS = ["id", "h", "delta", "proporcion", "eje_largo", "c_corto_inf", "material_cop"] + \
             [f"costo_r{int(r * 100):02d}" for r in RECARGOS]


def asimetria(t: dict) -> float:
    """Índice preregistrado: máx(Σluces_x/Σluces_y, inverso, vanos_x/vanos_y, inverso)."""
    sx, sy = float(t["Lx_m"]) * int(t["vanos_x"]), float(t["Ly_m"]) * int(t["vanos_y"])
    vx, vy = int(t["vanos_x"]), int(t["vanos_y"])
    return max(sx / sy, sy / sx, vx / vy, vy / vx)


def _forma_ancha(inf, cara_mm: float, precio_m2: float) -> float:
    """COP de formaleta (sin recargo) de las columnas con alguna cara ≥ cara_mm: el costo es lineal en el recargo."""
    tot = 0.0
    for f in inf.columnas:
        if f.get("diseno") is not None and max(f["c"], f.get("c_y", f["c"])) >= cara_mm:
            tot += f["cantidades"].encofrado_m2 * f["n"] * precio_m2
    return tot


def evaluar(t: dict) -> tuple[dict, list[dict]]:
    sys.path.insert(0, str(RAIZ / "packages" / "orquestador"))
    from src import diseno_edificio_3d as de, optimizar_edificio_3d as op
    t0 = time.time()
    co = de.CostoObra3D()
    base = dataclasses.replace(f3._proyecto(de, t), costo_obra=co)
    fila = {"id": t["id"], "N": t["N"], "capacidad": t["capacidad"], "asimetria": round(asimetria(t), 4)}
    disenos: list[dict] = []
    original = de.disenar_edificio

    def registrar(p):
        inf = original(p)
        if inf.cumple:
            ancha = _forma_ancha(inf, co.cara_ancha_mm, co.formaleta_cop_m2)
            sin = inf.cantidades["costo_cop"] - co.recargo_cara_ancha * ancha
            cy = p.columnas_y_mm or p.columnas_mm
            corto = min(p.columnas_mm[0], cy[0])
            largo = max(p.columnas_mm[0], cy[0])
            disenos.append({"id": t["id"], "h": p.vigas_mm[0][1], "delta": corto - min(p.columnas_mm[-1], cy[-1]),
                            "proporcion": round(largo / corto, 3),
                            "eje_largo": "" if largo == corto else ("x" if p.columnas_mm[0] > cy[0] else "y"),
                            "c_corto_inf": corto, "material_cop": inf.cantidades["costo_material_cop"],
                            **{f"costo_r{int(r * 100):02d}": sin + r * ancha for r in RECARGOS}})
        return inf
    de.disenar_edificio = registrar
    try:
        r = op.optimizar(base, proporciones=op.PROPORCIONES_RECT)
    except Exception as ex:                                            # noqa: BLE001
        return {**fila, "estado": f"error: {type(ex).__name__}: {ex}"[:200], "segundos": round(time.time() - t0, 1)}, []
    finally:
        de.disenar_edificio = original
    if r.mejor is not None:                                           # control interno: el registro reproduce al óptimo
        mejor = min(d["costo_r15"] for d in disenos)
        assert abs(mejor - r.mejor.cantidades["costo_cop"]) <= 1e-6 * mejor, "el registro no reproduce el óptimo"
    fila |= {"estado": "ok", "disenos": len(disenos), "evaluaciones_deriva": r.evaluaciones_deriva,
             "evaluaciones_diseno": r.evaluaciones_diseno, "segundos": round(time.time() - t0, 1)}
    return fila, disenos


def _bootstrap_mediana(x: np.ndarray, n: int = 10000, semilla: int = 541) -> tuple[float, float]:
    rng = np.random.default_rng(semilla)
    med = np.median(rng.choice(x, size=(n, len(x)), replace=True), axis=1)
    return float(np.percentile(med, 2.5)), float(np.percentile(med, 97.5))


def _rangos(x: np.ndarray) -> np.ndarray:
    """Rangos con empates promediados (Spearman)."""
    orden = np.argsort(x, kind="stable")
    r = np.empty(len(x))
    r[orden] = np.arange(1, len(x) + 1)
    for v in np.unique(x):
        r[x == v] = r[x == v].mean()
    return r


def resumir(edificios: list[dict], disenos: list[dict]) -> dict:
    por_id: dict[str, list[dict]] = {}
    for d in disenos:
        por_id.setdefault(d["id"], []).append(d)
    out = {"preregistro": "#541 comentario F0 (2026-12-06) + enmienda 1",
           "errores": [(e["id"], e["estado"]) for e in edificios if e["estado"] != "ok"]}

    def contraste(col: str) -> dict:
        ahorro, rect, ids, orient = {}, {}, [], {"x": 0, "y": 0}
        for i, ds in por_id.items():
            a = [d for d in ds if d["eje_largo"] == ""]
            if not a:
                continue
            ca = min(float(d[col]) for d in a)
            b = min(ds, key=lambda d: float(d[col]))
            ahorro[i] = 1 - float(b[col]) / ca
            rect[i] = b["eje_largo"] != ""
            if rect[i]:
                orient[b["eje_largo"]] += 1
            ids.append(i)
        x = np.array([ahorro[i] for i in ids])
        res = {"n": len(ids), "ahorro_mediano": float(np.median(x)) if len(x) else None,
               "ic95": _bootstrap_mediana(x) if len(x) else None,
               "rango": [float(x.min()), float(x.max())] if len(x) else None,
               "optimo_rectangular": {"k": sum(rect.values()), "n": len(ids)}, "orientacion": orient,
               "b_mas_caro_que_a": [i for i in ids if ahorro[i] < -1e-9], "por_edificio": ahorro}
        return res

    prin = contraste("costo_r15")
    ic = prin["ic95"]
    h1a = prin["ahorro_mediano"] is not None and 0.01 <= prin["ahorro_mediano"] <= 0.05 and ic[0] > 0
    h1b = prin["n"] > 0 and prin["optimo_rectangular"]["k"] / prin["n"] >= 0.30
    out["H1"] = {**{k: v for k, v in prin.items() if k != "por_edificio"}, "a_pasa": h1a, "b_pasa": h1b,
                 "pasa": h1a and h1b}
    asim = {e["id"]: float(e["asimetria"]) for e in edificios if e["estado"] == "ok"}
    alta = [v for i, v in prin["por_edificio"].items() if asim.get(i, 0) >= 1.25]
    baja = [v for i, v in prin["por_edificio"].items() if asim.get(i, 0) < 1.25]
    out["H2"] = {"n_alta": len(alta), "n_baja": len(baja),
                 "mediana_alta": float(np.median(alta)) if alta else None,
                 "mediana_baja": float(np.median(baja)) if baja else None,
                 "pasa": bool(alta and baja and np.median(alta) > np.median(baja)),
                 "evaluable": len(alta) >= 5 and len(baja) >= 5}          # enmienda 2: 24 de 25 tienen índice ≥ 1,25
    pares = [(asim[i], v) for i, v in prin["por_edificio"].items() if i in asim]
    if len(pares) >= 3:                                               # descriptivo sin criterio (enmienda 2)
        rk = [_rangos(np.array(c, dtype=float)) for c in zip(*pares)]
        out["H2"]["spearman_asimetria_ahorro"] = float(np.corrcoef(rk[0], rk[1])[0, 1])
    out["sensibilidad_recargo"] = {f"{int(r * 100)} %": {k: v for k, v in contraste(f"costo_r{int(r * 100):02d}").items()
                                                          if k in ("n", "ahorro_mediano", "ic95", "optimo_rectangular")}
                                   for r in RECARGOS}
    out["solo_material"] = {k: v for k, v in contraste("material_cop").items()
                            if k in ("n", "ahorro_mediano", "ic95", "optimo_rectangular", "orientacion")}
    ok = [e for e in edificios if e["estado"] == "ok"]
    out["tiempo_s"] = {"mediana": float(np.median([float(e["segundos"]) for e in ok])) if ok else None,
                       "max": max((float(e["segundos"]) for e in ok), default=None)}
    out["evaluaciones_diseno"] = sum(int(e["evaluaciones_diseno"]) for e in ok)
    out["por_edificio"] = {i: {"ahorro": round(v, 4), "asimetria": asim.get(i)} for i, v in prin["por_edificio"].items()}
    return out


def _leer(ruta: Path) -> list[dict]:
    if not ruta.exists():
        return []
    with ruta.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--piloto", type=int, default=0)
    ap.add_argument("--hilos", type=int, default=6)
    ap.add_argument("--hasta", default=None, help="HH:MM: no lanza más edificios después de esa hora")
    ap.add_argument("--control", default=None, help="ID: corre el brazo A solo cuadrado y lo compara con el registro")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    with (DATOS / "f1_334" / "brazos.csv").open(encoding="utf-8") as f:
        ids = {r["id"] for r in csv.DictReader(f) if r["brazo"] == "sin_viento"}
    with (DATOS / "corpus.csv").open(encoding="utf-8") as f:
        casos = [r for r in csv.DictReader(f) if r["id"] in ids]
    out = SALIDA / ("piloto" if a.piloto else "")
    out.mkdir(parents=True, exist_ok=True)
    if a.control:
        sys.path.insert(0, str(RAIZ / "packages" / "orquestador"))
        from src import diseno_edificio_3d as de, optimizar_edificio_3d as op
        t = next(c for c in casos if c["id"] == a.control)
        r = op.optimizar(dataclasses.replace(f3._proyecto(de, t), costo_obra=de.CostoObra3D()))
        reg = [d for d in _leer(out / "disenos.csv") if d["id"] == a.control and d["eje_largo"] == ""]
        ca = min(float(d["costo_r15"]) for d in reg)
        print(json.dumps({"id": a.control, "A_aparte": r.mejor.cantidades["costo_cop"] if r.mejor else None,
                          "A_del_registro": ca}), flush=True)
        return
    if a.piloto:
        casos = sorted(casos, key=lambda c: int(c["N"]))[:a.piloto]   # el piloto usa los más bajos
    casos.sort(key=lambda c: -int(c["N"]))                           # los altos primero: tardan más
    print(f"{len(casos)} edificios; asimetría ≥ 1,25 en {sum(asimetria(c) >= 1.25 for c in casos)}", flush=True)
    ruta_ed, ruta_dis = out / "edificios.csv", out / "disenos.csv"
    hechos = {e["id"] for e in _leer(ruta_ed)}
    pend = [c for c in casos if c["id"] not in hechos]
    print(f"{len(hechos)} hechos, {len(pend)} pendientes", flush=True)
    limite = None
    if a.hasta:
        hh, mm = (int(x) for x in a.hasta.split(":"))
        limite = dt.datetime.now().replace(hour=hh, minute=mm, second=0, microsecond=0)
    if pend:
        nuevo_ed, nuevo_dis = not ruta_ed.exists(), not ruta_dis.exists()
        with Pool(a.hilos, maxtasksperchild=1) as pool, ruta_ed.open("a", encoding="utf-8", newline="") as fe, \
                ruta_dis.open("a", encoding="utf-8", newline="") as fd:
            we = csv.DictWriter(fe, fieldnames=CAMPOS_ED, extrasaction="ignore")
            wd = csv.DictWriter(fd, fieldnames=CAMPOS_DIS, extrasaction="ignore")
            if nuevo_ed:
                we.writeheader()
            if nuevo_dis:
                wd.writeheader()
            t0 = time.time()
            for fila, ds in pool.imap_unordered(evaluar, pend):
                wd.writerows(ds)
                we.writerow(fila)
                fe.flush()
                fd.flush()
                print(f"{fila['id']} N={fila['N']} {fila['estado']} {fila.get('segundos')} s "
                      f"({time.time() - t0:.0f} s total)", flush=True)
                if limite and dt.datetime.now() >= limite:
                    print("hora límite: se detiene; relanzar retoma lo pendiente", flush=True)
                    pool.terminate()
                    break
    edificios, disenos = _leer(ruta_ed), _leer(ruta_dis)
    if len(edificios) == len(casos):
        res = resumir(edificios, disenos)
        (out / "resultados_541.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({k: v for k, v in res.items() if k != "por_edificio"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
