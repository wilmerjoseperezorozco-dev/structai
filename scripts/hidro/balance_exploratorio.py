"""Intentos de tumbar lo confirmado, después del resultado: otros controles para el terreno y valor real de la evapotranspiración diaria.

Uso: python balance_exploratorio.py CATALOGO.csv CARPETA_HYDROMET CARPETA_ATRIBUTOS      (no cambia ningún veredicto)
"""
import json
import sys
import warnings

import balance_diario as bd
import balance_hipotesis as bh
import numpy as np

CONTROLES = {"base": (), "altura": ("10_mean_ele", "10_minimum_ele"), "clima": ("08_aridity", "08_high_prec_freq", "08_high_prec_dur", "08_low_prec_freq"), "relieve": ("10_equi_slope", "10_gravelius_index", "10_tc_kirpich"),
             "geologia": ("05_sedimen_rock_perc", "05_metamor_rock_perc", "05_unconso_depo_perc")}


def parcial(z, m, respuesta, variable, controles):
    c = [k for k in controles if k != variable]
    B = np.column_stack([np.ones(m.sum()), *(bh.rangos(z[k][m]) for k in ("ln_area", "ln_lluvia", "ln_seco")), *(bh.rangos(z["terreno"][m, z["nombres"].index(k)]) for k in c)])
    r1, r2 = (v - B @ np.linalg.lstsq(B, v, rcond=None)[0] for v in (bh.rangos(z["terreno"][m, z["nombres"].index(variable)]), bh.rangos(z[respuesta][m])))
    b = bh.remuestrear(z["bloque"][m], r1 * r2, r1 ** 2, r2 ** 2)
    return [round(float(x), 2) for x in ((r1 * r2).sum() / np.sqrt((r1 ** 2).sum() * (r2 ** 2).sum()), *np.percentile(b[:, 0] / np.sqrt(b[:, 1] * b[:, 2]), [2.5, 97.5]))]


def main(catalogo, hydromet, atributos):
    warnings.simplefilter("ignore", RuntimeWarning)
    d, at = bd.cargar(hydromet, catalogo, True), bd.leer_atributos(atributos)
    todas = np.ones(len(d["codigo"]), bool)
    z = bh.preparar(d, at, todas)
    te, R = ~z["busca"], {}
    juntos = CONTROLES["altura"] + CONTROLES["clima"] + CONTROLES["relieve"]
    for h in ("H5a", "H5d", "H5e"):
        r, v, _ = bh.RELACIONES[h]
        s = te & np.isfinite(z[r])
        R[h] = {k: parcial(z, s, r, v, c) for k, c in CONTROLES.items()} | {"altura_clima_y_relieve": parcial(z, s, r, v, juntos), "todas_las_cuencas_con_eso": parcial(z, np.isfinite(z[r]), r, v, juntos)}
    v = ("lluvia", "deficit", "lento", "fecha")
    e = {"diaria": bh.crecientes(z, ~te, te, v)}
    media = np.nanmean(d["E"], 1, keepdims=True)
    for n, E in (("promedio_de_la_cuenca", media), ("promedio_del_pais", np.nanmean(media))):
        w = bh.preparar({**d, "E": np.where(np.isfinite(d["E"]), E, np.nan)}, at, todas)
        e[n] = bh.crecientes(w, ~te, te, v)
    R["evapotranspiracion_diaria_frente_a"] = {n: bh.comparar(e["diaria"], e[n], z["bloque"]) for n in e if n != "diaria"}
    q = np.quantile(z["terreno"][te, z["nombres"].index("06_forest_perc")], [1 / 3, 2 / 3])
    b = z["terreno"][:, z["nombres"].index("06_forest_perc")]
    R["bosque"] = {"cortes_por_ciento": [float(x) for x in q], "respuesta_mediana": {"poco": float(np.nanmedian(z["sensibilidad"][te & (b <= q[0])])), "medio": float(np.nanmedian(z["sensibilidad"][te & (b > q[0]) & (b <= q[1])])), "mucho": float(np.nanmedian(z["sensibilidad"][te & (b > q[1])]))}}
    (bd.AQUI / "balance_exploratorio_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(R, ensure_ascii=False).replace("}, ", "},\n"))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:4])
