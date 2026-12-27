"""Estaciones cuya cuenca puede ser la de otro río: coordenada redondeada al minuto o área igual a la de una vecina de otra corriente (#1568).

Uso: python revision_ubicacion.py CATALOGO.csv CAMELS_AREAS.csv
No lee crecientes ni caudales: solo coordenadas, nombres y áreas. Salidas: revision_ubicacion.csv y revision_ubicacion_resultados.json
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import cuencas_nacionales as cn  # noqa: E402

RADIO_VECINA_KM, IGUALDAD, TOL_MINUTO = 8.0, 0.15, 0.005   # tolerancia en minutos: el catálogo trae 4 decimales de grado o más


def al_minuto(lat, lon):
    """¿Las dos coordenadas son minutos enteros? La posición puede estar corrida cerca de 1 km."""
    return all(abs(abs(x) * 60 - round(abs(x) * 60)) <= TOL_MINUTO for x in (lat, lon))


def gemelas(lat, lon, rio, area, radio=RADIO_VECINA_KM, igual=IGUALDAD):
    """Pares (i, j) de corrientes distintas, a menos de `radio` km y con áreas iguales dentro de `igual`: una de las dos puede estar mal ubicada."""
    a, b = cn.tamano_celda(lat)
    pares = []
    for i in range(len(lat)):
        d = np.hypot((lat - lat[i]) * a[i], (lon - lon[i]) * b[i])
        r = np.abs(np.log(area / area[i]))
        pares += [(i, int(j)) for j in np.where((d <= radio) & (r <= np.log(1 + igual)) & (rio != rio[i]))[0]]
    return pares


def main(catalogo, ruta_camels):
    cat = {r["codigo"]: r for r in cn.leer(catalogo)}
    camels = {r["codigo"]: float(r["area_km2"]) for r in cn.leer(ruta_camels)}
    filas = [r for a in ("cuencas_nacionales.csv", "cuencas_sin_usar.csv") for r in cn.leer(AQUI / a) if r["metodo"]]
    lat, lon = (np.array([float(cat[r["codigo"]][c]) for r in filas]) for c in ("latitud", "longitud"))
    rio = np.array([cat[r["codigo"]]["corriente"].strip().upper() for r in filas])
    area, auto = (np.array([float(r[c]) for r in filas]) for c in ("area_km2", "area_auto_km2"))
    minuto = np.array([al_minuto(a, b) for a, b in zip(lat, lon)])
    pares = gemelas(lat, lon, rio, area)
    gemela = np.zeros(len(filas), bool)
    gemela[[i for i, _ in pares]] = True
    con = np.array([r["codigo"] in camels for r in filas])
    razon = np.array([a / camels.get(r["codigo"], np.nan) for a, r in zip(auto, filas)])
    mal = np.abs(np.log(razon)) > np.log(2)
    util = np.array([not r["motivo_exclusion"] for r in filas])

    def tasa(m):
        return {"n": int(m.sum()), "mal_mas_de_2_veces": int((m & mal).sum())}
    R = {"estaciones": len(filas), "utiles": int(util.sum()), "utiles_al_minuto": int((util & minuto).sum()), "utiles_gemelas": int((util & gemela).sum()),
         "contraste_camels_col": {"al_minuto": tasa(con & minuto), "precisa": tasa(con & ~minuto), "gemela": tasa(con & gemela), "no_gemela": tasa(con & ~gemela),
                                  "ninguna_marca": tasa(con & ~gemela & ~minuto)}}
    with open(AQUI / "revision_ubicacion.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["codigo", "al_minuto", "area_gemela"])
        w.writerows([r["codigo"], int(m), int(g)] for r, m, g in zip(filas, minuto, gemela))
    (AQUI / "revision_ubicacion_resultados.json").write_text(json.dumps(R, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(R, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:3])
