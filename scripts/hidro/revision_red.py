"""¿La estación quedó en su río? Revisión siguiendo la red de drenaje, sin caudales ni crecientes (#1568).

Uso: python revision_red.py DIR15S.tif CAMELS_AREAS.csv CATALOGO.csv     (cerca de 15 s)
Salidas: revision_red.csv (una fila por estación) y revision_red_resultados.json. Criterios en docs/investigacion/REVISION_RED_ESTACIONES.md
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import cuencas_nacionales as cn  # noqa: E402

IGUALDAD, SALTO = 0.15, 2.0
LEJOS_KM, CERCA_KM, RAZON_LEJOS = 0.7, 0.35, 10.0
MENOR_KM2 = 500.0
MENORES = ("QUEBRADA", "QDA", "CAÑO", "AY ", "ARROYO", "ZANJON", "ZANJÓN")
MAX_PASOS = 20_000


def es_menor(rio):
    return rio.startswith(MENORES)


def aguas_abajo(dirs, f, c):
    """Índices planos de las celdas desde (f, c) hasta la salida, siguiendo D8."""
    nr, nc = dirs.shape
    camino = []
    while len(camino) < MAX_PASOS:
        camino.append(f * nc + c)
        paso = cn.D8.get(int(dirs[f, c]))
        if paso is None or not (0 <= f + paso[0] < nr and 0 <= c + paso[1] < nc):
            break
        f, c = f + paso[0], c + paso[1]
    return camino


def entra_a_rio_mayor(areas):
    """¿El recorrido desemboca en un cauce que aporta más que él? Ahí el río normalmente pierde su nombre."""
    a = np.asarray(areas, float)
    return bool(len(a) > 1 and (a[1:] / a[:-1] > SALTO).any())


def revisar(est, area_plana):
    """{codigo: set de marcas}. est: dicts con codigo, rio, celda, camino, dist_km, cerca_km2. Marcas:
    canal_ajeno  comparte canal y área con una estación de otro nombre, y es la intrusa (corriente menor o más lejos del cauce)
    canal_disputado  lo mismo, sin poder decir cuál es la intrusa
    paso_a_rio_mayor  otra estación del mismo río, aguas arriba, llega hasta aquí entrando a un cauce mayor
    menor_grande  quebrada, caño o arroyo con más de 500 km²
    salto_lejano  el cauce elegido está a más de 0,7 km y es más de 10 veces el que pasa junto a la estación"""
    m = {e["codigo"]: set() for e in est}
    en_celda = {}
    for e in est:
        en_celda.setdefault(e["celda"], []).append(e)
    for y in est:
        for n, celda in enumerate(y["camino"]):
            for x in en_celda.get(celda, ()):
                if x is y:
                    continue
                if x["rio"] == y["rio"]:
                    if n and entra_a_rio_mayor([area_plana[k] for k in y["camino"][:n + 1]]):
                        m[x["codigo"]].add("paso_a_rio_mayor")
                elif abs(math.log(area_plana[celda] / area_plana[y["celda"]])) <= math.log(1 + IGUALDAD):
                    if es_menor(x["rio"]) != es_menor(y["rio"]):
                        m[(x if es_menor(x["rio"]) else y)["codigo"]].add("canal_ajeno")
                    elif abs(x["dist_km"] - y["dist_km"]) > CERCA_KM:
                        m[max(x, y, key=lambda e: e["dist_km"])["codigo"]].add("canal_ajeno")
                    else:
                        m[x["codigo"]].add("canal_disputado")
                        m[y["codigo"]].add("canal_disputado")
    for e in est:
        a = area_plana[e["celda"]]
        if es_menor(e["rio"]) and a > MENOR_KM2:
            m[e["codigo"]].add("menor_grande")
        if e["dist_km"] > LEJOS_KM and a > RAZON_LEJOS * e["cerca_km2"]:
            m[e["codigo"]].add("salto_lejano")
    return m


def main(ruta_dir, ruta_camels, ruta_cat):
    import rasterio
    from rasterio.windows import from_bounds
    with rasterio.open(ruta_dir) as r:
        w = from_bounds(*cn.VENTANA, r.transform).round_offsets().round_lengths()
        dirs, tr = r.read(1, window=w), r.window_transform(w)
    h = tr.a
    lat, lon = tr.f - h * (np.arange(dirs.shape[0]) + 0.5), tr.c + h * (np.arange(dirs.shape[1]) + 0.5)
    alto, ancho = cn.tamano_celda(lat)
    area, = cn.acumular(dirs, np.repeat((alto * ancho * h * h)[:, None], len(lon), axis=1))
    cat, camels = {r["codigo"]: r for r in cn.leer(ruta_cat)}, {r["codigo"]: float(r["area_km2"]) for r in cn.leer(ruta_camels)}
    est = []
    for r in [r for a in ("cuencas_nacionales.csv", "cuencas_sin_usar.csv") for r in cn.leer(AQUI / a) if r["metodo"]]:
        c = cat[r["codigo"]]
        la, lo = float(c["latitud"]), float(c["longitud"])
        i, j, m = int((tr.f - la) / h), int((lo - tr.c) / h), int(cn.RADIO_KM / 0.4) + 2
        s = np.s_[i - m:i + m + 1, j - m:j + m + 1]
        a, b = cn.tamano_celda(la)
        d = np.hypot((lat[s[0]][:, None] - la) * a, (lon[s[1]][None, :] - lo) * b)
        x = cn.ubicar(area[s].ravel(), d.ravel())
        f, g = x // (2 * m + 1) + i - m, x % (2 * m + 1) + j - m
        cam = aguas_abajo(dirs, f, g)
        est.append({"codigo": r["codigo"], "rio": " ".join(c["corriente"].upper().split()), "celda": cam[0], "camino": cam, "dist_km": float(d.ravel()[x]),
                    "cerca_km2": float(area[s][d <= CERCA_KM].max(initial=area[i, j])), "util": not r["motivo_exclusion"]})
    plana = area.ravel()
    marcas = revisar(est, plana)
    con = [e for e in est if e["codigo"] in camels]
    mal = {e["codigo"]: abs(math.log(plana[e["celda"]] / camels[e["codigo"]])) > math.log(2) for e in con}

    def tasa(cumple):
        s = [e["codigo"] for e in con if cumple(marcas[e["codigo"]])]
        return {"n": len(s), "area_mal": sum(mal[k] for k in s)}
    nombres = ("canal_ajeno", "canal_disputado", "paso_a_rio_mayor", "menor_grande", "salto_lejano")
    R = {"estaciones": len(est), "utiles": sum(e["util"] for e in est), "utiles_por_marca": {n: sum(n in marcas[e["codigo"]] for e in est if e["util"]) for n in nombres},
         "contraste_camels_col": {"todas": {"n": len(con), "area_mal": sum(mal.values())}, **{n: tasa(lambda s, n=n: n in s) for n in nombres}, "sin_marca": tasa(lambda s: not s)}}
    with open(AQUI / "revision_red.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["codigo", *nombres])
        w.writerows([e["codigo"], *(int(n in marcas[e["codigo"]]) for n in nombres)] for e in est)
    (AQUI / "revision_red_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(R, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:4])
