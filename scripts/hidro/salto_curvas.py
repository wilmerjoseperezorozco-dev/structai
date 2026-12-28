"""EN25e: cuánto cambia el caudal, para el mismo nivel, cuando se renueva la curva nivel–caudal.

Preregistro: docs/investigacion/PREREGISTRO_SALTO_CURVAS_2026-12.md. Lee CSV ya descargados y solo escribe totales: ningún código de
estación. Uso: python scripts/hidro/salto_curvas.py CARPETA_HORARIA PLAN.json [resultado.json]
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from curvas_horarias import DIAS, FRACCION, TOL, TOL_M3S, Serie, _anos, _dentro, _dias, curva, leer, misma_horaria  # noqa: E402

UMBRAL, HUECO, DESFASE, REMUESTREOS = 0.10, 3, 300, 10_000


def _fraccion(c: Serie, h: np.ndarray, q: np.ndarray, tol: float) -> float:
    r = np.interp(h, *c)
    return float(np.mean(np.abs(q - r) <= np.maximum(tol * np.abs(r), TOL_M3S)))


def anos_utiles(t: np.ndarray, h: np.ndarray, q: np.ndarray) -> dict[int, tuple]:
    out, a = {}, _anos(t)
    for y in np.unique(a):
        m = a == y
        dias, orden = np.unique(_dias(t[m]), return_inverse=True)
        par = orden % 2 == 0
        if len(dias) >= 2 * DIAS and misma_horaria(curva(h[m][par], q[m][par]), t[m][~par], h[m][~par], q[m][~par]) is True:
            out[int(y)] = (t[m], h[m], q[m], curva(h[m], q[m]))
    return out


def corrimiento(c: Serie, t: np.ndarray, h: np.ndarray, q: np.ndarray, tol: float) -> int | None:
    """Desfase constante del nivel (cm) que devuelve las horas a la curva nueva, el más pequeño; None si no hay."""
    for k in sorted(range(-DESFASE, DESFASE + 1), key=abs):
        m = _dentro(c, h + k)
        if m.any() and len(np.unique(_dias(t[m]))) >= DIAS and _fraccion(c, h[m] + k, q[m], tol) >= FRACCION:
            return k
    return None


def cambio(vieja: Serie, nueva: Serie, h: np.ndarray, t: np.ndarray, banda: np.ndarray) -> tuple[float, float] | None:
    """(tamaño, cambio con signo) en la banda de niveles, como fracción; None con menos de 5 días."""
    m = banda & _dentro(nueva, h)
    a, b = np.interp(h[m], *vieja), np.interp(h[m], *nueva)
    pos = (a > 0) & (b > 0)
    if len(np.unique(_dias(t[m][pos]))) < 5:
        return None
    r = np.log(b[pos] / a[pos])
    return float(np.expm1(np.median(np.abs(r)))), float(np.expm1(np.median(r)))


def renovaciones(nivel: Serie, caudal: Serie, tol: float = TOL) -> tuple[list[dict], int]:
    """Renovaciones de una estación y cuántos pares de años útiles se pudieron comparar."""
    t, i, j = np.intersect1d(nivel[0], caudal[0], assume_unique=True, return_indices=True)
    u = anos_utiles(t, nivel[1][i], caudal[1][j])
    ys, out, comparados = sorted(u), [], 0
    desde, conocida = (ys[0] if ys else 0), False
    for a, b in zip(ys, ys[1:]):
        if b - a > HUECO:
            desde, conocida = b, False
            continue
        ta, ha, qa, ca = u[a]
        cb = u[b][3]
        m = _dentro(cb, ha)
        if not m.any() or len(np.unique(_dias(ta[m]))) < DIAS:
            desde, conocida = b, False
            continue
        comparados += 1
        if _fraccion(cb, ha[m], qa[m], tol) >= FRACCION:
            continue
        out.append({"alta": cambio(ca, cb, ha, ta, ha > np.percentile(ha, 90)), "baja": cambio(ca, cb, ha, ta, ha < np.percentile(ha, 25)),
                    "corrimiento": corrimiento(cb, ta, ha, qa, tol) is not None, "duracion": a - desde + 1 if conocida else None})
        desde, conocida = b, True
    return out, comparados


def una(x: tuple[str, str]) -> dict:
    e, hor = x
    s = leer(Path(hor) / f"{e}-NIVEL_H.csv"), leer(Path(hor) / f"{e}-CAUDAL_H.csv")
    r2, n = renovaciones(*s)
    r5, _ = renovaciones(*s, tol=0.05)
    return {"r2": r2, "r5": r5, "comparados": n}


def por_estacion(R: list[list[dict]], banda: str, con_corrimiento: bool = False) -> np.ndarray:
    v = [[x[banda][0] for x in r if x[banda] and (con_corrimiento or not x["corrimiento"])] for r in R]
    return np.array([np.median(x) for x in v if x])


def mediana_ic(x: np.ndarray, semilla: int = 1512) -> dict:
    if not len(x):
        return {"estaciones": 0}
    g = np.random.default_rng(semilla)
    b = np.median(x[g.integers(0, len(x), (REMUESTREOS, len(x)))], axis=1)
    return {"estaciones": len(x), "mediana": round(float(np.median(x)), 4), "ic97_5": [round(float(v), 4) for v in np.percentile(b, [1.25, 98.75])], "p25_p75_p90": [round(float(v), 4) for v in np.percentile(x, [25, 75, 90])]}


def veredicto(m: dict) -> str:
    if m["estaciones"] < 30:
        return "NO_EVALUABLE"
    return "CONFIRMADA" if m["ic97_5"][0] > UMBRAL else "NO_CONFIRMADA" if m["ic97_5"][1] <= UMBRAL else "NO_CONCLUYENTE"


def _rangos(x: np.ndarray) -> np.ndarray:
    _, inv, n = np.unique(x, return_inverse=True, return_counts=True)
    return (np.cumsum(n) - (n - 1) / 2)[inv]


def spearman_permutado(grupo: np.ndarray, x: np.ndarray, y: np.ndarray, semilla: int = 1512) -> tuple[float, float]:
    """rho y p de una cola (rho > 0). La duración se permuta dentro de la estación si tiene varias; las que tienen una, entre ellas."""
    g = np.random.default_rng(semilla)
    _, inv, n = np.unique(grupo, return_inverse=True, return_counts=True)
    bloque = np.where(n[inv] > 1, inv, -1)
    rx, ry = _rangos(x), _rangos(y)
    rho = float(np.corrcoef(rx, ry)[0, 1])
    base, cuenta = np.argsort(bloque, kind="stable"), 0
    for _ in range(REMUESTREOS):
        p = np.empty_like(rx)
        p[base] = rx[np.lexsort((g.random(len(rx)), bloque))]
        cuenta += np.corrcoef(p, ry)[0, 1] >= rho - 1e-12
    return rho, (cuenta + 1) / (REMUESTREOS + 1)


def main() -> None:
    hor, plan = sys.argv[1], json.loads(Path(sys.argv[2]).read_text())
    with ProcessPoolExecutor(8) as ex:
        R = list(ex.map(una, [(e, hor) for g in ("nuevas149", "control60", "faltan") for e in plan[g]], chunksize=4))
    r2, r5 = [r["r2"] for r in R], [r["r5"] for r in R]
    todas = [x for r in r2 for x in r]
    h6 = mediana_ic(por_estacion(r2, "alta"))
    con = [(i, x["duracion"], x["alta"][0]) for i, r in enumerate(r2) for x in r if x["duracion"] and x["alta"] and not x["corrimiento"]]
    h7: dict = {"renovaciones": len(con), "veredicto": "NO_EVALUABLE"}
    if len(con) >= 30:
        g, d, y = (np.array(v, dtype=float) for v in zip(*con))
        rho, p = spearman_permutado(g, d, y)
        h7 |= {"estaciones": len(set(g)), "rho": round(rho, 3), "p": round(p, 4), "veredicto": "CONFIRMADA" if rho > 0 and p < 0.025 else "NO_CONFIRMADA",
               "mediana_por_duracion": {k: [int(m.sum()), round(float(np.median(y[m])), 4) if m.any() else None] for k, m in (("1", d == 1), ("2 a 4", (d >= 2) & (d <= 4)), ("5 o más", d >= 5))}}
    signo = [x["alta"][1] for x in todas if x["alta"] and not x["corrimiento"]]
    out = {"estaciones": len(R), "con_anos_comparables": sum(r["comparados"] > 0 for r in R), "pares_de_anos": sum(r["comparados"] for r in R), "renovaciones": len(todas), "corrimientos_del_cero": sum(x["corrimiento"] for x in todas),
           "H6": h6 | {"veredicto": veredicto(h6)}, "aguas_bajas": mediana_ic(por_estacion(r2, "baja")), "H7": h7,
           "signo_en_aguas_altas": {"sube": sum(s > 0 for s in signo), "baja": sum(s < 0 for s in signo)},
           "sensibilidad": {"con_corrimientos": mediana_ic(por_estacion(r2, "alta", True)), "umbral_5_por_ciento": mediana_ic(por_estacion(r5, "alta"))}}
    s = json.dumps(out, ensure_ascii=False, indent=1)
    if len(sys.argv) > 3:
        Path(sys.argv[3]).write_text(s + "\n", encoding="utf-8", newline="\n")
    print(s)


if __name__ == "__main__":
    main()
