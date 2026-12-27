"""#307: kriging con aprendizaje activo frente a FORM + muestreo por importancia (F3b) en los mismos elementos.

Ver docs/memoria_calculo/PREREGISTRO_307_APRENDIZAJE_ACTIVO.md.
Uso:  python scripts/memorias_sinteticas/ak_307.py --piloto | --exploratorio | [--hilos 8]
Salida: data/memorias_sinteticas/ak307/{elementos.csv, resultados_307.json}
"""
from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import csv
import json
import math
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aprendizaje_activo as ak  # noqa: E402
import confiabilidad_f3b as f3b  # noqa: E402

SEMILLA = 307
N_EDIFICIOS = 160
PILOTO = ("4", "1", "454", "1079")          # usados para medir tiempos: fuera de la muestra
N_POBLACION = 10_000
N_INICIAL = 12
MAX_LLAMADAS = 200
TOL = 0.05
VAR = f3b.VARIANTES["central"]


class _Contada:
    def __init__(self, g):
        self.g, self.n = g, 0

    def __call__(self, x):
        y = self.g(x)
        self.n += len(np.atleast_1d(y))
        return y


def elemento(g, semilla: list[int]) -> dict:
    """FORM (común), referencia de la F3b y kriging sobre una población independiente de la de la referencia."""
    cont = _Contada(g)
    t = time.process_time()
    u_star, conv = f3b._form(cont, VAR)
    cpu_form, n_form = time.process_time() - t, cont.n
    cont.n, t = 0, time.process_time()
    ref = f3b._beta_elemento(cont, VAR, np.random.default_rng(semilla))      # incluye su propio FORM
    cpu_ref, n_ref = time.process_time() - t, cont.n
    nu = float(np.linalg.norm(u_star))
    signo = -1.0 if g(f3b._x_de_u(VAR, np.zeros((1, len(u_star)))))[0] < 0 else 1.0
    fila = {"beta_ref": ref["beta"], "techo": ref["techo"], "cov_ref": ref["cov"], "impreciso": ref["impreciso"], "form": conv,
            "beta_form": signo * nu, "llamadas_ref": n_ref, "cpu_ref": cpu_ref, "llamadas_form": n_form, "cpu_form": cpu_form}
    if signo > 0 and nu > f3b.BETA_TECHO:                                     # misma regla que la referencia: no se muestrea
        return {**fila, "muestreado": False, "ak_convergio": True, "beta_ak": ref["beta"], "llamadas_ak": n_ref, "cpu_ak": cpu_ref}
    rng = np.random.default_rng([*semilla, 1])
    t = time.process_time()
    z = rng.standard_normal((N_POBLACION, len(u_star)))
    w = np.exp(-z @ u_star - 0.5 * float(u_star @ u_star))
    r = ak.estimar(lambda u: g(f3b._x_de_u(VAR, u)), u_star + z, w, n_inicial=N_INICIAL, max_llamadas=MAX_LLAMADAS, rng=rng)
    return {**fila, "muestreado": True, "ak_convergio": r.convergio, "beta_ak": r.beta, "llamadas_ak": n_form + r.llamadas,
            "cpu_ak": cpu_form + time.process_time() - t}


def evaluar(c: dict) -> list[dict]:
    t = time.process_time()
    fila, elementos = f3b.elementos_de(c)
    base = {"id": c["id"], "N": c["N"], "zona": c["zona"], "estado": fila["estado"], "cpu_diseno": time.process_time() - t}
    if not elementos:
        return [base]
    return [{**base, "elem": i, "tipo": tipo, "nivel": nivel, **elemento(g, [SEMILLA, int(c["id"]), i])}
            for i, (g, tipo, nivel) in enumerate(elementos)]


def _explorar(a) -> list[dict]:
    """Exploratorio (después de medir): repite con FORM amortiguado los elementos donde el kriging no dio respuesta."""
    c, filas = a
    _, elementos = f3b.elementos_de(c)
    sal = []
    for f in filas:
        g, i = elementos[int(f["elem"])][0], int(f["elem"])
        u, conv, n = ak.form_amortiguado(lambda x: g(f3b._x_de_u(VAR, x)), len(f3b.VARS))
        pf, cov = f3b._is(g, VAR, u, f3b.N_IS, np.random.default_rng([SEMILLA, int(c["id"]), i, 2]))
        rng = np.random.default_rng([SEMILLA, int(c["id"]), i, 3])
        z = rng.standard_normal((N_POBLACION, len(u)))
        r = ak.estimar(lambda x: g(f3b._x_de_u(VAR, x)), u + z, np.exp(-z @ u - 0.5 * float(u @ u)), n_inicial=N_INICIAL,
                       max_llamadas=MAX_LLAMADAS, rng=rng)
        sal.append({"id": c["id"], "elem": i, "tipo": f["tipo"], "beta_ref": float(f["beta_ref"]), "cov_ref": float(f["cov_ref"]),
                    "beta_form2": float(np.linalg.norm(u)), "form2_convergio": conv, "llamadas_form2": n,
                    "beta_is2": float(-ak.ndtri(pf)) if pf > 0 else None, "cov_is2": cov if pf > 0 else None, "beta_ak2": r.beta})
    return sal


CAMPOS = ["id", "N", "zona", "estado", "cpu_diseno", "elem", "tipo", "nivel", "muestreado", "form", "techo", "impreciso", "beta_ref",
          "cov_ref", "beta_form", "beta_ak", "ak_convergio", "llamadas_ref", "llamadas_form", "llamadas_ak", "cpu_ref", "cpu_form", "cpu_ak"]


def wilson(k: int, n: int, z: float = 1.959964) -> list[float]:
    p, d = k / n, 1 + z * z / n
    m, h = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [(m - h) / d, (m + h) / d]


def por_edificio(filas: list[dict]) -> list[dict]:
    """β del edificio = mínimo de sus elementos con cada método. Un elemento sin converger deja al edificio sin β de kriging."""
    grupos: dict[str, list[dict]] = {}
    for f in filas:
        if f["estado"] == "ok":
            grupos.setdefault(f["id"], []).append(f)
    sal = []
    for i, g in grupos.items():
        # costos solo donde los métodos difieren: los elementos sobre el techo siguen la misma regla en ambos
        s = {k: sum(f[k] for f in g if f["muestreado"]) for k in ("llamadas_ref", "llamadas_ak", "cpu_ref", "cpu_ak")}
        s["cpu_ref_total"] = sum(f["cpu_ref"] for f in g)
        ref = min(f["beta_ref"] for f in g)
        a = min(f["beta_ak"] for f in g) if all(f["ak_convergio"] for f in g) else None
        sal.append({"id": i, "beta_ref": ref, "beta_ak": a, "beta_form": min(min(f["beta_form"], f3b.BETA_TECHO) for f in g),
                    "cpu_diseno": g[0]["cpu_diseno"], **s})
    return sal


def _razon(ed, a, b, reps=10_000):
    x = np.array([[e[a], e[b]] for e in ed], float)
    r = x[:, 0] / x[:, 1]
    rng = np.random.default_rng(SEMILLA)
    bs = np.median(r[rng.integers(0, len(r), (reps, len(r)))], axis=1)
    return {"mediana": float(np.median(r)), "ic95": [float(q) for q in np.percentile(bs, (2.5, 97.5))]}


def _acierto(ed, campo):
    dif = [None if e[campo] is None else abs(e[campo] - e["beta_ref"]) for e in ed]
    k = sum(d is not None and d <= TOL for d in dif)
    ic = wilson(k, len(ed))
    v = "NO_CONFIRMADA" if k / len(ed) < 0.95 else "CONFIRMADA" if ic[0] >= 0.90 else "NO_CONCLUYENTE"
    con = [d for d in dif if d is not None]
    return {"n": len(ed), "aciertos": k, "fraccion": k / len(ed), "ic95": ic, "sin_converger": len(ed) - len(con),
            "mediana_dif": float(np.median(con)), "max_dif": max(con), "veredicto": v}


def _umbral(r, minimo=10.0):
    return {**r, "veredicto": "CONFIRMADA" if r["ic95"][0] >= minimo else "NO_CONFIRMADA" if r["mediana"] < minimo else "NO_CONCLUYENTE"}


def resumir(filas: list[dict]) -> dict:
    todos = por_edificio(filas)
    ed = [e for e in todos if e["beta_ref"] < f3b.BETA_TECHO]          # en el techo todos los métodos coinciden por regla
    mues = [f for f in filas if f["estado"] == "ok" and f["muestreado"]]
    med = {k: float(np.mean([f[k] for f in mues])) for k in ("llamadas_ref", "llamadas_ak", "cpu_ref", "cpu_ak")}
    dis, ref, kri = (sum(e[k] for e in todos) for k in ("cpu_diseno", "cpu_ref_total", "cpu_ak"))
    err = np.array([abs(f["beta_ak"] - f["beta_ref"]) for f in mues if f["ak_convergio"]])
    return {"n_edificios": len({f["id"] for f in filas}), "n_ok": len(todos), "n_en_el_techo": len(todos) - len(ed),
            "H1_kriging": _acierto(ed, "beta_ak"), "H2_llamadas": _umbral(_razon(ed, "llamadas_ref", "llamadas_ak")),
            "H3_cpu": _umbral(_razon(ed, "cpu_ref", "cpu_ak")), "H4_form": _acierto(ed, "beta_form"),
            "elementos": {"muestreados": len(mues), "sin_converger": sum(not f["ak_convergio"] for f in mues),
                          "frac_dif_hasta_0_05": float((err <= TOL).mean()), "p99_dif": float(np.percentile(err, 99)), "max_dif": float(err.max()),
                          "promedios": med, "llamadas_form": float(np.mean([f["llamadas_form"] for f in mues]))},
            "cpu_s": {"diseno": dis, "referencia": ref, "kriging_solo_muestreados": kri, "referencia_solo_muestreados": sum(e["cpu_ref"] for e in todos), "ahorro_total_si_el_estimador_fuera_gratis": ref / (dis + ref)},
            "equilibrio_s_por_llamada": ak.costo_de_equilibrio(med["cpu_ref"], med["cpu_ak"], med["llamadas_ref"], med["llamadas_ak"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--piloto", action="store_true")
    ap.add_argument("--exploratorio", action="store_true")
    ap.add_argument("--hilos", type=int, default=8)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    with (f3b.RAIZ / "data" / "memorias_sinteticas" / "corpus.csv").open(encoding="utf-8") as f:
        casos = {r["id"]: r for r in csv.DictReader(f) if r["estado"] == "ok"}
    if a.piloto:
        with Pool(4) as pool:
            for r in pool.imap(evaluar, [casos[i] for i in PILOTO]):       # solo tiempos y convergencia: no se miran aciertos
                m = [f for f in r if f["muestreado"]]
                print(r[0]["id"], len(r), "elementos;", len(m), "muestreados; sin converger", sum(not f["ak_convergio"] for f in m),
                      *(f"{k} {sum(f[k] for f in r):.4g}" for k in ("llamadas_ref", "llamadas_ak", "cpu_ref", "cpu_ak")),
                      f"diseño {r[0]['cpu_diseno']:.1f} s", flush=True)
        return
    if a.exploratorio:
        out = f3b.RAIZ / "data" / "memorias_sinteticas" / "ak307"
        grupos: dict[str, list[dict]] = {}
        with (out / "elementos.csv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["ak_convergio"] == "False":
                    grupos.setdefault(r["id"], []).append(r)
        with Pool(a.hilos) as pool:
            sal = [f for r in pool.imap(_explorar, [(casos[i], g) for i, g in grupos.items()]) for f in r]
        (out / "exploratorio_form.json").write_text(json.dumps(sal, indent=1) + "\n", encoding="utf-8", newline="\n")
        c1, c2 = [f["cov_ref"] for f in sal], [f["cov_is2"] or math.inf for f in sal]
        print(len(sal), "elementos; CoV antes", np.median(c1), max(c1), "ahora", np.median(c2), max(c2), "kriging converge",
              sum(f["beta_ak2"] is not None for f in sal), "mayor cambio de beta", max(abs((f["beta_is2"] or 0) - f["beta_ref"]) for f in sal))
        return
    ids = sorted((i for i in casos if i not in PILOTO), key=int)
    eleg = [ids[k] for k in np.random.default_rng(SEMILLA).choice(len(ids), N_EDIFICIOS, replace=False)]
    out = f3b.RAIZ / "data" / "memorias_sinteticas" / "ak307"
    out.mkdir(parents=True, exist_ok=True)
    with Pool(a.hilos) as pool:
        filas = [f for r in pool.imap_unordered(evaluar, [casos[i] for i in eleg], chunksize=1) for f in r]
    filas.sort(key=lambda f: (int(f["id"]), f.get("elem", -1)))
    with (out / "elementos.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS, lineterminator="\n")
        w.writeheader()
        w.writerows({k: round(v, 6) if isinstance(v, float) else v for k, v in r.items()} for r in filas)
    res = resumir(filas)
    (out / "resultados_307.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
