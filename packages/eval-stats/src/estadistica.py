"""
Estadística para evaluar un sistema RAG -- issue #95, Frente A0.

Reglas que este módulo hace cumplir (para que ningún análisis las olvide):
- Los valores faltantes (NaN) NUNCA se rellenan en silencio: se descartan y se
  informa cuántos fueron. Un promedio sin su n real engaña.
- Toda comparación entre dos configuraciones es PAREADA por pregunta; solo
  entran los pares donde ambos lados tienen valor.
- Toda prueba reporta el tamaño de efecto y un IC, no solo el p-valor.
- Con varias pruebas a la vez, corregir con Holm (`holm`).

Solo depende de numpy y scipy. Semilla fija: los resultados son reproducibles.
"""
from __future__ import annotations

import math
import warnings

import numpy as np
from scipy import stats

SEMILLA = 20261106
N_REMUESTREOS = 10_000
NIVEL = 0.95
ALFA_NORMALIDAD = 0.05
# Desde 30 clústeres el IC 95 % percentil cubre ≥ 0,92 en todas las simulaciones; con 10 cubre 0,88–0,90 y con 5, 0,82–0,84
# (scripts/evaluacion/cobertura_clusters_994.json, #994).
MIN_CLUSTERS = 30


def _exigir_nivel(nivel: float) -> None:
    if not 0.0 < nivel < 1.0:                                                                                 # #872
        raise ValueError(f"el nivel de confianza debe estar entre 0 y 1, sin incluirlos; se recibió {nivel!r}")


def _exigir_remuestreos(n) -> None:
    if isinstance(n, bool) or n != int(n) or n < 1:
        raise ValueError(f"n_remuestreos debe ser un entero positivo; se recibió {n!r}")


def _a_vector(valores) -> np.ndarray:
    """Un valor por pregunta. Una matriz mezclaba filas con valores y daba −1 faltantes (#95)."""
    arr = _a_float(valores)
    if arr.ndim != 1:
        raise ValueError("se espera un vector: un valor por pregunta. Si hay réplicas, promédielas antes por pregunta")
    return arr


def _a_float(valores) -> np.ndarray:
    """NaN es «faltante»; ±inf no es una observación y se rechaza (#872)."""
    arr = np.asarray(valores, dtype=float)
    if np.isinf(arr).any():
        raise ValueError("hay valores infinitos: no son observaciones ni faltantes")
    return arr


def _validos(valores) -> np.ndarray:
    arr = _a_vector(valores)
    return arr[~np.isnan(arr)]


def _bootstrap_ic(v: np.ndarray, *, nivel: float, n_remuestreos: int, semilla: int) -> tuple[float, float, str]:
    """IC bootstrap de la media. BCa; si BCa no es calculable (muestra muy
    chica o degenerada) cae a percentil. Devuelve (inf, sup, método): "BCa", "percentil" o "no_estimable".

    Con un solo valor, o con todos iguales, no hay variabilidad que remuestrear: el IC es NaN con método "no_estimable".
    Antes salía (media, media), un ancho cero que se leía como precisión perfecta (#960)."""
    _exigir_nivel(nivel)
    _exigir_remuestreos(n_remuestreos)
    n = len(v)
    if n == 0:
        return (math.nan, math.nan, "no_estimable")
    if n < 2 or float(np.ptp(v)) == 0.0:
        return (math.nan, math.nan, "no_estimable")
    for metodo in ("BCa", "percentile"):
        try:
            r = stats.bootstrap(
                (v,), np.mean, confidence_level=nivel, n_resamples=n_remuestreos,
                method=metodo, random_state=np.random.default_rng(semilla),
            )
            lo, hi = float(r.confidence_interval.low), float(r.confidence_interval.high)
            if math.isfinite(lo) and math.isfinite(hi):
                return (lo, hi, "BCa" if metodo == "BCa" else "percentil")
        except Exception:
            continue
    return (math.nan, math.nan, "no_estimable")


def ic_bootstrap_media(valores, *, nivel: float = NIVEL, n_remuestreos: int = N_REMUESTREOS,
                       semilla: int = SEMILLA) -> tuple[float, float]:
    return _bootstrap_ic(_validos(valores), nivel=nivel, n_remuestreos=n_remuestreos, semilla=semilla)[:2]


def resumen(valores, *, nivel: float = NIVEL, n_remuestreos: int = N_REMUESTREOS,
            semilla: int = SEMILLA) -> dict:
    """media ± DE, mediana, IC bootstrap y -- lo más importante -- cuántos
    valores eran válidos de verdad."""
    arr = _a_vector(valores)
    v = arr[~np.isnan(arr)]
    n_total, n = len(arr), len(v)
    out = {
        "n_total": n_total,
        "n_validos": n,
        "n_faltantes": n_total - n,
        "pct_faltante": (100.0 * (n_total - n) / n_total) if n_total else math.nan,
        "media": math.nan, "de": math.nan, "mediana": math.nan,
        "ic_inf": math.nan, "ic_sup": math.nan, "ic_metodo": "no_estimable",
    }
    if n == 0:
        return out
    lo, hi, metodo = _bootstrap_ic(v, nivel=nivel, n_remuestreos=n_remuestreos, semilla=semilla)
    out.update(
        media=float(v.mean()),
        de=float(v.std(ddof=1)) if n > 1 else math.nan,
        mediana=float(np.median(v)),
        ic_inf=lo, ic_sup=hi, ic_metodo=metodo,
    )
    return out


def banda_sensibilidad_faltantes(valores, *, minimo: float = 0.0, maximo: float = 1.0) -> dict:
    """Cuánto podría moverse la media si los faltantes valieran lo peor o lo
    mejor posible. Si la banda es ancha, el promedio publicado depende de
    cuáles filas casualmente se pudieron calcular."""
    arr = _a_vector(valores)
    obs_fin = arr[~np.isnan(arr)]
    if not (math.isfinite(minimo) and math.isfinite(maximo) and minimo <= maximo):
        raise ValueError("la banda exige minimo <= maximo, ambos finitos")
    if len(obs_fin) and (obs_fin.min() < minimo or obs_fin.max() > maximo):
        raise ValueError(f"hay valores observados fuera de [{minimo}, {maximo}]: la banda no los acotaría")
    if len(arr) == 0:
        return {"media_observada": math.nan, "media_peor_caso": math.nan, "media_mejor_caso": math.nan}
    falt = np.isnan(arr)
    peor = np.where(falt, minimo, arr).mean()
    mejor = np.where(falt, maximo, arr).mean()
    obs = arr[~falt].mean() if (~falt).any() else math.nan
    return {"media_observada": float(obs), "media_peor_caso": float(peor), "media_mejor_caso": float(mejor)}


def ic_wilson(k: int, n: int, *, nivel: float = NIVEL) -> tuple[float, float]:
    """IC de Wilson para una proporción k/n (mejor que el normal con n chico)."""
    _exigir_nivel(nivel)
    if k != int(k) or n != int(n) or n < 0 or not 0 <= k <= n:
        raise ValueError(f"conteo imposible: {k} de {n}")
    if n == 0:
        return (math.nan, math.nan)
    ci = stats.binomtest(int(k), int(n)).proportion_ci(confidence_level=nivel, method="wilson")
    return (float(ci.low), float(ci.high))


def bootstrap_por_cluster(valores, clusters, *, nivel: float = NIVEL, n_remuestreos: int = N_REMUESTREOS,
                          semilla: int = SEMILLA) -> dict:
    """IC de la media remuestreando CLÚSTERES completos (p. ej. títulos de la
    norma): las preguntas de un mismo título no son independientes, y un
    bootstrap por pregunta subestima la incertidumbre.

    El estimando es la media PONDERADA POR OBSERVACIONES (no la media de medias). Con pocos clústeres el intervalo
    percentil queda corto: `scripts/evaluacion/cobertura_clusters_994.py` mide cuánto. Por debajo de MIN_CLUSTERS el resultado sale con
    `fiable = False` y una advertencia (#994)."""
    _exigir_nivel(nivel)
    _exigir_remuestreos(n_remuestreos)
    v = _a_float(valores)
    lista = list(clusters)
    if v.ndim != 1 or len(lista) != len(v):
        raise ValueError("valores y clusters deben ser vectores de la misma longitud")
    # Una etiqueta faltante no es igual ni a sí misma: su clúster quedaba con cero observaciones y el IC podía salir NaN (#872).
    if any(e is None or e != e for e in lista):
        raise ValueError("hay etiquetas de clúster faltantes: asígnelas o descarte esas filas antes de remuestrear")
    if len({isinstance(e, str) for e in lista}) > 1:       # 1 y '1' quedaban en el mismo clúster (#872)
        raise ValueError("las etiquetas de clúster mezclan texto y números: use un solo tipo")
    if len(set(lista)) != len({str(e) for e in lista}):    # (1, '1') y ('1', 1), o 1 y 1.0 (#95)
        raise ValueError("hay etiquetas de clúster distintas que se escriben igual, o iguales que se escriben distinto: unifique su tipo")
    c = np.unique(np.array([str(e) for e in lista]), return_inverse=True)[1]
    ok = ~np.isnan(v)
    v, c = v[ok], c[ok]
    etiquetas = np.unique(c)
    k = len(etiquetas)
    if k < 2:
        return {"media": float(v.mean()) if len(v) else math.nan, "ic_inf": math.nan, "ic_sup": math.nan,
                "n_clusters": k, "n_validos": len(v), "tamano_cluster_min_max": [len(v), len(v)] if k else None,
                "medias_distintas": 0, "fiable": False, "advertencia": "Menos de dos clústeres: el IC no es estimable."}
    sumas = np.array([v[c == e].sum() for e in etiquetas])
    cuentas = np.array([(c == e).sum() for e in etiquetas], dtype=float)
    rng = np.random.default_rng(semilla)
    idx = rng.integers(0, k, size=(n_remuestreos, k))
    medias = sumas[idx].sum(axis=1) / cuentas[idx].sum(axis=1)
    alfa = (1 - nivel) / 2
    lo, hi = np.quantile(medias, [alfa, 1 - alfa])
    constante = bool(np.all(v == v[0]))                    # todos iguales: el IC [x, x] no mide incertidumbre (#872)
    return {"media": float(v.mean()), "ic_inf": float(lo), "ic_sup": float(hi),
            "n_clusters": k, "n_validos": len(v), "tamano_cluster_min_max": [int(cuentas.min()), int(cuentas.max())],
            "medias_distintas": int(len(np.unique(np.round(medias, 12)))), "fiable": k >= MIN_CLUSTERS and not constante,
            "advertencia": None if k >= MIN_CLUSTERS and not constante else
            "Todos los valores son iguales: el remuestreo no puede estimar la incertidumbre." if constante else
            f"Solo {k} clústeres (< {MIN_CLUSTERS}): el intervalo cubre menos del {nivel:.0%} nominal; no lo use para decidir."}


def comparar_pareado(a, b, *, nivel: float = NIVEL, alfa_normalidad: float = ALFA_NORMALIDAD,
                     n_remuestreos: int = N_REMUESTREOS, semilla: int = SEMILLA) -> dict:
    """Compara dos configuraciones sobre las MISMAS preguntas. Diferencia = b - a
    (positiva = b mejor). Solo cuentan los pares con valor en ambos lados.

    Prueba principal: t pareada si Shapiro-Wilk sobre las diferencias no
    rechaza normalidad; Wilcoxon de rangos con signo en caso contrario. Se
    devuelven SIEMPRE ambos p-valores y ambos tamaños de efecto
    (dz de Cohen y correlación biserial de rangos pareada) para que se vea
    si la conclusión depende de la prueba elegida."""
    a, b = _a_float(a), _a_float(b)
    if a.shape != b.shape:
        raise ValueError("a y b deben tener la misma longitud (un valor por pregunta)")
    if a.ndim != 1:                             # una matriz 3×10 pasaba por 30 preguntas independientes (#95)
        raise ValueError("a y b deben ser vectores: un valor por pregunta. Si hay réplicas, promédielas antes por pregunta")
    ok = ~(np.isnan(a) | np.isnan(b))
    a, b = a[ok], b[ok]
    n = len(a)
    res: dict = {"n_pares": int(n), "n_descartados": int((~ok).sum())}
    if n < 3:
        res["prueba"] = "insuficiente"
        return res
    d = b - a
    d[np.abs(d) < 1e-12] = 0.0                  # 0,1 + 0,2 − 0,3 no es una mejora: un residuo de redondeo es un empate
    res.update(
        media_a=float(a.mean()), media_b=float(b.mean()),
        diff_media=float(d.mean()), diff_de=float(d.std(ddof=1)),
        n_mejoran=int((d > 0).sum()), n_empeoran=int((d < 0).sum()), n_iguales=int((d == 0).sum()),
    )
    res["diff_ic_inf"], res["diff_ic_sup"], res["diff_ic_metodo"] = _bootstrap_ic(
        d, nivel=nivel, n_remuestreos=n_remuestreos, semilla=semilla)

    degenerada = float(np.ptp(d)) == 0.0
    shapiro_p = None if degenerada else float(stats.shapiro(d).pvalue)
    res["shapiro_p"] = shapiro_p

    sd = float(d.std(ddof=1))
    res["dz"] = (float(d.mean()) / sd) if sd > 0 else (0.0 if d.mean() == 0 else None)
    p_t = None
    if sd > 0:
        p_t = float(stats.ttest_rel(b, a).pvalue)
    elif d.mean() == 0:
        p_t = 1.0
    res["p_t"] = p_t

    nz = d[d != 0]
    p_w, r_rb = None, None
    if len(nz) == 0:
        p_w, r_rb = 1.0, 0.0
    else:
        ranks = stats.rankdata(np.abs(nz))
        w_pos, w_neg = float(ranks[nz > 0].sum()), float(ranks[nz < 0].sum())
        r_rb = (w_pos - w_neg) / (w_pos + w_neg)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                p_w = float(stats.wilcoxon(nz).pvalue)
        except ValueError:
            p_w = None
    res["p_wilcoxon"], res["r_biserial"] = p_w, r_rb

    normal = shapiro_p is not None and shapiro_p >= alfa_normalidad
    if normal:
        res["prueba"], res["p"], res["efecto_nombre"], res["efecto"] = "t_pareada", p_t, "dz", res["dz"]
    else:
        res["prueba"], res["p"], res["efecto_nombre"], res["efecto"] = "wilcoxon", p_w, "r_biserial", r_rb
    return res


def mcnemar_exacto(a, b, *, nivel: float = NIVEL) -> dict:
    """McNemar exacto (binomial) para dos clasificadores binarios sobre las mismas
    preguntas. a, b: 1/True = acierta. n10 = solo a acierta, n01 = solo b acierta.
    Razón de momios = n01/n10 (>1: b gana más veces de las que pierde).
    Sin ningún par completo no hay contraste: p y las razones son NaN, no 1 (#95). Con pares y sin discordancias, p = 1."""
    _exigir_nivel(nivel)
    a, b = _a_float(a), _a_float(b)
    if a.shape != b.shape or a.ndim != 1:
        raise ValueError("a y b deben tener la misma longitud (un valor por pregunta)")
    ok = ~(np.isnan(a) | np.isnan(b))
    a, b = a[ok], b[ok]
    if not (np.isin(a, (0.0, 1.0)).all() and np.isin(b, (0.0, 1.0)).all()):                                   # #872
        raise ValueError("McNemar compara clasificadores binarios: los valores deben ser 0 o 1")
    a, b = a > 0.5, b > 0.5
    n = len(a)
    n11 = int((a & b).sum()); n10 = int((a & ~b).sum()); n01 = int((~a & b).sum()); n00 = n - n11 - n10 - n01
    disc = n01 + n10
    res = {
        "n_pares": n, "n11": n11, "n10_solo_a": n10, "n01_solo_b": n01, "n00": n00,
        "prop_a": (n11 + n10) / n if n else math.nan, "prop_b": (n11 + n01) / n if n else math.nan,
        "razon_momios": (n01 / n10) if n10 > 0 else (math.inf if n01 > 0 else math.nan),
        "razon_momios_haldane": (n01 + 0.5) / (n10 + 0.5) if n else math.nan,
    }
    res["diff_prop"] = res["prop_b"] - res["prop_a"] if n else math.nan
    if disc == 0:
        res.update(p=1.0 if n else math.nan, rm_ic_inf=math.nan, rm_ic_sup=math.nan)
        return res
    t = stats.binomtest(n01, disc, 0.5, alternative="two-sided")
    ci = t.proportion_ci(confidence_level=nivel, method="exact")
    res["p"] = float(t.pvalue)
    res["rm_ic_inf"] = ci.low / (1 - ci.low) if ci.low < 1 else math.inf
    res["rm_ic_sup"] = ci.high / (1 - ci.high) if ci.high < 1 else math.inf
    return res


def dentro_intervalo(prediccion: float, observado: float, q_inf: float, q_sup: float) -> bool:
    """¿Lo observado cae en el intervalo de la predicción? Los cuantiles son de residuos definidos como observado − predicho,
    así que los límites son predicho + q_inf y predicho + q_sup. Restarlos los cruza y solo da igual si son simétricos (#855)."""
    if not q_inf <= q_sup:
        raise ValueError("q_inf no puede ser mayor que q_sup")
    return bool(prediccion + q_inf <= observado <= prediccion + q_sup)


def cuantiles_conformes(residuos, *, nivel: float = 0.90, pesos=None) -> tuple[float, float] | None:
    """Límites (q_inf, q_sup) de un intervalo conforme de dos colas a partir de residuos observado − predicho.

    Deja (1 − nivel)/2 en cada cola y cuenta la observación nueva con peso 1, así que corrige por el tamaño de muestra: con 19
    residuos y nivel 0,90 usa el mínimo y el máximo. Si no alcanzan devuelve None: el límite sería infinito, no un número.
    `pesos` (≥ 0) permite dar menos peso a residuos de otra población, p. ej. otras regiones (#1566). Su escala importa: son
    absolutos frente al peso 1 de la observación nueva, así que un residuo plenamente comparable lleva peso 1. Subirlos todos
    aparenta más datos de los que hay, y con pesos arbitrarios no hay garantía de cobertura."""
    if not 0.0 < nivel < 1.0:
        raise ValueError("nivel debe estar entre 0 y 1")
    r = _a_float(residuos)
    w = np.ones(len(r)) if pesos is None else _a_float(pesos)
    if r.ndim != 1 or w.shape != r.shape or np.isnan(r).any() or np.isnan(w).any() or (w < 0).any():
        raise ValueError("residuos y pesos deben ser vectores iguales, sin faltantes y con pesos no negativos")
    r, w = r[w > 0], w[w > 0]
    if len(r) == 0:
        return None
    orden = np.argsort(r, kind="stable")
    r, w = r[orden], w[orden]
    meta = (1 + nivel) / 2 * (w.sum() + 1) - 1e-9
    if w.sum() < meta:
        return None
    sup = r[np.searchsorted(np.cumsum(w), meta)] if np.cumsum(w)[-1] >= meta else r[-1]
    inf = r[::-1][np.searchsorted(np.cumsum(w[::-1]), meta)] if np.cumsum(w[::-1])[-1] >= meta else r[0]
    return float(inf), float(sup)


def rango_biserial(x, y) -> float:
    """Correlación biserial de rangos de dos muestras independientes: P(x > y) − P(x < y), entre −1 y 1.

    Positiva = x tiende a ser MAYOR que y, la misma dirección de `mannwhitneyu(x, y, alternative="greater")`. SciPy
    devuelve la U de x, así que r = 2U/(n_x·n_y) − 1; escribirla como 1 − 2U/(n_x·n_y) invierte el signo (#880)."""
    x, y = _validos(x), _validos(y)
    if len(x) == 0 or len(y) == 0:
        return math.nan
    return float(2 * stats.mannwhitneyu(x, y).statistic / (len(x) * len(y)) - 1)


def holm(pvalores, *, m: int | None = None) -> list:
    """Corrección de Holm-Bonferroni. Una hipótesis sin p (None o NaN) se devuelve como None, pero sigue contando en la
    familia (#988): quitarla volvería más fácil declarar significativas a las demás. `m` fija otro tamaño de familia
    (el preregistrado), nunca menor que las hipótesis recibidas: para dejar una fuera de la familia, no se pasa (#805)."""
    p = list(pvalores)
    idx = [i for i, x in enumerate(p) if x is not None and not (isinstance(x, float) and math.isnan(x))]
    if any(not 0.0 <= p[i] <= 1.0 for i in idx):                                                             # #872
        raise ValueError("los p-valores deben estar entre 0 y 1")
    m = len(p) if m is None else m
    if isinstance(m, bool) or m != int(m) or m < len(p):
        raise ValueError(f"la familia (m = {m}) debe ser un entero no menor que las hipótesis recibidas ({len(p)})")
    ajustados = [None] * len(p)
    orden = sorted(idx, key=lambda i: p[i])
    maximo = 0.0
    for rango, i in enumerate(orden):
        maximo = max(maximo, (m - rango) * p[i])
        ajustados[i] = min(1.0, maximo)
    return ajustados
