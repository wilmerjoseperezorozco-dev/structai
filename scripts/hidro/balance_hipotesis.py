"""Hipótesis sobre humedad previa, caudales mínimos y terreno, comprobadas en cuencas que no se miraron (CAMELS-COL).

Preregistro: docs/investigacion/PREREGISTRO_BALANCE_HIDRICO_2026-12.md
  python balance_hipotesis.py ensayar CATALOGO.csv CARPETA_HYDROMET CARPETA_ATRIBUTOS [REPETICIONES]   (solo la mitad de búsqueda)
  python balance_hipotesis.py placebo  CATALOGO.csv CARPETA_HYDROMET CARPETA_ATRIBUTOS [REPETICIONES]   (falsas alarmas de H4 y H5)
  python balance_hipotesis.py comprobar CATALOGO.csv CARPETA_HYDROMET CARPETA_ATRIBUTOS                (una vez)
"""
from __future__ import annotations

import json
import sys
import warnings

import balance_diario as bd
import numpy as np
from ic90_regional import distancias_km

sys.path.insert(0, str(bd.AQUI.parents[1] / "packages" / "contrato-motor"))
from contrato_motor.balance_hidrico import area_incompatible, falta_agua  # noqa: E402

CRESTA, BUFFER_KM, MIN_EVENTOS, N_BOOT, N_AJENOS, SEMILLA = 100.0, 50.0, 40, 10_000, 5_000, 1229
ALFA = 0.05
# (respuesta, variable del terreno, signo esperado), escogidas en la mitad de búsqueda
RELACIONES = {"H5a": ("minimo", "05_sedimen_rock_perc", -1), "H5b": ("minimo", "07_andisols_perc", 1), "H5c": ("sensibilidad", "05_sedimen_rock_perc", 1),
              "H5d": ("sensibilidad", "06_forest_perc", -1), "H5e": ("sensibilidad", "10_cn_catchment", 1)}


def preparar(d, atributos, cuales):
    """Todo lo que necesitan las pruebas, para las cuencas `cuales` (las que tienen caudal visible)."""
    d = {k: v[cuales] for k, v in d.items()}
    area = np.array([atributos.get(c, {}).get("10_area", np.nan) for c in d["codigo"]])
    lluvia = np.nanmean(d["P"], 1) * 365.25
    qm = np.nanmean(d["Q"], 1)
    minimo = bd.minimos(d["Q"], d["presente"])
    ok = np.array([np.isfinite(a) and np.isfinite(m[0]) and m[0] > 0 and not area_incompatible(q, a, p) and not falta_agua(q, a, p) for a, m, q, p in zip(area, minimo, qm, lluvia)])
    motivos = {"entran": int(ok.sum()), "salen": int((~ok).sum())}
    d, area, lluvia, minimo = {k: v[ok] for k, v in d.items()}, area[ok], lluvia[ok], minimo[ok]
    P, E = bd.rellenar(d["P"]), bd.rellenar(d["E"])
    D, lento = bd.balance(P, E)
    A = bd.indice_previo(P)
    T = bd.tabla_eventos(P, D, A, np.nan_to_num(d["Q"]), bd.dias_fiables(d["presente"]), d["presente"])
    g = T[:, 0].astype(int)
    mes = np.stack([np.nanmean(np.where(bd.MES == m, d["P"], np.nan), 1) for m in range(1, 13)], 1)
    ev = {"g": g, "lluvia": np.log(T[:, 2]), "deficit": T[:, 3] / bd.CAPACIDAD, "previa": np.log(T[:, 4] + 5), "fecha": T[:, 5] / bd.CAPACIDAD,
          "lento": np.log(lento[g, T[:, 1].astype(int) - 2] + 0.05), "q": np.log(T[:, 6])}
    sens = np.full(len(area), np.nan)
    for c in range(len(area)):
        s = g == c
        if s.sum() >= MIN_EVENTOS:
            sens[c] = np.linalg.lstsq(np.column_stack([np.ones(s.sum()), ev["lluvia"][s], ev["previa"][s]]), ev["q"][s], rcond=None)[0][2]
    nombres = sorted({k for c in d["codigo"] for k in atributos[c]} - {"10_area"})
    km = distancias_km(d["lat"], d["lon"])
    lejos = (km >= BUFFER_KM) & ~((d["rio"][:, None] == d["rio"]) & (d["rio"] != ""))
    return {"motivos": motivos, "eventos": ev, "lejos": lejos, "bloque2": d["bloque"], "bloque": np.array([f"{int(np.floor(a))}_{int(np.floor(o))}" for a, o in zip(d["lat"], d["lon"])]),
            "busca": d["busca"], "lat": d["lat"], "lon": d["lon"], "ln_area": np.log(area), "ln_lluvia": np.log(lluvia), "ln_seco": np.log(np.sort(mes, 1)[:, :3].mean(1) + 0.1), "minimo": np.log(minimo[:, 0]),
            "minimo7": np.log(np.maximum(minimo[:, 1], 1e-4)), "sensibilidad": sens, "terreno": np.array([[atributos[c].get(k, 0.0) for k in nombres] for c in d["codigo"]]), "nombres": nombres}


def remuestrear(bloque, *partes):
    """Sumas de cada parte en N_BOOT remuestreos de bloques de 1°."""
    k, i = np.unique(bloque, return_inverse=True)
    s = np.stack([np.bincount(i, p, len(k)) for p in partes], 1)
    return s[np.random.default_rng(SEMILLA).integers(0, len(k), (N_BOOT, len(k)))].sum(1)


def comparar(nuevo, viejo, bloque):
    """Parte del error cuadrático que el modelo nuevo le quita al viejo, con IC 95 % por bloques."""
    m = np.isfinite(nuevo) & np.isfinite(viejo)
    b = remuestrear(bloque[m], nuevo[m], viejo[m])
    r = 1 - b[:, 0] / b[:, 1]
    return {"n": int(m.sum()), "bloques": int(len(np.unique(bloque[m]))), "quita": float(1 - nuevo[m].sum() / viejo[m].sum()), "ic95": [float(x) for x in np.percentile(r, [2.5, 97.5])]}


def crecientes(z, tr, te, variables, y="q"):
    """Error por cuenca de prueba; pendientes ajustadas en cuencas de entrenamiento lejanas."""
    ev, entrena = z["eventos"], z["lejos"] & tr
    entrena = entrena & np.isin(np.arange(len(tr)), ev["g"])
    e = bd.error_por_cuenca([ev[v] for v in variables], ev[y], ev["g"], entrena)
    return np.where(te, e, np.nan)


def cuantil(ref, x):
    r = np.sort(ref)
    return (np.searchsorted(r, x, "left") + np.searchsorted(r, x, "right")) / (2 * len(r))


def bajos(z, tr, te, base, terreno=False, y="minimo"):
    """Error cuadrático ciego del caudal mínimo de cada cuenca de prueba."""
    X = np.column_stack([np.ones(len(tr)), *(z[b] for b in base)])
    pen = np.zeros(X.shape[1])
    if terreno:
        T = np.column_stack([cuantil(c[tr], c) for c in z["terreno"].T])
        s = T[tr].std(0)
        T = (T[:, s > 0] - T[tr][:, s > 0].mean(0)) / s[s > 0]
        X, pen = np.column_stack([X, T]), np.r_[pen, np.full(T.shape[1], CRESTA)]
    e = np.full(len(tr), np.nan)
    for i in np.flatnonzero(te):
        t = tr & z["lejos"][i]
        e[i] = (z[y][i] - X[i] @ np.linalg.solve(X[t].T @ X[t] + np.diag(pen), X[t].T @ z[y][t])) ** 2
    return e


def rangos(x):
    return cuantil(x, x)


def vecino_ajeno(lat, lon, rng):
    """Índice de la cuenca más cercana a un punto corrido y reflejado al azar: conserva el parecido entre vecinas y rompe la relación."""
    la, lo = lat - lat.min(), lon - lon.min()
    p, q = (la + rng.uniform(0, la.max())) % la.max(), (lo * rng.choice([-1, 1]) + rng.uniform(0, lo.max())) % lo.max()
    return ((p[:, None] - la) ** 2 + (q[:, None] - lo) ** 2).argmin(1)


def relaciones(z, te, k, semilla=SEMILLA):
    """Correlación de rangos sin el efecto del área, la lluvia media y los meses secos. p de una cola: fracción de `k` terrenos ajenos que dan una igual o mayor."""
    out = {}
    for h, (respuesta, variable, signo) in RELACIONES.items():
        m = te & np.isfinite(z[respuesta])
        B = np.column_stack([np.ones(m.sum()), *(rangos(z[c][m]) for c in ("ln_area", "ln_lluvia", "ln_seco"))])
        Q = np.eye(len(B)) - B @ np.linalg.pinv(B)
        x, y = z["terreno"][m, z["nombres"].index(variable)], Q @ rangos(z[respuesta][m])
        rng = np.random.default_rng(semilla)
        X = np.stack([x, *(x[vecino_ajeno(z["lat"][m], z["lon"][m], rng)] for _ in range(k))])
        X = np.stack([rangos(v) for v in X]) @ Q
        r = (X @ y) / np.sqrt(np.maximum((X ** 2).sum(1), 1e-12) * (y ** 2).sum())
        b = remuestrear(z["bloque"][m], X[0] * y, X[0] ** 2, y ** 2)
        out[h] = {"n": int(m.sum()), "r": float(r[0]), "ic95": [float(v) for v in np.percentile(b[:, 0] / np.sqrt(b[:, 1] * b[:, 2]), [2.5, 97.5])],
                  "p": float((1 + (signo * r[1:] >= signo * r[0]).sum()) / (k + 1))}
    return out


def holm(p, alfa=ALFA):
    out, sigue = {}, True
    for i, (k, v) in enumerate(sorted(p.items(), key=lambda t: t[1])):
        sigue = sigue and v <= alfa / (len(p) - i)
        out[k] = sigue
    return out


def pruebas(z, tr, te, k=N_AJENOS):
    b = z["bloque"]
    con = {k: crecientes(z, tr, te, v) for k, v in {"fecha": ("lluvia", "fecha"), "previa": ("lluvia", "previa", "fecha"), "balance": ("lluvia", "deficit", "lento", "fecha")}.items()}
    q = {"media": bajos(z, tr, te, ("ln_area", "ln_lluvia")), "seco": bajos(z, tr, te, ("ln_area", "ln_lluvia", "ln_seco")), "terreno": bajos(z, tr, te, ("ln_area", "ln_lluvia", "ln_seco"), True)}
    R = {"H1": comparar(con["balance"], con["fecha"], b), "H2": comparar(con["balance"], con["previa"], b), "H3": comparar(q["seco"], q["media"], b), "H4": comparar(q["terreno"], q["seco"], b)}
    R |= relaciones(z, te, k)
    R["factor_tipico_minimos"] = {k: float(np.exp(np.sqrt(np.nanmedian(v)))) for k, v in q.items()}
    return R


def veredictos(R):
    v = {h: "CONFIRMADA" if R[h]["ic95"][0] > 0 else "EN_CONTRA" if R[h]["ic95"][1] < 0 else "NO_CONCLUYENTE" for h in ("H1", "H2", "H3", "H4")}
    pasa = holm({h: R[h]["p"] for h in RELACIONES})
    return v | {h: "CONFIRMADA" if pasa[h] else "NO_CONFIRMADA" for h in RELACIONES}


def ensayar(z, k, placebo=False):
    """Cuántas veces se confirmaría cada hipótesis partiendo en dos la mitad de búsqueda: menos cuencas que en la prueba real."""
    u, rng, out = np.unique(z["bloque2"]), np.random.default_rng(SEMILLA), []
    for _ in range(k):
        tr = np.isin(z["bloque2"], rng.permutation(u)[: len(u) // 2])
        if min(tr.sum(), (~tr).sum()) >= 50:
            R = pruebas(z | {"terreno": z["terreno"][vecino_ajeno(z["lat"], z["lon"], rng)]} if placebo else z, tr, ~tr, 300)
            out.append((veredictos(R), R))
    H = ("H1", "H2", "H3", "H4", *RELACIONES)
    return {"particiones": len(out), **{h: {"confirmada": float(np.mean([o[0][h] == "CONFIRMADA" for o in out])), "efecto_mediano": float(np.median([o[1][h].get("quita", o[1][h].get("r")) for o in out]))} for h in H}}


def comprobar(z):
    tr, te, b, ev = z["busca"], ~z["busca"], z["bloque"], z["eventos"]
    R = pruebas(z, tr, te)
    R["veredictos"] = veredictos(R)
    p = bd.error_por_cuenca([ev["lluvia"] * 0 + np.random.default_rng(1).normal(size=len(ev["g"]))], ev["q"], ev["g"], z["lejos"] & tr & np.isin(np.arange(len(tr)), ev["g"]))
    nada = np.where(te, p, np.nan)
    R["explica_dentro_de_cuenca"] = {k: comparar(crecientes(z, tr, te, v), nada, b) for k, v in {"aguacero": ("lluvia",), "aguacero_y_fecha": ("lluvia", "fecha"), "con_lluvia_previa": ("lluvia", "previa", "fecha"),
                                     "con_deficit": ("lluvia", "deficit", "fecha"), "con_balance": ("lluvia", "deficit", "lento", "fecha")}.items()}
    m = te[ev["g"]]
    seca, mojada = np.quantile(ev["previa"][m], [0.1, 0.9])
    c = bd.coeficientes([ev[v][m] for v in ("lluvia", "previa", "fecha")], ev["q"][m], ev["g"][m])
    R["mismo_aguacero"] = {"pendientes": [float(x) for x in c], "veces_mas_caudal_con_previa_alta_que_baja": float(np.exp(c[1] * (mojada - seca))), "aguacero_del_doble": float(2 ** c[0])}
    R["minimo_7_dias"] = {"H3": comparar(bajos(z, tr, te, ("ln_area", "ln_lluvia", "ln_seco"), y="minimo7"), bajos(z, tr, te, ("ln_area", "ln_lluvia"), y="minimo7"), b),
                          "H4": comparar(bajos(z, tr, te, ("ln_area", "ln_lluvia", "ln_seco"), True, "minimo7"), bajos(z, tr, te, ("ln_area", "ln_lluvia", "ln_seco"), y="minimo7"), b)}
    return R | {"motivos": z["motivos"], "cuencas": {"busca": int(tr.sum()), "comprueba": int(te.sum())}, "aguaceros": {"busca": int((~m).sum()), "comprueba": int(m.sum())}}


def main(modo, catalogo, hydromet, atributos, k="40"):
    warnings.simplefilter("ignore", RuntimeWarning)
    d = bd.cargar(hydromet, catalogo, modo == "comprobar")
    z = preparar(d, bd.leer_atributos(atributos), d["busca"] | (modo == "comprobar"))
    R = comprobar(z) if modo == "comprobar" else ensayar(z, int(k), modo == "placebo")
    (bd.AQUI / f"balance_{modo}_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(R, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:])
