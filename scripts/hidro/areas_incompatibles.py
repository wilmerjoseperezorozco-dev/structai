"""Cuencas de #151 cuyo caudal medio no cabe en la lluvia que reciben, y qué cambia al quitarlas (#1566, enmienda 1; posterior a los datos).

Uso: python scripts/hidro/areas_incompatibles.py CATALOGO.csv MEDIOS.csv
MEDIOS.csv: codigo, q_medio_m3s (media multianual del IDEAM ponderada por días del mes).
Salidas: areas_incompatibles.csv (una fila por estación) y areas_incompatibles_resultados.json.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parents[1] / "packages" / "contrato-motor"))
import ic90_regional as ic  # noqa: E402
from contrato_motor.balance_hidrico import MARGEN_LLUVIA, area_incompatible, escorrentia_mm  # noqa: E402

MARGENES = (1.0, MARGEN_LLUVIA, 1.5)
MIN_REGION = 30
N_BOOT = 10_000
SEMILLA = 1566


def recortar(d, m):
    return {k: ({T: v[m] for T, v in x.items()} if k == "q" else x[m]) for k, x in d.items()}


def constantes(d):
    out = {}
    for T in ic.TS:
        q = float(np.median(d["q"][T] / d["area"]))
        lo, hi = np.percentile(np.log(d["q"][T] / (q * d["area"])), [5, 95])
        out[T] = {"q": q, "factor_inferior": float(np.exp(lo)), "factor_superior": float(np.exp(hi))}
    return out


def errores_m2(d, entrena, T):
    """|ln obs − ln pred| de M2 (área, lluvia y pendiente) en la misma validación ciega."""
    X = np.column_stack([np.ones(len(d["area"])), np.log(d["area"]), np.log(d["lluvia"]), np.log(d["pendiente"])])
    y = np.log(d["q"][T])
    return np.array([abs(y[i] - X[i] @ np.linalg.lstsq(X[entrena[i]], y[entrena[i]], rcond=None)[0]) for i in range(len(y))])


def diferencia(a, b, bloque):
    """Mediana de a − b con IC 95 % por bloques; negativa = a se equivoca menos."""
    dif = a - b
    grupos = [np.where(bloque == k)[0] for k in np.unique(bloque)]
    rng = np.random.default_rng(SEMILLA)
    bs = [np.median(dif[np.concatenate([grupos[j] for j in rng.integers(0, len(grupos), len(grupos))])]) for _ in range(N_BOOT)]
    return {"dif_mediana_abs_ln": float(np.median(dif)), "ic95": [float(x) for x in np.percentile(bs, [2.5, 97.5])]}


def analizar(d):
    bloque, entrena = ic.particion(d)
    val = {T: ic.validar(d["area"], d["q"][T], d["region"], entrena, ic.VARIANTES) for T in ic.TS}
    tabla, central = ic.tabular(val, d["region"], bloque)
    n = {r: int((d["region"] == r).sum()) for r in (*ic.DECIDEN, "Orinoquia")}
    deciden = tuple(r for r in ic.DECIDEN if n[r] >= MIN_REGION)
    b0, m2 = np.abs(val[ic.T_PRIMARIO][1]), errores_m2(d, entrena, ic.T_PRIMARIO)
    return {"n": n, "bloques": int(len(np.unique(bloque))), "cobertura_nacional": ic.cobertura_nacional(val), "regiones_que_deciden": deciden,
            "decision": ic.decidir(tabla, deciden), "constantes_motor": constantes(d),
            "factor_tipico_T10": {"B0": float(np.exp(np.median(b0))), "M2": float(np.exp(np.median(m2)))},
            "M2_menos_B0_T10": diferencia(m2, b0, bloque), "valor_central": central, "por_periodo": tabla}


def main(catalogo, medios):
    d = ic.cargar(catalogo)
    with open(medios, encoding="utf-8") as f:
        qm = {r["codigo"]: float(r["q_medio_m3s"]) for r in csv.DictReader(f)}
    qm = np.array([qm[c] for c in d["codigo"]])
    escor = np.array([escorrentia_mm(q, a) for q, a in zip(qm, d["area"])])
    mal = {m: np.array([area_incompatible(q, a, p, m) for q, a, p in zip(qm, d["area"], d["lluvia"])]) for m in MARGENES}
    with open(AQUI / "areas_incompatibles.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["codigo", "region", "area_km2", "q_medio_m3s", "escorrentia_mm", "lluvia_mm", "area_incompatible"])
        for i in range(len(qm)):
            w.writerow([d["codigo"][i], d["region"][i], f"{d['area'][i]:.2f}", f"{qm[i]:.3f}", f"{escor[i]:.0f}", f"{d['lluvia'][i]:.0f}", int(mal[MARGEN_LLUVIA][i])])
    R = {"enmienda": "docs/investigacion/PREREGISTRO_IC90_REGIONAL_2026-12.md#enmienda-1", "posterior_a_los_datos": True,
         "excluidas": {str(m): {r: int((v & (d["region"] == r)).sum()) for r in (*ic.DECIDEN, "Orinoquia")} for m, v in mal.items()},
         "original": {k: v for k, v in analizar(d).items() if k not in ("por_periodo", "valor_central")},
         "depurado": {str(m): analizar(recortar(d, ~v)) for m, v in mal.items()}}
    (AQUI / "areas_incompatibles_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("excluidas", R["excluidas"])
    for nombre, a in (("original", R["original"]), *R["depurado"].items()):
        print("==", nombre, a["n"], a["cobertura_nacional"], a["regiones_que_deciden"], a["decision"], a["factor_tipico_T10"], a["M2_menos_B0_T10"])
        print("   ", {T: {k: round(x, 3) for k, x in c.items()} for T, c in a["constantes_motor"].items()})
    a = R["depurado"][str(MARGEN_LLUVIA)]
    ic.imprimir(a["por_periodo"])
    print(a["valor_central"][ic.T_PRIMARIO])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    assert math.isclose(MARGEN_LLUVIA, 1.2)
    main(*sys.argv[1:3])
