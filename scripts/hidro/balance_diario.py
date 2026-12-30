"""Balance diario de humedad del suelo por cuenca: déficit antes de cada aguacero, crecientes y caudales mínimos (CAMELS-COL).

Preregistro: docs/investigacion/PREREGISTRO_BALANCE_HIDRICO_2026-12.md
Las cuencas se parten en dos por bloques de 2°: en la mitad de búsqueda se puede mirar todo; el caudal de la de comprobación solo se abre con `comprobar`.
"""
from __future__ import annotations

import csv
import sys
from datetime import date
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent / "satelite")]

SEMILLA, LADO = 20261229, 2.0
CAPACIDAD, MEMORIA = 100.0, 60.0                      # mm que guarda el suelo; días que tarda en vaciarse el agua subterránea
CALENTAMIENTO, VENTANA_HUECO, MAX_HUECO = 365, 60, 3
EVENTOS_ANIO, SEPARACION, REDUCCION = 4, 7, 0.9
ORIGEN = date(1981, 1, 1).toordinal()
N_DIAS = date(2022, 12, 31).toordinal() - ORIGEN + 1


def mitades(lat, lon, semilla=SEMILLA):
    """(bloque, True si la cuenca es de búsqueda). Los bloques de 2° se reparten al azar alternando por tamaño, para que las mitades queden parejas."""
    b = np.array([f"{int(np.floor(a / LADO))}_{int(np.floor(o / LADO))}" for a, o in zip(lat, lon)])
    k, n = np.unique(b, return_counts=True)
    rng = np.random.default_rng(semilla)
    orden = np.lexsort((rng.random(len(k)), -n))
    busca = set()
    for i in range(0, len(k), 2):
        busca.add(k[orden[i:i + 2]][int(rng.integers(0, len(orden[i:i + 2])))])
    return b, np.array([x in busca for x in b])


def leer_serie(ruta, con_caudal):
    """Matriz (5 × días): lluvia, evapotranspiración potencial, Tmín, Tmáx y caudal; NaN donde falta la fila. Sin permiso, el caudal queda en NaN."""
    M = np.full((5, N_DIAS), np.nan)
    for linea in Path(ruta).read_text(encoding="utf-8", errors="replace").splitlines()[1:]:
        c = linea.split("\t")
        if len(c) < 6:
            continue
        d, m, a = map(int, c[0].split("/"))
        i = date(a, m, d).toordinal() - ORIGEN
        if 0 <= i < N_DIAS:
            M[:4, i] = [float(x) for x in c[1:5]]
            if con_caudal:
                M[4, i] = float(c[5])
    return M


DIA_ANIO = np.array([date.fromordinal(ORIGEN + i).timetuple().tm_yday for i in range(N_DIAS)])
MES = np.array([date.fromordinal(ORIGEN + i).month for i in range(N_DIAS)])
ANIO = np.array([date.fromordinal(ORIGEN + i).year for i in range(N_DIAS)])


def rellenar(x):
    """Días sin fila: el promedio del mes en esa cuenca. x: cuenca × día."""
    y = x.copy()
    for m in range(1, 13):
        s = MES == m
        media = np.nanmean(np.where(np.isfinite(x[:, s]), x[:, s], np.nan), axis=1, keepdims=True)
        y[:, s] = np.where(np.isfinite(x[:, s]), x[:, s], media)
    return y


def balance(P, E, capacidad=CAPACIDAD, memoria=MEMORIA):
    """(déficit al final del día en mm, caudal lento en mm/día). El suelo pierde E·(humedad relativa) y lo que rebosa alimenta el agua subterránea."""
    S, G = np.full(len(P), capacidad / 2), np.zeros(len(P))
    D, Q = np.empty(P.shape), np.empty(P.shape)
    for t in range(P.shape[1]):
        S = S + P[:, t]
        S = S - np.minimum(E[:, t] * np.minimum(S / capacidad, 1.0), S)
        sobra = np.maximum(S - capacidad, 0.0)
        S, G = S - sobra, G + sobra
        q = G / memoria
        G = G - q
        D[:, t], Q[:, t] = capacidad - S, q
    return D, Q


def dias_fiables(presente):
    """Días con a lo sumo 3 faltantes en los 60 anteriores y después del primer año de registro."""
    falta = np.cumsum(np.pad(~presente, ((0, 0), (1, 0))), axis=1)
    i = np.arange(presente.shape[1])
    n = falta[:, i + 1] - falta[:, np.maximum(i + 1 - VENTANA_HUECO, 0)]
    primero = presente.argmax(1)[:, None]
    return (n <= MAX_HUECO) & (i >= primero + CALENTAMIENTO)


def indice_previo(P):
    """Lluvia anterior con olvido: Σ 0,9^k · P de los días previos, sin incluir el propio día."""
    A = np.zeros(P.shape)
    for t in range(1, P.shape[1]):
        A[:, t] = REDUCCION * (A[:, t - 1] + P[:, t - 1])
    return A


def aguaceros(P2, fiable, n):
    """Índices de los n mayores totales de dos días, separados más de 7 días. P2[t] = P[t−1] + P[t]."""
    out, libre = [], fiable.copy()
    x = np.where(libre, P2, -1.0)
    for t in np.argsort(-x):
        if len(out) == n or x[t] <= 0:
            break
        if libre[t]:
            out.append(int(t))
            libre[max(0, t - SEPARACION):t + SEPARACION + 1] = False
    return sorted(out)


def clima_diario(x):
    """Valor esperado para la fecha: promedio por día del año suavizado a 31 días, por cuenca."""
    m = np.stack([np.nanmean(x[:, DIA_ANIO == d], axis=1) for d in range(1, 366)], 1)
    w = np.stack([np.roll(m, k, 1) for k in range(-15, 16)]).mean(0)
    return w[:, np.minimum(DIA_ANIO, 365) - 1]


def tabla_eventos(P, D, A, Q, fiable, presente):
    """Un renglón por aguacero: cuenca, lluvia de 2 días, déficit e índice previos, déficit esperado para la fecha y mayor caudal de los 4 días."""
    P2 = P + np.roll(P, 1, 1)
    P2[:, 0] = 0
    esperado = clima_diario(np.where(fiable, D, np.nan))
    filas = []
    for c in range(len(P)):
        ok = fiable[c] & np.roll(presente[c], 1) & presente[c]
        ok[-3:] = False
        ok &= np.roll(presente[c], -1) & np.roll(presente[c], -2)
        for t in aguaceros(P2[c], ok, int(round(EVENTOS_ANIO * ok.sum() / 365.25))):
            q = Q[c, t - 1:t + 3].max()
            if q > 0:
                filas.append((c, t, P2[c, t], D[c, t - 2], A[c, t - 1], esperado[c, t - 2], q))
    return np.array(filas)


def dentro_de_cuenca(x, g):
    """x menos el promedio de su cuenca."""
    n = np.maximum(np.bincount(g), 1)
    return x - (np.bincount(g, x) / n)[g]


def error_por_cuenca(X, y, g, entrena):
    """Error cuadrático medio de cada cuenca con pendientes ajustadas en otras cuencas (`entrena`: cuenca × cuenca). Cada cuenca pesa igual al ajustar."""
    X, y = np.column_stack([dentro_de_cuenca(x, g) for x in X]), dentro_de_cuenca(y, g)
    k = np.unique(g)
    n = {c: g == c for c in k}
    G = np.zeros((entrena.shape[0], X.shape[1], X.shape[1]))
    h = np.zeros((entrena.shape[0], X.shape[1]))
    for c in k:
        m = n[c]
        G[c], h[c] = X[m].T @ X[m] / m.sum(), X[m].T @ y[m] / m.sum()
    e = np.full(entrena.shape[0], np.nan)
    for c in k:
        b = np.linalg.solve(G[entrena[c]].sum(0), h[entrena[c]].sum(0))
        e[c] = ((y[n[c]] - X[n[c]] @ b) ** 2).mean()
    return e


def coeficientes(X, y, g):
    X, y = np.column_stack([dentro_de_cuenca(x, g) for x in X]), dentro_de_cuenca(y, g)
    w = 1 / np.sqrt(np.bincount(g)[g])
    return np.linalg.lstsq(X * w[:, None], y * w, rcond=None)[0]


def minimos(Q, presente):
    """(Q95, promedio de los mínimos anuales de 7 días) con los años de 330 días o más; NaN si hay menos de 10."""
    out = np.full((len(Q), 2), np.nan)
    for c in range(len(Q)):
        anios = [a for a in np.unique(ANIO) if presente[c, ANIO == a].sum() >= 330]
        if len(anios) < 10:
            continue
        q7 = np.convolve(np.where(presente[c], Q[c], np.nan), np.ones(7) / 7, "same")
        q7[[0, 1, 2, -3, -2, -1]] = np.nan                       # en los bordes no hay siete días
        out[c] = np.nanpercentile(Q[c, np.isin(ANIO, anios) & presente[c]], 5), np.mean([np.nanmin(q7[ANIO == a]) for a in anios])
    return out


def leer_atributos(carpeta):
    """{codigo: {variable: valor}} de geología, cobertura, suelos, clima, relieve y capacidad de uso. Nunca abre el 09 (firmas de caudal)."""
    out = {}
    for n in ("05", "06", "07", "08", "10", "11"):
        ruta = next(Path(carpeta).glob(f"{n}_*.csv"))
        with open(ruta, encoding="utf-8-sig", errors="replace") as f:
            for r in csv.DictReader(f, delimiter=";"):
                if (r.get("gauge_id") or "").strip():
                    c = str(int(float(r["gauge_id"]))).zfill(10)
                    for k, v in r.items():
                        if k and k != "gauge_id" and v not in (None, ""):
                            out.setdefault(c, {})[f"{n}_{k.strip().lower()}"] = float(v)
    return out


def cargar(hydromet, info, comprobar=False):
    """Coordenadas de la estación desde el catálogo, series y mitades. Sin `comprobar`, el caudal de la otra mitad queda en NaN."""
    cat = {r["codigo"]: r for r in csv.DictReader(open(info, encoding="utf-8"))}
    rutas = {p.stem.split("_")[-1].zfill(10): p for p in Path(hydromet).rglob("Hydromet_data_*.txt")}
    cod = np.array(sorted(c for c in rutas if c in cat))
    lat, lon = (np.array([float(cat[c][k]) for c in cod]) for k in ("latitud", "longitud"))
    rio = np.array([(cat[c]["corriente"] or "").strip().upper() for c in cod])
    bloque, busca = mitades(lat, lon)
    M = np.stack([leer_serie(rutas[c], comprobar or b) for c, b in zip(cod, busca)])
    return {"codigo": cod, "lat": lat, "lon": lon, "rio": rio, "bloque": bloque, "busca": busca, "presente": np.isfinite(M[:, 0]), "P": M[:, 0], "E": M[:, 1], "Q": M[:, 4]}
