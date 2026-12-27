"""¿El IC90 del caudal específico nacional (B0) se cumple en cada región? (#1566)

Preregistro: docs/investigacion/PREREGISTRO_IC90_REGIONAL_2026-12.md (subido antes de correr este archivo con datos reales).
Uso: python scripts/hidro/ic90_regional.py CATALOGO.csv
CATALOGO.csv es el catálogo de estaciones del IDEAM (columnas codigo, corriente, latitud, longitud).
Salida: scripts/hidro/ic90_regional_resultados.json, solo agregados por región.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1] / "packages" / "eval-stats" / "src"))
from estadistica import bootstrap_por_cluster, cuantiles_conformes, dentro_intervalo  # noqa: E402

TS = (2, 5, 10, 25, 50)
T_PRIMARIO = 10
REGION = {**{d: "Caribe" for d in ("08", "13", "20", "23", "44", "47", "70")},
          **{d: "Andina" for d in ("05", "15", "17", "25", "41", "54", "63", "66", "68", "73")},
          **{d: "Pacifica" for d in ("19", "52", "76")}, "50": "Orinoquia"}
DECIDEN = ("Andina", "Caribe", "Pacifica")
BUFFER_KM = 50.0
PESO_RESTO = 30.0
PESOS_EXPLORATORIOS = (15.0, 60.0)
COBERTURA_PUBLICADA = {2: 87.5, 5: 87.2, 10: 87.9, 25: 87.5, 50: 87.5}   # FE_DE_ERRATAS_855.md
COBERTURA_MIN, COBERTURA_PISO = 0.85, 0.80
N_BOOT, SEMILLA = 10_000, 1566


def distancias_km(lat, lon):
    """Matriz de distancias de círculo máximo (haversine, radio 6.371 km)."""
    f, g = np.radians(lat), np.radians(lon)
    a = np.sin((f[:, None] - f) / 2) ** 2 + np.cos(f)[:, None] * np.cos(f) * np.sin((g[:, None] - g) / 2) ** 2
    return 12742 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def limites(res, misma, clave, peso_resto=PESO_RESTO):
    """(q_inf, q_sup) del intervalo `clave`, o None si los residuos no alcanzan."""
    if clave == "N":
        return tuple(float(x) for x in np.percentile(res, [5, 95]))
    if clave == "R":
        return cuantiles_conformes(res[misma])
    fuera = int((~misma).sum())
    return cuantiles_conformes(res, pesos=np.where(misma, 1.0, peso_resto / fuera if fuera else 0.0))


def validar(area, q, region, entrena, variantes):
    """Validación ciega. Devuelve {clave: {dentro, ancho, bajo, respaldo}} y el error ln(obs) − ln(pred)."""
    n = len(area)
    out = {k: {"dentro": np.zeros(n, bool), "ancho": np.zeros(n), "bajo": np.zeros(n, bool), "respaldo": np.zeros(n, bool)} for k in variantes}
    err = np.zeros(n)
    for i in range(n):
        tr = entrena[i]
        q_esp = float(np.median(q[tr] / area[tr]))
        res = np.log(q[tr] / (q_esp * area[tr]))
        pred, obs = math.log(q_esp * area[i]), math.log(q[i])
        err[i] = obs - pred
        for k, (clave, peso) in variantes.items():
            lim = limites(res, region[tr] == region[i], clave, peso)
            if lim is None:
                out[k]["respaldo"][i] = True
                lim = limites(res, None, "N")
            out[k]["dentro"][i] = dentro_intervalo(pred, obs, *lim)
            out[k]["ancho"][i] = lim[1] - lim[0]
            out[k]["bajo"][i] = obs < pred + lim[0]
    return out, err


def decidir(tabla, deciden=DECIDEN):
    """Aplica el criterio preregistrado. tabla[T][clave][region] = {cobertura, ancho_mediano}."""
    admisibles = {}
    for k in ("N", "R", "C"):
        ok = all(tabla[T_PRIMARIO][k][r]["cobertura"] >= COBERTURA_MIN for r in deciden) and \
            all(tabla[T][k][r]["cobertura"] >= COBERTURA_PISO for T in TS for r in deciden)
        if ok:
            admisibles[k] = float(np.mean([tabla[T_PRIMARIO][k][r]["ancho_mediano"] for r in deciden]))
    return {"admisibles": admisibles, "ganador": min(admisibles, key=admisibles.get) if admisibles else None}


def veredicto_h1(c):
    if c["cobertura"] >= 0.80:
        return "NO_CONFIRMADA"
    return "NO_CONCLUYENTE" if c["ic95"][1] >= 0.90 else "CONFIRMADA"


def cargar(catalogo):
    fq = {e["codigo"]: e for e in json.loads((AQUI.parent / "satelite" / "frecuencia_crecientes_ideam.json").read_text(encoding="utf-8"))
          if e["rep"] <= 0.10 and e["n"] >= 30}
    with open(catalogo, encoding="utf-8") as f:
        cat = {r["codigo"]: r for r in csv.DictReader(f)}
    with open(AQUI / "cuencas_estaciones.csv", encoding="utf-8") as f:
        filas = [r for r in csv.DictReader(f) if r["variante"] == "r1500" and not r["motivo_exclusion"] and r["codigo"] in fq and r["codigo"] in cat]
    if len(filas) != 257:
        raise SystemExit(f"se esperaban 257 estaciones y hay {len(filas)}")
    c = [cat[r["codigo"]] for r in filas]
    return {"codigo": np.array([r["codigo"] for r in filas]), "lluvia": np.array([float(r["lluvia_media_mm"]) for r in filas]),
            "pendiente": np.array([float(r["pend_media_pct"]) for r in filas]), "area": np.array([float(r["area_km2"]) for r in filas]), "region": np.array([REGION[r["depto"]] for r in filas]),
            "lat": np.array([float(x["latitud"]) for x in c]), "lon": np.array([float(x["longitud"]) for x in c]),
            "rio": np.array([(x["corriente"] or "").strip().upper() for x in c]),
            "q": {T: np.array([float(fq[r["codigo"]]["q_gev"][str(T)]) for r in filas]) for T in TS}}


VARIANTES = {"N": ("N", 0.0), "R": ("R", 0.0), "C": ("C", PESO_RESTO), **{f"C{p:.0f}": ("C", p) for p in PESOS_EXPLORATORIOS}}


def particion(d):
    """(bloques de 1°, matriz de entrenamiento): sin la propia estación, sin las de < 50 km y sin las de la misma corriente."""
    bloque = np.array([f"{math.floor(a)}_{math.floor(b)}" for a, b in zip(d["lat"], d["lon"])])
    entrena = (distancias_km(d["lat"], d["lon"]) >= BUFFER_KM) & ~((d["rio"][:, None] == d["rio"]) & (d["rio"] != ""))
    np.fill_diagonal(entrena, False)
    return bloque, entrena


def cobertura_nacional(val):
    return {T: round(100 * float(val[T][0]["N"]["dentro"].mean()), 1) for T in TS}


def tabular(val, region, bloque):
    """Cobertura, ancho y lado de la falla por periodo, intervalo y región, más el error del valor central."""
    tabla, central = {}, {}
    for T in TS:
        out, err = val[T]
        tabla[T], central[T] = {}, {}
        for r in (*DECIDEN, "Orinoquia"):
            m = region == r
            central[T][r] = {"factor_tipico": float(np.exp(np.median(np.abs(err[m])))), "obs_sobre_pred_mediana": float(np.exp(np.median(err[m])))}
            for k, o in out.items():
                b = bootstrap_por_cluster(o["dentro"][m].astype(float), bloque[m])
                tabla[T].setdefault(k, {})[r] = {
                    "n": int(m.sum()), "bloques": b["n_clusters"], "cobertura": float(o["dentro"][m].mean()), "ic95": [b["ic_inf"], b["ic_sup"]],
                    "ic95_fiable": b["fiable"], "ancho_mediano": float(np.median(o["ancho"][m])),
                    "fallan_por_debajo": int(o["bajo"][m].sum()), "fallan_por_encima": int((~o["dentro"][m] & ~o["bajo"][m]).sum()),
                    "con_respaldo_nacional": int(o["respaldo"][m].sum())}
    return tabla, central


def imprimir(tabla):
    for T in TS:
        for k in VARIANTES:
            print(T, f"{k:<4}", "  ".join(f"{r[:4]} n={v['n']} {100 * v['cobertura']:5.1f} [{100 * v['ic95'][0]:.0f};{100 * v['ic95'][1]:.0f}] a={v['ancho_mediano']:.2f} ↓{v['fallan_por_debajo']} ↑{v['fallan_por_encima']} r{v['con_respaldo_nacional']}"
                                          for r, v in tabla[T][k].items()))


def constantes(d):
    out = {}
    for T in TS:
        q = float(np.median(d["q"][T] / d["area"]))
        lo, hi = np.percentile(np.log(d["q"][T] / (q * d["area"])), [5, 95])
        out[T] = {"q": q, "factor_inferior": float(np.exp(lo)), "factor_superior": float(np.exp(hi))}
    return out


def diferencia(a, b, bloque):
    """Mediana de a − b con IC 95 % por bloques; negativa = a se equivoca menos."""
    dif = a - b
    grupos = [np.where(bloque == k)[0] for k in np.unique(bloque)]
    rng = np.random.default_rng(SEMILLA)
    bs = [np.median(dif[np.concatenate([grupos[j] for j in rng.integers(0, len(grupos), len(grupos))])]) for _ in range(N_BOOT)]
    return {"dif_mediana_abs_ln": float(np.median(dif)), "ic95": [float(x) for x in np.percentile(bs, [2.5, 97.5])]}


def main(catalogo):
    d = cargar(catalogo)
    bloque, entrena = particion(d)
    val = {T: validar(d["area"], d["q"][T], d["region"], entrena, VARIANTES) for T in TS}
    nacional = cobertura_nacional(val)
    if nacional != COBERTURA_PUBLICADA:
        raise SystemExit(f"control del instrumento: {nacional} no reproduce {COBERTURA_PUBLICADA}; no se lee nada por región")
    tabla, central = tabular(val, d["region"], bloque)
    p = tabla[T_PRIMARIO]
    R = {"preregistro": "docs/investigacion/PREREGISTRO_IC90_REGIONAL_2026-12.md", "control_cobertura_nacional": nacional,
         "H1": veredicto_h1(p["N"]["Caribe"]),
         "H2": "CONFIRMADA" if all(p["C"][r]["cobertura"] >= COBERTURA_MIN for r in DECIDEN) else "NO_CONFIRMADA",
         "H3": {r: p["C"][r]["ancho_mediano"] < p["R"][r]["ancho_mediano"] for r in DECIDEN},
         "decision": decidir(tabla), "por_periodo": tabla, "valor_central": central}
    (AQUI / "ic90_regional_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("control", nacional, "| H1", R["H1"], "| H2", R["H2"], "| H3", R["H3"], "|", R["decision"])
    imprimir(tabla)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(sys.argv[1])
