"""F2 de #490: sustituto ML de la capacidad de columna y medición de H3 (definiciones fijadas en #490 antes de correr).

Por familia/forma: 20 000 muestras (candidato de la rejilla de F1 × K·L aleatorio), MLP en numpy (2×64, tanh, Adam)
sobre log(rasgos, A, I, K·L) → log(capacidad); partición 80/20 con semilla 490.
  Error: |pred/real − 1| en prueba; primario p95 ≤ 2 %.
  Velocidad (primario): optimo() directo frente a optimo con el sustituto como filtro (descarta pred < 0,9·demanda y
  verifica con la fórmula, en orden de masa); resultado idéntico en 100 casos. También se reporta frente a un directo
  justo, que para en el primer factible en orden de masa.
Declarado: tras el piloto con N = 2000 se vectorizó el cálculo de los rasgos del sustituto (se calculan una vez por
candidato; solo cambia K·L). No se tocó el modelo, los datos ni los criterios.
Declarado (corrección posterior al resultado): en concreto el arnés comparaba con candidatos de βdns = 0,6 fijo mientras
optimo() usa el βdns del caso; se corrigió el arnés (no el modelo, que sigue sin βdns como entrada).
F2_SOLO=<familia> corre solo esa familia y la fusiona en el JSON existente.
Uso: python f2_sustituto.py <salida.json>
"""
import json
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402

from src import optimo as op  # noqa: E402

M = op.Materiales(fc_madera=10.0, e_min_madera=5000.0, densidad_madera=600.0,
                  fc_guadua=14.0, e05_guadua=7500.0, densidad_guadua=700.0)
CASOS = [("acero_laminado", "tubo_circular"), ("acero_laminado", "tubo_rectangular"), ("acero_laminado", "perfil_i"),
         ("cfst", "tubo_circular"), ("cfst", "tubo_rectangular"), ("madera", "rectangular"), ("guadua", "culmos"),
         ("concreto", "rectangular")]
N = int(os.environ.get("F2_N", 20000))
SEMILLA = 490


def rasgos(c, kl):
    return np.log(np.array([*c.rasgos, c.area, c.i_min, kl], dtype=float) + 1.0)


class MLP:
    def __init__(self, n_in, h=64, semilla=SEMILLA):
        g = np.random.default_rng(semilla)
        self.p = [g.normal(0, 1 / math.sqrt(n_in), (n_in, h)), np.zeros(h), g.normal(0, 1 / math.sqrt(h), (h, h)),
                  np.zeros(h), g.normal(0, 1 / math.sqrt(h), (h, 1)), np.zeros(1)]

    def _fwd(self, x):
        w1, b1, w2, b2, w3, b3 = self.p
        a1 = np.tanh(x @ w1 + b1)
        a2 = np.tanh(a1 @ w2 + b2)
        return a1, a2, (a2 @ w3 + b3)[:, 0]

    def ajustar(self, x, y, epocas=400, lote=256, lr=3e-3, semilla=SEMILLA):
        self.mx, self.sx = x.mean(0), x.std(0) + 1e-12
        self.my, self.sy = y.mean(), y.std() + 1e-12
        x, y = (x - self.mx) / self.sx, (y - self.my) / self.sy
        g = np.random.default_rng(semilla)
        m = [np.zeros_like(q) for q in self.p]
        v = [np.zeros_like(q) for q in self.p]
        t = 0
        for ep in range(epocas):
            idx = g.permutation(len(x))
            tasa = lr * (0.5 * (1 + math.cos(math.pi * ep / epocas)) + 0.01)
            for i in range(0, len(x), lote):
                j = idx[i:i + lote]
                xb, yb = x[j], y[j]
                a1, a2, out = self._fwd(xb)
                d = 2 * (out - yb)[:, None] / len(j)
                w1, b1, w2, b2, w3, b3 = self.p
                gw3, gb3 = a2.T @ d, d.sum(0)
                d2 = (d @ w3.T) * (1 - a2 ** 2)
                gw2, gb2 = a1.T @ d2, d2.sum(0)
                d1 = (d2 @ w2.T) * (1 - a1 ** 2)
                gw1, gb1 = xb.T @ d1, d1.sum(0)
                t += 1
                for k, gr in enumerate((gw1, gb1, gw2, gb2, gw3, gb3)):
                    m[k] = 0.9 * m[k] + 0.1 * gr
                    v[k] = 0.999 * v[k] + 0.001 * gr ** 2
                    self.p[k] -= tasa * (m[k] / (1 - 0.9 ** t)) / (np.sqrt(v[k] / (1 - 0.999 ** t)) + 1e-8)
        return self

    def predecir(self, x):
        return self._fwd((x - self.mx) / self.sx)[2] * self.sy + self.my


def muestras(fam, forma, rnd):
    cands = op.candidatos(fam, forma, M)
    xs, ys, intentos = [], [], 0
    while len(xs) < N and intentos < 4 * N:
        intentos += 1
        c = rnd.choice(cands)
        k, l = rnd.uniform(0.5, 2.0), rnd.uniform(1.0, 12.0) * 1000
        try:
            r = c.evaluar(k, l)
        except ValueError:
            continue
        if r.esbeltez > r.esbeltez_maxima:
            continue
        xs.append(rasgos(c, k * l))
        ys.append(math.log(r.capacidad_kN))
    return np.array(xs), np.array(ys), cands


def base_rasgos(cands):
    """Rasgos fijos de cada candidato; solo la última columna (log K·L) cambia por caso (vectorizado tras el piloto)."""
    return np.array([rasgos(c, 1.0) for c in cands])


def con_sustituto(cands, modelo, fam, h, k, d, l, base):
    dem, _b = op.demanda(fam, d, l)
    x = base.copy()
    x[:, -1] = math.log(k * h * 1000 + 1.0)                           # cands ya ordenados por masa
    pred = np.exp(modelo.predecir(x))
    for c, p in zip(cands, pred):
        if p < 0.9 * dem:
            continue
        try:
            r = c.evaluar(k, h * 1000)
        except ValueError:
            continue
        if r.esbeltez <= r.esbeltez_maxima and r.capacidad_kN >= dem:
            return c.seccion
    return None


def directo_temprano(cands, fam, h, k, d, l):
    dem, _b = op.demanda(fam, d, l)
    for c in cands:
        try:
            r = c.evaluar(k, h * 1000)
        except ValueError:
            continue
        if r.esbeltez <= r.esbeltez_maxima and r.capacidad_kN >= dem:
            return c.seccion
    return None


res = {"definiciones": "ver comentario en #490 (F2, definiciones operativas de H3)", "N": N, "familias": []}
solo = os.environ.get("F2_SOLO")
for fam, forma in CASOS:
    if solo and fam != solo:
        continue
    rnd = random.Random(SEMILLA)
    t0 = time.perf_counter()
    x, y, cands = muestras(fam, forma, rnd)
    t_datos = time.perf_counter() - t0
    g = np.random.default_rng(SEMILLA)
    idx = g.permutation(len(x))
    corte = int(0.8 * len(x))
    tr, te = idx[:corte], idx[corte:]
    t0 = time.perf_counter()
    modelo = MLP(x.shape[1]).ajustar(x[tr], y[tr])
    t_ajuste = time.perf_counter() - t0
    err = np.abs(np.exp(modelo.predecir(x[te]) - y[te]) - 1)
    # velocidad por evaluación (contexto): fórmula escalar vs sustituto en lote
    t_eval_directo = t_datos / max(1, len(x))
    t0 = time.perf_counter()
    for _ in range(5):
        modelo.predecir(x[te])
    t_eval_sust = (time.perf_counter() - t0) / (5 * len(te))
    # extremo a extremo
    cands_ord = sorted(cands, key=lambda c: c.masa_kg_m)
    base = base_rasgos(cands_ord)
    rc = random.Random(SEMILLA + 1)
    casos = []
    for _ in range(100):
        dd = rc.uniform(5, 400) if fam in ("madera", "guadua") else rc.uniform(20, 1500)
        casos.append((rc.uniform(2, 10), rc.choice([0.7, 1.0, 1.0, 2.0]), dd, dd * rc.uniform(0.2, 1.0)))
    t_opt = t_temp = t_sus = 0.0
    iguales = 0
    diferencias = []
    for h, k, d, l in casos:
        t0 = time.perf_counter(); o = op.optimo(fam, forma, h, k, d, l, M); t_opt += time.perf_counter() - t0
        if fam == "concreto":
            # Corrección posterior al resultado (declarada): en concreto el evaluador depende de βdns del caso, como en
            # optimo(); ambos métodos reconstruyen los candidatos con ese βdns y pagan ese tiempo.
            beta = 1.2 * d / (1.2 * d + 1.6 * l)
            t0 = time.perf_counter()
            cc = sorted(op.candidatos(fam, forma, M, beta), key=lambda c: c.masa_kg_m)
            a = directo_temprano(cc, fam, h, k, d, l); t_temp += time.perf_counter() - t0
            t0 = time.perf_counter()
            cc = sorted(op.candidatos(fam, forma, M, beta), key=lambda c: c.masa_kg_m)
            b = con_sustituto(cc, modelo, fam, h, k, d, l, base); t_sus += time.perf_counter() - t0
        else:
            t0 = time.perf_counter(); a = directo_temprano(cands_ord, fam, h, k, d, l); t_temp += time.perf_counter() - t0
            t0 = time.perf_counter(); b = con_sustituto(cands_ord, modelo, fam, h, k, d, l, base); t_sus += time.perf_counter() - t0
        ref = o.seccion if o else None
        iguales += (ref == a == b)
        if ref != b:
            diferencias.append({"H": h, "K": k, "D": d, "L": l, "directo": ref, "sustituto": b})
    f = {"familia": fam, "forma": forma, "muestras": len(x), "prueba": len(te),
         "error_mediana": float(np.median(err)), "error_p95": float(np.percentile(err, 95)), "error_max": float(err.max()),
         "t_eval_directo_us": t_eval_directo * 1e6, "t_eval_sustituto_us": t_eval_sust * 1e6,
         "t_optimo_s": t_opt, "t_directo_temprano_s": t_temp, "t_sustituto_s": t_sus,
         "acel_vs_optimo": t_opt / t_sus, "acel_vs_directo_temprano": t_temp / t_sus,
         "iguales_de_100": iguales, "t_ajuste_s": t_ajuste, "diferencias": diferencias[:10]}
    f["h3_primaria"] = bool(f["error_p95"] <= 0.02 and f["acel_vs_optimo"] >= 10 and iguales == 100)
    f["h3_directo_justo"] = bool(f["error_p95"] <= 0.02 and f["acel_vs_directo_temprano"] >= 10 and iguales == 100)
    res["familias"].append(f)
    print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in f.items()}, flush=True)
if solo and os.path.exists(sys.argv[1]):
    previo = json.load(open(sys.argv[1], encoding="utf-8"))
    previo["familias"] = [f for f in previo["familias"] if f["familia"] != solo] + res["familias"]
    res = previo
json.dump(res, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
