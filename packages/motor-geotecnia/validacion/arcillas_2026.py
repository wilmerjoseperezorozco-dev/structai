"""Contraste con 2.148 arcillas del mundo (#136). Reglas en PRERREGISTRO_ARCILLAS_2026.md.

Datos: Kootahi (2026), Zenodo 22763430, CC BY 4.0. No se versionan.
Uso (desde packages/motor-geotecnia): python validacion/arcillas_2026.py <arcillas.csv> [salida.json]
El CSV sale de scripts/datos/ordenar_suelos_campo.py.
"""
from __future__ import annotations

import csv
import json
import statistics as st
import sys
from collections import Counter, defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI.parents[1] / "contrato-motor"))
from src.consolidacion import asentamiento_primario  # noqa: E402

PA = 100.0                 # kPa: la base normaliza con «approximately 100 kPa»
GS_PLAUSIBLE = (2.5, 2.9)
DELTAS, RAZONES = (25.0, 50.0, 100.0, 200.0), (0.1, 0.2)


def leer(ruta: Path) -> list[dict]:
    texto = ("sitio", "referencia")
    return [{k: v if k in texto else (float(v) if v != "" else None) for k, v in r.items()}
            for r in csv.DictReader(ruta.open(encoding="utf-8"))]


def gs_implicito(f: dict) -> float:
    """Gs que satura el suelo: S = w·Gs/e = 1 (la fórmula de motor-suelos/fases.py)."""
    return f["e0"] / (f["w_pct"] / 100.0)


def limites_coherentes(f: dict) -> bool:
    return abs(f["ll_pct"] - f["lp_pct"] - f["ip_pct"]) <= 1.0 and f["ip_pct"] > 0 and \
        abs((f["w_pct"] - f["lp_pct"]) / f["ip_pct"] - f["il"]) <= 0.02


def razon_nc(sigma0: float, sigma_p: float, delta: float, cr_cc: float) -> float:
    """Asentamiento suponiendo σ'p = σ'0 sobre el asentamiento con σ'p medido. Cc, e0 y espesor se cancelan."""
    comun = dict(cc=1.0, cr=cr_cc, e0=1.0, espesor_m=1.0, sigma0_kpa=sigma0, delta_kpa=delta)
    return asentamiento_primario(**comun, sigma_p_kpa=sigma0) / asentamiento_primario(**comun, sigma_p_kpa=sigma_p)


def clase_plasticidad(f: dict) -> str:
    return ("H" if f["ll_pct"] >= 50 else "L") + (" sobre" if f["ip_pct"] >= 0.73 * (f["ll_pct"] - 20) else " bajo") + " la línea A"


def _cuantiles(v: list[float]) -> dict:
    q = st.quantiles(v, n=10, method="inclusive")
    return {"p10": q[0], "mediana": st.median(v), "p90": q[8]}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    filas = leer(Path(sys.argv[1]))
    gs = [gs_implicito(f) for f in filas]
    ok = [f for f in filas if f["sigma_p_pa"] >= f["sigma_v0_pa"]]
    costo = {}
    for d in DELTAS:
        for r in RAZONES:
            sitios, clases, todo = defaultdict(list), defaultdict(list), []
            for f in ok:
                x = razon_nc(f["sigma_v0_pa"] * PA, f["sigma_p_pa"] * PA, d, r)
                todo.append(x); sitios[f["sitio"]].append(x); clases[clase_plasticidad(f)].append(x)
            costo[f"Δσ={d:g} kPa, Cr/Cc={r}"] = {**_cuantiles(todo), "mediana_entre_sitios": st.median(map(st.median, sitios.values())),
                                               "por_clase": {k: st.median(v) for k, v in sorted(clases.items())}}
    sal = {"registros": len(filas), "sitios": len({f["sitio"] for f in filas}),
           "gs_fuera_de_rango": sum(not GS_PLAUSIBLE[0] <= g <= GS_PLAUSIBLE[1] for g in gs), "gs_implicito": _cuantiles(gs),
           "limites_incoherentes": sum(not limites_coherentes(f) for f in filas),
           "rechazados_sigma_p_menor": len(filas) - len(ok), "ocr": _cuantiles([f["ocr"] for f in filas]),
           "clases": dict(sorted(Counter(map(clase_plasticidad, filas)).items())), "costo_de_suponer_nc": costo}
    t = json.dumps(json.loads(json.dumps(sal), parse_float=lambda x: round(float(x), 3)), ensure_ascii=False, indent=1)
    print(t)
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(t + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
