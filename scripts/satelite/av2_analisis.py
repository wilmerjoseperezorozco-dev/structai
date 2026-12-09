"""Teoría A-v2 (#631), saturación de mecanismos físicos: análisis confirmatorio fijado en PRERREGISTRO_AV2_SATURACION.md.

Por región (Andina principal; Pacífica y Orinoquía réplica), con el mismo NB2 de P-A2:
  M0:      ln μ = a + b·ln(1+E) + c·log_pob + ln(años)     (E = días con P48 ≥ 50 mm, CHIRPS)
  M_mun:   M0 + pendiente media municipal (z)
  M_micro: M0 + F_torr (z)
  M_ambos: M0 + pendiente municipal (z) + F_torr (z)
Calibración 2019–2022, held-out 2023–2024. ΔLL en el held-out, IC por bootstrap de municipios (10 000, semilla 631).

PV2-1 (el mecanismo existe): M_mun frente a M0, IC95 > 0 y p unilateral < α.
PV2-2 (saturación): g = [LL(M_ambos) − LL(M_mejor)] / n_días-evento del held-out, donde M_mejor es el de M_mun y
  M_micro con mayor log-verosimilitud en la CALIBRACIÓN (no se elige mirando el held-out).
  SATURA si el percentil 97,5 del bootstrap de g es < δ = 0,05 nats por día-evento.
  GANA (refuta) si el percentil 2,5 de g es > 0.
  Si no, NO CONCLUYENTE.

Uso (venv geo):  python -I scripts/satelite/av2_analisis.py --eventos RUTA/av2_eventos_rapidas.csv
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

from pa2_analisis import CAL, HELD, ajustar, exposicion, nb_ll  # noqa: E402

SALIDA = AQUI / "av2_resultados.json"
B, SEMILLA, ALFA, DELTA = 10_000, 631, 0.05, 0.05
REGIONES = {"Andina": {"05", "11", "15", "17", "25", "41", "54", "63", "66", "68", "73"},
            "Pacifica": {"19", "27", "52", "76"}, "Orinoquia": {"50", "81", "85", "99"}}
PRINCIPAL, REPLICAS = "Andina", ("Pacifica", "Orinoquia")


def analizar_region(cods, y_c, y_h, E_c, E_h, lp, pm, fz, semilla=SEMILLA) -> dict:
    z = lambda v: (v - v.mean()) / v.std()
    rho = float(spearmanr(fz, pm).statistic)
    out = {"n_municipios": len(cods), "dias_evento_calibracion": int(y_c.sum()), "dias_evento_heldout": int(y_h.sum()),
           "municipios_con_evento_heldout": int((y_h > 0).sum()), "spearman_Ftorr_pendmun": rho}
    if rho > 0.9:
        out["veredicto"] = "NO DISCRIMINANTE (guarda de correlación: la saturación sería trivial)"
        return out
    if y_h.sum() < 20 or (y_h > 0).sum() < 10 or y_c.sum() < 20:
        out["veredicto"] = "NO EVALUABLE (poder)"
        return out
    uno = np.ones(len(cods))
    bc, bh = np.column_stack([uno, np.log1p(E_c), lp]), np.column_stack([uno, np.log1p(E_h), lp])
    extra = {"M0": [], "M_mun": [z(pm)], "M_micro": [z(fz)], "M_ambos": [z(pm), z(fz)]}
    ll = {}
    for k, cols in extra.items():
        Xc, Xh = np.column_stack([bc, *cols]), np.column_stack([bh, *cols])
        beta, alfa, ok = ajustar(Xc, y_c, np.full(len(cods), np.log(4.0)))
        ll[k] = nb_ll(y_h, np.exp(Xh @ beta + np.log(2.0)), alfa)
        ll_c = nb_ll(y_c, np.exp(Xc @ beta + np.log(4.0)), alfa)
        out[k] = {"beta": beta.tolist(), "alfa": alfa, "convergio": ok, "LL_calibracion": float(ll_c.sum()),
                  "LL_heldout": float(ll[k].sum())}
    idx = np.random.default_rng(semilla).integers(0, len(cods), size=(B, len(cods)))
    n_h = float(y_h.sum())

    def boot(d):
        b = d[idx].sum(axis=1)
        return float(d.sum()), b

    d1, b1 = boot(ll["M_mun"] - ll["M0"])
    out["PV2_1"] = {"dLL": d1, "ic95": [float(np.percentile(b1, 2.5)), float(np.percentile(b1, 97.5))],
                    "p_unilateral": float((b1 <= 0).mean())}
    mejor = max(("M_mun", "M_micro"), key=lambda k: out[k]["LL_calibracion"])
    g, bg = boot(ll["M_ambos"] - ll[mejor])
    out["PV2_2"] = {"mejor_individual_por_calibracion": mejor, "dLL": g, "por_dia_evento": g / n_h,
                    "p2_5": float(np.percentile(bg, 2.5)) / n_h, "p97_5": float(np.percentile(bg, 97.5)) / n_h}
    if out["PV2_2"]["p2_5"] > 0:
        out["PV2_2"]["clase"] = "GANA"
    elif out["PV2_2"]["p97_5"] < DELTA:
        out["PV2_2"]["clase"] = "SATURA"
    else:
        out["PV2_2"]["clase"] = "NO CONCLUYENTE"
    out["convergencia_todos"] = all(out[k]["convergio"] for k in extra)
    return out


def clasificar(r: dict, alfa: float) -> str:
    if "veredicto" in r:
        return r["veredicto"]
    p1 = r["PV2_1"]
    mec = p1["ic95"][0] > 0 and p1["p_unilateral"] < alfa
    c2 = r["PV2_2"]["clase"]
    if c2 == "GANA":
        return "REFUTADA (una segunda medida del mismo mecanismo agrega información)"
    if not mec:
        return "NO EVALUABLE (el relieve no mejora: sin mecanismo que saturar)"
    if c2 == "SATURA":
        return "CORROBORADA (forma débil)"
    return "NO CONCLUYENTE"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--eventos", type=Path, required=True)
    a = ap.parse_args()
    mun = {m["codigo"]: m for m in json.loads((AQUI / "dem_poligonos_colombia.json").read_text(encoding="utf-8"))["municipios"]}
    pob = {r["codigo"]: float(r["poblacion"]) for r in csv.DictReader(open(AQUI / "v1_panel.csv", encoding="utf-8"))
           if r["poblacion"] not in ("", None)}
    ft = {m["codigo"]: m["F_torr"] for m in json.loads((AQUI / "av2_ftorr_regiones.json").read_text(encoding="utf-8"))["municipios"]}
    ch = json.loads((AQUI / "chirps_diario_colombia.json").read_text(encoding="utf-8"))
    dias = np.array([dt.date.fromisoformat(s) for s in ch["dias"]])
    ev: dict[str, list[dt.date]] = {}
    for r in csv.DictReader(open(a.eventos, encoding="utf-8")):
        ev.setdefault(r["codigo_municipio"], []).append(dt.date.fromisoformat(r["fecha"][:10]))

    def cuenta(c, ini, fin):
        return sum(1 for f in ev.get(c, []) if ini <= f <= fin)

    out = {"prerregistro": "scripts/satelite/PRERREGISTRO_AV2_SATURACION.md", "delta_nats_por_dia_evento": DELTA}
    for reg, deptos in REGIONES.items():
        todos = sorted(c for c in mun if c[:2] in deptos)
        cods = [c for c in todos if c in pob and c in ft and c in ch["municipios"] and pob[c] > 0]
        r = analizar_region(
            cods, np.array([cuenta(c, *CAL) for c in cods], float), np.array([cuenta(c, *HELD) for c in cods], float),
            np.array([exposicion(ch["municipios"][c], dias, *CAL) for c in cods], float),
            np.array([exposicion(ch["municipios"][c], dias, *HELD) for c in cods], float),
            np.log(np.array([pob[c] for c in cods])), np.array([mun[c]["pend_media_pct"] for c in cods]),
            np.array([ft[c] for c in cods]))
        r["excluidos"] = sorted(set(todos) - set(cods))
        out[reg] = r
    out[PRINCIPAL]["veredicto_A_v2"] = clasificar(out[PRINCIPAL], ALFA)
    # Réplicas: Holm m = 2 sobre el p de PV2-1.
    evaluables = sorted((r for r in REPLICAS if "PV2_1" in out[r]), key=lambda r: out[r]["PV2_1"]["p_unilateral"])
    seguir = True
    for i, reg in enumerate(evaluables):
        umbral = ALFA / (len(evaluables) - i)
        pasa = seguir and out[reg]["PV2_1"]["p_unilateral"] < umbral
        out[reg]["veredicto_A_v2"] = clasificar(out[reg], umbral if pasa else 0.0)
        out[reg]["umbral_holm"] = umbral
        seguir = pasa
    for reg in REPLICAS:
        out[reg].setdefault("veredicto_A_v2", clasificar(out[reg], ALFA))
    SALIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: ({kk: vv for kk, vv in v.items() if kk != "excluidos"} if isinstance(v, dict) else v)
                      for k, v in out.items()}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
