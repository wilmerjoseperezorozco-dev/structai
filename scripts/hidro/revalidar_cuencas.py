"""Validación de B0 con las cuencas nacionales y prueba en estaciones aparte (#1568). Uso: python revalidar_cuencas.py CATALOGO.csv"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import ic90_regional as ic  # noqa: E402
from areas_incompatibles import constantes, diferencia  # noqa: E402
from cuencas_nacionales import AREA_MAX, AREA_MIN, leer  # noqa: E402
from estadistica import bootstrap_por_cluster  # noqa: E402

REGIONES = ("Andina", "Caribe", "Pacifica", "Orinoquia", "Amazonia")
MIN_REGION, T0 = 30, ic.T_PRIMARIO


def veredictos(aparte, factor_sup, factor_tipico, caribe, m1_b0):
    """Criterios preregistrados. aparte/caribe: cobertura y n; m1_b0: IC 95 % de la diferencia de |error| M1 − B0."""
    regiones_ok = all(v["cobertura"] >= 0.80 for v in aparte["por_region"].values() if v["n"] >= MIN_REGION)
    si = {True: "CONFIRMADA", False: "NO_CONFIRMADA"}
    return {"H1": si[0.85 <= aparte["cobertura"] <= 0.97 and regiones_ok], "H2": si[factor_sup < 8], "H3": si[factor_tipico < 1.70],
            "H4": "NO_EVALUABLE" if caribe["n"] < MIN_REGION else si[caribe["cobertura"] >= 0.85], "H5": si[m1_b0[1] < 0]}


def armar(filas, cat, fq, col="area_km2"):
    c = [cat[r["codigo"]] for r in filas]
    return {"codigo": np.array([r["codigo"] for r in filas]), "region": np.array([r["region"] for r in filas]),
            "area": np.array([float(r[col]) for r in filas]), "lluvia": np.array([float(r["lluvia_mm"]) for r in filas]),
            "lat": np.array([float(x["latitud"]) for x in c]), "lon": np.array([float(x["longitud"]) for x in c]),
            "rio": np.array([(x["corriente"] or "").strip().upper() for x in c]),
            "q": {T: np.array([float(fq[r["codigo"]]["q_gev"][str(T)]) for r in filas]) for T in ic.TS}}


def cobertura(dentro, region, bloque):
    def uno(m):
        b = bootstrap_por_cluster(dentro[m].astype(float), bloque[m])
        return {"n": int(m.sum()), "cobertura": float(dentro[m].mean()), "ic95": [b["ic_inf"], b["ic_sup"]], "ic95_fiable": b["fiable"]}
    return {**uno(np.ones(len(dentro), bool)), "por_region": {r: uno(region == r) for r in REGIONES if (region == r).any()}}


def error_m1(d, entrena, T):
    X = np.column_stack([np.ones(len(d["area"])), np.log(d["area"]), np.log(d["lluvia"])])
    y = np.log(d["q"][T])
    return np.array([abs(y[i] - X[i] @ np.linalg.lstsq(X[entrena[i]], y[entrena[i]], rcond=None)[0]) for i in range(len(y))])


def analizar(cal, ap):
    bloque, entrena = ic.particion(cal)
    val = {T: ic.validar(cal["area"], cal["q"][T], cal["region"], entrena, {"N": ("N", 0.0)}) for T in ic.TS}
    k = constantes(cal)
    bl_ap, _ = ic.particion(ap)
    out = {"n_calibracion": len(cal["area"]), "n_aparte": len(ap["area"]), "bloques": int(len(np.unique(bloque))), "area_max_km2": float(cal["area"].max()),
           "constantes": k, "ciega": {}, "aparte": {}}
    for T in ic.TS:
        r = np.log(ap["q"][T] / (k[T]["q"] * ap["area"]))
        dentro = (r >= np.log(k[T]["factor_inferior"])) & (r <= np.log(k[T]["factor_superior"]))
        out["aparte"][T] = {**cobertura(dentro, ap["region"], bl_ap), "factor_tipico": float(np.exp(np.median(np.abs(r))))}
        err = val[T][1]
        out["ciega"][T] = {**cobertura(val[T][0]["N"]["dentro"], cal["region"], bloque), "factor_tipico": float(np.exp(np.median(np.abs(err)))),
                           "factor_tipico_region": {g: float(np.exp(np.median(np.abs(err[cal["region"] == g])))) for g in REGIONES if (cal["region"] == g).any()},
                           "obs_sobre_pred_region": {g: float(np.exp(np.median(err[cal["region"] == g]))) for g in REGIONES if (cal["region"] == g).any()}}
    m1, b0 = error_m1(cal, entrena, T0), np.abs(val[T0][1])
    out["M1_menos_B0_T10"] = {**diferencia(m1, b0, bloque), "factor_tipico_M1": float(np.exp(np.median(m1)))}
    c = out["ciega"][T0]
    out["veredictos"] = veredictos(out["aparte"][T0], k[T0]["factor_superior"], c["factor_tipico"],
                                   c["por_region"].get("Caribe", {"n": 0}), out["M1_menos_B0_T10"]["ic95"])
    return out


def main(catalogo):
    cat = {r["codigo"]: r for r in leer(catalogo)}
    fq = {e["codigo"]: e for e in json.loads((AQUI.parent / "satelite" / "frecuencia_crecientes_ideam.json").read_text(encoding="utf-8"))}
    todas = leer(AQUI / "cuencas_nacionales.csv")

    def correr(sel, col="area_km2"):
        f = [r for r in todas if sel(r)]
        return analizar(*(armar([r for r in f if r["conjunto"] == c], cat, fq, col) for c in ("calibracion", "aparte")))

    limpia = lambda r: not r["motivo_exclusion"]  # noqa: E731
    R = {"preregistro": "docs/investigacion/PREREGISTRO_CUENCAS_NACIONALES_2026-12.md", "principal": correr(limpia), "sensibilidad": {
        "area_automatica": correr(lambda r: r["motivo_exclusion"] in ("", "area_mayor_20000km2", "area_menor_5km2", "no_cuadra_con_lluvia")
                                  and AREA_MIN <= float(r["area_auto_km2"]) <= AREA_MAX
                                  and float(r["escorrentia_mm"]) * float(r["area_km2"]) <= 1.5 * float(r["lluvia_mm"]) * float(r["area_auto_km2"]), "area_auto_km2"),
        "margen_1.2": correr(lambda r: limpia(r) and float(r["escorrentia_mm"]) <= 1.2 * float(r["lluvia_mm"])),
        "sin_tope_de_area": correr(lambda r: r["motivo_exclusion"] in ("", "area_mayor_20000km2") and float(r["lluvia_mm"]) > 0)}}
    (AQUI / "revalidar_cuencas_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for n, a in (("PRINCIPAL", R["principal"]), *R["sensibilidad"].items()):
        print("==", n, a["n_calibracion"], a["n_aparte"], "bloques", a["bloques"], a["veredictos"], "M1-B0", a["M1_menos_B0_T10"])
        for T in ic.TS:
            k, c, p = a["constantes"][T], a["ciega"][T], a["aparte"][T]
            print(f"  T{T}: q={k['q']:.3f} [{k['factor_inferior']:.2f}; {k['factor_superior']:.2f}] ciega {100 * c['cobertura']:.1f} f={c['factor_tipico']:.2f} | aparte {100 * p['cobertura']:.1f} f={p['factor_tipico']:.2f}")
    for lado in ("ciega", "aparte"):
        print(lado, {g: (v["n"], round(100 * v["cobertura"], 1), [round(100 * x) for x in v["ic95"]]) for g, v in R["principal"][lado][T0]["por_region"].items()})
    print({k: {g: round(x, 2) for g, x in R["principal"]["ciega"][T0][k].items()} for k in ("factor_tipico_region", "obs_sobre_pred_region")})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1])
