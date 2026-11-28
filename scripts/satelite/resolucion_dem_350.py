"""#350 fase 1 (PROTOCOLO_RESOLUCION_DEM_350.md): susceptibilidad con relieve a 30 m (M30) frente a 90 m (M90).

R1: Δ = AUC(G1-M30) − AUC(G1-M90) en los departamentos andinos dejados fuera > 0 (IC95 % por bootstrap de departamentos
andinos, pareado). Mejora útil si además Δ ≥ 0,02. Descriptivos: B0, Δ por departamento, Caribe y Pacífico.

Uso (entorno geo): python -I resolucion_dem_350.py <susceptibilidad_muestras_wc.csv> <dem30.csv> <salida.json>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import hipotesis_h6_satelite_ml as h6  # noqa: E402
import pesos_evidencia_mm as pe  # noqa: E402

N_BOOT = 2000
UTIL = 0.02
REGIONES_30 = ("Caribe", "Andina", "Pacifica")
CAT0, CAT1 = ["edad"], ["edad", "cob"]


def auc(y, s):
    return float(roc_auc_score(y, s)) if 0 < y.sum() < len(y) else float("nan")


def predecir(modelo, d, tr, te, y, sufijo):
    num0 = [f"pend{sufijo}", f"curv{sufijo}", "logfalla"]
    if modelo == "B0":
        return pe.modelo_logit(num0, CAT0).fit(d[tr], y[tr]).predict_proba(d[te])[:, 1]
    X = h6.tabla_gbm(d, num0 + ["loglluvia"], CAT1)
    g = HistGradientBoostingClassifier(categorical_features="from_dtype", **h6.HGB).fit(X[tr], y[tr])
    return g.predict_proba(X[te])[:, 1]


def p_boot(v):
    return h6.p_boot(np.asarray(v))


def main(muestras: str, dem30: str, salida: str):
    sys.stdout.reconfigure(encoding="utf-8")
    d = h6.preparar_wc(pd.read_csv(muestras, dtype={"mun": str}))
    cuenta = d[d.presencia == 1].groupby("depto").size()
    evaluables = set(cuenta[cuenta >= pe.MIN_PRES_DEPTO].index)          # mismo criterio que #349 (muestra completa)
    v30 = pd.read_csv(dem30).set_index("fila")
    d = d.join(v30, how="inner")
    d["region"] = d.depto.map(pe.REG)
    d = d[d.depto.isin(evaluables) & d.region.isin(REGIONES_30)].reset_index(drop=True)
    d = d.rename(columns={"pend": "pend90", "curv": "curv90"})
    y, dept = d.presencia.to_numpy(), d.depto.to_numpy()
    deptos = sorted(set(dept))
    andinos = [k for k in deptos if pe.REG[k] == "Andina"]
    print(f"Puntos pareados: {len(d)} (presencias {int(y.sum())}); departamentos {len(deptos)}, andinos {len(andinos)}",
          flush=True)
    print(f"Correlación pendiente 30 m vs 90 m: {np.corrcoef(d.pend30, d.pend90)[0, 1]:.3f}; "
          f"mediana pend30/pend90 = {np.median(d.pend30 / np.maximum(d.pend90, 0.1)):.2f}", flush=True)

    oof = {f"{m}_{s}": np.full(len(d), np.nan) for m in ("B0", "G1") for s in ("90", "30")}
    for k, dep in enumerate(deptos):
        te = dept == dep; tr = ~te
        for m in ("B0", "G1"):
            for s in ("90", "30"):
                oof[f"{m}_{s}"][te] = predecir(m, d, tr, te, y, s)
        print(f"  {k + 1}/{len(deptos)} {dep} {pe.REG[dep]}: G1 90 {auc(y[te], oof['G1_90'][te]):.3f} "
              f"→ 30 {auc(y[te], oof['G1_30'][te]):.3f}", flush=True)

    res = {"n": len(d), "presencias": int(y.sum()), "departamentos": deptos, "andinos": andinos}
    idx_d = {k: np.where(dept == k)[0] for k in deptos}

    def delta_region(region_deptos, m):
        idx = np.concatenate([idx_d[k] for k in region_deptos])
        punto = auc(y[idx], oof[f"{m}_30"][idx]) - auc(y[idx], oof[f"{m}_90"][idx])
        rng = np.random.default_rng(20261107)
        v = []
        for _ in range(N_BOOT):
            sel = rng.choice(region_deptos, len(region_deptos), replace=True)
            ii = np.concatenate([idx_d[k] for k in sel])
            v.append(auc(y[ii], oof[f"{m}_30"][ii]) - auc(y[ii], oof[f"{m}_90"][ii]))
        v = np.array(v)
        return {"auc_90": auc(y[idx], oof[f"{m}_90"][idx]), "auc_30": auc(y[idx], oof[f"{m}_30"][idx]),
                "delta": punto, "ic": [float(x) for x in np.percentile(v, [2.5, 97.5])], "p": p_boot(v)}

    r1 = delta_region(andinos, "G1")
    r1["cumple"] = r1["ic"][0] > 0
    r1["mejora_util"] = bool(r1["cumple"] and r1["delta"] >= UTIL)
    res["R1_G1_andina"] = r1
    res["B0_andina"] = delta_region(andinos, "B0")
    for reg in ("Caribe", "Pacifica"):
        ds = [k for k in deptos if pe.REG[k] == reg]
        res[f"G1_{reg}"] = delta_region(ds, "G1") if len(ds) >= 2 else None
    tabla = []
    for k in deptos:
        m = dept == k
        tabla.append({"depto": k, "region": pe.REG[k], "presencias": int(y[m].sum()),
                      **{f"auc_{c}": auc(y[m], oof[c][m]) for c in oof},
                      "frac_arbol": float((d.cob[m] == "10").mean())})
    res["tabla"] = tabla
    med = {c: float(np.median([f[f"auc_{c}"] for f in tabla if f["region"] == "Andina"])) for c in ("G1_90", "G1_30")}
    res["mediana_andina"] = med
    Path(salida).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

    print("\nR1 (G1, Andina):", json.dumps(r1))
    print("B0 Andina:", json.dumps(res["B0_andina"]))
    for reg in ("Caribe", "Pacifica"):
        print(f"G1 {reg}:", json.dumps(res[f"G1_{reg}"]))
    print("Mediana andina:", json.dumps(med))
    print("\nPor departamento (G1 90 → 30 | B0 90 → 30 | fracción con árboles):")
    for f in sorted(tabla, key=lambda f: (f["region"], f["auc_G1_90"])):
        print(f"  {f['depto']} {f['region']:<9} pres {f['presencias']:5d}  G1 {f['auc_G1_90']:.3f} → {f['auc_G1_30']:.3f} "
              f"({f['auc_G1_30'] - f['auc_G1_90']:+.3f}) | B0 {f['auc_B0_90']:.3f} → {f['auc_B0_30']:.3f} | "
              f"árbol {f['frac_arbol']:.0%}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
