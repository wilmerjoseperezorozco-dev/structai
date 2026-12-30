"""Segunda prueba de la confiabilidad fijada antes, en Brasil: lluvias intermedias y cambio de signo entre zonas.

Preregistro: docs/investigacion/PREREGISTRO_CONFIABILIDAD_BRASIL_2026-12.md
  python brasil_confiabilidad.py resumir  CARPETA     (deja la lluvia diaria en un archivo local; no lee caudales)
  python brasil_confiabilidad.py versiones CARPETA    (no lee caudales)
  python brasil_confiabilidad.py simular CARPETA EXPONENTE CAMBIO REPETICIONES SEMILLA     (crecientes inventadas)
  python brasil_confiabilidad.py probar  CARPETA      (lee los caudales; una sola vez)
Datos: CAMELS-BR 1.2, Chagas y otros (2020, 2025), doi:10.5281/zenodo.15025488, CC BY 4.0. No se versionan.
"""
from __future__ import annotations

import datetime
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import chile_confiabilidad as cc
import numpy as np

AQUI = cc.AQUI
PRODUCTOS = ("p_brdwgd", "p_chirps", "p_cpc", "p_era5land", "p_mswep")
DIAS = [(datetime.date(1981, 1, 1) + datetime.timedelta(i)).strftime("%Y%m%d") for i in range(14610)]
LAMBDA_REF = 0.99                       # CHIRPS, por colocación triple con los otros cuatro productos, sin caudales
BETA_COL, SIGMA_COL = 1.016, 0.693      # exponente de la lluvia y desviación del residuo en las 470 estaciones de Colombia
DISTANCIAS, VENTANAS = (100, 200, 300, 400, 600, 1500), (30, 90, 90, 180)
TAMANOS, DECIDEN, ESTABLES = (25, 50, 100, 150), (25, 50), (100, 150)
N_REP, SEMILLA, CELDA, BUFFER_KM, AREA_MAX, REG_MAX, USO_MAX = 1000, 15025488, 3.0, 100.0, 50_000.0, 10.0, 5.0
P_CAMBIO, LAMBDA_USUAL, TOL_H1 = 0.05, 0.7, 0.06
MARGEN, TOL_R2 = 0.01, 0.10             # la regla no pierde más de 1 punto; el R² previsto acierta a ±0,10
RIVALES = ("nunca", "siempre", "F>1", "F>2", "F>3.84", "cresta", "placebo", "lambda>=0.7")
REGLAS = (*RIVALES, "previa", "estable", "previa_estable")
LEJANAS, BARAJADAS = ("a_400_km", "a_600_km", "a_1500_km"), ("barajada_1", "barajada_2")


def _serie(ruta):
    L = [x.split() for x in open(ruta, encoding="utf-8") if x.strip()]
    ix = [L[0].index(p) if p in L[0] else None for p in PRODUCTOS]
    d = {f[0] + f[1].zfill(2) + f[2].zfill(2): [float(f[j]) if j is not None else np.nan for j in ix] for f in L[1:]}
    return Path(ruta).name[:8], np.array([d.get(k, [np.nan] * 5) for k in DIAS], dtype="f4")


def resumir_lluvia(carpeta):
    rutas = sorted(map(str, (Path(carpeta) / "lluvia").rglob("*.txt")))
    with ProcessPoolExecutor(6) as e:
        r = list(e.map(_serie, rutas, chunksize=20))
    np.savez_compressed(Path(carpeta) / "lluvia_1981_2020.npz", id=np.array([x[0] for x in r]), p=np.stack([x[1] for x in r]))


def leer_cuencas(carpeta):
    """No lee `camels_br_hydrology.txt`, que sale del caudal."""
    def tabla(n):
        L = [x.split() for x in open(Path(carpeta) / "atributos" / "01_CAMELS_BR_attributes" / f"camels_br_{n}.txt", encoding="utf-8", errors="replace") if x.strip()]
        return {f[0]: dict(zip(L[0], f)) for f in L[1:]}
    z = np.load(Path(carpeta) / "lluvia_1981_2020.npz")
    ids, h, t, g = z["id"], tabla("human_intervention"), tabla("topography"), tabla("location")
    def col(tab, c):
        return np.array([float(tab[i][c]) for i in ids])
    p = z["p"]
    m = (col(h, "regulation_degree") <= REG_MAX) & (col(h, "consumptive_use_perc") <= USO_MAX) & (col(t, "area") <= AREA_MAX) & np.isfinite(np.nanmean(p, 1)).all(1)
    d = {"id": ids[m], "area": col(t, "area")[m], "gauge_lat": col(g, "gauge_lat")[m], "gauge_lon": col(g, "gauge_lon")[m], "p": p[m]}
    d["bloque"] = (np.floor(d["gauge_lat"] / CELDA) * 1000 + np.floor(d["gauge_lon"] / CELDA)).astype(int)
    return d


def colocacion(residuos):
    """Confiabilidad de cada producto por colocación triple, promediada sobre todas las parejas de otros productos."""
    C, k = np.cov(residuos), len(residuos)
    return [float(np.mean([C[i, a] * C[i, b] / (C[a, b] * C[i, i]) for a in range(k) for b in range(a) if i not in (a, b)])) for i in range(k)]


def versiones(d):
    """{nombre: (ln lluvia, λ dada el área)}. λ = 0,99·r² con CHIRPS, quitando el área, o 0 si la correlación es negativa."""
    from ic90_regional import distancias_km
    rng, a, media = np.random.default_rng(SEMILLA), np.log(d["area"]), {k: np.log(np.nanmean(d["p"][:, :, j], 1)) for j, k in enumerate(PRODUCTOS)}
    ref, D = media["p_chirps"], distancias_km(d["gauge_lat"], d["gauge_lon"])
    v = {"chirps": ref, "mswep": media["p_mswep"], "era5land": media["p_era5land"]}
    v |= {f"a_{km}_km": ref[np.abs(D - km).argmin(1)] for km in DISTANCIAS}
    for i, k in enumerate(VENTANAS):
        j = int(rng.integers(0, len(DIAS) - k))
        v[f"{k}_dias_{i}"] = np.log(np.nanmean(d["p"][:, j:j + k, 1], 1) + 0.05)
    v |= {b: rng.permutation(ref) for b in BARAJADAS}
    r0, sal = cc.residuo(ref, a), {}
    for k, x in v.items():
        r = float(np.corrcoef(cc.residuo(x, a), r0)[0, 1])
        sal[k] = (x, LAMBDA_REF if k == "chirps" else 0.0 if k in BARAJADAS or r < 0 else LAMBDA_REF * r * r)
    return sal


def r2_previsto(ref, a):
    """R² parcial esperado sin mirar caudales: el exponente y el residuo de Colombia con la variación de la lluvia de aquí."""
    s2 = float((cc.residuo(ref, a) ** 2).mean())
    return BETA_COL**2 * s2 / (BETA_COL**2 * s2 + SIGMA_COL**2)


def cambia_de_signo(a, x, y, zona):
    """Tres zonas de ajuste: ¿la pendiente de x cambia de signo y las pendientes difieren (F, p < 0,05)?"""
    from scipy.stats import f as F
    Z = np.eye(3)[zona]
    comun = np.column_stack([Z, a, x])
    libre = np.column_stack([Z, a, Z * x[:, None]])
    if np.linalg.matrix_rank(libre) < 7:
        return False
    b = np.linalg.lstsq(libre, y, rcond=None)[0]
    s1, s2 = ((y - libre @ b) ** 2).sum(), ((y - comun @ np.linalg.lstsq(comun, y, rcond=None)[0]) ** 2).sum()
    p = F.sf((s2 - s1) / 2 / (s1 / (len(y) - 7)), 2, len(y) - 7)
    return bool(b[4:].min() < 0 < b[4:].max() and p < P_CAMBIO)


def zonas(lat, lon):
    """Tercios de las estaciones de ajuste a lo largo de su eje geográfico principal."""
    X = np.column_stack([lat - lat.mean(), (lon - lon.mean()) * np.cos(np.radians(lat.mean()))])
    t = X @ np.linalg.svd(X, full_matrices=False)[2][0]
    return np.argsort(np.argsort(t, kind="stable"), kind="stable") * 3 // len(t)


def particiones(d, n_rep):
    from ic90_regional import distancias_km
    rng, D, g = np.random.default_rng(SEMILLA + 1), distancias_km(d["gauge_lat"], d["gauge_lon"]), np.unique(d["bloque"])
    for _ in range(n_rep):
        te = np.isin(d["bloque"], rng.permutation(g)[:round(len(g) / 3)])
        yield np.flatnonzero(te), np.flatnonzero(~te & (D[:, te].min(1) > BUFFER_KM)), rng


def correr(d, y, V, r2_previo, n_rep=N_REP):
    a, N, sal = np.log(d["area"]), len(y), {}
    u = np.ones(N)
    for n in TAMANOS:
        entra = {k: cc.ganancia_exacta(lam * r2_previo, n) > 0 for k, (_, lam) in V.items()}
        parte = sum(entra.values()) / len(V)
        suma, cuenta, usadas = {r: np.zeros(N) for r in ("area", *REGLAS)}, np.zeros(N), 0
        por_v, cambios = {k: [np.zeros(N), np.zeros(N)] for k in V}, dict.fromkeys(V, 0)
        for te, pool, rng in particiones(d, n_rep):
            if len(pool) < n:
                continue
            usadas += 1
            tr = rng.choice(pool, n, replace=False)
            X1, z = np.column_stack([u, a]), zonas(d["gauge_lat"][tr], d["gauge_lon"][tr])
            b1 = cc.ajustar(X1[tr], y[tr])
            e1, s1 = (y[te] - X1[te] @ b1) ** 2, ((y[tr] - X1[tr] @ b1) ** 2).sum()
            cuenta[te] += 1
            suma["area"][te] += e1
            for k, (x, lam) in V.items():
                X2 = np.column_stack([u, a, x - x[tr].mean()])
                b2 = cc.ajustar(X2[tr], y[tr])
                e2, s2 = (y[te] - X2[te] @ b2) ** 2, ((y[tr] - X2[tr] @ b2) ** 2).sum()
                F, cambia = (s1 - s2) / (s2 / (n - 3)), n in ESTABLES and cambia_de_signo(a[tr], x[tr], y[tr], z)
                cambios[k] += cambia
                por_v[k][0][te] += e1
                por_v[k][1][te] += e2
                dentro = {r: F > t for r, t in cc.UMBRALES.items()} | {"lambda>=0.7": lam >= LAMBDA_USUAL, "previa": entra[k], "estable": not cambia, "previa_estable": entra[k] and not cambia}
                for r, si in dentro.items():
                    suma[r][te] += (e2 if si else e1) / len(V)
                suma["placebo"][te] += (parte * e2 + (1 - parte) * e1) / len(V)
                suma["cresta"][te] += (y[te] - X2[te] @ cc.cresta(X2[tr], y[tr])) ** 2 / len(V)
        sal[n] = {"usadas": usadas, "cuenta": cuenta, "suma": suma, "por_v": por_v, "entra": entra, "cambios": {k: c / max(usadas, 1) for k, c in cambios.items()}}
    return sal


def resumir(d, y, V, sal, r2_previo, ref="chirps", lejanas=LEJANAS):
    a, i = np.log(d["area"]), np.arange(len(y))
    from balance_informacion import r2_parcial
    r2 = r2_parcial(a, V[ref][0], y)
    adj = max(0.0, 1 - (1 - r2) * (len(y) - 2) / (len(y) - 3))
    R = {"n": len(i), "celdas": len(np.unique(d["bloque"])), "r2_parcial_referencia": float(r2), "r2_previsto_sin_caudales": r2_previo, "por_n": {}}
    for n, s in sal.items():
        if s["usadas"] < 200:
            R["por_n"][n] = {"usadas": s["usadas"], "motivo": "pocas particiones"}
            continue
        w = np.maximum(s["cuenta"], 1)
        base = s["suma"]["area"] / w
        filas = {k: {"lambda": V[k][1], "formula": cc.ganancia_exacta(V[k][1] / V[ref][1] * adj, n), "cambia_de_signo": s["cambios"][k], "entra": s["entra"][k],
                     **cc.cociente((e1 - e2) / w, e1 / w, d["bloque"])} for k, (e1, e2) in s["por_v"].items()}
        obs = np.array([f["valor"] for f in filas.values()])
        def media(ks, s=s, w=w):
            return sum((s["por_v"][k][0] - s["por_v"][k][1]) / w for k in ks) / len(ks)
        def contra(r, rivales, s=s, w=w, base=base):
            return {q: cc.cociente((s["suma"][r] - s["suma"][q]) / w, base, d["bloque"]) for q in rivales}
        R["por_n"][n] = {"usadas": s["usadas"], "versiones": filas, "desvio_medio_formula": float(np.mean([abs(f["formula"] - f["valor"]) for f in filas.values()])),
                         "desvio_medio_constante": float(np.abs(obs - obs.mean()).mean()), "ganancia": {r: float(1 - (s["suma"][r] / w).sum() / base.sum()) for r in REGLAS},
                         "previa_menos": contra("previa", RIVALES), "estable_menos": contra("estable", ("siempre", "F>3.84", "cresta")),
                         "previa_estable_menos_previa": contra("previa_estable", ("previa",))["previa"],
                         "lejanas_menos_barajadas": cc.cociente(media(lejanas) - media(BARAJADAS), base, d["bloque"])}
    R["veredictos"] = veredictos(R["por_n"], r2_previo, r2)
    return R


def veredictos(p, previsto, observado):
    si = {True: "CONFIRMADA", False: "NO_CONFIRMADA"}
    if any("versiones" not in p.get(n, {}) for n in TAMANOS):
        return dict.fromkeys(("H1", "H2", "H3", "H4", "H5"), "NO_EVALUABLE")
    return {"H1": si[all(p[n]["desvio_medio_formula"] <= min(TOL_H1, p[n]["desvio_medio_constante"]) for n in TAMANOS)],
            "H2": si[all(p[n]["previa_menos"][r]["ic95"][1] < MARGEN for n in DECIDEN for r in RIVALES) and all(p[25]["previa_menos"][r]["ic95"][1] < 0 for r in ("siempre", "F>3.84"))],
            "H3": si[abs(previsto - observado) <= TOL_R2],
            "H4": si[p[100]["lejanas_menos_barajadas"]["ic95"][1] < 0],
            "H5": si[all(p[n]["estable_menos"]["siempre"]["ic95"][1] < 0 for n in ESTABLES)]}


def simuladas(d, V, beta, cambio, rng, sd_celda=0.35, sd=0.75):
    """Crecientes inventadas. `cambio` > 0 agrega un efecto de la lluvia lejana (1.500 km) que es + en el norte y − en el sur."""
    g, i = np.unique(d["bloque"], return_inverse=True)
    lejos = V["a_1500_km"][0]
    signo = np.where(d["gauge_lat"] > np.median(d["gauge_lat"]), 1.0, -1.0)
    return -1 + 0.8 * np.log(d["area"]) + beta * V["chirps"][0] + cambio * signo * (lejos - lejos.mean()) + rng.normal(0, sd_celda, len(g))[i] + rng.normal(0, sd, len(i))


def crecientes(carpeta, ids):
    """ln Q de 10 años (GEV de máximos anuales del caudal medio diario, 1980-2024) o NaN si no hay 15 años con 300 días."""
    from gev_anual import ajustar_gev, q_gev
    out, motivo = np.full(len(ids), np.nan), {"pocos_anios": 0, "ajuste_invalido": 0}
    archivos = {f.name[:8]: f for f in (Path(carpeta) / "caudal").rglob("*.txt")}
    for j, i in enumerate(ids):
        L = [x.split() for x in open(archivos[i], encoding="utf-8") if x.strip()]
        c, por = L[0].index("streamflow_m3s"), {}
        for f in L[1:]:
            if 1980 <= int(f[0]) <= 2024 and f[c] not in ("nan", "NA", "NaN"):
                por.setdefault(int(f[0]), []).append(float(f[c]))
        s = np.array([max(v) for v in por.values() if len(v) >= cc.MIN_DIAS and max(v) > 0])
        if len(s) < cc.MIN_ANIOS:
            motivo["pocos_anios"] += 1
            continue
        q = float(q_gev(ajustar_gev(s), 10))
        if np.isfinite(q) and 0.2 * s.max() < q < 5 * s.max():
            out[j] = np.log(q)
        else:
            motivo["ajuste_invalido"] += 1
    return out, motivo


def main(modo, carpeta, *resto):
    if modo == "resumir":
        return resumir_lluvia(carpeta)
    d = leer_cuencas(carpeta)
    a = np.log(d["area"])
    lam = colocacion([cc.residuo(np.log(np.nanmean(d["p"][:, :, j], 1)), a) for j in range(5)])
    V = versiones(d)
    r2p = r2_previsto(V["chirps"][0], a)
    print("cuencas", len(a), "celdas", len(np.unique(d["bloque"])), "colocación", dict(zip(PRODUCTOS, np.round(lam, 2).tolist())), "R² previsto", round(r2p, 3))
    if modo == "versiones":
        print({k: round(v[1], 2) for k, v in V.items()})
        print("umbral de λ", {n: round(1 / (n - 3) / r2p, 2) for n in TAMANOS}, "posibles", [len(p) for _, p, _ in particiones(d, 12)])
    elif modo == "simular":
        beta, cambio, k, s0 = float(resto[0]), float(resto[1]), int(resto[2]), int(resto[3])
        for s in range(s0, s0 + k):
            y = simuladas(d, V, beta, cambio, np.random.default_rng(s))
            R = resumir(d, y, V, correr(d, y, V, r2p, 200), r2p)
            P = R["por_n"]
            print(json.dumps({"beta": beta, "cambio": cambio, "r2": round(R["r2_parcial_referencia"], 3), **R["veredictos"], "desv": [round(P[n]["desvio_medio_formula"], 3) for n in TAMANOS if "versiones" in P[n]],
                              "g": {n: {r: round(100 * v, 1) for r, v in P[n]["ganancia"].items()} for n in TAMANOS if "versiones" in P[n]},
                              "sup": {n: {r: round(100 * v["ic95"][1], 1) for r, v in P[n]["previa_menos"].items()} for n in DECIDEN},
                              "lej": [round(100 * P[100]["lejanas_menos_barajadas"]["valor"], 1), round(100 * P[100]["lejanas_menos_barajadas"]["ic95"][1], 1)] if "versiones" in P[100] else None,
                              "est": {n: {r: round(100 * v["ic95"][1], 1) for r, v in P[n]["estable_menos"].items()} for n in ESTABLES if "versiones" in P[n]}}), flush=True)
    else:
        y, motivo = crecientes(carpeta, d["id"])
        ok = np.isfinite(y)
        d, V = {k: v[ok] for k, v in d.items()}, {k: (x[ok], lam) for k, (x, lam) in V.items()}
        R = {"excluidas": motivo, **resumir(d, y[ok], V, correr(d, y[ok], V, r2p), r2p)}
        (AQUI / "brasil_confiabilidad_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps(R["veredictos"]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:])
