"""Caudal mínimo Q95 en sitios sin aforo con área, lluvia anual y lluvia de los tres meses más secos, y su intervalo del 90 %.

    ln Q95 = a + b ln A + c ln P + d ln P3        A en km², P en mm/año, P3 = media de los tres meses más secos en mm/mes

Preregistro: docs/investigacion/PREREGISTRO_CAUDAL_MINIMO_2026-12.md
  python caudal_minimo.py tabla     CATALOGO.csv HYDROMET ATRIBUTOS     arma caudal_minimo_calibracion.csv con CAMELS-COL
  python caudal_minimo.py calibrar                                      constantes congeladas, solo con esa tabla versionada
  python caudal_minimo.py contar    CATALOGO.csv                        estaciones de comprobación, sin leer su caudal
  python caudal_minimo.py comprobar CATALOGO.csv CARPETA_Q_MEDIA_D      una sola vez
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent / "satelite"), str(AQUI.parents[1] / "packages" / "eval-stats" / "src")]
AREA, CORTE_SECO, BUFFER_KM, ALFA = (5.0, 20_000.0), 50.0, 50.0, 0.10
MIN_ANIOS, MIN_DIAS, MIN_GRUPO, PISO, RANGO, N_BOOT, SEMILLA = 10, 330, 30, 0.80, (0.85, 0.97), 10_000, 1230
TABLA, FIJAS = AQUI / "caudal_minimo_calibracion.csv", AQUI / "caudal_minimo_constantes.json"
CAMPOS = ("codigo", "region", "lat", "lon", "rio", "area_km2", "lluvia_mm", "seca_mm", "q95_m3s", "falta_agua")


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def lluvias():
    """{código: (lluvia anual, media de los tres meses más secos)} en mm."""
    m = {r["codigo"]: sorted(float(v) for k, v in r.items() if k != "codigo") for r in leer(AQUI / "lluvia_mensual_cuencas.csv")}
    return {c: (sum(v), sum(v[:3]) / 3) for c, v in m.items()}


def q95_diario(fechas, valores):
    """(Q95, caudal medio) con los años de 330 días o más; None si hay menos de 10. Un día repetido se promedia y un negativo se descarta."""
    dia = {}
    for f, v in zip(fechas, valores):
        if math.isfinite(v) and v >= 0:
            dia.setdefault(f, []).append(v)
    anio = {}
    for f, v in dia.items():
        anio.setdefault(f[:4], []).append(sum(v) / len(v))
    q = [v for a in anio.values() if len(a) >= MIN_DIAS for v in a]
    return (float(np.percentile(q, 5)), float(np.mean(q))) if sum(len(a) >= MIN_DIAS for a in anio.values()) >= MIN_ANIOS else None


def arreglos(filas):
    f = lambda k: np.array([float(r[k]) for r in filas])  # noqa: E731
    return {"lat": f("lat"), "lon": f("lon"), "rio": np.array([r["rio"] for r in filas]), "region": np.array([r["region"] for r in filas]), "A": f("area_km2"), "P": f("lluvia_mm"),
            "D": f("seca_mm"), "q": f("q95_m3s"), "falta": np.array([r["falta_agua"] == "1" for r in filas])}


def lejos(a, b):
    """Matriz booleana: la estación j de `b` queda a 50 km o más de la i de `a` y en otro río."""
    from ic90_regional import distancias_km
    km = distancias_km(np.r_[a["lat"], b["lat"]], np.r_[a["lon"], b["lon"]])[: len(a["lat"]), len(a["lat"]):]
    return (km >= BUFFER_KM) & ~((a["rio"][:, None] == b["rio"]) & (b["rio"] != ""))


def matriz(d, seca=True):
    return np.column_stack([np.ones(len(d["A"])), np.log(d["A"]), np.log(d["P"]), *([np.log(d["D"])] if seca else [])])


def ajustar(X, y, t):
    return np.linalg.solve(X[t].T @ X[t], X[t].T @ y[t])


def calibrar(d, seca=True):
    """Coeficientes y límites del residuo por clase de estiaje. Los que tienen falta de agua no entran al ajuste, pero sí a los límites: quien consulta no sabe si es su caso."""
    from estadistica import cuantiles_conformes
    X, y, L = matriz(d, seca), np.log(d["q"]), lejos(d, d)
    e = np.array([y[i] - X[i] @ ajustar(X, y, L[i] & ~d["falta"]) for i in range(len(y))])
    c = d["D"] < CORTE_SECO
    return {"coeficientes": [float(v) for v in ajustar(X, y, ~d["falta"])], "limites": {n: [float(v) for v in cuantiles_conformes(e[m], nivel=1 - ALFA)] for n, m in (("seco", c), ("humedo", ~c))},
            "n": len(y), "n_ajuste": int((~d["falta"]).sum()), "n_clase": {"seco": int(c.sum()), "humedo": int((~c).sum())}, "factor_tipico_ciego": float(np.exp(np.median(np.abs(e))))}


def estimar(k, d, seca=True):
    """(ln central, ln inferior, ln superior)."""
    y = matriz(d, seca) @ np.array(k["coeficientes"])
    lim = np.array([k["limites"]["seco" if s < CORTE_SECO else "humedo"] for s in d["D"]])
    return y, y + lim[:, 0], y + lim[:, 1]


def tabla(catalogo, hydromet, atributos):
    import balance_diario as bd
    from contrato_motor.balance_hidrico import area_incompatible, falta_agua
    d, at, ll = bd.cargar(hydromet, catalogo, True), bd.leer_atributos(atributos), lluvias()
    reg = {r["codigo"]: r["region"] for n in ("cuencas_nacionales.csv", "cuencas_sin_usar.csv") for r in leer(AQUI / n)}
    q, qm, filas = bd.minimos(d["Q"], d["presente"])[:, 0], np.nanmean(d["Q"], 1), []
    for i, c in enumerate(d["codigo"]):
        a, (p, s) = at[c]["10_area"], ll[c]
        if AREA[0] <= a <= AREA[1] and np.isfinite(q[i]) and not area_incompatible(qm[i], a, p):
            filas.append((c, reg[c], f"{d['lat'][i]:.4f}", f"{d['lon'][i]:.4f}", d["rio"][i], f"{a:.2f}", f"{p:.0f}", f"{s:.1f}", f"{q[i]:.6g}", int(falta_agua(qm[i], a, p))))
    with open(TABLA, "w", encoding="utf-8", newline="") as g:
        e = csv.writer(g, lineterminator="\n")
        e.writerow(CAMPOS)
        e.writerows(filas)
    print(len(filas), "cuencas de calibración")


def comprobacion(catalogo, carpeta=None):
    """Estaciones con área revisada que no están en CAMELS-COL. Sin carpeta no se lee ningún caudal."""
    from contrato_motor.balance_hidrico import area_incompatible, falta_agua
    rev, cat, ll = {r["codigo"]: r["clase"] for r in leer(AQUI / "revision_area_estaciones.csv")}, {r["codigo"]: r for r in leer(catalogo)}, lluvias()
    dom = json.loads(FIJAS.read_text(encoding="utf-8"))["dominio"]
    filas, fuera = [], {"fuera_de_dominio": 0, "menos_de_10_anios": 0, "area_imposible": 0}
    for n in ("cuencas_nacionales.csv", "cuencas_sin_usar.csv"):
        for r in leer(AQUI / n):
            c = r["codigo"]
            if r["metodo"] != "hydrosheds" or rev.get(c) in (None, "area_ajena", "dudosa") or c not in ll or not AREA[0] <= float(r["area_km2"]) <= AREA[1]:
                continue
            if any(not dom[k][0] <= v <= dom[k][1] for k, v in zip(("area_km2", "lluvia_mm", "seca_mm"), (float(r["area_km2"]), *ll[c]))):
                fuera["fuera_de_dominio"] += 1
                continue
            f = {"codigo": c, "region": r["region"], "lat": cat[c]["latitud"], "lon": cat[c]["longitud"], "rio": (cat[c]["corriente"] or "").strip().upper(),
                 "area_km2": r["area_km2"], "lluvia_mm": ll[c][0], "seca_mm": ll[c][1], "q95_m3s": "nan", "falta_agua": "0"}
            if carpeta:
                s = leer(Path(carpeta) / f"{c}-Q_MEDIA_D.csv")
                q = q95_diario([x["fechaObservacion"][:10] for x in s], [float(x["valorObservado"] or "nan") for x in s])
                if q is None or area_incompatible(q[1], float(r["area_km2"]), ll[c][0]):
                    fuera["menos_de_10_anios" if q is None else "area_imposible"] += 1
                    continue
                f |= {"q95_m3s": q[0], "falta_agua": str(int(falta_agua(q[1], float(r["area_km2"]), ll[c][0])))}
            filas.append(f)
    return filas, fuera


def grupos(d):
    g = {str(r): d["region"] == r for r in np.unique(d["region"])}
    for k, n in (("A", "area"), ("P", "lluvia"), ("D", "meses_secos")):
        a, b = np.quantile(d[k], [1 / 3, 2 / 3])
        g |= {f"{n}_bajo": d[k] <= a, f"{n}_medio": (d[k] > a) & (d[k] <= b), f"{n}_alto": d[k] > b}
    return g


def boot(bloque, v):
    """IC 95 % de la media de `v` remuestreando bloques de 1°."""
    _, i = np.unique(bloque, return_inverse=True)
    s, n = np.bincount(i, v), np.bincount(i)
    j = np.random.default_rng(SEMILLA).integers(0, len(n), (N_BOOT, len(n)))
    return [float(x) for x in np.percentile(s[j].sum(1) / n[j].sum(1), [2.5, 97.5])]


def evaluar(k, k0, d):
    """Cobertura, error y grupos. Un río que se seca (Q95 = 0) queda fuera del intervalo y cuenta como falla; no entra al error en logaritmo."""
    with np.errstate(divide="ignore"):
        y = np.log(d["q"])
    c, lo, hi = estimar(k, d)
    c0, lo0, hi0 = estimar(k0, d, False)
    bl, dentro = np.array([f"{math.floor(a)}_{math.floor(o)}" for a, o in zip(d["lat"], d["lon"])]), (y >= lo) & (y <= hi)
    f = np.isfinite(y)
    dif = np.abs(y - c)[f] - np.abs(y - c0)[f]
    def resumen(m):
        return {"n": int(m.sum()), "cobertura": float(dentro[m].mean()), "ic95": boot(bl[m], dentro[m].astype(float))}
    g = {n: resumen(m) for n, m in grupos(d).items() if m.sum()}
    R = {"total": resumen(np.ones(len(y), bool)), "grupos": g, "diferencia_de_error": {"media": float(dif.mean()), "ic95": boot(bl[f], dif)}, "secos_del_todo": int((~f).sum()),
         "factor_tipico": float(np.exp(np.median(np.abs(y - c)[f]))), "factor_tipico_solo_lluvia_anual": float(np.exp(np.median(np.abs(y - c0)[f]))), "sesgo_mediano": float(np.exp(np.median((y - c)[f]))),
         "falla_por_abajo": float((y < lo).mean()), "falla_por_arriba": float((y > hi).mean()), "cobertura_solo_lluvia_anual": float(((y >= lo0) & (y <= hi0)).mean())}
    R["veredictos"] = {"H1": "CONFIRMADA" if RANGO[0] <= R["total"]["cobertura"] <= RANGO[1] else "NO_CONFIRMADA",
                       "H2": "CONFIRMADA" if all(v["cobertura"] >= PISO for v in g.values() if v["n"] >= MIN_GRUPO) else "NO_CONFIRMADA",
                       "H3": "CONFIRMADA" if R["diferencia_de_error"]["ic95"][1] < 0 else "EN_CONTRA" if R["diferencia_de_error"]["ic95"][0] > 0 else "NO_CONCLUYENTE"}
    return R


def potencia(d, coberturas=(0.90, 0.87, 0.84, 0.80), k=4000, rho=0.10):
    """Probabilidad de pasar H1 y H2 si el intervalo cubre lo mismo en todas partes y los aciertos se parecen dentro de cada bloque de 1° (correlación `rho`)."""
    _, i = np.unique([f"{math.floor(a)}_{math.floor(o)}" for a, o in zip(d["lat"], d["lon"])], return_inverse=True)
    G, rng, s = [m for m in grupos(d).values() if m.sum() >= MIN_GRUPO], np.random.default_rng(SEMILLA), 1 / rho - 1
    R = {}
    for p in coberturas:
        x = rng.random((k, len(i))) < rng.beta(p * s, (1 - p) * s, (k, i.max() + 1))[:, i]
        h1, h2 = (x.mean(1) >= RANGO[0]) & (x.mean(1) <= RANGO[1]), np.all([x[:, m].mean(1) >= PISO for m in G], 0)
        R[str(p)] = {"H1": float(h1.mean()), "H2": float(h2.mean()), "ambas": float((h1 & h2).mean())}
    return R


def main(modo, *a):
    if modo == "tabla":
        return tabla(*a)
    cal = arreglos(leer(TABLA))
    if modo == "calibrar":
        R = {"seca": calibrar(cal), "solo_anual": calibrar(cal, False), "dominio": {n: [float(cal[k].min()), float(cal[k].max())] for k, n in (("A", "area_km2"), ("P", "lluvia_mm"), ("D", "seca_mm"))},
             "estaciones_por_region": {str(r): int((cal["region"] == r).sum()) for r in np.unique(cal["region"])}}
        FIJAS.write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    else:
        filas, fuera = comprobacion(a[0], a[1] if modo == "comprobar" else None)
        d = arreglos(filas)
        ajena = lejos(d, cal).all(1)
        if modo == "contar":
            R = {"n": len(filas), "fuera": fuera, "a_50_km_y_otro_rio": int(ajena.sum()), "otro_rio": int((~np.isin(d["rio"], cal["rio"])).sum()), "grupos": {n: int(m.sum()) for n, m in grupos(d).items()}, "seco": int((d["D"] < CORTE_SECO).sum()), "potencia": potencia(d)}
        else:
            k = json.loads(FIJAS.read_text(encoding="utf-8"))
            sub = lambda m: {n: v[m] for n, v in d.items()}  # noqa: E731
            R = {"fuera": fuera, **evaluar(k["seca"], k["solo_anual"], d)}
            R["informativo"] = {n: {"n": int(m.sum()), "cobertura": evaluar(k["seca"], k["solo_anual"], sub(m))["total"]["cobertura"]}
                                for n, m in (("otro_rio", ~np.isin(d["rio"], cal["rio"])), ("lejos_y_otro_rio", ajena), ("falta_agua", d["falta"]), ("sin_falta_agua", ~d["falta"])) if m.sum() >= 5}
            (AQUI / "caudal_minimo_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(R, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(AQUI.parents[1] / "packages" / "contrato-motor"))
    main(*sys.argv[1:])
