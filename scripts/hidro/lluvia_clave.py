"""Exploración: ¿qué lluvia explica mejor la creciente, la media anual o la del mes o día más lluvioso? Brasil y Chile. No confirma nada.

Uso: python lluvia_clave.py CARPETA_CAMELS_BR CARPETA_CAMELS_CL
"""
import json
import sys
import warnings

import brasil_confiabilidad as bc
import chile_confiabilidad as cc
import numpy as np
from balance_informacion import r2_parcial


def candidatas(p, dias):
    """{nombre: ln de la lluvia} desde la serie diaria (cuenca × día)."""
    mes, anio = np.array([int(x[4:6]) for x in dias]), np.array([int(x[:4]) for x in dias])
    v = {"media_anual": np.nanmean(p, 1), "maximo_diario_anual": np.mean([np.nanmax(p[:, anio == a], 1) for a in np.unique(anio)], 0)}
    m = np.stack([np.nanmean(p[:, mes == k], 1) for k in range(1, 13)], 1)
    v["mes_mas_lluvioso"] = m.max(1)
    return {k: np.log(x + 0.05) for k, x in (v | {f"mes_{k + 1:02d}": m[:, k] for k in range(12)}).items()}


def main(br, cl):
    warnings.simplefilter("ignore")
    R = {}
    d = bc.leer_cuencas(br)
    y, _ = bc.crecientes(br, d["id"])
    e = cc.leer_cuencas(cl)
    z, _ = cc.crecientes_chile(cl, e["id"])
    dias = [x[0].replace("-", "") for x in list(cc.tabla(f"{cl}/tmpa/7_CAMELScl_precip_tmpa.txt"))[1:]]
    for pais, d, p, y, dd in (("Brasil", d, d["p"][:, :, 1], y, bc.DIAS), ("Chile", e, e["tmpa_diaria"].T, z, dias)):
        ok, a, v = np.isfinite(y), np.log(d["area"]), candidatas(p, dd)
        d = {"gauge_lat": d["gauge_lat"][ok], "gauge_lon": d["gauge_lon"][ok], "bloque": d["bloque"][ok]}
        partes = list(bc.particiones(d, 300))
        y, a, v, u = y[ok], a[ok], {k: x[ok] for k, x in v.items()}, np.ones(ok.sum())

        def error(X):
            c = np.zeros((2, len(y)))
            for te, tr, _ in partes:
                if len(tr) >= 30:
                    c[:, te] += np.stack([(y[te] - X[te] @ cc.ajustar(X[tr], y[tr])) ** 2, np.ones(len(te))])
            return c[0] / np.maximum(c[1], 1)
        base, anual = error(np.column_stack([u, a])), error(np.column_stack([u, a, v["media_anual"]]))
        R[pais] = {"n": len(y), **{k: {"r2_parcial": round(float(r2_parcial(a, x, y)), 3), "error_quitado_en_zonas_no_vistas": round(1 - float(error(np.column_stack([u, a, x])).sum() / base.sum()), 3)} for k, x in v.items()},
                   "maximo_menos_media": cc.cociente(error(np.column_stack([u, a, v["maximo_diario_anual"]])) - anual, base, d["bloque"])}
    (cc.AQUI / "lluvia_clave_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for k, x in R.items():
        print(k, x["n"], {a: tuple(b.values()) for a, b in x.items() if a != "n"})


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:])
