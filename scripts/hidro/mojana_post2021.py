"""EN11, EN12 y EN13: el río Cauca aguas abajo de Caregato antes y después de agosto de 2021.

Protocolo congelado: docs/investigacion/PREREGISTRO_MOJANA_POST2021_2026-12.md, sección 3.
Uso: python mojana_post2021.py DIR   (CSV del IDEAM: 0025027270-NV_MEDIA_D.csv, -Q_MEDIA_D.csv, -TR_QS_M.csv, …)
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
LF, LV, ACHI, TC, MAG = "0025027270", "0025027200", "0025027160", "0025027640", "0025027680"
D0 = date(2010, 1, 1).toordinal()
N = date(2026, 12, 31).toordinal() - D0 + 1
B, SEMILLA = 4000, 20261223


def dia(a, m, d) -> int:
    return date(a, m, d).toordinal() - D0


PER = {"entrena": (dia(2015, 1, 1), dia(2019, 12, 31)), "placebo": (dia(2020, 1, 1), dia(2021, 7, 31)),
       "abierto1": (dia(2021, 9, 1), dia(2022, 12, 31)), "abierto2": (dia(2024, 6, 1), N - 1)}
FECHAS = [date.fromordinal(D0 + i) for i in range(N)]
MES = np.array([f.year * 12 + f.month - 1 for f in FECHAS])
T = np.arange(N)


def leer(d: Path, est: str, var: str) -> np.ndarray:
    v = np.full(N, np.nan)
    with open(d / f"{est}-{var}.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            i = date.fromisoformat(r["fechaObservacion"][:10]).toordinal() - D0
            if 0 <= i < N and r["valorObservado"]:
                v[i] = float(r["valorObservado"])
    return v


def en(p: str) -> np.ndarray:
    a, b = PER[p]
    return (T >= a) & (T <= b)


def boot(x, mes, rng, y=None, mes_y=None) -> np.ndarray:
    """Mediana de x (menos la de y, con los mismos meses) remuestreando meses completos."""
    ms = np.unique(mes)
    gx = {m: x[mes == m] for m in ms}
    gy = {m: y[mes_y == m] for m in ms} if y is not None else None
    sal = np.empty(B)
    for k in range(B):
        s = rng.choice(ms, len(ms))
        sal[k] = np.median(np.concatenate([gx[m] for m in s]))
        if gy:
            sal[k] -= np.median(np.concatenate([gy[m] for m in s]))
    return sal


def ic(b) -> list:
    return np.percentile(b, [2.5, 97.5]).tolist()


def en13(h, rng, con_mag=True) -> dict:
    sal, p75 = {}, np.nanpercentile(h[LF][en("entrena")], 75)

    def X(r):
        x = np.full(N, np.nan)
        x[r:] = h[LF][:N - r] / 100
        c = [np.ones(N), x, x ** 2] + ([h[MAG] / 100] if con_mag else [])
        return np.column_stack(c)
    for nombre, est in (("las_varas", LV), ("achi", ACHI)):
        y, mejor = h[est] / 100, None
        for r in range(6):
            M = X(r)
            ok = en("entrena") & np.isfinite(M).all(1) & np.isfinite(y)
            c = np.linalg.lstsq(M[ok], y[ok], rcond=None)[0]
            s = float(np.std(y[ok] - M[ok] @ c))
            if mejor is None or s < mejor[0]:
                mejor = (s, r, c, int(ok.sum()))
        s, r, c, n = mejor
        M = X(r)
        delta = M @ c - y
        alto = M[:, 1] * 100 >= p75
        res = {"rezago_d": r, "sd_ajuste_m": s, "n_entrena": n}
        for p in ("placebo", "abierto1", "abierto2"):
            ok = en(p) & alto & np.isfinite(delta)
            if ok.sum() < 30:
                res[p] = {"n": int(ok.sum())}
                continue
            b = boot(delta[ok], MES[ok], rng)
            res[p] = {"n": int(ok.sum()), "meses": len(np.unique(MES[ok])), "delta_m": float(np.median(delta[ok])), "ic95": ic(b),
                      "p": float((1 + (b <= 0).sum()) / (B + 1)), "p90_m": float(np.percentile(delta[ok], 90))}
        res["placebo_ok"] = bool(abs(res["placebo"].get("delta_m", 9)) < 0.10)
        sal[nombre] = res
    if not con_mag:
        return sal
    e = [sal["las_varas"], sal["achi"]]
    ps = sorted(e, key=lambda q: q["abierto1"]["p"])
    ps[0]["p_holm"] = min(1.0, 2 * ps[0]["abierto1"]["p"])
    ps[1]["p_holm"] = max(ps[0]["p_holm"], ps[1]["abierto1"]["p"])
    si = [q["placebo_ok"] and q["abierto1"]["delta_m"] >= 0.10 and q["abierto1"]["ic95"][0] > 0 and q["p_holm"] < 0.05 for q in e]
    dudoso = any(not q["placebo_ok"] or (q["abierto1"]["ic95"][0] <= 0 and q["abierto1"]["ic95"][1] >= 0.10) for q in e)
    sal["veredicto"] = ("CONFIRMADA" if all(si) else "EN_CONTRA" if all(q["abierto1"]["ic95"][1] < 0 for q in e)
                        else "NO_CONCLUYENTE" if any(si) or dudoso else "NO_CONFIRMADA")
    return sal


def en11(h, q, rng) -> dict:
    sal, dz = {}, {}
    for nombre, est in (("las_flores", LF), ("las_varas", LV), ("tres_cruces", TC)):
        H, Q = h[est] / 100, q[est]
        ok = np.isfinite(H) & np.isfinite(Q) & (Q > 0)
        t = en("entrena") & ok
        c = np.polyfit(np.log(Q[t]), H[t], 3)
        rango = (Q >= np.nanpercentile(Q[t], 1)) & (Q <= np.nanpercentile(Q[t], 99))
        # ¿la curva publicada se actualizó? tabla nivel→caudal de los 12 meses previos a la rotura
        prev = ok & (T >= dia(2020, 8, 1)) & (T < dia(2021, 8, 1))
        orden = np.argsort(H[prev])
        hp, qp = H[prev][orden], Q[prev][orden]
        sal[nombre] = {"sd_curva_m": float(np.std(H[t] - np.polyval(c, np.log(Q[t]))))}
        for p in ("placebo", "abierto1", "abierto2"):
            m = en(p) & ok & rango
            m2 = en(p) & ok & (H >= hp[0]) & (H <= hp[-1])
            igual = float(np.mean(np.abs(np.interp(H[m2], hp, qp) / Q[m2] - 1) < 0.01)) if m2.any() else None
            z = H[m] - np.polyval(c, np.log(Q[m]))
            dz[nombre, p] = (z, MES[m])
            sal[nombre][p] = {"n": int(m.sum()), "dz_m": float(np.median(z)), "frac_dias_con_curva_previa": igual}
    for p in ("abierto1", "abierto2"):
        (a, ma), (b, mb) = dz["las_varas", p], dz["las_flores", p]
        com = np.intersect1d(ma, mb)
        a, ma, b, mb = a[np.isin(ma, com)], ma[np.isin(ma, com)], b[np.isin(mb, com)], mb[np.isin(mb, com)]
        sal[f"dif_{p}"] = {"m": float(np.median(a) - np.median(b)), "ic95": ic(boot(a, ma, rng, b, mb))}
    congelada = any(sal[e][p]["frac_dias_con_curva_previa"] >= 0.8 for e in ("las_varas", "las_flores") for p in ("abierto1", "abierto2"))
    pasa = all(sal["las_varas"][p]["dz_m"] >= 0.25 and sal[f"dif_{p}"]["ic95"][0] > 0 for p in ("abierto1", "abierto2"))
    sal["veredicto"] = "NO_EVALUABLE" if congelada else "CONFIRMADA" if pasa else "NO_CONFIRMADA"
    return sal


def mensual(d: Path, est: str) -> dict:
    with open(d / f"{est}-TR_QS_M.csv", encoding="utf-8-sig") as f:
        return {int(r["fechaObservacion"][:4]) * 12 + int(r["fechaObservacion"][5:7]) - 1: float(r["valorObservado"])
                for r in csv.DictReader(f) if r["valorObservado"]}


def en12(d, q, rng) -> dict:
    sal, C, Qm = {}, {}, {}
    for est in (LF, LV):
        s = mensual(d, est)
        qm = {m: float(np.nanmean(q[est][MES == m])) for m in np.unique(MES) if np.isfinite(q[est][MES == m]).sum() >= 20}
        Qm[est] = qm
        C[est] = {m: s[m] / qm[m] for m in s if m in qm and s[m] > 0}
        r2 = []
        for a in range(2015, 2027):
            k = [m for m in C[est] if m // 12 == a]
            if len(k) >= 6:
                r2.append(float(np.corrcoef(np.log([qm[m] for m in k]), np.log([s[m] for m in k]))[0, 1] ** 2))
        sal[f"r2_mediano_{est}"] = float(np.median(r2))

    def grupo(dic_a, dic_b, p):
        a, b = PER[p]
        ms = [m for m in dic_a if m in dic_b and MES[a] <= m <= MES[b]]
        return np.log([dic_a[m] / dic_b[m] for m in ms])
    for nombre, (A, Bb) in {"concentracion": (C[LV], C[LF]), "caudal": (Qm[LV], Qm[LF])}.items():
        ref = grupo(A, Bb, "entrena")
        for p in ("placebo", "abierto1", "abierto2"):
            x = grupo(A, Bb, p)
            bt = np.median(rng.choice(x, (B, len(x))), 1) - np.median(rng.choice(ref, (B, len(ref))), 1)
            sal[f"{nombre}_{p}"] = {"meses": len(x), "cambio": float(np.exp(np.median(x) - np.median(ref)) - 1), "ic95": (np.exp(np.percentile(bt, [2.5, 97.5])) - 1).tolist()}
    c = sal["concentracion_abierto1"]
    sal["veredicto"] = ("NO_EVALUABLE" if max(sal[f"r2_mediano_{e}"] for e in (LF, LV)) > 0.99
                        else "CONFIRMADA" if c["cambio"] <= -0.10 and c["ic95"][1] < 0 else "NO_CONFIRMADA")
    return sal


def main() -> None:
    d = Path(sys.argv[1])
    h = {e: leer(d, e, "NV_MEDIA_D") for e in (LF, LV, ACHI, TC, MAG)}
    q = {e: leer(d, e, "Q_MEDIA_D") for e in (LF, LV, TC)}
    rng = np.random.default_rng(SEMILLA)
    ref = h[LF][np.isfinite(h[LF])]
    roturas = {f.isoformat(): {"nivel_cm": float(h[LF][f.toordinal() - D0]), "percentil_2010_2026": float((ref <= h[LF][f.toordinal() - D0]).mean() * 100)}
               for f in (date(2021, 8, 27), date(2024, 5, 6))}
    sal = {"EN13": en13(h, rng), "EN13_sin_magangue": en13(h, rng, False), "EN11": en11(h, q, rng), "EN12": en12(d, q, rng), "EN14_descriptivo": roturas}
    (AQUI / "mojana_post2021_resultados.json").write_text(json.dumps(sal, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(sal, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
