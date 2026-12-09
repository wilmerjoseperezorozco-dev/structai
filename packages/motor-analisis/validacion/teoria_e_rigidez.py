"""Teoría candidata E: rigidez relativa losa–muro como parámetro dominante del error del diafragma rígido.

Prerregistro: validacion/PRERREGISTRO_TEORIA_E.md (publicado antes de generar el held-out).

R_piso (por dirección de carga) se calcula a mano, sin el modelo de elementos finitos:
- Diafragma: viga Timoshenko en su plano (E = fe·Ec, G = E/2(1+ν), I = t·B³/12, A_s = 5/6·t·B) con apoyos rígidos en
  las líneas de muro, carga uniforme. c = flecha máxima / carga total.
- Muros: voladizo de altura N·H con EI = n_muros·Ec·0,70·tw·L³/12 y fuerzas de piso triangulares (F_i ∝ i).
- R_piso = máx_i c·|F_i − F_{i−1}| / máx_i deriva_muro_i (deflexión relativa del diafragma entre pisos frente a la
  deriva máxima de los muros).

Uso:
  python -I validacion/teoria_e_rigidez.py --ajuste      # ajuste en los datos de HE5b2 (ya vistos) -> umbral R*
  python -I validacion/teoria_e_rigidez.py --heldout     # genera y evalúa los edificios nuevos (solo tras publicar)
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

import he5b_muros_607 as hm  # noqa: E402
import he5b2_muros_607 as h2  # noqa: E402
from he6_qi_deriva import EC, H  # noqa: E402

NX, NU, FC_MURO = hm.NX, hm.NU, hm.FC_MURO
SALIDA_AJUSTE = AQUI / "teoria_e_ajuste.json"
SALIDA = AQUI / "teoria_e_resultados.json"
HELDOUT_E = {"N": (4, 8, 12), "L": (4.5, 7.0), "NY": (3, 5, 8), "t": (0.07, 0.12), "TW": (0.15, 0.30),
             "FE": (0.35, 0.70)}
B_BOOT, SEMILLA = 2000, 578
ALFA = 0.05
AUC_MIN, AUC_LI_MIN, BACC_MIN, MARGEN_NI = 0.90, 0.85, 0.80, 0.03


def soportes(disp: str, d: str, ny: int, L: float):
    """Luz S, peralte B y posiciones de las líneas de muro a lo largo de la viga-diafragma."""
    if d == "y":                                # carga en Y: viga a lo largo de X
        S, B = NX * L, ny * L
        sop = [L, 2 * L] if disp == "nucleo" else [0.0, S]
    else:                                       # carga en X: viga a lo largo de Y
        S, B = ny * L, NX * L
        j = (ny - 2) // 2
        if disp == "nucleo":
            sop = [j * L, (j + 1) * L]
        elif disp == "extremos_centro":
            sop = [0.0, ((ny - 1) // 2) * L, S]
        else:
            sop = [0.0, S]
    return S, B, sorted(set(sop))


def flecha_viga(S: float, B: float, t: float, E: float, sop, n: int = 240) -> float:
    """Flecha máxima de una viga Timoshenko con apoyos rígidos en `sop` bajo carga uniforme w = 1 (por metro)."""
    G = E / (2 * (1 + NU))
    EI, GA = E * t * B**3 / 12, 5 / 6 * G * t * B
    le = S / n
    nd = 2 * (n + 1)
    K, F = np.zeros((nd, nd)), np.zeros(nd)
    phi = 12 * EI / (GA * le**2)
    k = EI / (le**3 * (1 + phi)) * np.array([
        [12, 6 * le, -12, 6 * le], [6 * le, (4 + phi) * le**2, -6 * le, (2 - phi) * le**2],
        [-12, -6 * le, 12, -6 * le], [6 * le, (2 - phi) * le**2, -6 * le, (4 + phi) * le**2]])
    for e in range(n):
        ix = [2 * e, 2 * e + 1, 2 * e + 2, 2 * e + 3]
        K[np.ix_(ix, ix)] += k
        F[ix] += np.array([le / 2, le**2 / 12, le / 2, -le**2 / 12])
    fijos = {2 * int(round(s / le)) for s in sop}
    libres = [i for i in range(nd) if i not in fijos]
    u = np.zeros(nd)
    u[libres] = np.linalg.solve(K[np.ix_(libres, libres)], F[libres])
    return float(np.abs(u[0::2]).max())


def deriva_muro_max(N: int, EI: float, F) -> float:
    """Deriva de piso máxima de un voladizo con cargas puntuales F_i a la altura i·H."""
    h = np.arange(1, N + 1) * H
    z = np.concatenate([[0.0], h])
    u = np.zeros(N + 1)
    for Fi, hi in zip(F, h):
        u += Fi * np.where(z <= hi, z**2 * (3 * hi - z), hi**2 * (3 * z - hi)) / (6 * EI)
    return float(np.max(np.diff(u)))


def r_piso(disp: str, d: str, N: int, L: float, ny: int, t: float, fe: float, tw: float = 0.20) -> float:
    S, B, sop = soportes(disp, d, ny, L)
    c = flecha_viga(S, B, t, fe * EC, sop) / S
    F = np.arange(1, N + 1, dtype=float)
    F *= 1000.0 / F.sum()
    nw = 3 if (disp == "extremos_centro" and d == "x") else 2
    EI = nw * EC * FC_MURO * tw * L**3 / 12
    salto = c * np.abs(np.diff(np.concatenate([[0.0], F])))
    return float(salto.max() / deriva_muro_max(N, EI, F))


def filas_he5b2():
    """Filas (edificio, dirección) de HE5b2 ya vistas: búsqueda + held-out 1×1, con fe 0,25 / 0,5 / 1,0."""
    d = json.loads((AQUI / "he5b2_muros_607_resultados.json").read_text(encoding="utf-8"))
    out = []
    for clave, fe in (("principal", 0.5), ("sens_025", 0.25), ("sens_100", 1.0)):
        for k in ("edificios", "edificios_heldout_1x1"):
            for f in d[clave].get(k, []):
                for di in "xy":
                    out.append({"sistema": f["sistema"], "disposicion": f["disposicion"], "N": f["N"], "L": f["L"],
                                "ny": f["ny"], "t": f["t"], "fe": fe, "tw": 0.20, "dir": di,
                                "error": max(f[f"error_V_{di}"], f[f"error_deriva_{di}"]),
                                "razon_A3672a": f[f"razon_A3672a_{di}"]})
    return out


def auc(pos, neg) -> float:
    """AUC de Mann-Whitney (empates = 1/2)."""
    v = np.concatenate([pos, neg])
    r = np.argsort(np.argsort(v, kind="mergesort"), kind="mergesort").astype(float) + 1
    for x in np.unique(v):                       # rangos medios en empates
        m = v == x
        if m.sum() > 1:
            r[m] = r[m].mean()
    return float((r[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def ajuste() -> dict:
    """Logística P(error ≥ 5 %) = σ(a + b·ln R_piso) en los datos ya vistos; R* = exp(−a/b)."""
    from scipy.optimize import minimize
    filas = filas_he5b2()
    lr = np.log([r_piso(f["disposicion"], f["dir"], f["N"], f["L"], f["ny"], f["t"], f["fe"]) for f in filas])
    y = np.array([f["error"] >= hm.UMBRAL for f in filas])
    def nll(th):                                 # logística sin penalización por máxima verosimilitud
        z = th[0] + th[1] * lr
        return float(np.sum(np.logaddexp(0.0, z) - y * z))
    r = minimize(nll, np.zeros(2), method="BFGS")
    a, b = float(r.x[0]), float(r.x[1])
    rz = np.array([f["razon_A3672a"] for f in filas])
    out = {"n_filas": len(filas), "a": a, "b": b, "R_estrella": math.exp(-a / b),
           "auc_R_piso_en_muestra": auc(lr[y], lr[~y]), "auc_razon_A3672a_en_muestra": auc(rz[y], rz[~y]),
           "nota": "Datos de HE5b2 ya vistos: el ajuste construye la teoría; no es evidencia a favor."}
    SALIDA_AJUSTE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def _wilson(k, n, z=1.96):
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [c - h, c + h]


def evaluar_heldout(gp, filas_previas=None) -> list[dict]:
    hechas = {(f["sistema"], f["disposicion"], f["N"], f["L"], f["ny"], f["t"], f["tw"], f["fe"]) for f in (filas_previas or [])}
    out = list(filas_previas or [])
    tw0 = hm.TW
    try:
        for sis, disp, N, L, ny, t, tw, fe in itertools.product(hm.SISTEMAS, hm.DISPOSICIONES, *HELDOUT_E.values()):
            if (sis, disp, N, L, ny, t, tw, fe) in hechas:
                continue
            hm.TW = tw                                # prop_muro lee el espesor global en cada llamada
            f = h2.evaluar(gp, sis, disp, N, L, ny, t, fe)
            f.update({"tw": tw, "fe": fe})
            out.append(f)
    finally:
        hm.TW = tw0
    return out


def criterios(edificios: list[dict], aj: dict) -> dict:
    rng = np.random.default_rng(SEMILLA)
    filas = []
    for f in edificios:
        for di in "xy":
            e = max(f[f"error_V_{di}"], f[f"error_deriva_{di}"])
            filas.append((len(filas) // 2, math.log(r_piso(f["disposicion"], di, f["N"], f["L"], f["ny"], f["t"], f["fe"], f["tw"])),
                          f[f"razon_A3672a_{di}"], e >= hm.UMBRAL))
    ed = np.array([r[0] for r in filas])
    lr, rz, y = (np.array([r[i] for r in filas]) for i in (1, 2, 3))
    auc_r, auc_z = auc(lr[y], lr[~y]), auc(rz[y], rz[~y])
    pred = lr > math.log(aj["R_estrella"])
    sens, esp = float(pred[y].mean()), float((~pred[~y]).mean())
    bacc = (sens + esp) / 2
    ids = np.unique(ed)
    br, bd = [], []
    for _ in range(B_BOOT):                         # bootstrap por edificio (las dos direcciones van juntas)
        s = rng.choice(ids, size=len(ids))
        idx = np.concatenate([np.flatnonzero(ed == i) for i in s])
        yy = y[idx]
        if yy.all() or (~yy).all():
            continue
        a1, a2 = auc(lr[idx][yy], lr[idx][~yy]), auc(rz[idx][yy], rz[idx][~yy])
        br.append(a1)
        bd.append(a1 - a2)
    br, bd = np.array(br), np.array(bd)
    li_r = float(np.percentile(br, 2.5))
    li_d = float(np.percentile(bd, 2.5))
    e1 = auc_r >= AUC_MIN and li_r > AUC_LI_MIN and bacc >= BACC_MIN
    e2 = li_d > -MARGEN_NI
    return {"n_edificios": len(edificios), "n_filas": len(filas), "n_error_ge_5pct": int(y.sum()),
            "E1": {"auc_R_piso": auc_r, "ic95": [li_r, float(np.percentile(br, 97.5))], "R_estrella": aj["R_estrella"],
                   "sensibilidad": sens, "especificidad": esp, "exactitud_balanceada": bacc, "cumple": bool(e1)},
            "E2": {"auc_razon_A3672a_MEF": auc_z, "delta_auc": auc_r - auc_z,
                   "ic95_delta": [li_d, float(np.percentile(bd, 97.5))], "margen_no_inferioridad": -MARGEN_NI,
                   "cumple": bool(e2)},
            "replicas_validas": int(len(br))}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--ajuste", action="store_true")
    ap.add_argument("--heldout", action="store_true")
    a = ap.parse_args()
    if a.ajuste:
        print(json.dumps(ajuste(), ensure_ascii=False, indent=1))
    if a.heldout:
        aj = json.loads(SALIDA_AJUSTE.read_text(encoding="utf-8"))
        gp = hm._geopot()
        parcial = AQUI / "teoria_e_heldout_parcial.json"
        previas = json.loads(parcial.read_text(encoding="utf-8")) if parcial.exists() else []
        t0 = time.time()
        edificios = evaluar_heldout(gp, previas)
        parcial.write_text(json.dumps(edificios), encoding="utf-8")
        res = {"prerregistro": "validacion/PRERREGISTRO_TEORIA_E.md", "ajuste": aj, "segundos": round(time.time() - t0),
               **criterios(edificios, aj), "edificios": edificios}
        SALIDA.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
        print(json.dumps({k: v for k, v in res.items() if k != "edificios"}, ensure_ascii=False, indent=1, default=float))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
