"""EN1: ¿El Niño reduce más la lluvia en municipios planos costeros que en serranías cercanas del Caribe?

Protocolo congelado: docs/investigacion/PREREGISTRO_ENSO_TERRITORIO_2026-12.md, sección 4.
Uso: python en1_nino_relieve.py DIR_CHIRPS DIR_POLIGONOS ONI.txt
  DIR_CHIRPS: carpeta con chirps_mensual_colombia_1981_2018.json y chirps_mensual_colombia.json
  DIR_POLIGONOS: carpeta con poligonos_08.geojson, etc. (IGAC)
  ONI.txt: https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
CARIBE = ("08", "13", "20", "23", "44", "47", "70")
# Línea de costa aproximada (lon, lat), de Arboletes a Punta Gallinas; error de pocos km frente a un corte de 60 km
COSTA = [(-76.43, 8.85), (-76.18, 9.25), (-75.78, 9.42), (-75.58, 9.53), (-75.68, 9.75), (-75.60, 10.10), (-75.55, 10.42),
         (-75.27, 10.79), (-75.02, 10.98), (-74.85, 11.10), (-74.50, 11.03), (-74.22, 11.02), (-74.20, 11.25), (-73.60, 11.27),
         (-73.27, 11.42), (-72.92, 11.55), (-72.45, 11.78), (-72.10, 12.05), (-71.70, 12.45)]
N, SEMILLA = 10_000, 20261223


def _km(p, q):
    return np.hypot((p[0] - q[0]) * 111.32 * np.cos(np.radians((p[1] + q[1]) / 2)), (p[1] - q[1]) * 110.57)


def _dist_costa(p) -> float:
    c = np.array(COSTA)
    fino = np.vstack([np.linspace(a, b, 40) for a, b in zip(c[:-1], c[1:])])
    return float(_km((fino[:, 0], fino[:, 1]), p).min())


def centroides(carpeta: Path) -> dict:
    from shapely.geometry import shape
    sal = {}
    for d in CARIBE:
        for f in json.loads((carpeta / f"poligonos_{d}.geojson").read_text(encoding="utf-8"))["features"]:
            g = shape(f["geometry"])
            if not g.is_empty:
                sal[f["properties"]["CODIGO"]] = (g.centroid.x, g.centroid.y)
    return sal


def estratos(cen: dict, costa_km: float = 60.0) -> tuple[list, list]:
    dem = json.loads((AQUI / "dem_poligonos_caribe.json").read_text(encoding="utf-8"))["municipios"]
    dem = [m for m in dem if m["codigo"] in cen]
    plano = [m["codigo"] for m in dem if m["pend_mediana_pct"] < 3 and m["elev_p90_m"] < 100 and _dist_costa(cen[m["codigo"]]) <= costa_km]
    sierra = [m["codigo"] for m in dem if m["elev_media_m"] < 1000 and m["elev_p90_m"] >= 100 and m["pend_p90_pct"] >= 15
              and min(_km(cen[m["codigo"]], cen[p]) for p in plano) <= 100]
    return plano, sierra


def _v(d: dict, c: str) -> list:
    return d["municipios"][c]['precip_mm']


def lluvia(carpeta: Path) -> tuple[list, dict]:
    a, b = (json.loads((carpeta / f).read_text(encoding="utf-8")) for f in ("chirps_mensual_colombia_1981_2018.json", "chirps_mensual_colombia.json"))
    return a["meses"] + b["meses"], {c: np.array(_v(a, c) + _v(b, c), float) for c in a["municipios"] if c in b["municipios"]}


def oni_def(ruta: Path) -> dict:
    """ONI de DJF por año de enero."""
    return {int(p[1]): float(p[3]) for p in (l.split() for l in ruta.read_text().splitlines()) if len(p) == 4 and p[0] == "DJF"}


def anual(meses, serie, sel) -> np.ndarray:
    pos = {m: i for i, m in enumerate(meses)}
    return np.array([serie[[pos[f"{a if m >= 6 else a + 1}-{m:02d}"] for m in sel]].sum() for a in range(1981, 2024)])


def contraste(D, fase, rng) -> dict:
    x, y = D[fase == 1], D[fase == 0]
    delta = x.mean() - y.mean()
    boot = rng.choice(x, (N, len(x))).mean(1) - rng.choice(y, (N, len(y))).mean(1)
    z = np.concatenate([x, y])
    perm = rng.permuted(np.tile(z, (N, 1)), axis=1)
    p = (1 + (perm[:, :len(x)].mean(1) - perm[:, len(x):].mean(1) <= delta).sum()) / (N + 1)
    return {"delta": delta, "ic95": np.percentile(boot, [2.5, 97.5]).tolist(), "p": p}


def main() -> None:
    chirps, polig, oni = map(Path, sys.argv[1:4])
    meses, ll = lluvia(chirps)
    cen = {c: v for c, v in centroides(polig).items() if c in ll}
    djf = np.array([oni_def(oni)[a + 1] for a in range(1981, 2024)])
    fase = np.where(djf >= 0.5, 1, np.where(djf <= -0.5, -1, 0))
    mitad = np.arange(43) < 21                                     # 1981-82 … 2001-02
    rng = np.random.default_rng(SEMILLA)
    TODO = [6, 7, 8, 9, 10, 11, 12, 1, 2, 3, 4, 5]

    def medir(costa_km=60.0, sel=TODO, dep=None):
        pl, si = estratos(cen, costa_km)
        if dep:
            pl, si = [c for c in pl if c[:2] == dep], [c for c in si if c[:2] == dep]

        def R(cods):
            filas = []
            for c in cods:
                t = anual(meses, ll[c], sel)
                filas.append(t / t[fase == 0].mean())
            return np.mean(filas, axis=0)
        return pl, si, R(pl), R(si)

    sal = {"años": {"nino": int((fase == 1).sum()), "neutro": int((fase == 0).sum()), "nina": int((fase == -1).sum())}, "pruebas": {}, "descriptivo": {}}
    for nombre, dep in (("caribe", None), ("atlantico", "08")):
        pl, si, a, b = medir(dep=dep)
        D = a - b
        r = contraste(D, fase, rng)
        r |= {"n_plano": len(pl), "n_sierra": len(si), "planos": pl, "sierras": si, "R_plano_nino": a[fase == 1].mean(), "R_sierra_nino": b[fase == 1].mean(),
              "delta_1a_mitad": D[mitad & (fase == 1)].mean() - D[mitad & (fase == 0)].mean(),
              "delta_2a_mitad": D[~mitad & (fase == 1)].mean() - D[~mitad & (fase == 0)].mean(),
              "delta_nina": D[fase == -1].mean() - D[fase == 0].mean(), "R_plano_nina": a[fase == -1].mean(), "R_sierra_nina": b[fase == -1].mean()}
        sal["pruebas"][nombre] = r
    ps = sorted(sal["pruebas"], key=lambda k: sal["pruebas"][k]["p"])
    sal["pruebas"][ps[0]]["p_holm"] = min(1.0, 2 * sal["pruebas"][ps[0]]["p"])
    sal["pruebas"][ps[1]]["p_holm"] = max(sal["pruebas"][ps[0]]["p_holm"], sal["pruebas"][ps[1]]["p"])
    for r in sal["pruebas"].values():
        lo, hi = r["ic95"]
        r["veredicto"] = ("CONFIRMADA" if r["delta"] <= -0.05 and hi < 0 and r["p_holm"] < 0.05 and r["delta_1a_mitad"] < 0 and r["delta_2a_mitad"] < 0
                          else "EN_CONTRA" if lo > 0 else "NO_CONCLUYENTE" if lo <= -0.05 and hi >= 0 else "NO_CONFIRMADA")
    for nombre, kw in (("jun-nov", {"sel": TODO[:6]}), ("dic-may", {"sel": TODO[6:]}), ("costa_40km", {"costa_km": 40.0}), ("costa_80km", {"costa_km": 80.0})):
        pl, si, a, b = medir(**kw)
        sal["descriptivo"][nombre] = contraste(a - b, fase, rng) | {"n_plano": len(pl), "n_sierra": len(si), "R_plano_nino": a[fase == 1].mean(), "R_sierra_nino": b[fase == 1].mean()}
    (AQUI / "en1_nino_relieve_resultados.json").write_text(json.dumps(sal, ensure_ascii=False, indent=1, default=float) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in sal.items()}, ensure_ascii=False, indent=1, default=float))


if __name__ == "__main__":
    main()
