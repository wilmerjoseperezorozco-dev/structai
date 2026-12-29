"""Reajuste del modelo de área y lluvia (M1) con las 470 estaciones de área revisada y validación ciega por zonas (#1568).

Preregistro: docs/investigacion/PREREGISTRO_REAJUSTE_470_2026-12.md
Uso: python reajuste_470.py CATALOGO.csv CARPETA_Q_MX_A     (menos de un minuto)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent / "satelite")]
import cuencas_nacionales as cn  # noqa: E402
import ic90_regional as ic  # noqa: E402
import modelo_lluvia as ml  # noqa: E402
from estadistica import cuantiles_conformes  # noqa: E402

T0, MIN_GRUPO, PISO, RANGO = ic.T_PRIMARIO, 30, 0.80, (0.85, 0.97)
MALAS = ("area_ajena", "dudosa")
TOL_CONTROL = 1e-6


def ajustes(X, y, pesos):
    """Coeficientes de un ajuste por mínimos cuadrados por cada fila booleana de `pesos` (m × n)."""
    G = (pesos @ (X[:, :, None] * X[:, None, :]).reshape(len(X), -1)).reshape(len(pesos), X.shape[1], X.shape[1])
    return np.linalg.solve(G, (pesos @ (X * y[:, None]))[:, :, None])[:, :, 0]


def validar_anidado(area, lluvia, q, entrena):
    """Error ciego y límites ciegos de cada estación.

    Ni el valor central ni el intervalo de la estación i ven datos suyos, de su mismo río ni de menos de 50 km: el intervalo sale de repetir
    la validación ciega dentro del entrenamiento de i."""
    X, y = np.column_stack([np.ones(len(area)), np.log(area), np.log(lluvia)]), np.log(q)
    E = entrena.astype(float)
    err = y - (X * ajustes(X, y, E)).sum(1)
    lim = np.empty((len(y), 2))
    for i, t in enumerate(entrena):
        lim[i] = cuantiles_conformes((y - (X * ajustes(X, y, E * E[i])).sum(1))[t])
    return err, lim


def grupos(d):
    """Grupos que deben cumplir el piso de cobertura: región, tercio de área y tercio de lluvia."""
    g = {r: d["region"] == r for r in np.unique(d["region"])}
    for c in ("area", "lluvia"):
        a, b = np.quantile(d[c], [1 / 3, 2 / 3])
        g |= {f"{c}_baja": d[c] <= a, f"{c}_media": (d[c] > a) & (d[c] <= b), f"{c}_alta": d[c] > b}
    return g


def cobertura(dentro, d, bloque):
    def uno(m):
        b = ic.bootstrap_por_cluster(dentro[m].astype(float), bloque[m])
        return {"n": int(m.sum()), "cobertura": float(dentro[m].mean()), "ic95": [b["ic_inf"], b["ic_sup"]]}
    return {**uno(np.ones(len(dentro), bool)), "por_grupo": {k: uno(m) for k, m in grupos(d).items()}}


def veredictos(dif, cob):
    h2 = RANGO[0] <= cob["cobertura"] <= RANGO[1] and all(v["cobertura"] >= PISO for v in cob["por_grupo"].values() if v["n"] >= MIN_GRUPO)
    return {"H1": "CONFIRMADA" if dif["ic95"][1] < 0 else "NO_CONFIRMADA", "H2": "CONFIRMADA" if h2 else "NO_CONFIRMADA"}


def analizar(d, T):
    bloque, entrena = ic.particion(d)
    err, lim = validar_anidado(d["area"], d["lluvia"], d["q"][T], entrena)
    b0 = ic.validar(d["area"], d["q"][T], d["region"], entrena, {"N": ("N", 0.0)})
    lo, hi = cuantiles_conformes(err)
    return {**ml.media_por_bloques(np.abs(err) - np.abs(b0[1]), bloque), "factor_tipico": {"M1": float(np.exp(np.median(np.abs(err)))), "B0": float(np.exp(np.median(np.abs(b0[1]))))},
            "coef": [float(x) for x in ml.ajustar(d["area"], d["lluvia"], d["q"][T])], "factor_inferior": float(np.exp(lo)), "factor_superior": float(np.exp(hi)),
            "sesgo_mediano_por_grupo": {k: float(np.exp(np.median(err[m]))) for k, m in grupos(d).items()},
            "cobertura_M1": cobertura((err >= lim[:, 0]) & (err <= lim[:, 1]), d, bloque), "cobertura_B0": cobertura(b0[0]["N"]["dentro"], d, bloque)}


def fuera_de_region(d, T):
    """Cobertura al predecir cada región grande sin haber visto ninguna estación de ella."""
    out = {}
    for r in np.unique(d["region"]):
        m = d["region"] == r
        if m.sum() < MIN_GRUPO:
            continue
        o = ml.filtrar(d, ~m)
        _, entrena = ic.particion(o)
        err, _ = validar_anidado(o["area"], o["lluvia"], o["q"][T], entrena)
        lo, hi = cuantiles_conformes(err)
        e = np.log(d["q"][T][m]) - ml.ln_m1(ml.ajustar(o["area"], o["lluvia"], o["q"][T]), d["area"][m], d["lluvia"][m])
        out[str(r)] = {"n": int(m.sum()), "cobertura": float(((e >= lo) & (e <= hi)).mean()), "obs_sobre_pred": float(np.exp(np.median(e)))}
    return out


def cargar(catalogo, carpeta):
    """Las 494 estaciones en uso y su clase de la revisión de área."""
    from gev_anual import leer
    archivo = {p.name.split("-")[0]: p for p in Path(carpeta).glob("*.csv")}
    clase = {r["codigo"]: r["clase"] for r in cn.leer(AQUI / "revision_area_estaciones.csv")}
    fq = {r["codigo"]: {"q_gev": ml.crecientes(leer(archivo[r["codigo"]]))} for r in cn.leer(AQUI / "cuencas_sin_usar.csv") if r["codigo"] in clase}
    d = ml.unir(ml.unir(ml.cargar(catalogo, "calibracion"), ml.cargar(catalogo, "aparte")), ml.cargar(catalogo, "nueva", "cuencas_sin_usar.csv", fq))
    if set(d["codigo"]) != set(clase) or len(d["codigo"]) != len(clase):
        raise SystemExit("las estaciones no son las 494 revisadas")
    return d, np.array([clase[c] for c in d["codigo"]])


def main(catalogo, carpeta):
    K = json.loads((AQUI / "modelo_lluvia_congelado.json").read_text(encoding="utf-8"))
    c = ml.cargar(catalogo, "calibracion")
    control = float(np.max(np.abs(ml.ajustar(c["area"], c["lluvia"], c["q"][T0]) - K["M1"][str(T0)]["coef"])))
    if control > TOL_CONTROL:
        raise SystemExit(f"control del instrumento: no reproduce el modelo congelado ({control}); no se lee nada")
    todas, clase = cargar(catalogo, carpeta)
    buenas = ~np.isin(clase, MALAS)
    d = ml.filtrar(todas, buenas)
    R = {"control": control, "n": int(buenas.sum()), "area_km2": [float(d["area"].min()), float(d["area"].max())], "lluvia_mm": [float(d["lluvia"].min()), float(d["lluvia"].max())],
         "principal": {str(T): analizar(d, T) for T in ic.TS}, "con_las_494": analizar(todas, T0),
         "sin_las_que_no_tienen_contraste": analizar(ml.filtrar(todas, buenas & (clase != "sin_contraste")), T0), "region_no_vista": fuera_de_region(d, T0)}
    p = R["principal"][str(T0)]
    R["veredictos"] = veredictos(p, p["cobertura_M1"])
    (AQUI / "reajuste_470_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({**R, "principal": p}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:3])
