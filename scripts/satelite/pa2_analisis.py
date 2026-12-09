"""P-A2 (#629, teoría A): análisis confirmatorio fijado en PRERREGISTRO_PA2_ARROYOS_629.md.

M0:      ln μ = a + b·ln(1+E) + c·log_pob + ln(años)
M_mun:   M0 + d·pend_mun_z
M_micro: M0 + d·F_torr_z
NB2 por máxima verosimilitud (scipy) ajustada en la calibración (2019–2022); ΔLL en el held-out (2023–2024),
IC95 por bootstrap de municipios (10 000, semilla 629), p unilateral, Holm m = 2.

Uso (venv geo):
  python -I scripts/satelite/pa2_analisis.py --eventos RUTA/rescate_603_eventos_inundacion.csv
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import gammaln
from scipy.stats import spearmanr

AQUI = Path(__file__).resolve().parent
SALIDA = AQUI / "pa2_resultados.json"
UMBRAL_P48 = 50.0
CAL = (dt.date(2019, 1, 1), dt.date(2022, 12, 31))
HELD = (dt.date(2023, 1, 1), dt.date(2024, 12, 31))
B, SEMILLA, ALFA = 10_000, 629, 0.05


def nb_ll(y, mu, alfa):
    """Log-verosimilitud NB2 por observación (var = μ + α μ²)."""
    r = 1.0 / alfa
    return gammaln(y + r) - gammaln(r) - gammaln(y + 1) + r * np.log(r / (r + mu)) + y * np.log(mu / (r + mu))


def ajustar(X, y, off):
    def nll(th):
        beta, la = th[:-1], th[-1]
        mu = np.exp(np.clip(X @ beta + off, -30, 30))
        return -nb_ll(y, mu, np.exp(la)).sum()
    th0 = np.zeros(X.shape[1] + 1)
    th0[0] = np.log(max(y.mean(), 1e-3)) - off.mean()
    r = minimize(nll, th0, method="BFGS", options={"maxiter": 5000, "gtol": 1e-4})
    return r.x[:-1], float(np.exp(r.x[-1])), bool(r.success)


def exposicion(serie, dias, ini, fin):
    p = np.array([np.nan if v is None else v for v in serie], float)
    p48 = p[1:] + p[:-1]
    d = dias[1:]
    sel = (d >= ini) & (d <= fin)
    return int(np.nansum(p48[sel] >= UMBRAL_P48))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--eventos", type=Path, required=True)
    a = ap.parse_args()

    mun = {m["codigo"]: m for m in json.loads((AQUI / "dem_poligonos_caribe.json").read_text(encoding="utf-8"))["municipios"]}
    pob = {r["codigo"]: float(r["poblacion"]) for r in csv.DictReader(open(AQUI / "panel_caribe.csv", encoding="utf-8"))}
    ft = {m["codigo"]: m["F_torr"] for m in json.loads((AQUI / "pa2_ftorr_caribe.json").read_text(encoding="utf-8"))["municipios"]}
    ch = json.loads((AQUI / "chirps_diario_colombia.json").read_text(encoding="utf-8"))
    dias = np.array([dt.date.fromisoformat(s) for s in ch["dias"]])
    ev = {(r["codigo_municipio"], r["fecha"][:10]) for r in csv.DictReader(open(a.eventos, encoding="utf-8")) if r["clase"] == "rapida"}

    cods = sorted(c for c in mun if c in pob and c in ft and c in ch["municipios"])
    excl = sorted(set(mun) - set(cods))

    def cuenta(c, ini, fin):
        return sum(1 for (m, f) in ev if m == c and ini <= dt.date.fromisoformat(f) <= fin)

    y_c = np.array([cuenta(c, *CAL) for c in cods], float)
    y_h = np.array([cuenta(c, *HELD) for c in cods], float)
    E_c = np.array([exposicion(ch["municipios"][c], dias, *CAL) for c in cods], float)
    E_h = np.array([exposicion(ch["municipios"][c], dias, *HELD) for c in cods], float)
    lp = np.log(np.array([pob[c] for c in cods]))
    pm = np.array([mun[c]["pend_media_pct"] for c in cods])
    fz = np.array([ft[c] for c in cods])
    z = lambda v: (v - v.mean()) / v.std()
    rho = float(spearmanr(fz, pm).statistic)

    out = {"prerregistro": "scripts/satelite/PRERREGISTRO_PA2_ARROYOS_629.md", "n_municipios": len(cods), "excluidos": excl,
           "dias_evento_calibracion": int(y_c.sum()), "dias_evento_heldout": int(y_h.sum()),
           "municipios_con_evento_heldout": int((y_h > 0).sum()), "spearman_Ftorr_pendmun": rho}
    if rho > 0.9:
        out["P_A2"] = "NO DISCRIMINANTE (guarda de correlación)"
    elif y_h.sum() < 20 or (y_h > 0).sum() < 10:
        out["P_A2"] = "NO EVALUABLE (poder)"
    if "P_A2" in out:
        SALIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0

    base_c = np.column_stack([np.ones(len(cods)), np.log1p(E_c), lp])
    base_h = np.column_stack([np.ones(len(cods)), np.log1p(E_h), lp])
    modelos = {"M0": (base_c, base_h), "M_mun": (np.column_stack([base_c, z(pm)]), np.column_stack([base_h, z(pm)])),
               "M_micro": (np.column_stack([base_c, z(fz)]), np.column_stack([base_h, z(fz)]))}
    ll_h = {}
    for k, (Xc, Xh) in modelos.items():
        beta, alfa, ok = ajustar(Xc, y_c, np.full(len(cods), np.log(4.0)))
        mu_h = np.exp(Xh @ beta + np.log(2.0))
        ll_h[k] = nb_ll(y_h, mu_h, alfa)
        out[k] = {"beta": beta.tolist(), "alfa": alfa, "convergio": ok, "LL_heldout": float(ll_h[k].sum())}

    rng = np.random.default_rng(SEMILLA)
    idx = rng.integers(0, len(cods), size=(B, len(cods)))
    pruebas = {}
    for k in ("M_mun", "M_micro"):
        d = ll_h[k] - ll_h["M0"]
        boot = d[idx].sum(axis=1)
        pruebas[k] = {"dLL": float(d.sum()), "ic95": [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
                      "p_unilateral": float((boot <= 0).mean())}
    orden = sorted(pruebas, key=lambda k: pruebas[k]["p_unilateral"])
    seguir = True
    for i, k in enumerate(orden):                         # Holm, m = 2
        umbral = ALFA / (2 - i)
        pruebas[k]["umbral_holm"] = umbral
        pruebas[k]["pasa_holm"] = bool(seguir and pruebas[k]["p_unilateral"] < umbral)
        seguir = pruebas[k]["pasa_holm"]
    for k, r in pruebas.items():
        if r["ic95"][0] > 0 and r["pasa_holm"]:
            r["clase"] = "MEJORA"
        elif r["dLL"] <= 0 or r["ic95"][1] < 0:
            r["clase"] = "NO MEJORA"
        else:
            r["clase"] = "NO CONCLUYENTE"
    out["pruebas"] = pruebas
    mi, mu_ = pruebas["M_micro"]["clase"], pruebas["M_mun"]["clase"]
    if mi == "NO CONCLUYENTE" or (mi == "MEJORA" and mu_ == "NO CONCLUYENTE"):
        out["P_A2"] = "NO CONCLUYENTE"
    elif mi == "MEJORA" and mu_ == "NO MEJORA":
        out["P_A2"] = "SE CUMPLE"
    else:
        out["P_A2"] = f"FALLA (micro {mi}, municipal {mu_})"
    SALIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k not in ("excluidos",)}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
