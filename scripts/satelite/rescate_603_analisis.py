"""#603: análisis preregistrado (comentario 7529936360 de #603, congelado el 2026-12-08 antes de mirar la lluvia de los eventos).

Predictores para el día t del reporte:
- L5    = Σ P(t−4..t)
- L1    = máx P(t−4..t)
- API15 = Σ_{i=0}^{14} k^i · P(t−5−i)  (k = 0,90)
- L1A   = logística con log1p(L1) y log1p(API15), ajustada solo con la calibración y pesos de clase balanceados.

Confirmatoria: held-out UNGRD 2023–2024 del Caribe. ΔAUC = AUC(L1A) − AUC(L5); bootstrap por municipio (10 000 réplicas,
semilla 603); p = fracción de réplicas con ΔAUC ≤ 0.
Éxito si se cumplen las cuatro condiciones:
- IC95 > 0;
- AUC(L1A) ≥ 0,75;
- falsas alarmas < 0,68 con el umbral fijado en la calibración para una sensibilidad de 0,80;
- p < 0,05/28.
Si quedan menos de 30 eventos en el held-out, la prueba es «no medible».

Uso: python scripts/satelite/rescate_603_analisis.py  → scripts/satelite/rescate_603_resultados.json
"""
from __future__ import annotations

import csv
import datetime as dt
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import rankdata
from sklearn.linear_model import LogisticRegression

AQUI = Path(__file__).resolve().parent
K = 0.90
K_SENS = (0.85, 0.95)
B = 10_000
SEMILLA = 603
ALFA, FAMILIA = 0.05, 28
N_MIN = 30
EXCLUSION_DIAS = 7
CARIBE = {"08", "13", "20", "23", "44", "47", "70"}
ANDINA = {"05", "11", "15", "17", "25", "41", "54", "63", "66", "68", "73"}
PERIODOS = {  # (catálogo, conjunto) -> rango de fechas de los negativos (mismo periodo del catálogo)
    ("desinventar", "calibracion"): ("1998-01-21", "2017-12-31"),   # 20 días de historia para API15 desde 1998-01-01
    ("ungrd", "calibracion"): ("2019-01-01", "2022-12-31"),
    ("ungrd", "heldout"): ("2023-01-01", "2024-12-31"),
}


def auc(pos: np.ndarray, neg: np.ndarray) -> float:
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    r = rankdata(np.concatenate([pos, neg]))
    return float((r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def series() -> tuple[list[dt.date], dict[str, np.ndarray]]:
    """Serie diaria continua 1998–2024 por municipio: une el archivo 1998–2018 con el de 2019–2024 del repo."""
    a = json.loads((AQUI / "chirps_diario_colombia_1998_2018.json").read_text(encoding="utf-8"))
    b = json.loads((AQUI / "chirps_diario_colombia.json").read_text(encoding="utf-8"))
    dias = [dt.date.fromisoformat(d) for d in a["dias"] + b["dias"]]
    assert all((y - x).days == 1 for x, y in zip(dias, dias[1:])), "la serie unida no es continua"
    comunes = set(a["municipios"]) & set(b["municipios"])
    return dias, {m: np.asarray(a["municipios"][m] + b["municipios"][m], dtype="float64") for m in comunes}


def predictores(p: np.ndarray, k: float) -> dict[str, np.ndarray]:
    """L5, L1 y API15 para cada día t (NaN si falta historia)."""
    n = len(p)
    l5, l1, api = (np.full(n, np.nan) for _ in range(3))
    ventanas = np.lib.stride_tricks.sliding_window_view(p, 5)             # ventana [t−4, t] en el índice t−4
    l5[4:], l1[4:] = ventanas.sum(1), ventanas.max(1)
    pesos = k ** np.arange(15)                                            # i = 0..14 sobre P(t−5−i)
    ant = np.lib.stride_tricks.sliding_window_view(p, 15)[:, ::-1] @ pesos  # índice j: P(j+14), P(j+13)..P(j)
    api[19:] = ant[:n - 19]                                              # t = j + 19 → usa P(t−5)..P(t−19)
    return {"L5": l5, "L1": l1, "API15": api}


def tabla(dias, ser, eventos, region: set, k: float, catalogos) -> dict:
    """Positivos y negativos por (catálogo, conjunto) con sus predictores y su municipio."""
    idx = {d: i for i, d in enumerate(dias)}
    anio_dia = np.array([d.year for d in dias])
    evm = defaultdict(set)
    for e in eventos:
        if e["codigo_municipio"][:2] in region:
            evm[e["codigo_municipio"]].add(idx.get(dt.date.fromisoformat(e["fecha"]), -10**6))
    out, excluidos = {}, defaultdict(int)
    for clave in catalogos:
        ini, fin = (idx[dt.date.fromisoformat(x)] for x in PERIODOS[clave])
        pos, neg = defaultdict(list), defaultdict(list)
        for m, p in ser.items():
            if m[:2] not in region:
                continue
            pr = predictores(p, k)
            mask = np.zeros(len(p), bool)
            mask[ini:fin + 1] = True
            for i in evm.get(m, ()):                                      # ±7 días alrededor de cualquier evento
                if i >= 0:
                    mask[max(0, i - EXCLUSION_DIAS):i + EXCLUSION_DIAS + 1] = False
            ok = mask & np.isfinite(pr["L5"]) & np.isfinite(pr["API15"])
            for v in ("L5", "L1", "API15"):
                neg[v].append(pr[v][ok])
            neg["mun"].append(np.full(int(ok.sum()), m))
            neg["anio"].append(anio_dia[ok])
            propios = [e for e in eventos if e["codigo_municipio"] == m and e["catalogo"] == clave[0] and e["conjunto"] == clave[1]]
            for e in propios:
                i = idx.get(dt.date.fromisoformat(e["fecha"]))
                if i is None or not (np.isfinite(pr["L5"][i]) and np.isfinite(pr["API15"][i])):
                    excluidos[clave] += 1
                    continue
                for v in ("L5", "L1", "API15"):
                    pos[v].append(pr[v][i])
                pos["mun"].append(m)
                pos["anio"].append(anio_dia[i])
        out[clave] = {"pos": {v: np.asarray(x) for v, x in pos.items()},
                      "neg": {v: np.concatenate(x) for v, x in neg.items()}}
    # eventos de la región sin serie CHIRPS en su municipio
    for e in eventos:
        if e["codigo_municipio"][:2] in region and e["codigo_municipio"] not in ser:
            c = (e["catalogo"], e["conjunto"])
            if c in out:
                excluidos[c] += 1
    return {"datos": out, "excluidos": {f"{a}|{b}": n for (a, b), n in excluidos.items()}}


def X(d: dict) -> np.ndarray:
    return np.column_stack([np.log1p(d["L1"]), np.log1p(d["API15"])])


def unir(datos: dict, claves) -> dict:
    return {lado: {v: np.concatenate([datos[c][lado][v] for c in claves]) for v in ("L5", "L1", "API15", "mun", "anio")}
            for lado in ("pos", "neg")}


def ajustar(cal: dict) -> LogisticRegression:
    x = np.vstack([X(cal["pos"]), X(cal["neg"])])
    y = np.concatenate([np.ones(len(cal["pos"]["L5"])), np.zeros(len(cal["neg"]["L5"]))])
    return LogisticRegression(class_weight="balanced", max_iter=1000).fit(x, y)


def puntajes(modelo, d: dict) -> np.ndarray:
    return modelo.decision_function(X(d))


def bootstrap_mun(held: dict, sp: np.ndarray, sn: np.ndarray, base_p: np.ndarray, base_n: np.ndarray, rng) -> dict:
    """ΔAUC = AUC(candidato) − AUC(base), con remuestreo pareado de municipios."""
    mp, mn = held["pos"]["mun"], held["neg"]["mun"]
    muns = np.unique(np.concatenate([mp, mn]))
    ip = {m: np.flatnonzero(mp == m) for m in muns}
    ineg = {m: np.flatnonzero(mn == m) for m in muns}
    d0 = auc(sp, sn) - auc(base_p, base_n)
    ds = np.empty(B)
    for b in range(B):
        sel = rng.choice(muns, len(muns), replace=True)
        a = np.concatenate([ip[m] for m in sel])
        c = np.concatenate([ineg[m] for m in sel])
        ds[b] = auc(sp[a], sn[c]) - auc(base_p[a], base_n[c]) if len(a) else np.nan
    ds = ds[np.isfinite(ds)]
    return {"delta_auc": float(d0), "ic95": [float(np.percentile(ds, 2.5)), float(np.percentile(ds, 97.5))],
            "p_unilateral": float(np.mean(ds <= 0)), "replicas_validas": int(len(ds)), "municipios": int(len(muns))}


def falsas_alarmas(cal_pos_s: np.ndarray, held_neg_s: np.ndarray, held_pos_s: np.ndarray) -> dict:
    umbral = float(np.percentile(cal_pos_s, 20))                          # sensibilidad 0,80 en la calibración
    return {"umbral": umbral, "falsas_alarmas_heldout": float(np.mean(held_neg_s >= umbral)),
            "sensibilidad_heldout": float(np.mean(held_pos_s >= umbral))}


def contraste(datos, cal_claves, held_clave, rng=None) -> dict:
    cal, held = unir(datos, cal_claves), datos[held_clave]
    mod = ajustar(cal)
    sp, sn = puntajes(mod, held["pos"]), puntajes(mod, held["neg"])
    r = {"n_cal_pos": int(len(cal["pos"]["L5"])), "n_held_pos": int(len(held["pos"]["L5"])),
         "n_held_neg": int(len(held["neg"]["L5"])),
         "auc_L1A": auc(sp, sn), "auc_L5": auc(held["pos"]["L5"], held["neg"]["L5"]),
         "auc_L1": auc(held["pos"]["L1"], held["neg"]["L1"]),
         "coef_log1p_L1": float(mod.coef_[0][0]), "coef_log1p_API15": float(mod.coef_[0][1]),
         "fa_L1A": falsas_alarmas(puntajes(mod, cal["pos"]), sn, sp),
         "fa_L5": falsas_alarmas(cal["pos"]["L5"], held["neg"]["L5"], held["pos"]["L5"])}
    if rng is not None:
        r["L1A_vs_L5"] = bootstrap_mun(held, sp, sn, held["pos"]["L5"], held["neg"]["L5"], rng)
    return r


def cv_anual(datos, cal_claves) -> dict:
    """Secundaria: validación por bloques de año dentro de la calibración.

    Se deja fuera un año cada vez y L1A se reajusta sin él. El AUC se calcula sobre los puntajes fuera de bloque, juntos.
    """
    cal = unir(datos, cal_claves)
    sp, sn = np.full(len(cal["pos"]["L5"]), np.nan), np.full(len(cal["neg"]["L5"]), np.nan)
    for y in np.unique(cal["pos"]["anio"]):
        tr = {lado: {v: a[cal[lado]["anio"] != y] for v, a in cal[lado].items()} for lado in ("pos", "neg")}
        te = {lado: {v: a[cal[lado]["anio"] == y] for v, a in cal[lado].items()} for lado in ("pos", "neg")}
        mod = ajustar(tr)
        sp[cal["pos"]["anio"] == y] = puntajes(mod, te["pos"])
        sn[cal["neg"]["anio"] == y] = puntajes(mod, te["neg"])
    okn = np.isfinite(sn)          # negativos de años sin ningún evento no tienen bloque propio: quedan fuera
    return {"anios": int(len(np.unique(cal["pos"]["anio"]))), "auc_L1A_oof": auc(sp, sn[okn]),
            "auc_L5": auc(cal["pos"]["L5"], cal["neg"]["L5"][okn]), "auc_L1": auc(cal["pos"]["L1"], cal["neg"]["L1"][okn])}


def main():
    eventos = list(csv.DictReader((AQUI / "rescate_603_eventos.csv").open(encoding="utf-8")))
    dias, ser = series()
    out = {"preregistro": "https://github.com/wilmerjoseperezorozco-dev/structai/issues/603#issuecomment-7529936360",
           "municipios_con_serie": len(ser)}
    car_claves = [("desinventar", "calibracion"), ("ungrd", "calibracion"), ("ungrd", "heldout")]
    t = tabla(dias, ser, eventos, CARIBE, K, car_claves)
    datos = t["datos"]
    out["excluidos_sin_serie"] = t["excluidos"]
    held_n = len(datos[("ungrd", "heldout")]["pos"]["L5"])
    rng = np.random.default_rng(SEMILLA)
    conf = contraste(datos, car_claves[:2], ("ungrd", "heldout"), rng if held_n >= N_MIN else None)
    if held_n < N_MIN:
        conf["exito"], conf["nota"] = None, f"no medible: {held_n} eventos del held-out con serie (< {N_MIN})"
    else:
        b = conf["L1A_vs_L5"]
        conf["umbral_holm_primero"] = ALFA / FAMILIA
        conf["criterios"] = {"ic95_mayor_0": b["ic95"][0] > 0, "auc_L1A_ge_075": conf["auc_L1A"] >= 0.75,
                             "fa_menor_068": conf["fa_L1A"]["falsas_alarmas_heldout"] < 0.68,
                             "p_holm": b["p_unilateral"] < ALFA / FAMILIA}
        conf["exito"] = bool(all(conf["criterios"].values()))
    out["confirmatoria_caribe"] = conf
    # Secundarias
    sec = {}
    for k in K_SENS:
        dk = tabla(dias, ser, eventos, CARIBE, k, car_claves)["datos"]
        sec[f"caribe_k{k}"] = contraste(dk, car_claves[:2], ("ungrd", "heldout"))
    sec["caribe_cal_solo_desinventar"] = contraste(datos, car_claves[:1], ("ungrd", "heldout"))
    sec["caribe_cal_solo_ungrd"] = contraste(datos, car_claves[1:2], ("ungrd", "heldout"))
    and_claves = [("ungrd", "calibracion"), ("ungrd", "heldout")]
    ta = tabla(dias, ser, eventos, ANDINA, K, and_claves)
    sec["andina_control"] = contraste(ta["datos"], and_claves[:1], ("ungrd", "heldout"))
    sec["andina_excluidos"] = ta["excluidos"]
    sec["caribe_cv_anual"] = cv_anual(datos, car_claves[:2])
    out["secundarias"] = sec
    (AQUI / "rescate_603_resultados.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float),
                                                    encoding="utf-8")
    print(json.dumps(out["confirmatoria_caribe"], ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
