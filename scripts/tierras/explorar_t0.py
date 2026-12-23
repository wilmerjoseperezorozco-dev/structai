"""L3 tierras, T0 EXPLORATORIO: estados volumétricos (banco, suelto, compactado) con dos conjuntos publicados.

Masa seca constante: V_a·γd_a = V_b·γd_b. No es un motor ni una validación: los datos se miraron antes de fijar umbrales.
Uso: python scripts/tierras/explorar_t0.py            (menos de 5 s; solo numpy)
"""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

DATOS = Path(__file__).resolve().parents[2] / "docs" / "investigacion" / "tierras"
PCF_A_G_CM3 = 0.45359237 / 0.3048**3 / 1000
GS_SUPUESTO = 2.70  # supuesto de la curva de saturación; ninguno de los dos conjuntos se ajusta con él
TIPICO_WISDOT = {"arena limpia": (10, 15), "arena limosa": (15, 25), "limo": (20, 30), "arcilla": (25, 35)}
CLASE = {"SP": "arena limpia", "SM": "arena limosa", "SP-SM": "arena limosa", "SC-SM": "arena limosa",
         "ML": "limo", "CL": "arcilla", "CH": "arcilla"}


def leer(nombre: str) -> list[dict]:
    with open(DATOS / nombre, encoding="utf-8", newline="") as f:
        filas = list(csv.DictReader(x for x in f if not x.startswith("#")))
    return [{k: (v if k in ("uscs", "suelo") else (float(v) if v else None)) for k, v in r.items()} for r in filas]


def cambio_pct(densidad_origen: float, densidad_destino: float) -> float:
    """Cambio de volumen, en %, al pasar de un estado a otro con la misma masa seca."""
    return 100 * (densidad_origen / densidad_destino - 1)


def saturacion(w: np.ndarray, s: float) -> np.ndarray:
    """γd = Gs·S/(S + w·Gs), con w en fracción y S el grado de saturación."""
    return GS_SUPUESTO * s / (s + w * GS_SUPUESTO)


def ajustar_s(w: np.ndarray, d: np.ndarray) -> float:
    malla = np.linspace(0.3, 1.0, 701)
    return float(malla[np.argmin([np.abs(d - saturacion(w, s)).mean() for s in malla])])


def dejar_uno_fuera(w: np.ndarray, d: np.ndarray) -> dict[str, float]:
    e: dict[str, list[float]] = {"media": [], "lineal": [], "saturacion": []}
    for i in range(len(d)):
        m = np.arange(len(d)) != i
        b, a = np.polyfit(w[m], d[m], 1)
        e["media"].append(abs(d[i] - d[m].mean()))
        e["lineal"].append(abs(d[i] - (a + b * w[i])))
        e["saturacion"].append(abs(d[i] - saturacion(w[i:i + 1], ajustar_s(w[m], d[m]))[0]))
    return {k: float(np.mean(v)) for k, v in e.items()}


def calcular() -> dict:
    sinc, wis = leer("sincelejo_dib_2020.csv"), leer("wisconsin_g22_05.csv")
    w = np.array([r["w_pct"] for r in sinc]) / 100
    d = np.array([r["densidad_seca"] for r in sinc])
    b, a = np.polyfit(w, d, 1)
    s = ajustar_s(w, d)
    ext = [r for r in wis if r["uscs"] in ("ML", "CL", "CH") and r["banco_pcf"]]
    we = np.array([r["w_banco_pct"] for r in ext]) / 100
    de = np.array([r["banco_pcf"] for r in ext]) * PCF_A_G_CM3
    pred = {"media": np.full(len(de), d.mean()), "lineal": a + b * we, "saturacion": saturacion(we, s)}
    estados = []
    for r in wis:
        if not r["banco_pcf"]:
            continue
        clase = CLASE.get(r["uscs"])
        estados.append({"suelo": r["suelo"], "uscs": r["uscs"], "clase": clase,
                        "banco_a_suelto": cambio_pct(r["banco_pcf"], r["suelto_pcf"]),
                        "compactado_a_banco": cambio_pct(r["proctor_pcf"], r["banco_pcf"]),
                        "tipico": float(np.mean(TIPICO_WISDOT[clase])) if clase else None})
    return {"n_sincelejo": len(d), "lineal": (float(a), float(b)), "s": s, "loo": dejar_uno_fuera(w, d),
            "n_externo": len(de), "externo_mae": {k: float(np.abs(v - de).mean()) for k, v in pred.items()},
            "externo_sesgo": {k: float((v - de).mean()) for k, v in pred.items()}, "estados": estados}


def main() -> None:
    r = calcular()
    print(f"Sincelejo n={r['n_sincelejo']}: gd = {r['lineal'][0]:.3f} {r['lineal'][1]:+.3f}·w; S={r['s']:.3f}")
    print("MAE dejando uno fuera (g/cm3):", {k: round(v, 3) for k, v in r["loo"].items()})
    print(f"Wisconsin finos n={r['n_externo']}, sin reajustar. MAE:", {k: round(v, 3) for k, v in r["externo_mae"].items()},
          "sesgo:", {k: round(v, 3) for k, v in r["externo_sesgo"].items()})
    for e in r["estados"]:
        t = "" if e["tipico"] is None else f"  tabla {e['tipico']:.0f}"
        print(f"{e['suelo']:>2} {e['uscs']:<6} banco→suelto {e['banco_a_suelto']:5.1f} %  compactado→banco {e['compactado_a_banco']:5.1f} %{t}")
    for c in TIPICO_WISDOT:
        v = [e["compactado_a_banco"] for e in r["estados"] if e["clase"] == c]
        print(f"{c}: medido medio {np.mean(v):.1f} % (n={len(v)}), tabla típica {TIPICO_WISDOT[c]}")
    x = np.array([[e["compactado_a_banco"], e["tipico"]] for e in r["estados"] if e["tipico"] is not None])
    print(f"tabla menos medido: media {np.mean(x[:, 1] - x[:, 0]):.1f} puntos, n={len(x)}, por encima en {int((x[:, 1] > x[:, 0]).sum())}")
    s = np.array([e["banco_a_suelto"] for e in r["estados"]])
    print(f"banco→suelto: {s.min():.0f} a {s.max():.0f} %, media {s.mean():.0f} %")


if __name__ == "__main__":
    main()
