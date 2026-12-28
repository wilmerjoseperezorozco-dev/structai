"""EN25d: ¿acierta el método horario cuando le faltan horas? Se las esconde y compara con lo que dicen las horas completas.

Preregistro: docs/investigacion/PREREGISTRO_VALIDACION_HORARIA_2026-12.md. Solo escribe totales: ningún código de estación.
Uso: python scripts/hidro/validar_horario.py CARPETA_HORARIA CARPETA_DIARIA PLAN.json [resultado.json]
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from curvas_horarias import Serie, ano_distinto, clasificar, leer, wilson  # noqa: E402

Z975 = 2.2414
DECIDIDAS = ("ANTIGUA", "NUEVA")


def a_ciegas(nivel: Serie, caudal: Serie, diario: Serie) -> tuple[dict, dict]:
    """(respuesta con solo horas, respuesta con las horas anteriores al último año escondidas y el caudal diario)."""
    nada: Serie = (diario[0][:0], diario[1][:0])
    comun = np.intersect1d(nivel[0], caudal[0], assume_unique=True)
    if not len(comun):
        r = clasificar(nivel, caudal, nada)
        return r, r
    v = caudal[0] > comun[-1] - np.timedelta64(365, "D")
    return clasificar(nivel, caudal, nada), clasificar(nivel, (caudal[0][v], caudal[1][v]), diario)


def puntuar(pares: list[tuple[str, str]]) -> dict:
    conocidas = [(a, b) for a, b in pares if a in DECIDIDAS]
    dec = [(a, b) for a, b in conocidas if b in DECIDIDAS]
    nuevas = [b for a, b in dec if a == "NUEVA"]
    n_ant, n_nue = (sum(a == c for a, _ in conocidas) for c in DECIDIDAS)
    acierto = sum(a == b for a, b in dec) / len(dec) if dec else 0.0
    falsas = sum(b == "ANTIGUA" for b in nuevas) / len(nuevas) if nuevas else 1.0
    suficiente = len(dec) >= 30 and n_ant >= 10 and n_nue >= 10
    return {"respuesta_conocida": len(conocidas), "antiguas_conocidas": n_ant, "nuevas_conocidas": n_nue, "clasificadas_a_ciegas": len(dec), "acierto": round(acierto, 4), "nuevas_dadas_por_antiguas": round(falsas, 4),
            "tabla": {f"horas {a} / a ciegas {b}": n for (a, b), n in sorted(Counter(conocidas).items())},
            "veredicto": "NO_EVALUABLE" if not suficiente else "CONFIRMADA" if acierto >= 0.90 and falsas <= 0.05 else "NO_CONFIRMADA"}


def una(x: tuple[str, str, str]) -> dict:
    e, hor, dia = x
    s = leer(Path(hor) / f"{e}-NIVEL_H.csv"), leer(Path(hor) / f"{e}-CAUDAL_H.csv"), leer(Path(dia) / f"{e}-Q_MEDIA_D.csv")
    real, ciega = a_ciegas(*s)
    return {"real": real["clase"], "ciega": ciega["clase"], "c": clasificar(*s)["clase"], "ano": ano_distinto(x)}


def main() -> None:
    hor, dia, plan = sys.argv[1], sys.argv[2], json.loads(Path(sys.argv[3]).read_text())
    grupos = ("nuevas149", "control60", "faltan")
    est = [(e, hor, dia) for g in grupos for e in plan[g]]
    with ProcessPoolExecutor(8) as ex:
        R = list(ex.map(una, est, chunksize=4))
    por, i = {}, 0
    for g in grupos:
        por[g] = R[i:i + len(plan[g])]
        i += len(plan[g])
    anos = [r["ano"] for r in por["nuevas149"] if r["ano"] is not None]
    k, n = sum(anos), len(anos)
    ic = wilson(k, n, Z975)
    h4 = "NO_EVALUABLE" if n < 30 else "CONFIRMADA" if ic[0] > 0.20 else "NO_CONFIRMADA" if ic[1] <= 0.20 else "NO_CONCLUYENTE"
    h5 = puntuar([(r["real"], r["ciega"]) for r in por["nuevas149"]])
    ya = puntuar([(r["real"], r["ciega"]) for r in por["faltan"]])
    ya["veredicto"] = "SIN_VEREDICTO: ya se habían abierto"
    out = {"H4": {"anos_revisables": n, "falsos": k, "proporcion": round(k / n, 4) if n else None, "ic97_5": ic, "veredicto": h4}, "H5": h5, "H5_en_las_162_sin_veredicto": ya}
    if h5["veredicto"] == "CONFIRMADA":
        def estimar(rs: list[dict]) -> dict:
            a, m = sum(r["c"] == "ANTIGUA" for r in rs), sum(r["c"] in DECIDIDAS for r in rs)
            return {"activas": len(rs), "evaluadas": m, "antiguas": a, "proporcion": round(a / m, 4), "ic95": wilson(a, m), "peor_caso_todas_las_activas": round(a / len(rs), 4), "clases": dict(Counter(r["c"] for r in rs))}
        out["estimacion_descriptiva"] = {"las_162": estimar(por["faltan"]), "las_209_del_censo": estimar(por["nuevas149"] + por["control60"]), "pais_371": estimar(R)}
    s = json.dumps(out, ensure_ascii=False, indent=1)
    if len(sys.argv) > 4:
        Path(sys.argv[4]).write_text(s + "\n", encoding="utf-8", newline="\n")
    print(s)


if __name__ == "__main__":
    main()
