"""¿Por qué falla el intervalo de M1 en la Andina? Ruido de registros cortos o agua que falta (#1568). EXPLORATORIO, posterior a los datos.

Uso: python causa_falla_intervalo.py CATALOGO.csv CAMELS_AREAS.csv CARPETA_Q_MX_A   (unos dos minutos)
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent / "satelite")]
import modelo_lluvia as ml  # noqa: E402

N_BOOT, MINIMO = 60, 0.10


def ruido_ln_q10(a):
    """Dispersión de ln Q10 por muestreo: se simulan series del mismo largo con la GEV ajustada (semiancho 16-84 %)."""
    from gev_anual import ajustar_gev, q_gev
    from scipy import stats
    x, semilla = a
    p, rng = ajustar_gev(x), np.random.default_rng(semilla)
    q = np.array([q_gev(ajustar_gev(stats.genextreme.rvs(*p, size=len(x), random_state=rng)), 10) for _ in range(N_BOOT)])
    return float(np.subtract(*np.percentile(np.log(q[q > 0]), [84, 16])) / 2)


def coeficiente(fila, area=None):
    """Parte de la lluvia que sale por el río; con `area`, como si la cuenca midiera eso."""
    e = float(fila["escorrentia_mm"]) * (float(fila["area_km2"]) / area if area else 1.0)
    return e / float(fila["lluvia_mm"])


def contraste_areas(filas, camels, minimo=MINIMO):
    """Sin crecientes: ¿la falta de agua delata áreas automáticas infladas? La referencia es CAMELS-COL."""
    x = [(float(r["area_auto_km2"]) / camels[r["codigo"]], coeficiente(r, float(r["area_auto_km2"]))) for r in filas
         if r["codigo"] in camels and r["motivo_exclusion"] in ("", "area_mayor_20000km2", "no_cuadra_con_lluvia", "area_menor_5km2")]
    x = np.array([v for v in x if np.isfinite(v[1])])
    grande, buena = x[:, 0] > 2, (x[:, 0] > 0.75) & (x[:, 0] < 1.33)
    return {"comparables": len(x), "infladas": int(grande.sum()), "infladas_detectadas": int((x[grande, 1] < minimo).sum()), "buenas": int(buena.sum()),
            "falsas_alarmas": int((x[buena, 1] < minimo).sum()), "coeficiente_mediano_buenas": float(np.median(x[buena, 1]))}


def main(catalogo, ruta_camels, carpeta):
    from gev_anual import leer
    K = json.loads((AQUI / "modelo_lluvia_congelado.json").read_text(encoding="utf-8"))
    archivo = {p.name.split("-")[0]: p for p in Path(carpeta).glob("*.csv")}
    viejas, sin_usar = lotes = [ml.cn.leer(AQUI / a) for a in ("cuencas_nacionales.csv", "cuencas_sin_usar.csv")]
    fila = {r["codigo"]: r for lote in lotes for r in lote}
    series = {r["codigo"]: leer(archivo[r["codigo"]]) for r in sin_usar if not r["motivo_exclusion"]}
    fq = {k: {"q_gev": q} for k, s in series.items() if not isinstance(q := ml.crecientes(s), str)}
    d = ml.cargar(catalogo, "nueva", "cuencas_sin_usar.csv", fq)
    d = ml.filtrar(d, ml.en_dominio(d, K))
    err = ml.errores(d, K, ml.T0)[0]
    ok = ml.dentro(err, K["M1"][str(ml.T0)])
    tareas = [(np.array([v for _, v in sorted(series[c].items()) if v > 0]), int(c) % 99991) for c in d["codigo"]]
    with ProcessPoolExecutor(6) as ex:
        s = np.array(list(ex.map(ruido_ln_q10, tareas, chunksize=4)))
    coef, andina = np.array([coeficiente(fila[c]) for c in d["codigo"]]), d["region"] == "Andina"
    util = [r for r in viejas if not r["motivo_exclusion"]]
    R = {"nuevas": len(err), "ruido_parte_de_la_varianza": float((s ** 2).mean() / (err ** 2).mean()), "ruido_mediano_ln": float(np.median(s)),
         "contraste_con_camels_col": contraste_areas([*viejas, *sin_usar], {r["codigo"]: float(r["area_km2"]) for r in ml.cn.leer(ruta_camels)}),
         "fallas_andinas": int((andina & ~ok).sum()), "fallas_andinas_por_debajo": int((andina & ~ok & (err < 0)).sum()),
         "fallas_andinas_con_coef_menor_0.2": int((andina & ~ok & (coef < 0.2)).sum()), "aciertos_andinos_con_coef_menor_0.2": int((andina & ok & (coef < 0.2)).sum()),
         "falta_agua_en_uso": {c: int(sum(coeficiente(r) < MINIMO for r in util if r["conjunto"] == c)) for c in ("calibracion", "aparte")} | {"nuevas": int((coef < MINIMO).sum())}}
    (AQUI / "causa_falla_intervalo_resultados.json").write_text(json.dumps(R, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(R, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:4])
