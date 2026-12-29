"""Exploratorio y posterior al resultado: ¿dónde falla el intervalo del reajuste? (#1568). No cambia el veredicto.

Uso: python reajuste_470_subgrupos.py CATALOGO.csv CARPETA_Q_MX_A
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import cuencas_nacionales as cn  # noqa: E402
import reajuste_470 as rj  # noqa: E402

POCA_AGUA = 0.20


def cuenta(dentro, m):
    return {"n": int(m.sum()), "dentro": int(dentro[m].sum())}


def main(catalogo, carpeta):
    todas, clase = rj.cargar(catalogo, carpeta)
    conjunto = {r["codigo"]: r["conjunto"] for r in cn.leer(AQUI / "revision_area_estaciones.csv")}
    filas = {r["codigo"]: r for a in ("cuencas_nacionales.csv", "cuencas_sin_usar.csv") for r in cn.leer(AQUI / a)}
    R = {}
    for nombre, m in (("470", ~np.isin(clase, rj.MALAS)), ("494", np.ones(len(clase), bool))):
        d = rj.ml.filtrar(todas, m)
        _, entrena = rj.ic.particion(d)
        err, lim = rj.validar_anidado(d["area"], d["lluvia"], d["q"][rj.T0], entrena)
        dentro = (err >= lim[:, 0]) & (err <= lim[:, 1])
        conj = np.array([conjunto[k] for k in d["codigo"]])
        seco = np.array([float(filas[k]["escorrentia_mm"]) < POCA_AGUA * float(filas[k]["lluvia_mm"]) for k in d["codigo"]])
        R[nombre] = {**{c: cuenta(dentro, conj == c) for c in ("calibracion", "aparte", "nueva")}, "andinas_nuevas": cuenta(dentro, (conj == "nueva") & (d["region"] == "Andina")),
                     "poca_agua": cuenta(dentro, seco), "resto": cuenta(dentro, ~seco), "fallan_por_debajo": int((err < lim[:, 0]).sum()), "fallan_por_encima": int((err > lim[:, 1]).sum())}
    (AQUI / "reajuste_470_subgrupos_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(R, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:3])
