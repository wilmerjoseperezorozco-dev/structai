"""¿Cuándo conviene agregar una variable? Balance entre lo que explica y lo que cuesta estimarla (teoría A, exploratorio).

Informe: docs/investigacion/RESULTADOS_BALANCE_INFORMACION.md
Uso: python balance_informacion.py CATALOGO.csv CARPETA_Q_MX_A     (menos de un minuto)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
T, SEMILLA, N_BOOT = 10, 601, 10_000
LAMBDAS, TAMANOS = (1.0, 0.9, 0.7, 0.5, 0.3, 0.1, 0.03, 0.0), (10, 15, 25, 50, 100)
REGLAS = {"nunca": np.inf, "siempre": -np.inf, "F>1": 1.0, "F>2": 2.0, "F>3.84": 3.84, "F>10": 10.0}


def ganancia_esperada(r2_parcial: float, n: float, q: int = 1) -> float:
    """Fracción del error cuadrático que se espera quitar en datos nuevos al agregar q variables, ajustando con n casos.

    Lo que explican (R² parcial de la variable TAL COMO SE MIDIÓ) menos lo que cuesta estimarlas. Es la forma por caso de la condición de
    Wu, Harris y McAuley (2007). Supone que la relación es la misma donde se ajusta y donde se usa."""
    if not (0 <= r2_parcial < 1 and n > 0 and q >= 1):
        raise ValueError("se necesita 0 <= R² parcial < 1, n > 0 y q >= 1")
    return r2_parcial - q * (1 - r2_parcial) / n


def casos_minimos(r2_parcial: float, q: int = 1) -> float:
    """Casos independientes a partir de los cuales agregar las q variables deja de perder en promedio."""
    if not 0 < r2_parcial < 1:
        raise ValueError("el R² parcial debe estar entre 0 y 1")
    return q * (1 - r2_parcial) / r2_parcial


def confiabilidad_condicional(confiabilidad: float, r2_con_las_demas: float) -> float:
    """Confiabilidad de lo que la variable agrega sobre las que ya están. `r2_con_las_demas` usa la variable medida.

    Baja a 0 cuando lo no redundante es puro error de medición: ahí la saturación y la falta de confiabilidad son lo mismo."""
    if not (0 < confiabilidad <= 1 and 0 <= r2_con_las_demas < 1):
        raise ValueError("se necesita 0 < confiabilidad <= 1 y 0 <= R² < 1")
    return max(0.0, (confiabilidad - r2_con_las_demas) / (1 - r2_con_las_demas))


def error_de(X, y, tr, te):
    b = np.linalg.lstsq(X[tr], y[tr], rcond=None)[0]
    return y[te] - X[te] @ b, float(((y[tr] - X[tr] @ b) ** 2).sum())


def agregar(a, p, y, tr, te):
    """(F de la variable en el ajuste, ganancia relativa de error cuadrático en `te`) al agregar p a un modelo con a."""
    u = np.ones(len(y))
    (e1, s1), (e2, s2) = error_de(np.column_stack([u, a]), y, tr, te), error_de(np.column_stack([u, a, p]), y, tr, te)
    return (s1 - s2) / (s2 / (len(tr) - 3)), 1 - float((e2 ** 2).mean() / (e1 ** 2).mean())


def r2_parcial(a, p, y):
    u, i = np.ones(len(y)), np.arange(len(y))
    return 1 - error_de(np.column_stack([u, a, p]), y, i, i)[1] / error_de(np.column_stack([u, a]), y, i, i)[1]


def ensuciar(v, lam, rng):
    """v con error de medición: confiabilidad `lam`. Con 0 queda ruido puro."""
    return rng.normal(0, 1, len(v)) if lam == 0 else v + rng.normal(0, v.std() * np.sqrt(1 / lam - 1), len(v)) if lam < 1 else v


def main(catalogo, carpeta):
    sys.path[:0] = [str(AQUI), str(AQUI.parent / "satelite")]
    import ic90_regional as ic
    import modelo_lluvia as ml
    import reajuste_470 as r4
    ln, rng = np.log, np.random.default_rng(SEMILLA)

    def ciego(a, p, q, E):
        u, E = np.ones(len(a)), E.astype(float)
        return [ln(q) - (X * r4.ajustes(X, ln(q), E)).sum(1) for X in (np.column_stack([u, ln(a)]), np.column_stack([u, ln(a), ln(p)]))]

    def dif(e):
        return np.abs(e[1]) - np.abs(e[0])

    viejo = ic.cargar(catalogo)
    todas, clase = r4.cargar(catalogo, carpeta)
    d = ml.filtrar(todas, ~np.isin(clase, r4.MALAS))
    pos = {c: i for i, c in enumerate(d["codigo"])}
    comunes = np.array([c in pos for c in viejo["codigo"]])
    v, w = ml.filtrar(viejo, comunes), ml.filtrar(d, np.array([pos[c] for c in viejo["codigo"][comunes]]))
    assert np.allclose(v["q"][T], w["q"][T])
    bl, E = ic.particion(w)
    ev, en = ciego(v["area"], v["lluvia"], w["q"][T], E), ciego(w["area"], w["lluvia"], w["q"][T], E)
    bv, Ev = ic.particion(viejo)
    R = {"confiabilidad_area": {"n": int(comunes.sum()), "lambda_area_vieja": float(np.cov(ln(v["area"]), ln(w["area"]))[0, 1] / ln(v["area"]).var(ddof=1)),
                                "lluvia_con_area_vieja": ml.media_por_bloques(dif(ev), bl), "lluvia_con_area_corregida": ml.media_por_bloques(dif(en), bl),
                                "cambio": ml.media_por_bloques(dif(en) - dif(ev), bl)},
         "las_257_viejas": ml.media_por_bloques(dif(ciego(viejo["area"], viejo["lluvia"], viejo["q"][T], Ev)), bv)}
    a, p, y, n = ln(d["area"]), ln(d["lluvia"]), ln(d["q"][T]), len(d["area"])
    bl, E = ic.particion(d)
    R["dosis"] = {"n": n, "r2_parcial_lluvia": r2_parcial(a, p, y), "filas": []}
    for lam in LAMBDAS:
        o, f = [], []
        for _ in range(1 if lam == 1 else 40):
            x = ensuciar(p, lam, rng)
            e = ciego(d["area"], np.exp(x), d["q"][T], E)
            o.append(1 - (e[1] ** 2).mean() / (e[0] ** 2).mean())
            f.append(ganancia_esperada(r2_parcial(a, x, y), n))
        R["dosis"]["filas"].append({"confiabilidad": lam, "observada": float(np.mean(o)), "formula": float(np.mean(f))})
    R["muestra_pequena"], g = [], np.unique(bl)
    for m in TAMANOS:
        for lam in (1.0, 0.3, 0.05, 0.0):
            F, G = [], []
            for _ in range(400):
                k = rng.permutation(g)
                te, pool = np.flatnonzero(np.isin(bl, k[:len(g) // 3])), np.flatnonzero(np.isin(bl, k[len(g) // 3:]))
                r = agregar(a, ensuciar(p, lam, rng), y, rng.choice(pool, m, replace=False), te)
                F.append(r[0])
                G.append(r[1])
            F, G = np.array(F), np.array(G)
            R["muestra_pequena"].append({"n": m, "confiabilidad": lam, "veces_que_gana": float((G > 0).mean()),
                                         "ganancia_por_regla": {k: float(np.where(F > u, G, 0).mean()) for k, u in REGLAS.items()}})
    R["region_no_vista"] = {}
    for r in ("Andina", "Caribe", "Pacifica", "Orinoquia"):
        te = np.flatnonzero(d["region"] == r)
        X = np.column_stack([np.ones(len(te)), a[te], p[te]])
        cb = []
        for _ in range(2000):
            i = rng.integers(0, len(te), len(te))
            cb.append(np.linalg.lstsq(X[i], y[te][i], rcond=None)[0][2])
        F, G = agregar(a, p, y, np.flatnonzero(d["region"] != r), te)
        R["region_no_vista"][r] = {"n": len(te), "F_en_el_ajuste": float(F), "ganancia": G, "exponente_lluvia": float(np.linalg.lstsq(X, y[te], rcond=None)[0][2]),
                                   "exponente_ic95": [float(x) for x in np.percentile(cb, [2.5, 97.5])]}
    (AQUI / "balance_informacion_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: x for k, x in R.items() if k != "muestra_pequena"}, indent=0, ensure_ascii=False))
    for f in R["muestra_pequena"]:
        print(f["n"], f["confiabilidad"], round(f["veces_que_gana"], 2), {k: round(100 * x, 1) for k, x in f["ganancia_por_regla"].items()})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:3])
