"""EN25c: edad de la curva nivel–caudal con datos horarios, para los ríos donde el promedio diario no alcanza.

Preregistro: docs/investigacion/PREREGISTRO_CURVAS_HORARIAS_2026-12.md. Lee CSV ya descargados y solo escribe totales: ningún código de
estación. Uso: python scripts/hidro/curvas_horarias.py CARPETA_HORARIA CARPETA_DIARIA PLAN.json [resultado.json]
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

TOL, TOL_M3S, FRACCION, DIAS, ANTIGUA = 0.02, 0.02, 0.90, 30, 10
TOL_DIA, FRACCION_DIA = 0.05, 0.80
ACTIVA = np.datetime64("2023-01-01")
Serie = tuple[np.ndarray, np.ndarray]            # tiempos únicos y ordenados, valores


def leer(ruta: Path) -> Serie:
    t, x = [], []
    for f in ruta.read_text(encoding="utf-8", errors="replace").split("\n")[1:]:
        c = f.split(",")
        if len(c) > 1 and c[1].strip():
            t.append(c[0][:19].replace(" ", "T"))
            x.append(float(c[1]))
    tt, i = np.unique(np.array(t, dtype="datetime64[s]"), return_index=True)
    return tt, np.array(x, dtype=float)[i]


def curva(h: np.ndarray, q: np.ndarray) -> Serie:
    k = np.rint(h)
    o = np.argsort(k, kind="stable")
    n, ini = np.unique(k[o], return_index=True)
    return n, np.array([np.median(g) for g in np.split(q[o], ini[1:])])


def _dentro(c: Serie, h: np.ndarray) -> np.ndarray:
    return (h >= c[0][0]) & (h <= c[0][-1])


def _dias(t: np.ndarray) -> np.ndarray:
    return t.astype("datetime64[D]")


def _anos(t: np.ndarray) -> np.ndarray:
    return t.astype("datetime64[Y]").astype(int) + 1970


def misma_horaria(c: Serie, t: np.ndarray, h: np.ndarray, q: np.ndarray) -> bool | None:
    m = _dentro(c, h)
    if len(np.unique(_dias(t[m]))) < DIAS:
        return None
    r = np.interp(h[m], *c)
    return bool(np.mean(np.abs(q[m] - r) <= np.maximum(TOL * np.abs(r), TOL_M3S)) >= FRACCION)


def razon_diaria(c: Serie, nivel: Serie, diario: Serie) -> Serie:
    """Caudal medio diario publicado / promedio del caudal de la curva en los niveles de ese día."""
    t, h = nivel
    d, ini, n = np.unique(_dias(t), return_index=True, return_counts=True)
    if not len(d) or not len(diario[0]):
        return d[:0], np.array([])
    bien = np.add.reduceat(_dentro(c, h).astype(int), ini) == n
    q = np.add.reduceat(np.interp(h, *c), ini) / n
    usa = bien & (n >= 2) & (q > 0)
    comun, i, j = np.intersect1d(d[usa], _dias(diario[0]), return_indices=True)
    return comun, diario[1][j] / q[usa][i]


def misma_diaria(r: np.ndarray) -> bool | None:
    if len(r) < DIAS:
        return None
    return bool(abs(np.median(r) - 1) <= TOL and np.mean(np.abs(r - 1) <= TOL_DIA) >= FRACCION_DIA)


def clasificar(nivel: Serie, caudal: Serie, diario: Serie) -> dict:
    t, i, j = np.intersect1d(nivel[0], caudal[0], assume_unique=True, return_indices=True)
    if not len(t) or t[-1] < ACTIVA:
        return {"clase": "NO_EVALUABLE", "motivo": "sin pares horarios desde 2023"}
    h, q = nivel[1][i], caudal[1][j]
    inicio = t[-1] - np.timedelta64(365, "D")
    ref = t > inicio
    dias, orden = np.unique(_dias(t[ref]), return_inverse=True)
    if len(dias) < 2 * DIAS:
        return {"clase": "NO_EVALUABLE", "motivo": "pocos días recientes"}
    par = orden % 2 == 0
    if misma_horaria(curva(h[ref][par], q[ref][par]), t[ref][~par], h[ref][~par], q[ref][~par]) is not True:
        return {"clase": "NO_EVALUABLE", "motivo": "el nivel horario no reproduce el caudal"}
    c, ultimo = curva(h[ref], q[ref]), int(_anos(t[-1:])[0])
    d, r = razon_diaria(c, nivel, diario)
    via_diaria = misma_diaria(r[d > _dias(np.array([inicio]))[0]]) is True
    ah, ad, desde, usada = _anos(t), _anos(d), ultimo, False
    for a in range(ultimo, min(int(_anos(nivel[0][:1])[0]), ultimo) - 1, -1):
        v = misma_horaria(c, t[ah == a], h[ah == a], q[ah == a])
        if v is None and via_diaria:
            v = misma_diaria(r[ad == a])
            usada = usada or v is not None
        if v is False:
            break
        if v:
            desde = a
    else:
        a = None
    edad = ultimo - desde
    clase = "ANTIGUA" if edad >= ANTIGUA else "NUEVA" if a is not None else "SIN_ANOS"
    return {"clase": clase, "edad": edad, "via_diaria": usada, "motivo": None if clase != "SIN_ANOS" else "la vía diaria no sirve" if not via_diaria else "la serie no llega a 10 años"}


def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    if not n:
        return [0.0, 1.0]
    p, d = k / n, 1 + z * z / n
    m, e = (p + z * z / (2 * n)) / d, z * ((p * (1 - p) + z * z / (4 * n)) / n) ** 0.5 / d
    return [round(m - e, 4), round(m + e, 4)]


def una(x: tuple[str, str, str]) -> dict:
    e, hor, dia = x
    return clasificar(leer(Path(hor) / f"{e}-NIVEL_H.csv"), leer(Path(hor) / f"{e}-CAUDAL_H.csv"), leer(Path(dia) / f"{e}-Q_MEDIA_D.csv"))


def ano_distinto(x: tuple[str, str, str]) -> bool | None:
    """Exploratorio, posterior a ver la compuerta: el año que el método A dio por distinto, ¿cumple la curva hora por hora?"""
    from censo_curvas import edad_curva, serie
    e, hor, dia = x
    a = edad_curva(serie(Path(dia) / f"{e}-NV_MEDIA_D.csv"), serie(Path(dia) / f"{e}-Q_MEDIA_D.csv")).ultimo_ano_distinto
    n, q = leer(Path(hor) / f"{e}-NIVEL_H.csv"), leer(Path(hor) / f"{e}-CAUDAL_H.csv")
    t, i, j = np.intersect1d(n[0], q[0], assume_unique=True, return_indices=True)
    if a is None or not len(t):
        return None
    ref, m = t > t[-1] - np.timedelta64(365, "D"), _anos(t) == a
    return misma_horaria(curva(n[1][i][ref], q[1][j][ref]), t[m], n[1][i][m], q[1][j][m])


def main() -> None:
    from censo_curvas import una as metodo_a
    hor, dia, plan = sys.argv[1], sys.argv[2], json.loads(Path(sys.argv[3]).read_text())
    est = plan["control60"] + plan["faltan"]
    with ProcessPoolExecutor(6) as ex:
        A = ex.map(metodo_a, [(e, dia) for e in plan["control60"]], chunksize=4)
        R = list(ex.map(una, [(e, hor, dia) for e in est], chunksize=3))
        A = [r["a"] for r in A]
        ex_a = list(ex.map(ano_distinto, [(e, hor, dia) for e in plan["control60"]], chunksize=4))
    n0 = len(plan["control60"])
    ctl, fal = R[:n0], R[n0:]
    pares = [(a >= ANTIGUA, r["clase"] == "ANTIGUA") for a, r in zip(A, ctl) if r["clase"] in ("ANTIGUA", "NUEVA")]
    nuevas = [b for a, b in pares if not a]
    acierto, falsas = sum(a == b for a, b in pares) / max(len(pares), 1), sum(nuevas) / max(len(nuevas), 1)
    puerta = {"clasificadas": len(pares), "acierto": round(acierto, 4), "nuevas_dadas_por_antiguas": round(falsas, 4), "tabla_A_C": {f"A {'antigua' if a else 'nueva'} / C {'antigua' if b else 'nueva'}": n for (a, b), n in sorted(Counter(pares).items())},
              "pasa": len(pares) >= 30 and acierto >= 0.90 and falsas <= 0.05}
    k, n = sum(r["clase"] == "ANTIGUA" for r in fal), sum(r["clase"] in ("ANTIGUA", "NUEVA") for r in fal)
    ic = wilson(k, n)
    ver = "NO_EVALUABLE" if not puerta["pasa"] or n < 30 else "CONFIRMADA" if ic[0] > 0.10 else "NO_CONFIRMADA" if ic[1] <= 0.10 else "NO_CONCLUYENTE"

    def cuenta(rs: list[dict]) -> dict:
        return {"clases": dict(Counter(r["clase"] for r in rs)), "motivos": dict(Counter(r["motivo"] for r in rs if r["motivo"])), "con_via_diaria": sum(r.get("via_diaria", False) for r in rs)}
    out = {"compuerta": puerta, "control": cuenta(ctl), "faltantes": cuenta(fal), "H3": {"evaluadas": n, "antiguas": k, "proporcion": round(k / n, 4) if n else None, "ic95": ic, "veredicto": ver},
           "exploratorio_ano_distinto_de_A": {"la_hora_dice_misma_curva": sum(v is True for v in ex_a), "la_hora_confirma_el_cambio": sum(v is False for v in ex_a), "sin_horas_para_ver": sum(v is None for v in ex_a)}}
    s = json.dumps(out, ensure_ascii=False, indent=1)
    if len(sys.argv) > 4:
        Path(sys.argv[4]).write_text(s + "\n", encoding="utf-8", newline="\n")
    print(s)


if __name__ == "__main__":
    main()
