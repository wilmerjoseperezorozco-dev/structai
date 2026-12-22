"""HL1 (#1398): ¿un índice a mano anticipa cuándo alguna columna queda con tracción neta última en la base?

λ = E·h_eq / (W·B/2), el mayor de las dos direcciones, con E = Σ Fs/R, h_eq = Σ Fi·hi / Σ Fi, W el peso sísmico y B el lado
en planta paralelo al sismo. La respuesta la da el orquestador (reacciones 3D y combinaciones B.2.4). La muestra y los
criterios se publicaron en el issue antes de correr.

    python scripts/memorias_sinteticas/hl1_levantamiento.py      -> hl1_levantamiento_resultados.json
"""
from __future__ import annotations

import itertools
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1] / "packages" / "orquestador"))
SEMILLA, N, N_BOOT = 20261222, 400, 4000
ZONAS = (0.05, 0.10, 0.15, 0.20, 0.25, 0.30)


def caso(i: int) -> dict:
    g = np.random.default_rng([SEMILLA, i])
    nx, ny, pisos = int(g.integers(1, 5)), int(g.integers(1, 5)), int(g.integers(2, 11))
    lx, ly = (round(float(g.uniform(3.5, 7.0)), 1) for _ in range(2))
    luz, aa = max(lx, ly), float(g.choice(ZONAS))
    lado = 50 * round((300 + 25 * pisos * luz / 5) / 50)
    return dict(luces_x_m=(lx,) * nx, luces_y_m=(ly,) * ny, alturas_piso_m=(round(float(g.uniform(2.6, 3.6)), 1),) * pisos,
                columnas_mm=(lado,) * pisos, vigas_mm=((300, 50 * int(np.ceil(luz * 1000 / 12 / 50))),) * pisos,
                carga_muerta_kpa=round(float(g.uniform(4.0, 7.0)), 1), carga_viva_kpa=1.8, aa=aa, av=aa,
                perfil_suelo=str(g.choice(["B", "C", "D", "E"])),
                capacidad="DMI" if aa <= 0.10 else "DMO" if aa <= 0.20 else "DES")


def evaluar(i: int) -> dict:
    from src import cimentacion_edificio_3d as ci, diseno_edificio_3d as de
    p = de.ProyectoEdificio3D(**caso(i))
    nodos, r = ci.reacciones_por_caso(p)
    combs = ci.combinaciones(list(r))
    pu = min(float(ci._comb(r, cu, n["k"])[0]) for n in nodos for _nom, _cs, cu in combs)
    s = de.analisis_sismico(p, de.construir_modelo(p))
    h = list(itertools.accumulate(p.alturas_piso_m))
    lam = max(sum(f * z for f, z in zip(s[d]["E_kn"], h)) / (s["W_kn"] * sum(luces) / 2)
              for d, luces in (("x", p.luces_x_m), ("y", p.luces_y_m)))
    return {"i": i, "lambda": lam, "aa_fa": p.aa * s["fa"], "traccion": pu <= 0, "pu_min_kn": pu, "aa": p.aa, "pisos": len(h),
            "vanos_min": min(len(p.luces_x_m), len(p.luces_y_m))}


def auc(x, y) -> float:
    a, b = x[y], x[~y]
    d = a[:, None] - b[None, :]
    return float((d > 0).mean() + 0.5 * (d == 0).mean())


def main():
    with ProcessPoolExecutor(5) as ex:
        filas = list(ex.map(evaluar, range(N), chunksize=8))
    y = np.array([f["traccion"] for f in filas])
    lam, zona = np.array([f["lambda"] for f in filas]), np.array([f["aa_fa"] for f in filas])
    aj = np.arange(N) % 2 == 0                                     # pares: fijan λ*; impares: evalúan
    ev = ~aj
    cortes = np.unique(lam[aj])
    youden = [(lam[aj & y] >= c).mean() + (lam[aj & ~y] < c).mean() for c in cortes]
    corte = float(cortes[int(np.argmax(youden))])
    n1, n0 = int(y[ev].sum()), int((~y[ev]).sum())
    r = {"issue": 1398, "n": N, "evaluacion": {"con_traccion": n1, "sin_traccion": n0}, "lambda_corte": corte}
    if min(n1, n0) < 30:
        r["HL1"] = "NO_EVALUABLE"
    else:
        L, Z, Y = lam[ev], zona[ev], y[ev]
        g, bl, bd = np.random.default_rng(SEMILLA), [], []
        while len(bl) < N_BOOT:
            k = g.integers(0, len(Y), len(Y))
            if 0 < Y[k].sum() < len(Y):
                bl.append(auc(L[k], Y[k]))
                bd.append(bl[-1] - auc(Z[k], Y[k]))
        a, z = auc(L, Y), auc(Z, Y)
        r |= {"auc_lambda": a, "auc_lambda_ic95": np.percentile(bl, [2.5, 97.5]).tolist(), "auc_aa_fa": z,
              "delta": a - z, "delta_ic95": np.percentile(bd, [2.5, 97.5]).tolist(),
              "sensibilidad": float((L[Y] >= corte).mean()), "especificidad": float((L[~Y] < corte).mean())}
        r["HL1"] = "CONFIRMADA" if a >= 0.90 and r["auc_lambda_ic95"][0] >= 0.85 and a - z >= 0.03 else "NO_CONFIRMADA"
    print(json.dumps(r, indent=2, ensure_ascii=False))
    (AQUI / "hl1_levantamiento_resultados.json").write_text(json.dumps({**r, "casos": filas}, ensure_ascii=False, indent=0),
                                                            encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
