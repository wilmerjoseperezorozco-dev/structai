"""¿La humedad previa del suelo baja las falsas alarmas de la lluvia de 5 días para movimientos en masa? (Andina y Pacífica)

Preregistro: docs/investigacion/PREREGISTRO_HUMEDAD_DESLIZAMIENTOS_2026-12.md
Uso: humedad_deslizamientos.py explorar LLUVIA_1998_2018.json UNGRD.parquet
     humedad_deslizamientos.py comprobar LLUVIA_1998_2018.json UNGRD.parquet DI_export_col.zip
`explorar` usa solo la UNGRD 2019-2024, ya abierta. Los eventos de DesInventar 1998-2017 solo se cruzan con la lluvia en `comprobar`.
Señal estadística sobre reportes por municipio: no es un sistema de alerta temprana ni dice que un lugar sea seguro.
"""
from __future__ import annotations

import json
import re
import sys
import zipfile
from datetime import date
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
REGION = {**dict.fromkeys("05 11 15 17 25 41 54 63 66 68 73".split(), "Andina"), **dict.fromkeys("19 27 52 76".split(), "Pacifica")}
CAPACIDAD, VENTANA, EXCLUSION, SENSIBILIDAD = 100.0, 5, 7, 0.80
ETP_0, ETP_Z = 3.992, -0.000415                       # mm/día y mm/día por metro de altitud: 346 cuencas de CAMELS-COL, R² = 0,61
CLASES, REPLICAS, SEMILLA = 2000, 5000, 20261229
MODELOS = {"lluvia": ("L5",), "humedad": ("L5", "S"), "previa15": ("L5", "A15"), "previa30": ("L5", "A30")}
_FICHA = re.compile(rb"<TR><serial>[^<]*</serial>\s*<level0>(\d*)</level0>\s*<level1>(\d*)</level1>.*?<evento>([^<]*)</evento>"
                    rb".*?<fechano>(\d*)</fechano>\s*<fechames>(\d*)</fechames>\s*<fechadia>(\d*)</fechadia>", re.S)


def acumulada(P, dias):
    """Lluvia de los `dias` que terminan en cada día; NaN mientras la ventana está incompleta."""
    c = np.cumsum(np.pad(P.astype(float), ((0, 0), (1, 0))), axis=1)
    out = np.full(P.shape, np.nan)
    out[:, dias - 1:] = c[:, dias:] - c[:, :-dias]
    return out


def atrasar(x, k):
    out = np.full(x.shape, np.nan)
    out[:, k:] = x[:, :-k]
    return out


def humedad(P, etp, capacidad=CAPACIDAD):
    """Agua guardada al final del día, como fracción de la capacidad. El suelo pierde etp·(humedad relativa) y lo que rebosa se va."""
    S, H = np.full(len(P), capacidad / 2), np.empty(P.shape)
    for t in range(P.shape[1]):
        S = S + P[:, t]
        S = np.minimum(S - np.minimum(etp * np.minimum(S / capacidad, 1.0), S), capacidad)
        H[:, t] = S / capacidad
    return H


def variables(P, etp):
    """L5 llega hasta el día del reporte; S, A15 y A30 terminan justo antes de esos 5 días, sin traslaparse."""
    return {"L5": np.log1p(acumulada(P, VENTANA)), "S": atrasar(humedad(P, etp), VENTANA),
            "A15": np.log1p(atrasar(acumulada(P, 15), VENTANA)), "A30": np.log1p(atrasar(acumulada(P, 30), VENTANA))}


def lejos_de_eventos(ev, dias=EXCLUSION):
    """Días sin ningún evento del mismo municipio a `dias` días o menos."""
    c = np.cumsum(np.pad(ev, ((0, 0), (1, 0))), axis=1)
    i, n = np.arange(ev.shape[1]), ev.shape[1]
    return c[:, np.minimum(i + dias + 1, n)] == c[:, np.maximum(i - dias, 0)]


def ajustar(M, y):
    """Logística con el mismo peso total para días con y sin evento. La primera columna de M es la constante."""
    w = np.where(y > 0, 0.5 / y.sum(), 0.5 / (1 - y).sum()) * len(y)
    b = np.zeros(M.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-M @ b))
        d = np.linalg.solve((M * (w * p * (1 - p))[:, None]).T @ M + 1e-9 * np.eye(len(b)), M.T @ (w * (y - p)))
        b += d
        if abs(d).max() < 1e-9:
            return b
    raise RuntimeError("la logística no convergió")


def histogramas(valor, evento, grupo, n_grupos):
    """Conteos por grupo y clase de rango: (eventos, sin evento). Las clases son cuantiles comunes, así que solo importa el orden."""
    cortes = np.unique(np.quantile(valor, np.linspace(0, 1, CLASES + 1)[1:-1]))
    k = np.searchsorted(cortes, valor, side="right") + grupo * CLASES
    f = lambda s: np.bincount(k[s], minlength=n_grupos * CLASES).reshape(n_grupos, CLASES).astype(float)
    return f(evento), f(~evento)


def falsas_alarmas(hp, hn, sensibilidad=SENSIBILIDAD):
    """Fracción de días sin evento por encima del umbral que detecta esa fracción de eventos. Interpola dentro de la clase."""
    hp, hn = np.atleast_2d(hp), np.atleast_2d(hn)
    cp, cn = (np.cumsum(h[:, ::-1], 1) / h.sum(1, keepdims=True) for h in (hp, hn))
    j = np.argmax(cp >= sensibilidad - 1e-12, axis=1)
    r = np.arange(len(j))
    a0, b0 = np.where(j > 0, cp[r, j - 1], 0.0), np.where(j > 0, cn[r, j - 1], 0.0)
    return b0 + (cn[r, j] - b0) * (sensibilidad - a0) / (cp[r, j] - a0)


def remuestreo(H, base, candidato, replicas=REPLICAS, semilla=SEMILLA):
    """Réplicas de FA(base) − FA(candidato) al volver a sortear departamentos completos. Positivo: el candidato da menos falsas alarmas."""
    n = len(H[base][0])
    W = np.random.default_rng(semilla).multinomial(n, np.full(n, 1 / n), size=replicas).astype(float)
    return falsas_alarmas(W @ H[base][0], W @ H[base][1]) - falsas_alarmas(W @ H[candidato][0], W @ H[candidato][1])


def emparejados(ev, libre, anio, mes_dia):
    """Cada evento con los días de la misma fecha en los demás años del mismo municipio. Devuelve (estrato, fila, columna, es_evento)."""
    por_fecha = {}
    for t, md in enumerate(mes_dia):
        por_fecha.setdefault(md, []).append(t)
    out, e = [], 0
    for m, t in zip(*np.nonzero(ev)):
        controles = [u for u in por_fecha[mes_dia[t]] if anio[u] != anio[t] and libre[m, u]]
        if controles:
            out.append((e, m, t, 1))
            out += [(e, m, u, 0) for u in controles]
            e += 1
    return np.array(out, int).reshape(-1, 4)


def logistica_condicional(X, estrato, y):
    """Coeficientes comparando solo dentro de cada estrato (un evento por estrato)."""
    n, b = estrato.max() + 1, np.zeros(X.shape[1])
    suma = lambda v: np.bincount(estrato, v, n)
    for _ in range(50):
        r = np.exp(np.clip(X @ b, -500, 500))
        p = r / suma(r)[estrato]
        media = np.stack([suma(p * X[:, j]) for j in range(X.shape[1])], 1)
        Z = X - media[estrato]
        d = np.linalg.solve((Z * p[:, None]).T @ Z + 1e-9 * np.eye(len(b)), Z[y > 0].sum(0))
        b += d
        if abs(d).max() < 1e-9:
            return b
    raise RuntimeError("la logística condicional no convergió")


# ------------------------------------------------------------------ datos
def cargar_lluvia(ruta_1998):
    a, b = (json.loads(Path(r).read_text(encoding="utf-8")) for r in (ruta_1998, AQUI / "chirps_diario_colombia.json"))
    cod = sorted(c for c in set(a["municipios"]) & set(b["municipios"]) if c[:2] in REGION)
    P = np.array([a["municipios"][c] + b["municipios"][c] for c in cod], float)
    dias = [date.fromisoformat(d) for d in a["dias"] + b["dias"]]
    if not np.isfinite(P).all() or dias[-1].toordinal() - dias[0].toordinal() + 1 != len(dias):
        raise ValueError("la serie de lluvia tiene huecos")
    alt = {m["codigo"]: m.get("elev_media_m") for m in json.loads((AQUI / "dem_poligonos_colombia.json").read_text(encoding="utf-8"))["municipios"]}
    con = np.array([alt.get(c) is not None for c in cod])
    z = np.array([alt[c] for c, s in zip(cod, con) if s], float)
    return [c for c, s in zip(cod, con) if s], dias, P[con], np.maximum(ETP_0 + ETP_Z * z, 0.5)


def matriz(pares, cod, dias):
    i, t0, ev = {c: k for k, c in enumerate(cod)}, dias[0].toordinal(), np.zeros((len(cod), len(dias)), bool)
    for c, f in pares:
        t = f.toordinal() - t0
        if c in i and 0 <= t < len(dias):
            ev[i[c], t] = True
    return ev


def eventos_ungrd(ruta):
    import polars as pl
    t = pl.read_parquet(ruta).filter(pl.col("evento").str.to_uppercase().str.contains("MOVIMIENTO"))
    return {(str(c).zfill(5), date.fromisoformat(str(f)[:10])) for c, f in zip(t["codigo_municipio"], t["fecha"]) if f}


def leer_desinventar(trozos):
    """Pares (municipio, fecha) de «Deslizamiento» 1998-2017 en la Andina y la Pacífica, a partir de trozos del XML."""
    out, buf = set(), b""
    for ch in trozos:
        buf += ch
        k = buf.rfind(b"</TR>")
        if k < 0:
            continue
        parte, buf = buf[:k + 5], buf[k + 5:]
        for m in _FICHA.finditer(parte):
            l0, l1, ev, a, me, d = (x.decode("latin-1") for x in m.groups())
            if ev.lower().startswith("deslizamiento") and l0.zfill(2) in REGION and a and me and d and 1998 <= int(a) <= 2017:
                try:
                    out.add((l1.zfill(5), date(int(a), int(me), int(d))))
                except ValueError:                    # mes o día en cero: fecha desconocida
                    continue
    return out


def eventos_desinventar(ruta_zip):
    with zipfile.ZipFile(ruta_zip) as z, z.open("DI_export_col.xml") as f:
        return leer_desinventar(iter(lambda: f.read(16_000_000), b""))


# ------------------------------------------------------------------ análisis
def tomar(V, nombres, sel):
    return np.column_stack([np.ones(int(sel.sum()))] + [V[v][sel] for v in nombres])


def congelar(V, ev, sel):
    """Coeficientes de cada modelo con los días de `sel` (eventos y días lejos de eventos)."""
    y = ev[sel].astype(float)
    return {m: ajustar(tomar(V, v, sel), y) for m, v in MODELOS.items()}


def evaluar(V, ev, sel, coef, grupo, n_grupos):
    g = np.broadcast_to(grupo[:, None], ev.shape)[sel]
    return {m: histogramas(tomar(V, v, sel) @ coef[m], ev[sel], g, n_grupos) for m, v in MODELOS.items()}


def resumen(H, filas=slice(None)):
    H = {m: (a[filas], b[filas]) for m, (a, b) in H.items()}
    out = {"eventos": int(H["lluvia"][0].sum()), "falsas_alarmas": {m: float(falsas_alarmas(a.sum(0), b.sum(0))[0]) for m, (a, b) in H.items()}}
    for nombre, base, cand in (("lluvia_menos_humedad", "lluvia", "humedad"), ("previa15_menos_humedad", "previa15", "humedad"),
                               ("previa30_menos_humedad", "previa30", "humedad"), ("lluvia_menos_previa15", "lluvia", "previa15")):
        r = remuestreo(H, base, cand)
        out[nombre] = {"valor": out["falsas_alarmas"][base] - out["falsas_alarmas"][cand], "ic95": np.percentile(r, [2.5, 97.5]).tolist(),
                       "p": float((1 + (r <= 0).sum()) / (1 + len(r)))}
    return out


def efecto_emparejado(V, ev, libre, dias, sel_dias, dep, replicas=1000):
    """Razón de probabilidades por cada 10 puntos más de humedad, a igual lluvia de 5 días, mismo municipio y misma fecha."""
    libre = libre & sel_dias[None, :] & np.isfinite(V["S"])
    T = emparejados(ev & sel_dias[None, :] & np.isfinite(V["S"]), libre, [d.year for d in dias], [(d.month, d.day) for d in dias])
    X = np.column_stack([V["L5"][T[:, 1], T[:, 2]], V["S"][T[:, 1], T[:, 2]] * 10])
    b = logistica_condicional(X, T[:, 0], T[:, 3])
    g, grupos = dep[T[:, 1]], np.unique(dep[T[:, 1]])
    partes = [np.nonzero(g == k)[0] for k in grupos]
    rng, r = np.random.default_rng(SEMILLA), []
    for _ in range(replicas):
        s = rng.integers(0, len(grupos), len(grupos))
        i = np.concatenate([partes[k] for k in s])
        e = np.concatenate([T[partes[k], 0] + j * (T[:, 0].max() + 1) for j, k in enumerate(s)])
        r.append(logistica_condicional(X[i], np.unique(e, return_inverse=True)[1], T[i, 3])[1])
    return {"eventos": int(T[:, 3].sum()), "razon": float(np.exp(b[1])), "ic95": np.exp(np.percentile(r, [2.5, 97.5])).tolist(),
            "p": float((1 + (np.array(r) <= 0).sum()) / (1 + len(r)))}


def preparar(ruta_1998, ruta_ungrd):
    cod, dias, P, etp = cargar_lluvia(ruta_1998)
    ev = matriz(eventos_ungrd(ruta_ungrd), cod, dias)
    dep = np.array([c[:2] for c in cod])
    return cod, dias, P, etp, ev, dep


def explorar(ruta_1998, ruta_ungrd):
    cod, dias, P, etp, ev, dep = preparar(ruta_1998, ruta_ungrd)
    anio, (nombres, g) = np.array([d.year for d in dias]), np.unique(dep, return_inverse=True)
    V, libre = variables(P, etp), lejos_de_eventos(ev)
    con = (ev | libre) & np.isfinite(V["A30"])
    cal, prueba = con & (anio >= 2019) & (anio <= 2022), con & (anio >= 2023)
    H = evaluar(V, ev, prueba, congelar(V, ev, cal), g, len(nombres))
    out = {"municipios": len(cod), "prueba_2023_2024": resumen(H)}
    for r in ("Andina", "Pacifica"):
        out[r] = resumen(H, np.array([REGION[d] == r for d in nombres]))
    out["emparejado_2019_2024"] = efecto_emparejado(V, ev, libre, dias, anio >= 2019, dep, 300)
    # Placebo: humedad de la misma fecha, un año antes. Conserva municipio y estación, y borra el estado real del suelo.
    F = {**V, "S": atrasar(V["S"], 365)}
    out["placebo_humedad_de_otro_ano"] = resumen(evaluar(F, ev, prueba, congelar(F, ev, cal), g, len(nombres)))
    out["placebo_emparejado"] = efecto_emparejado(F, ev, libre, dias, anio >= 2019, dep, 300)
    todo = con & (anio >= 2019)
    coef = congelar(V, ev, todo)
    H = evaluar(V, ev, todo, coef, g, len(nombres))
    out["todo_2019_2024_dentro_de_muestra"], out["potencia"] = resumen(H), potencia(H)
    out["coeficientes_congelados_2019_2024"] = {m: b.tolist() for m, b in coef.items()}
    return out


def potencia(H, efectos=(0.01, 0.02, 0.03, 0.04), z=2.5):
    """Probabilidad de confirmar cada efecto verdadero si la dispersión entre departamentos se repite. z = 2,5 es el peor caso de Holm con 4 hipótesis."""
    out, r = {}, np.random.default_rng(SEMILLA).normal(size=20000)
    for base, cand in (("lluvia", "humedad"), ("previa15", "humedad"), ("lluvia", "previa15")):
        s = remuestreo(H, base, cand).std()
        out[f"{base}_menos_{cand}"] = {"error_estandar": float(s), **{str(e): float((e / s + r > z).mean()) for e in efectos}}
    return out


def holm(p, alfa=0.025):
    """{nombre: se confirma} con p de una cola; al primer fallo se detiene."""
    out, sigue = {}, True
    for i, k in enumerate(sorted(p, key=p.get)):
        sigue = sigue and p[k] < alfa / (len(p) - i)
        out[k] = sigue
    return out


def comprobar(ruta_1998, ruta_ungrd, ruta_zip):
    cod, dias, P, etp, ev, dep = preparar(ruta_1998, ruta_ungrd)
    anio, (nombres, g) = np.array([d.year for d in dias]), np.unique(dep, return_inverse=True)
    V = variables(P, etp)
    coef = congelar(V, ev, (ev | lejos_de_eventos(ev)) & np.isfinite(V["A30"]) & (anio >= 2019))
    nuevo = matriz(eventos_desinventar(ruta_zip), cod, dias)
    libre, rango = lejos_de_eventos(nuevo), (anio >= 2000) & (anio <= 2017)
    H = evaluar(V, nuevo, (nuevo | libre) & rango, coef, g, len(nombres))
    out = {"principal": resumen(H), "emparejado": efecto_emparejado(V, nuevo, libre, dias, rango, dep)}
    a = out["principal"]
    out["hipotesis_confirmadas"] = holm({"H1": out["emparejado"]["p"], "H2": a["lluvia_menos_humedad"]["p"], "H3": a["lluvia_menos_previa15"]["p"],
                                         "H4": a["previa15_menos_humedad"]["p"]})
    for r in ("Andina", "Pacifica"):
        out[r] = resumen(H, np.array([REGION[d] == r for d in nombres]))
    F = {**V, "S": atrasar(V["S"], 365)}
    out["placebo_emparejado"] = efecto_emparejado(F, nuevo, libre, dias, rango, dep)
    dia = np.array([d.day for d in dias])
    out["sin_dias_1_y_15"] = resumen(evaluar(V, nuevo, (nuevo | libre) & rango & ~np.isin(dia, (1, 15)), coef, g, len(nombres)))
    out["sin_2010_2011"] = resumen(evaluar(V, nuevo, (nuevo | libre) & rango & ~np.isin(anio, (2010, 2011)), coef, g, len(nombres)))
    for c in (50.0, 200.0):
        W = {**V, "S": atrasar(humedad(P, etp, c), VENTANA)}
        k = congelar(W, ev, (ev | lejos_de_eventos(ev)) & np.isfinite(V["A30"]) & (anio >= 2019))
        out[f"capacidad_{c:.0f}_mm"] = resumen(evaluar(W, nuevo, (nuevo | libre) & rango, k, g, len(nombres)))
    return out


def main() -> None:
    modo, *rutas = sys.argv[1:]
    res = {"explorar": explorar, "comprobar": comprobar}[modo](*rutas)
    (AQUI / f"humedad_deslizamientos_{modo}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
