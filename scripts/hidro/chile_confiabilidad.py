"""¿Sirve conocer de antemano la confiabilidad de una variable cuando hay pocos casos? Prueba en cuencas de Chile (teoría A).

Preregistro: docs/investigacion/PREREGISTRO_CONFIABILIDAD_CHILE_2026-12.md
  python chile_confiabilidad.py versiones CARPETA_CAMELS_CL          (no lee caudales)
  python chile_confiabilidad.py simular CARPETA_CAMELS_CL            (crecientes inventadas)
  python chile_confiabilidad.py probar CARPETA_CAMELS_CL             (lee los caudales; una sola vez)
Datos: CAMELS-CL, Alvarez-Garreton y otros (2018), doi:10.1594/PANGAEA.894885, CC BY 4.0. No se versionan.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent / "satelite")]

COLUMNAS = ("gauge_id", "gauge_lat", "gauge_lon", "n_obs", "area", "p_mean_cr2met", "p_mean_chirps", "p_mean_mswep", "frac_snow_cr2met", "interv_degree", "big_dam")
R2_COLOMBIA = 0.16285          # R² parcial de la lluvia sobre el área en las 257 cuencas de Colombia (T = 10), fijado antes
LAMBDA_REF = 0.94              # confiabilidad de CR2MET por colocación triple con CHIRPS, MSWEP y TMPA, sin caudales
DIAS, DISTANCIAS = (10, 30, 90, 365), (100, 300, 600, 1000)
TAMANOS, DECIDEN, N_REP, N_BOOT, SEMILLA = (15, 25, 50, 75), (15, 25), 1000, 10_000, 894885
MIN_ANIOS, MIN_DIAS, NIEVE_MAX, INTERV_MAX, BUFFER_KM, FAJA = 15, 300, 0.30, 0.10, 50.0, 1.0
UMBRALES = {"nunca": np.inf, "siempre": -np.inf, "F>1": 1.0, "F>2": 2.0, "F>3.84": 3.84}
RIVALES = (*UMBRALES, "cresta", "placebo")   # placebo: la misma regla con las confiabilidades repartidas al azar
TOL_H1, PEOR_H3 = {15: 0.08, 25: 0.06, 50: 0.06, 75: 0.06}, -0.05


def ganancia_exacta(r2_parcial, n, previas=1, q=1):
    """Ganancia esperada con n casos y predictores normales: 1 - (1 - R²p)(n - previas - 2)/(n - previas - q - 2).

    `ganancia_esperada` es su aproximación para n grande; con 15 casos la diferencia ya importa."""
    if not (0 <= r2_parcial <= 1 and n > previas + q + 2):
        raise ValueError("se necesita 0 <= R² parcial <= 1 y n > previas + q + 2")
    return 1 - (1 - r2_parcial) * (n - previas - 2) / (n - previas - q - 2)


def tabla(ruta):
    with open(ruta, encoding="utf-8", errors="replace") as f:
        yield from csv.reader(f, delimiter="\t")


def numeros(v):
    return np.array([float(x) if x.strip() not in ("NA", "") else np.nan for x in v])


def leer_cuencas(carpeta):
    """Solo las columnas de COLUMNAS: las que salen del caudal (q_mean, Q95...) no se leen."""
    c = Path(carpeta)
    r = {x[0]: x[1:] for x in tabla(c / "atributos" / "1_CAMELScl_attributes.txt") if x[0] in COLUMNAS}
    d = {k: numeros(v) for k, v in r.items() if k != "gauge_id"} | {"id": np.array([x.strip() for x in r["gauge_id"]])}
    t = list(tabla(c / "tmpa" / "7_CAMELScl_precip_tmpa.txt"))
    pos = {h.strip(): j for j, h in enumerate(t[0])}
    Z = np.array([numeros(x[1:]) for x in t[1:]])[:, [pos[i] - 1 for i in d["id"]]]
    m = (d["big_dam"] == 0) & (d["interv_degree"] <= INTERV_MAX) & (d["frac_snow_cr2met"] <= NIEVE_MAX) & (d["n_obs"] >= MIN_ANIOS * MIN_DIAS) & (np.isfinite(Z).mean(0) > 0.99)
    d = {k: v[m] for k, v in d.items()} | {"tmpa_diaria": np.nan_to_num(Z[:, m])}
    d["bloque"] = np.floor(d["gauge_lat"] / FAJA).astype(int)
    return d


def residuo(v, a):
    X = np.column_stack([np.ones(len(a)), a])
    return v - X @ np.linalg.lstsq(X, v, rcond=None)[0]


def versiones(d):
    """{nombre: (ln de la lluvia, confiabilidad condicional dado el área)}. No usa caudales."""
    from ic90_regional import distancias_km
    rng, a, ref = np.random.default_rng(SEMILLA), np.log(d["area"]), np.log(d["p_mean_cr2met"])
    v = {p: np.log(d[f"p_mean_{p}"]) for p in ("cr2met", "chirps", "mswep")} | {"tmpa": np.log(d["tmpa_diaria"].mean(0))}
    for k in DIAS:
        i = int(rng.integers(0, len(d["tmpa_diaria"]) - k))
        v[f"{k}_dias"] = np.log(d["tmpa_diaria"][i:i + k].mean(0) + 0.05)
    D = distancias_km(d["gauge_lat"], d["gauge_lon"])
    for km in DISTANCIAS:
        v[f"a_{km}_km"] = ref[np.abs(D - km).argmin(1)]
    for j in (1, 2):
        v[f"barajada_{j}"] = rng.permutation(ref)
    r0 = residuo(ref, a)
    return {k: (x, 0.0 if k.startswith("barajada") else LAMBDA_REF * float(np.corrcoef(residuo(x, a), r0)[0, 1]) ** 2 if k != "cr2met" else LAMBDA_REF) for k, x in v.items()}


def ajustar(X, y, castigo=0.0):
    """Mínimos cuadrados; `castigo` solo sobre la última columna, que llega centrada en el ajuste."""
    P = np.zeros((X.shape[1],) * 2)
    P[-1, -1] = castigo
    return np.linalg.solve(X.T @ X + P, X.T @ y)


def cresta(X, y):
    """Coeficientes con el castigo de menor error dejando uno afuera."""
    s = ((X[:, -1] - X[:, -1].mean()) ** 2).sum()
    mejor = None
    for c in (0, 0.1, 0.3, 1, 3, 10, 100, 1e6):
        P = np.zeros((X.shape[1],) * 2)
        P[-1, -1] = c * s
        A = np.linalg.solve(X.T @ X + P, X.T)
        e = ((y - X @ (A @ y)) / (1 - np.einsum("ij,ji->i", X, A))) ** 2
        if mejor is None or e.sum() < mejor[0]:
            mejor = (e.sum(), A @ y)
    return mejor[1]


def particiones(d, n_rep=N_REP):
    """(prueba, entrenamiento posible): un tercio de las fajas de latitud contra el resto a más de 50 km."""
    from ic90_regional import distancias_km
    rng, D, g = np.random.default_rng(SEMILLA + 1), distancias_km(d["gauge_lat"], d["gauge_lon"]), np.unique(d["bloque"])
    for _ in range(n_rep):
        te = np.isin(d["bloque"], rng.permutation(g)[:round(len(g) / 3)])
        yield np.flatnonzero(te), np.flatnonzero(~te & (D[:, te].min(1) > BUFFER_KM)), rng


def correr(d, y, V, n_rep=N_REP):
    """Error cuadrático medio por estación, para el modelo de solo área y para cada regla; más la ganancia por versión."""
    a, N = np.log(d["area"]), len(y)
    reglas = (*RIVALES, "previa")
    sal = {}
    for n in TAMANOS:
        entra = {k: ganancia_exacta(lam * R2_COLOMBIA, n) > 0 for k, (_, lam) in V.items()}
        parte = sum(entra.values()) / len(V)
        suma = {r: np.zeros(N) for r in ("area", *reglas)}
        cuenta, por_v, usadas = np.zeros(N), {k: [np.zeros(N), np.zeros(N)] for k in V}, 0
        for te, pool, rng in particiones(d, n_rep):
            if len(pool) < n:
                continue
            usadas += 1
            tr = rng.choice(pool, n, replace=False)
            u = np.ones(N)
            X1 = np.column_stack([u, a])
            b1 = ajustar(X1[tr], y[tr])
            e1, s1 = (y[te] - X1[te] @ b1) ** 2, ((y[tr] - X1[tr] @ b1) ** 2).sum()
            cuenta[te] += 1
            suma["area"][te] += e1
            for k, (x, _) in V.items():
                X2 = np.column_stack([u, a, x - x[tr].mean()])
                b2 = ajustar(X2[tr], y[tr])
                e2, s2 = (y[te] - X2[te] @ b2) ** 2, ((y[tr] - X2[tr] @ b2) ** 2).sum()
                F = (s1 - s2) / (s2 / (n - 3))
                por_v[k][0][te] += e1
                por_v[k][1][te] += e2
                for r, t in UMBRALES.items():
                    suma[r][te] += (e2 if F > t else e1) / len(V)
                suma["cresta"][te] += (y[te] - X2[te] @ cresta(X2[tr], y[tr])) ** 2 / len(V)
                suma["previa"][te] += (e2 if entra[k] else e1) / len(V)
                suma["placebo"][te] += (parte * e2 + (1 - parte) * e1) / len(V)
        sal[n] = {"usadas": usadas, "cuenta": cuenta, "suma": suma, "por_v": por_v}
    return sal


def cociente(num, den, bloque):
    """num/den sumados por estación, con IC 95 % remuestreando fajas."""
    g = np.unique(bloque)
    s = np.array([[num[bloque == b].sum(), den[bloque == b].sum()] for b in g])
    i = np.random.default_rng(SEMILLA + 2).integers(0, len(g), (N_BOOT, len(g)))
    t = s[i].sum(1)
    return {"valor": float(s[:, 0].sum() / s[:, 1].sum()), "ic95": [float(x) for x in np.percentile(t[:, 0] / t[:, 1], [2.5, 97.5])]}


def resumir(d, y, V, sal):
    a, R = np.log(d["area"]), {}
    ref = V["cr2met"][0]
    rr = [((residuo(y, a)) ** 2).sum(), (lambda X: ((y - X @ np.linalg.lstsq(X, y, rcond=None)[0]) ** 2).sum())(np.column_stack([np.ones(len(y)), a, ref]))]
    r2_ref = 1 - rr[1] / rr[0]
    r2_adj = max(0.0, 1 - (1 - r2_ref) * (len(y) - 2) / (len(y) - 3))
    R["r2_parcial_cr2met"], R["n"], R["fajas"], R["por_n"] = r2_ref, len(y), len(np.unique(d["bloque"])), {}
    for n, s in sal.items():
        if s["usadas"] < 200:
            R["por_n"][n] = {"usadas": s["usadas"], "motivo": "pocas particiones"}
            continue
        w = np.maximum(s["cuenta"], 1)
        base = s["suma"]["area"] / w
        filas = {k: {"lambda": V[k][1], "formula": ganancia_exacta(V[k][1] / LAMBDA_REF * r2_adj, n), **cociente((e1 - e2) / w, e1 / w, d["bloque"])} for k, (e1, e2) in s["por_v"].items()}
        obs = np.array([f["valor"] for f in filas.values()])
        R["por_n"][n] = {"usadas": s["usadas"], "versiones": filas, "desvio_medio_constante": float(np.abs(obs - obs.mean()).mean()), "desvio_medio_formula": float(np.mean([abs(f["formula"] - f["valor"]) for f in filas.values()])),
                         "ganancia": {r: float(1 - (s["suma"][r] / w).sum() / base.sum()) for r in (*RIVALES, "previa")},
                         "previa_menos": {r: cociente((s["suma"]["previa"] - s["suma"][r]) / w, base, d["bloque"]) for r in RIVALES}}
    R["veredictos"] = veredictos(R["por_n"])
    return R


def veredictos(p):
    si = {True: "CONFIRMADA", False: "NO_CONFIRMADA"}
    if any("versiones" not in p.get(n, {}) for n in TAMANOS):
        return dict.fromkeys(("H1", "H2", "H3"), "NO_EVALUABLE")
    return {"H1": si[all(p[n]["desvio_medio_formula"] <= min(TOL_H1[n], p[n]["desvio_medio_constante"]) for n in TAMANOS)],
            "H2": si[all(p[n]["previa_menos"][r]["ic95"][1] < 0 for n in DECIDEN for r in RIVALES)],
            "H3": si[not any(f["ic95"][1] < PEOR_H3 for f in p[max(TAMANOS)]["versiones"].values())]}


def simuladas(d, V, beta, rng, sd_faja=0.35, sd=0.75):
    """Crecientes inventadas con la lluvia CR2MET de verdad y ruido con parte común por faja."""
    g, i = np.unique(d["bloque"], return_inverse=True)
    return -1 + 0.8 * np.log(d["area"]) + beta * V["cr2met"][0] + rng.normal(0, sd_faja, len(g))[i] + rng.normal(0, sd, len(i))


def crecientes_chile(carpeta, ids):
    """ln Q de 10 años por estación (GEV de máximos anuales del caudal medio diario), o NaN si no hay 15 años con 300 días."""
    from gev_anual import ajustar_gev, q_gev
    f = next((Path(carpeta) / "caudal").glob("*.txt"))
    t = tabla(f)
    cab = [h.strip() for h in next(t)]
    col, maxi, dias = [cab.index(i) for i in ids], {}, {}
    for x in t:
        anio = int(x[0][:4])
        v = numeros([x[j] for j in col])
        ok = np.isfinite(v)
        maxi[anio] = np.fmax(maxi.get(anio, np.full(len(ids), np.nan)), v)
        dias[anio] = dias.get(anio, 0) + ok
    out, motivo = np.full(len(ids), np.nan), {"pocos_anios": 0, "ajuste_invalido": 0}
    for j in range(len(ids)):
        s = np.array([maxi[k][j] for k in sorted(maxi) if dias[k][j] >= MIN_DIAS and maxi[k][j] > 0])
        if len(s) < MIN_ANIOS:
            motivo["pocos_anios"] += 1
            continue
        q = float(q_gev(ajustar_gev(s), 10))
        if np.isfinite(q) and 0.2 * s.max() < q < 5 * s.max():
            out[j] = np.log(q)
        else:
            motivo["ajuste_invalido"] += 1
    return out, motivo


def main(modo, carpeta, *resto):
    d = leer_cuencas(carpeta)
    V = versiones(d)
    print("cuencas", len(d["id"]), "fajas", len(np.unique(d["bloque"])), {k: round(l, 2) for k, (_, l) in V.items()})
    if modo == "versiones":
        for te, pool, _ in list(particiones(d, 5)):
            print("prueba", len(te), "posibles", len(pool))
    elif modo == "simular":
        beta, k = float(resto[0]), int(resto[1])
        for s in range(int(resto[2]), int(resto[2]) + k):
            y = simuladas(d, V, beta, np.random.default_rng(s))
            R = resumir(d, y, V, correr(d, y, V, 300))
            print(json.dumps({"beta": beta, "s": s, "r2": round(R["r2_parcial_cr2met"], 2), **R["veredictos"], "desv": [round(R["por_n"][n]["desvio_medio_formula"], 3) for n in TAMANOS],
                              **{f"g{n}": {r: round(100 * v, 1) for r, v in R["por_n"][n]["ganancia"].items()} for n in DECIDEN},
                              "sup": {n: {r: round(100 * v["ic95"][1], 1) for r, v in R["por_n"][n]["previa_menos"].items()} for n in DECIDEN}}), flush=True)
    else:
        y, motivo = crecientes_chile(carpeta, d["id"])
        ok = np.isfinite(y)
        d = {k: (v[:, ok] if k == "tmpa_diaria" else v[ok]) for k, v in d.items()}
        V = {k: (x[ok], lam) for k, (x, lam) in V.items()}
        R = {"excluidas": motivo, **resumir(d, y[ok], V, correr(d, y[ok], V))}
        (AQUI / "chile_confiabilidad_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps(R["veredictos"]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:])
