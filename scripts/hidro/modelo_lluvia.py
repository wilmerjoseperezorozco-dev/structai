"""Prueba del modelo de área y lluvia (M1) en estaciones que nunca se han usado (#1568).

Preregistro: docs/investigacion/PREREGISTRO_MODELO_LLUVIA_2026-12.md
  python modelo_lluvia.py cuencas DIR15S.tif CAMELS_AREAS.csv CATALOGO.csv MEDIOS.csv LLUVIA.npz   (no lee crecientes)
  python modelo_lluvia.py congelar CATALOGO.csv     (solo calibración; escribe modelo_lluvia_congelado.json)
  python modelo_lluvia.py probar CATALOGO.csv CARPETA_Q_MX_A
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
import revalidar_cuencas as rv  # noqa: E402
from areas_incompatibles import constantes  # noqa: E402
from estadistica import cuantiles_conformes  # noqa: E402

T0, MIN_ANIOS, MAX_REP = ic.T_PRIMARIO, 15, 0.10
MIN_ESTACIONES, MIN_BLOQUES, MIN_REGION = 60, 20, 30
TOLERANCIA_CONTROL, N_CONTROL = 0.01, 10
N_BOOT, SEMILLA = 10_000, 1568


def ajustar(area, lluvia, q):
    """[a, b, c] de ln Q = a + b ln A + c ln P por mínimos cuadrados."""
    return np.linalg.lstsq(np.column_stack([np.ones(len(area)), np.log(area), np.log(lluvia)]), np.log(q), rcond=None)[0]


def ln_m1(coef, area, lluvia):
    return coef[0] + coef[1] * np.log(area) + coef[2] * np.log(lluvia)


def media_por_bloques(dif, bloque):
    """Media con IC 95 % remuestreando bloques espaciales."""
    g = [dif[bloque == k] for k in np.unique(bloque)]
    s, n = np.array([x.sum() for x in g]), np.array([len(x) for x in g])
    i = np.random.default_rng(SEMILLA).integers(0, len(g), (N_BOOT, len(g)))
    return {"media": float(dif.mean()), "ic95": [float(x) for x in np.percentile(s[i].sum(1) / n[i].sum(1), [2.5, 97.5])], "n": len(dif), "bloques": len(g)}


def veredictos(union, nuevas, cobertura):
    """union/nuevas: media de |error M1| − |error B0| e IC; cobertura: del intervalo de M1 en las nuevas."""
    if nuevas["n"] < MIN_ESTACIONES or nuevas["bloques"] < MIN_BLOQUES:
        return {"H1": "NO_EVALUABLE", "H2": "NO_EVALUABLE"}
    h1 = union["ic95"][1] < 0 and nuevas["media"] < 0
    h2 = 0.85 <= cobertura["cobertura"] <= 0.97 and all(v["cobertura"] >= 0.80 for v in cobertura["por_region"].values() if v["n"] >= MIN_REGION)
    return {"H1": "CONFIRMADA" if h1 else "NO_CONFIRMADA", "H2": "CONFIRMADA" if h2 else "NO_CONFIRMADA"}


def cargar(catalogo, conjunto, archivo="cuencas_nacionales.csv", fq=None):
    cat = {r["codigo"]: r for r in cn.leer(catalogo)}
    if fq is None:
        fq = {e["codigo"]: e for e in json.loads((AQUI.parent / "satelite" / "frecuencia_crecientes_ideam.json").read_text(encoding="utf-8"))}
    return rv.armar([r for r in cn.leer(AQUI / archivo) if not r["motivo_exclusion"] and r["conjunto"] == conjunto and r["codigo"] in fq], cat, fq)


def congelar(catalogo):
    d = cargar(catalogo, "calibracion")
    _, entrena = ic.particion(d)
    k, m1 = constantes(d), {}
    for T in ic.TS:
        y = np.log(d["q"][T])
        ciego = np.array([y[i] - ln_m1(ajustar(d["area"][t], d["lluvia"][t], d["q"][T][t]), d["area"][i], d["lluvia"][i]) for i, t in enumerate(entrena)])
        lo, hi = cuantiles_conformes(ciego)
        m1[T] = {"coef": [float(x) for x in ajustar(d["area"], d["lluvia"], d["q"][T])], "factor_inferior": float(np.exp(lo)), "factor_superior": float(np.exp(hi))}
    R = {"n": len(d["area"]), "lluvia_mm": [float(d["lluvia"].min()), float(d["lluvia"].max())], "area_km2": [float(d["area"].min()), float(d["area"].max())], "M1": m1, "B0": k}
    (AQUI / "modelo_lluvia_congelado.json").write_text(json.dumps(R, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(R))


def errores(d, K, T):
    y = np.log(d["q"][T])
    return y - ln_m1(K["M1"][str(T)]["coef"], d["area"], d["lluvia"]), y - np.log(K["B0"][str(T)]["q"] * d["area"])


def dentro(err, k):
    return (err >= np.log(k["factor_inferior"])) & (err <= np.log(k["factor_superior"]))


def unir(a, b):
    return {k: ({T: np.concatenate([v[T], b[k][T]]) for T in v} if k == "q" else np.concatenate([v, b[k]])) for k, v in a.items()}


def filtrar(d, m):
    return {k: ({T: x[m] for T, x in v.items()} if k == "q" else v[m]) for k, v in d.items()}


def en_dominio(d, K):
    return (d["lluvia"] >= K["lluvia_mm"][0]) & (d["lluvia"] <= K["lluvia_mm"][1]) & (d["area"] >= K["area_km2"][0]) & (d["area"] <= K["area_km2"][1])


def comparar(d, K, T):
    m1, b0 = errores(d, K, T)
    bloque, _ = ic.particion(d)
    return {**media_por_bloques(np.abs(m1) - np.abs(b0), bloque), "factor_tipico": {"M1": float(np.exp(np.median(np.abs(m1)))), "B0": float(np.exp(np.median(np.abs(b0))))},
            "cobertura_M1": rv.cobertura(dentro(m1, K["M1"][str(T)]), d["region"], bloque), "cobertura_B0": rv.cobertura(dentro(b0, K["B0"][str(T)]), d["region"], bloque)}


def crecientes(serie):
    """{T: Q_T} por GEV, o el motivo por el que la serie no sirve."""
    from gev_anual import ajustar_gev, q_gev
    x = np.array([v for _, v in sorted(serie.items()) if v > 0])
    if len(x) < MIN_ANIOS:
        return "menos_de_15_anios"
    if 1 - len(set(np.round(x, 6))) / len(x) > MAX_REP:
        return "valores_repetidos"
    q = q_gev(ajustar_gev(x), ic.TS)
    return {str(T): float(v) for T, v in zip(ic.TS, q)} if np.all(np.isfinite(q)) and np.all(q > 0) else "ajuste_invalido"


def codigos_control(catalogo):
    c = sorted(cargar(catalogo, "calibracion")["codigo"])
    return [str(x) for x in c[::len(c) // N_CONTROL][:N_CONTROL]]


def probar(catalogo, carpeta):
    from collections import Counter

    from gev_anual import leer
    archivo = {p.name.split("-")[0]: p for p in Path(carpeta).glob("*.csv")}
    K = json.loads((AQUI / "modelo_lluvia_congelado.json").read_text(encoding="utf-8"))
    ref = {e["codigo"]: e for e in json.loads((AQUI.parent / "satelite" / "frecuencia_crecientes_ideam.json").read_text(encoding="utf-8"))}
    control = {c: crecientes(leer(archivo[c]))[str(T0)] / ref[c]["q_gev"][str(T0)] - 1 for c in codigos_control(catalogo)}
    if max(map(abs, control.values())) > TOLERANCIA_CONTROL:
        raise SystemExit(f"control del instrumento: no se reproducen las crecientes conocidas {control}; no se lee nada")
    fq, motivos, anios = {}, Counter(), {}
    for r in cn.leer(AQUI / "cuencas_sin_usar.csv"):
        if r["motivo_exclusion"]:
            continue
        q = crecientes(leer(archivo[r["codigo"]]))
        if isinstance(q, str):
            motivos[q] += 1
        else:
            fq[r["codigo"]], anios[r["codigo"]] = {"q_gev": q}, sum(v > 0 for v in leer(archivo[r["codigo"]]).values())
    nuevas, aparte = cargar(catalogo, "nueva", "cuencas_sin_usar.csv", fq), cargar(catalogo, "aparte")
    motivos["fuera_del_dominio"] = int((~en_dominio(nuevas, K)).sum())
    nuevas, aparte = filtrar(nuevas, en_dominio(nuevas, K)), filtrar(aparte, en_dominio(aparte, K))
    union = unir(nuevas, aparte)
    R = {"control_max": max(map(abs, control.values())), "descartes": dict(motivos),
         **{n: {T: comparar(d, K, T) for T in ic.TS} for n, d in (("union", union), ("nuevas", nuevas), ("aparte", aparte))},
         "sensibilidad_20_anios": comparar(filtrar(nuevas, np.array([anios[c] >= 20 for c in nuevas["codigo"]])), K, T0)}
    R["veredictos"] = veredictos(R["union"][T0], R["nuevas"][T0], R["nuevas"][T0]["cobertura_M1"])
    (AQUI / "modelo_lluvia_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: (v if k in ("control_max", "descartes", "veredictos", "sensibilidad_20_anios") else v[T0]) for k, v in R.items()}, indent=1, ensure_ascii=False))


def cuencas(*rutas):
    cn.guardar(cn.delinear(*rutas, [{**r, "conjunto": "nueva"} for r in cn.leer(AQUI / "estaciones_sin_usar.csv") if r["depto"] in cn.REGION]), AQUI / "cuencas_sin_usar.csv")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"cuencas": cuencas, "congelar": congelar, "probar": probar}[sys.argv[1]](*sys.argv[2:])
