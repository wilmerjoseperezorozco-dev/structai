"""SM1–SM6 (#1525): ritmo mundial de sismos, placas, El Niño y qué se puede anticipar.

Uso: python scripts/investigacion/ritmo_sismico.py CARPETA_DE_DATOS SALIDA.json
Descarga a la carpeta (fuera del repositorio) lo que falte. Criterios: docs/investigacion/PREREGISTRO_RITMO_SISMICO_2026-12.md
"""
from __future__ import annotations

import csv
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy import sparse, stats
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "packages" / "contrato-motor"))
from contrato_motor.ritmo_sismico import fraccion_capturada, rango_normal_anual  # noqa: E402

FIN = datetime(2026, 12, 24, 12, tzinfo=timezone.utc)
R_T, DIA = 6371.0, 86400.0
USGS = "https://earthquake.usgs.gov/fdsnws/event/1/query?format=csv&orderby=time-asc&eventtype=earthquake&minmagnitude=5.5&starttime={}&endtime={}"
ONI = "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt"
PLACAS = ("https://services.arcgis.com/jIL9msH9OI208GCb/arcgis/rest/services/Tectonic_Plates_and_Boundaries/FeatureServer/0/query"
          "?where=1%3D1&outFields=*&outSR=4326&f=geojson&resultOffset={}")
TRIM = ["DJF", "JFM", "FMA", "MAM", "AMJ", "MJJ", "JJA", "JAS", "ASO", "SON", "OND", "NDJ"]


def bajar(url: str, destino: Path) -> str:
    if not destino.exists():
        with urllib.request.urlopen(url, timeout=60) as r:
            destino.write_bytes(r.read())
    return destino.read_text(encoding="utf-8")


def xyz(lat, lon):
    la, lo = np.radians(lat), np.radians(lon)
    return R_T * np.c_[np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)]


def cuerda(km):
    return 2 * R_T * np.sin(np.asarray(km) / (2 * R_T))


def catalogo(d: Path):
    filas = []
    for a in range(1976, 2027, 3):
        fin = min(datetime(a + 3, 1, 1, tzinfo=timezone.utc), FIN)
        filas += csv.DictReader(bajar(USGS.format(f"{a}-01-01", fin.strftime("%Y-%m-%dT%H:%M:%S")), d / f"usgs_{a}.csv").splitlines())
    unicos = list({f["id"]: f for f in filas}.values())
    t = np.array([datetime.fromisoformat(f["time"].replace("Z", "+00:00")).timestamp() for f in unicos])
    lat, lon, mag, prof = (np.array([float(f[k] or "nan") for f in unicos]) for k in ("latitude", "longitude", "mag", "depth"))
    o = np.argsort(t, kind="stable")
    return t[o], lat[o], lon[o], mag[o], prof[o], [unicos[i]["place"] for i in o]


def sin_replicas(t, p, m):
    """Gardner y Knopoff (1974): de mayor a menor, cada sismo retira los menores que caen después en su ventana."""
    viva = np.ones(len(t), bool)
    for i in np.lexsort((t, -m)):
        if not viva[i]:
            continue
        dias = 10 ** (0.032 * m[i] + 2.7389) if m[i] >= 6.5 else 10 ** (0.5409 * m[i] - 0.547)
        a, b = np.searchsorted(t, t[i], "right"), np.searchsorted(t, t[i] + dias * DIA, "right")
        cerca = np.linalg.norm(p[a:b] - p[i], axis=1) <= cuerda(10 ** (0.1238 * m[i] + 0.983))
        viva[a:b][cerca & (m[a:b] <= m[i])] = False
    return viva


def anio_de(t):
    return np.array([datetime.fromtimestamp(x, timezone.utc).year for x in t])


def main(carpeta: str, salida: str) -> None:
    d = Path(carpeta)
    d.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(1525)
    t, lat, lon, mag, prof, lugar = catalogo(d)
    p, anio = xyz(lat, lon), anio_de(t)
    ok = sin_replicas(t, p, mag)
    R: dict = {"eventos": len(t), "sin_replicas": int(ok.sum()), "corte": FIN.isoformat()}

    # SM1
    exp = (FIN - datetime(2026, 1, 1, tzinfo=timezone.utc)).total_seconds() / DIA / 365
    R["SM1"] = {"exposicion": exp}
    for u in (5.5, 6.0, 6.5, 7.0, 7.5):
        h = np.array([np.sum((anio == a) & (mag >= u)) for a in range(1976, 2026)])
        bajo, alto = rango_normal_anual(h.tolist(), exp)
        n = int(np.sum((anio == 2026) & (mag >= u)))
        R["SM1"][str(u)] = {"2026": n, "media": float(h.mean() * exp), "p2.5": bajo, "p97.5": alto, "min": int(h.min()), "max": int(h.max()),
                            "anios_con_mas": int((h * exp > n).sum()), "max_anios": [int(1976 + i) for i in np.argsort(-h)[:3]]}
    mo = 10 ** (1.5 * mag + 9.1)
    e = {a: float(mo[anio == a].sum()) for a in range(1976, 2027)}
    R["momento_2026_puesto"] = 1 + sum(v > e[2026] for a, v in e.items() if a < 2026)
    fin = FIN.timestamp()
    v30 = np.array([np.sum((t > f - 30 * DIA) & (t <= f) & (mag >= 5.5)) for f in np.arange(t[0] + 30 * DIA, fin - 30 * DIA, 30 * DIA)])
    u30 = int(np.sum(t > fin - 30 * DIA))
    R["ultimos_30_dias"] = {"n": u30, "mediana": float(np.median(v30)), "percentil": float((v30 < u30).mean())}
    R["fuertes_2026"] = [[datetime.fromtimestamp(t[i], timezone.utc).strftime("%Y-%m-%d"), float(mag[i]), float(prof[i]), lugar[i]] for i in np.where((anio == 2026) & (mag >= 7))[0]]

    # SM2
    s = t[ok & (mag >= 7) & (anio < 2026)] / DIA
    w = np.diff(s)
    ks = lambda x: stats.kstest(x / x.mean(), "expon").statistic  # noqa: E731
    k0 = ks(w)
    nulo = np.array([ks(rng.exponential(size=len(w))) for _ in range(5000)])
    hs = np.bincount(anio[ok & (mag >= 7) & (anio < 2026)] - 1976, minlength=50)
    R["SM2"] = {"n": len(s), "espera_media_dias": float(w.mean()), "espera_mediana_dias": float(np.median(w)), "espera_max_dias": float(w.max()), "ks": float(k0),
                "p": float((1 + (nulo >= k0).sum()) / 5001), "varianza_sobre_media_anual": float(hs.var(ddof=1) / hs.mean())}

    # Malla casi de igual área
    celdas = []
    for la in np.arange(-89.55, 90, .9):
        n_lon = max(1, round(400 * np.cos(np.radians(la))))
        celdas += [(la, (j + .5) * 360 / n_lon - 180) for j in range(n_lon)]
    c = xyz(*np.array(celdas).T)
    N = len(c)

    # SM3
    feats, k = [], 0
    while True:
        g = json.loads(bajar(PLACAS.format(k), d / f"placas_{k}.json"))["features"]
        feats += g
        if len(g) < 1000:
            break
        k += len(g)
    pts = []
    for f in feats:
        lin = f["geometry"]["coordinates"]
        for ln in (lin if f["geometry"]["type"] == "MultiLineString" else [lin]):
            q = xyz(*np.array(ln, float)[:, :2].T[::-1])
            for a, b in zip(q[:-1], q[1:]):
                x = a + (b - a) * np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / 10) + 1))[:, None]
                pts.append(x * R_T / np.linalg.norm(x, axis=1)[:, None])
    borde = cKDTree(np.vstack(pts))
    dc, ds = borde.query(c)[0], borde.query(p)[0]
    y26 = anio == 2026
    f_s, f_t = float((ds[y26] <= cuerda(200)).mean()), float((dc <= cuerda(200)).mean())
    R["SM3"] = {"tramos": len(feats), "n": int(y26.sum()), "fraccion_sismos": f_s, "fraccion_tierra": f_t, "razon": f_s / f_t,
                "historico": float((ds[~y26] <= cuerda(200)).mean()), "lejos_2026": [[float(mag[i]), lugar[i]] for i in np.where(y26 & (ds > cuerda(500)))[0]][:12]}

    # SM5
    arbol = cKDTree(c)
    fi, co, va = [], [], []
    for i, v in enumerate(arbol.query_ball_point(p, cuerda(300))):
        g = np.exp(-.5 * (np.linalg.norm(c[v] - p[i], axis=1) / 75) ** 2)
        fi += v; co += [i] * len(v); va += list(g / g.sum())  # noqa: E702
    K = sparse.csc_matrix((va, (fi, co)), shape=(N, len(t)))
    propia = arbol.query(p)[1]
    top, res = int(.10 * N), {}
    franja = np.zeros(N, bool); franja[np.argsort(dc)[:top]] = True  # noqa: E702
    for a in range(2006, 2027):
        den = np.asarray(K[:, anio < a].sum(axis=1)).ravel()
        den = .99 * den / den.sum() + .01 / N
        q = (anio == a) & (mag >= 6)
        res[a] = [int(q.sum()), fraccion_capturada(den.tolist(), propia[q].tolist(), .10), float(franja[propia[q]].mean())]
    R["SM5"] = {"2026": res[2026], "2006-2025": {"mapa_media": float(np.mean([res[a][1] for a in range(2006, 2026)])), "mapa_min": min(res[a][1] for a in range(2006, 2026)),
                "placas_media": float(np.mean([res[a][2] for a in range(2006, 2026)])), "gana_mapa": sum(res[a][1] > res[a][2] for a in range(2006, 2026))}, "por_anio": res}

    z = np.zeros(N, bool); z[np.argsort(-den)[:top]] = True  # noqa: E702
    np.savez(d / "figura.npz", celdas=np.array(celdas), zona=z, lat=lat[y26], lon=lon[y26], mag=mag[y26], anuales=np.bincount(anio[mag >= 7] - 1976, minlength=51))

    # SM4
    oni = {}
    for ln in bajar(ONI, d / "oni.txt").splitlines()[1:]:
        x = ln.split()
        oni[int(x[1]) * 12 + TRIM.index(x[0])] = float(x[3])
    mes = np.array([(q := datetime.fromtimestamp(x, timezone.utc)).year * 12 + q.month - 1 for x in t])
    meses = np.arange(1976 * 12, max(oni) + 1)
    y = np.array([np.sum(ok & (mes == m)) for m in meses]) / np.array([(datetime((m + 1) // 12, (m + 1) % 12 + 1, 1) - datetime(m // 12, m % 12 + 1, 1)).days for m in meses])
    o = np.array([oni[m] for m in meses])
    dif = lambda oo, yy=y: float(np.log(yy[oo >= .5].mean() / yy[np.abs(oo) < .5].mean()))  # noqa: E731
    d0, nu = dif(o), np.array([dif(np.roll(o, j)) for j in range(1, len(o))])
    R["SM4"] = {"meses": len(o), "meses_nino": int((o >= .5).sum()), "oni_ultimo": float(o[-1]), "cambio_pct": 100 * (np.exp(d0) - 1), "p": float((1 + (np.abs(nu) >= abs(d0)).sum()) / len(o)),
                "minimo_detectable_pct": 100 * (np.exp(2.8 * nu.std()) - 1),
                "rezagos_pct": {j: round(100 * (np.exp(dif(o[:-j], y[j:])) - 1), 1) for j in range(1, 13)}, "nino_fuerte_pct": 100 * (y[o >= 1.5].mean() / y[np.abs(o) < .5].mean() - 1), "meses_nino_fuerte": int((o >= 1.5).sum())}

    # SM6
    def lejos(sel):
        a_, b_ = [], []
        for i in np.where((mag >= 7.5) & (anio < 2026) & (t > t[0] + 30 * DIA))[0]:
            far = (np.linalg.norm(p - p[i], axis=1) > cuerda(1500)) & sel
            a_.append(np.sum(far & (t > t[i]) & (t <= t[i] + 3 * DIA)))
            b_.append(np.sum(far & (t < t[i]) & (t >= t[i] - 30 * DIA)) / 10)
        x = np.array(a_) - np.array(b_)
        nul = (rng.choice([-1, 1], (10000, len(x))) * x).mean(axis=1)
        bo = rng.integers(0, len(x), (5000, len(x)))
        ra = np.array(a_)[bo].sum(1) / np.array(b_)[bo].sum(1)
        return {"n": len(x), "razon": float(sum(a_) / sum(b_)), "ic95": [float(v) for v in np.percentile(ra, [2.5, 97.5])], "p": float((1 + (np.abs(nul) >= abs(x.mean())).sum()) / 10001)}
    R["SM6"] = lejos(np.ones(len(t), bool))
    R["SM6"]["sin_replicas_sensibilidad"] = lejos(ok)

    ps = sorted((R[k]["p"], k) for k in ("SM2", "SM4", "SM6"))
    m = 0.0
    for i, (v, k) in enumerate(ps):
        m = max(m, min(1.0, v * (3 - i)))
        R[k]["p_holm"] = m

    # Exploratorio: alrededor de Colombia
    q = (lat > -5) & (lat < 14) & (lon > -83) & (lon < -66)
    por_anio = np.bincount(anio[q & (mag >= 7)] - 1976, minlength=51)
    R["region_colombia"] = {"m7_2026": int(por_anio[50]), "m7_media": float(por_anio[:50].mean()), "m7_max_1976_2025": int(por_anio[:50].max()), "2026": int((q & y26).sum()), "media_anual": float((q & ~y26).sum() / 50), "lista": [[datetime.fromtimestamp(t[i], timezone.utc).strftime("%Y-%m-%d"), float(mag[i]), float(prof[i]), lugar[i]] for i in np.where(q & y26)[0]]}
    Path(salida).write_text(json.dumps(R, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:3])
