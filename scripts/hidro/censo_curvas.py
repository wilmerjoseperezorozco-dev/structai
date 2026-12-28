"""EN25b: censo de la edad de la curva nivel–caudal en las 935 estaciones del IDEAM con los dos datos diarios.

Preregistro: docs/investigacion/PREREGISTRO_CENSO_CURVAS_2026-12.md. Lee los CSV ya descargados y solo escribe totales: ningún código
de estación. Uso: python scripts/hidro/censo_curvas.py CARPETA [resultado.json]
"""
from __future__ import annotations

import csv
import json
import random
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path
from statistics import median

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1] / "packages" / "contrato-motor"))
from contrato_motor.curva_gasto import edad_curva, edad_curva_por_sesgo  # noqa: E402

SEMILLA, MUESTRA, ACTIVA, UMBRAL = 1496, 300, date(2023, 1, 1), 0.10
CONTROLES = {"Las Varas": "0025027200", "Las Flores": "0025027270"}
Z = 2.2414                                   # bilateral 97,5 %: Holm con dos hipótesis
Serie = dict[date, float]


def serie(ruta: Path) -> Serie:
    d = {}
    for f in ruta.read_text(encoding="utf-8", errors="replace").split("\n")[1:]:
        c = f.split(",")
        try:
            d[date.fromisoformat(c[0][:10])] = float(c[1])
        except (ValueError, IndexError):
            continue
    return d


def wilson(k: int, n: int, z: float = Z) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    m, e = (p + z * z / (2 * n)) / d, z * ((p * (1 - p) + z * z / (4 * n)) / n) ** 0.5 / d
    return m - e, m + e


def veredicto(ic: tuple[float, float]) -> str:
    return "CONFIRMADA" if ic[0] > UMBRAL else "NO_CONFIRMADA" if ic[1] <= UMBRAL else "NO_CONCLUYENTE"


def nivel_bajo(nivel: Serie, desde: int) -> float | None:
    """Cambio (cm) del percentil 10 anual del nivel desde `desde`: pendiente de Theil–Sen por los años transcurridos."""
    anos: dict[int, list[float]] = {}
    for d, h in nivel.items():
        if d.year >= desde:
            anos.setdefault(d.year, []).append(h)
    p = sorted((a, sorted(v)[len(v) // 10]) for a, v in anos.items() if len(v) >= 300)
    if len(p) < 8:
        return None
    return median((y2 - y1) / (a2 - a1) for i, (a1, y1) in enumerate(p) for a2, y2 in p[i + 1:]) * (p[-1][0] - p[0][0])


def una(x: tuple[str, str]) -> dict:
    est, carpeta = x
    q, h = serie(Path(carpeta) / f"{est}-Q_MEDIA_D.csv"), serie(Path(carpeta) / f"{est}-NV_MEDIA_D.csv")
    comunes = set(q) & set(h)
    out = {"est": est, "activa": bool(q) and max(q) >= ACTIVA}
    if not out["activa"] or not comunes or max(comunes) < ACTIVA:
        return out | {"motivo": "sin nivel y caudal a la vez"}
    a, b = edad_curva(h, q), edad_curva_por_sesgo(h, q)
    e = a if a.estado == "EVALUADA" else b
    return out | {"a": a.edad_anos, "b": b.edad_anos, "motivo": a.motivo, "desde_a": a.sin_cambio_desde, "ultimo": max(comunes).year, "ventana": max(comunes).year - min(comunes).year,
                  "deriva_cm": nivel_bajo(h, e.sin_cambio_desde) if e.edad_anos is not None and e.edad_anos >= 10 else None}


def resumen(R: list[dict], edad) -> dict:
    act = [r for r in R if r["activa"]]
    ev = [x for x in (edad(r) for r in act) if x is not None]
    k, n = sum(x >= 10 for x in ev), len(ev)
    ic = wilson(k, n)
    return {"estaciones": len(R), "activas": len(act), "evaluadas": n, "edad_minima": {str(a): sum(x >= a for x in ev) for a in (2, 5, 10, 15, 20, 30)},
            "proporcion_10": round(k / n, 4) if n else None, "ic_97_5": [round(x, 4) for x in ic], "veredicto": veredicto(ic),
            "sensibilidad_todas_las_activas": {"proporcion": round(k / len(act), 4), "ic_97_5": [round(x, 4) for x in wilson(k, len(act))]}}


def main() -> None:
    carpeta = sys.argv[1]
    est = sorted(json.loads((Path(carpeta) / "listado.json").read_text())["Q_MEDIA_D"])
    vistas = set(random.Random(SEMILLA).sample(est, MUESTRA))
    with ProcessPoolExecutor(10) as ex:
        R = list(ex.map(una, [(e, carpeta) for e in est], chunksize=8))
    por = {r["est"]: r for r in R}
    va, fl = (por[c].get("desde_a") for c in CONTROLES.values())
    control = va is not None and fl is not None and va <= 2020 and fl >= 2021
    dos = [(r["a"], r["b"]) for r in R if r.get("a") is not None]
    con_b = [(a, b) for a, b in dos if b is not None]
    aciertos = sum((a >= 10) == (b >= 10) for a, b in con_b)
    nuevas = [b for a, b in con_b if a < 10]
    puerta = {"evaluadas_por_a": len(dos), "tambien_por_b": len(con_b), "acierto": round(aciertos / len(con_b), 4), "nuevas_marcadas_antiguas": round(sum(b >= 10 for b in nuevas) / len(nuevas), 4)}
    puerta["pasa"] = puerta["acierto"] >= 0.90 and puerta["nuevas_marcadas_antiguas"] <= 0.05
    h1 = resumen([r for r in R if r["est"] not in vistas], lambda r: r.get("a"))
    h2 = resumen(R, lambda r: r["a"] if r.get("a") is not None else r.get("b"))
    if not puerta["pasa"]:
        h2["veredicto"] = "NO_EVALUABLE"
    if not control:
        h1["veredicto"] = h2["veredicto"] = "NO_EVALUABLE"
    der = [r["deriva_cm"] for r in R if r.get("a") is not None and r["a"] >= 10 and r["deriva_cm"] is not None]
    with (AQUI / "revision_area_estaciones.csv").open(encoding="utf-8") as f:
        red = {r["codigo"] for r in csv.DictReader(f) if r["clase"] not in ("area_ajena", "dudosa")}  # las 470 de reajuste_470.py
    enred = [r for r in R if r["est"] in red and r.get("a") is not None]
    out = {"control": {"Las Varas": va, "Las Flores": fl, "pasa": control}, "H1_635_nuevas_metodo_A": h1, "compuerta_B": puerta, "H2_935_metodos_A_y_B": h2,
           "descriptivo_935_metodo_A": resumen(R, lambda r: r.get("a")), "descriptivo_300_ya_vistas": resumen([r for r in R if r["est"] in vistas], lambda r: r.get("a")),
           "motivos_no_evaluable_A": dict(Counter(r["motivo"] for r in R if r["activa"] and r.get("a") is None)),
           "exploratorio": {"antiguas_A_con_tendencia": len(der), "nivel_bajo_baja_30cm_o_mas": sum(x <= -30 for x in der), "nivel_bajo_sube_30cm_o_mas": sum(x >= 30 for x in der),
                            "red_de_crecientes": len(red), "de_ellas_evaluadas": len(enred), "de_ellas_10_anos_o_mas": sum(r["a"] >= 10 for r in enred)}}
    s = json.dumps(out, ensure_ascii=False, indent=1)
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(s + "\n", encoding="utf-8", newline="\n")
    print(s)


if __name__ == "__main__":
    main()
