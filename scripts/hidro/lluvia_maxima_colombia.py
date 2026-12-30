"""¿Qué lluvia estima mejor la creciente en Colombia: la media anual o el máximo diario de cada año?

Preregistro: docs/investigacion/PREREGISTRO_LLUVIA_MAXIMA_COLOMBIA_2026-12.md
  python lluvia_maxima_colombia.py simular CATALOGO.csv CARPETA_Q_MX_A CASO REPETICIONES INFO_CAMELS.csv   (crecientes inventadas)
  python lluvia_maxima_colombia.py probar CATALOGO.csv CARPETA_Q_MX_A CARPETA_HYDROMET
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent / "satelite")]
import ic90_regional as ic  # noqa: E402
import modelo_lluvia as ml  # noqa: E402
from estadistica import cuantiles_conformes  # noqa: E402
from reajuste_470 import MALAS, ajustes, cargar  # noqa: E402

T0, MIN_DIAS, MIN_ANIOS, MIN_ESTACIONES, MIN_REGION = ic.T_PRIMARIO, 330, 10, 200, 30
MODELOS = {"area": (), "media": ("media",), "maxima": ("maxima",), "ambas": ("media", "maxima")}
UTIL = 0.05                                          # parte del error cuadrático que debe quitar para cambiar el motor
# (exponente de la media, exponente de la máxima, desviación del residuo) de cada mundo inventado; el residuo total de área y media queda en 0,69
CASOS = {"solo_media": (1.016, 0.0, 0.69), "solo_maxima": (0.0, 1.6, 0.64), "maxima_fuerte": (0.0, 2.4, 0.57), "ninguna": (0.0, 0.0, 0.69)}


def resumir_lluvia(fechas, mm):
    """(media anual en mm, promedio de los máximos diarios de cada año) con los años de 330 días o más; None si hay menos de 10."""
    mm = np.asarray(mm, float)
    ok = np.isfinite(mm) & (mm >= 0)
    anio = np.array([int(f[-4:]) for f in fechas])
    buenos = [mm[ok & (anio == a)] for a in np.unique(anio) if (ok & (anio == a)).sum() >= MIN_DIAS]
    return (float(np.mean([x.mean() for x in buenos]) * 365.25), float(np.mean([x.max() for x in buenos]))) if len(buenos) >= MIN_ANIOS else None


def leer_lluvia(ruta):
    """Solo lee fecha y precipitación: la columna de caudal no se abre."""
    f, p = [], []
    for linea in Path(ruta).read_text(encoding="utf-8", errors="replace").splitlines()[1:]:
        c = linea.split("\t")
        if len(c) > 1:
            f.append(c[0])
            p.append(float(c[1]) if c[1].strip() not in ("", "NA", "NaN", "nan") else np.nan)
    return f, p


def errores(d, y, entrena):
    """{modelo: error ciego de cada estación}: ajusta sin ella, sin su mismo río y sin nada a menos de 50 km."""
    out = {}
    for m, cs in MODELOS.items():
        X = np.column_stack([np.ones(len(y)), np.log(d["area"]), *(np.log(d[c]) for c in cs)])
        out[m] = y - (X * ajustes(X, y, entrena.astype(float))).sum(1)
    return out


def comparar(e, bloque, a, b):
    """Diferencia de error cuadrático a − b (negativa: gana a), su IC 95 % por bloques y la parte del error que a le quita a b."""
    return {**ml.media_por_bloques(e[a] ** 2 - e[b] ** 2, bloque), "error_cuadratico_quitado": float(1 - (e[a] ** 2).mean() / (e[b] ** 2).mean())}


def analizar(d, y):
    bloque, entrena = ic.particion(d)
    e = errores(d, y, entrena)
    r = {m: dict(zip(("inf", "sup"), (float(np.exp(x)) for x in cuantiles_conformes(v)))) for m, v in e.items()}
    return {"n": len(y), "bloques": int(len(np.unique(bloque))), "factor_tipico": {m: float(np.exp(np.median(np.abs(v)))) for m, v in e.items()}, "intervalo": r,
            "ancho": {m: v["sup"] / v["inf"] for m, v in r.items()}, "maxima_menos_media": comparar(e, bloque, "maxima", "media"),
            "ambas_menos_media": comparar(e, bloque, "ambas", "media"), "media_menos_area": comparar(e, bloque, "media", "area"),
            "por_region": {str(g): float((e["maxima"] ** 2 - e["media"] ** 2)[d["region"] == g].mean()) for g in np.unique(d["region"]) if (d["region"] == g).sum() >= MIN_REGION}}


def veredicto(c, util=0.0):
    """Confirmada si el IC queda del lado bueno y el efecto llega a `util`; en contra si queda del lado malo; si no, no concluyente."""
    if c["ic95"][0] > 0:
        return "EN_CONTRA"
    return "CONFIRMADA" if c["ic95"][1] < 0 and c["error_cuadratico_quitado"] >= util else "NO_CONCLUYENTE"


def veredictos(p):
    if p["n"] < MIN_ESTACIONES:
        return dict.fromkeys(("H1", "H2", "H3"), "NO_EVALUABLE")
    a, b = p["maxima_menos_media"], p["ambas_menos_media"]
    h3 = "CONFIRMADA" if "CONFIRMADA" in (veredicto(a, UTIL), veredicto(b, UTIL)) else "NO_CONFIRMADA"
    return {"H1": veredicto(a), "H2": veredicto(b), "H3": h3}


def base(catalogo, carpeta, con):
    """Estaciones de área revisada que además están en CAMELS-COL."""
    d, clase = cargar(catalogo, carpeta)
    return ml.filtrar(d, ~np.isin(clase, MALAS) & np.isin(d["codigo"], list(con)))


def campo(d, km, rng):
    from ic90_regional import distancias_km
    k = np.exp(-distancias_km(d["lat"], d["lon"]) / km)
    return np.linalg.cholesky(k + 1e-8 * np.eye(len(k))) @ rng.normal(size=len(k))


def simular(d, caso, k, rng):
    """Máximos inventados con la relación que tienen los municipios de Colombia (pendiente 0,635 y residuo 0,163) y crecientes inventadas."""
    bm, bx, s = CASOS[caso]
    out = []
    for _ in range(k):
        x = 0.635 * np.log(d["lluvia"]) + 0.163 * campo(d, 200, rng)
        y = 0.65 * np.log(d["area"]) + bm * np.log(d["lluvia"]) + bx * x + s * (np.sqrt(0.3) * campo(d, 150, rng) + np.sqrt(0.7) * rng.normal(size=len(x)))
        p = analizar({**d, "media": d["lluvia"], "maxima": np.exp(x)}, y)
        out.append((veredictos(p), p["maxima_menos_media"]["error_cuadratico_quitado"], p["ambas_menos_media"]["error_cuadratico_quitado"]))
    return {"caso": caso, "k": k, "n": len(d["area"]), **{h: float(np.mean([o[0][h] == "CONFIRMADA" for o in out])) for h in ("H1", "H2", "H3")},
            "H1_en_contra": float(np.mean([o[0]["H1"] == "EN_CONTRA" for o in out])), "quita_maxima": float(np.median([o[1] for o in out])), "quita_ambas": float(np.median([o[2] for o in out]))}


def probar(catalogo, carpeta, hydromet):
    lluvia = {p.stem.split("_")[-1].zfill(10): resumir_lluvia(*leer_lluvia(p)) for p in Path(hydromet).rglob("Hydromet_data_*.txt")}
    todas = base(catalogo, carpeta, lluvia)
    d = ml.filtrar(todas, np.array([lluvia[c] is not None for c in todas["codigo"]]))
    d["media"], d["maxima"] = np.array([lluvia[c] for c in d["codigo"]]).T
    R = {"en_comun": len(todas["area"]), "sin_10_anios_de_lluvia": len(todas["area"]) - len(d["area"]), "correlacion_ln": float(np.corrcoef(np.log(d["media"]), np.log(d["maxima"]))[0, 1]),
         "principal": {str(T): analizar(d, np.log(d["q"][T])) for T in ic.TS},
         "con_nuestra_lluvia_media": analizar({**d, "media": d["lluvia"]}, np.log(d["q"][T0]))}
    R["veredictos"] = veredictos(R["principal"][str(T0)])
    (AQUI / "lluvia_maxima_colombia_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({**R, "principal": R["principal"][str(T0)]}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "simular":
        ids = {x.split(";")[0].zfill(10) for x in Path(sys.argv[6]).read_text(encoding="utf-8-sig", errors="replace").splitlines()[1:]}
        print(json.dumps(simular(base(sys.argv[2], sys.argv[3], ids), sys.argv[4], int(sys.argv[5]), np.random.default_rng(1568))))
    else:
        probar(*sys.argv[2:5])
