"""Extrae las series de EN17, EN19, EN20, EN21 y EN22 (La Mojana). Solo extrae; el contraste está en mojana_satelite_analisis.py.

Protocolo: docs/investigacion/PREREGISTRO_MOJANA_SATELITE_2026-12.md
Uso: python mojana_satelite_extraer.py {en17|en19|en20|en21|en22} DIR DIR_IDEAM
  DIR: sword.json (tramos SWORD v17b con geometría), cienagas.json (OpenStreetMap); ahí se escriben los CSV.
"""
from __future__ import annotations

import csv
import json
import os
import sys
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

# Antes de importar rasterio: así la configuración vale en todos los hilos
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="1", GDAL_HTTP_TIMEOUT="40", VSI_CACHE="TRUE")

import numpy as np  # noqa: E402
import rasterio  # noqa: E402
from rasterio.enums import Resampling  # noqa: E402
from rasterio.features import geometry_mask  # noqa: E402
from rasterio.warp import transform_bounds, transform_geom  # noqa: E402
from rasterio.windows import from_bounds  # noqa: E402
from scipy import ndimage  # noqa: E402
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box, mapping, shape  # noqa: E402
from shapely.ops import polygonize, unary_union  # noqa: E402

PC = "https://planetarycomputer.microsoft.com/api"
D = Path(sys.argv[2])
KM = 1 / 110.6                                              # grados por km, suficiente a 8° N
_tok: dict = {}
_cerrojo = threading.Lock()


def stac(col, dt, bbox, extra=None) -> list:
    b, n = {"collections": [col], "bbox": bbox, "datetime": dt, "limit": 200, **(extra or {})}, []
    while True:
        for i in range(7):
            try:
                r = json.load(urllib.request.urlopen(urllib.request.Request(PC + "/stac/v1/search", json.dumps(b).encode(), {"Content-Type": "application/json"}), timeout=60))
                break
            except Exception:  # noqa: BLE001 — red
                if i == 6:
                    raise
                time.sleep(3 * (i + 1))
        n += r["features"]
        sig = [x for x in r.get("links", []) if x["rel"] == "next"]
        if not sig:
            return n
        b = sig[0]["body"]


def firmar(col, href) -> str:
    """Firma pública de Planetary Computer por contenedor (la firma por colección falla con MODIS)."""
    cuenta, cont = href.split("/")[2].split(".")[0], href.split("/")[3]
    with _cerrojo:
        if (cuenta, cont) not in _tok or time.time() - _tok[cuenta, cont][1] > 1200:
            for i in range(6):
                try:
                    _tok[cuenta, cont] = (json.load(urllib.request.urlopen(f"{PC}/sas/v1/token/{cuenta}/{cont}", timeout=30))["token"], time.time())
                    break
                except Exception:  # noqa: BLE001 — red
                    if i == 5:
                        raise
                    time.sleep(2 * (i + 1))
    return f"{href}?{_tok[cuenta, cont][0]}"


def leer(url, bbox, dec=1):
    """Ventana de la imagen, su transformación y su CRS; None si no cubre la zona completa."""
    with rasterio.open(url) as s:
        w = from_bounds(*transform_bounds("EPSG:4326", s.crs, *bbox), s.transform).round_offsets().round_lengths()
        if w.col_off < 0 or w.row_off < 0 or w.col_off + w.width > s.width or w.row_off + w.height > s.height:
            return None
        alto, ancho = max(1, int(w.height // dec)), max(1, int(w.width // dec))
        a = s.read(1, window=w, out_shape=(alto, ancho), resampling=Resampling.average if dec > 1 else Resampling.nearest)
        t = s.window_transform(w) * rasterio.Affine.scale(w.width / ancho, w.height / alto)
        return a, t, s.crs


def dentro(geom, sh, t, crs) -> np.ndarray:
    return ~geometry_mask([transform_geom("EPSG:4326", crs, mapping(geom))], sh, t)


def correr(f, items, nombre, campos, hilos=10):
    t0, filas, err = time.time(), [], 0

    def seguro(x):
        for i in range(5):
            try:
                return f(x)
            except Exception as e:  # noqa: BLE001 — red: se reintenta y se cuenta
                ult = e
                time.sleep(2 * (i + 1))
        return ult
    with ThreadPoolExecutor(hilos) as ex:
        for j, r in enumerate(ex.map(seguro, items), 1):
            if j % 50 == 0:
                print(nombre, j, len(items), f"{time.time() - t0:.0f} s", flush=True)
            if isinstance(r, Exception):
                err += 1
                if err == 1:
                    print(nombre, "primer error:", type(r).__name__, str(r)[:160], flush=True)
            elif r:
                filas += r
    with open(D / f"{nombre}.csv", "w", newline="", encoding="utf-8") as g:
        w = csv.writer(g)
        w.writerow(campos)
        w.writerows(sorted(filas))
    print(f"{nombre}: {len(items)} escenas, {len(filas)} filas, {err} errores, {time.time() - t0:.0f} s")


def _dias(est, signo, atras) -> set:
    """Fechas cuyo nivel (o el de `atras` días antes) está sobre (signo 1) o bajo (−1) la mediana 2015-2019."""
    with open(Path(sys.argv[3]) / f"{est}-NV_MEDIA_D.csv", encoding="utf-8-sig") as g:
        nv = {date.fromisoformat(r["fechaObservacion"][:10]): float(r["valorObservado"]) for r in csv.DictReader(g) if r["valorObservado"]}
    p = np.percentile([v for k, v in nv.items() if 2015 <= k.year <= 2019], 50)
    return {(k + timedelta(days=atras)).isoformat() for k, v in nv.items() if signo * (v - p) >= 0}


def _orbita(its, corte) -> int:
    c: dict = {}
    for i in its:
        f = i["properties"]["datetime"][:10]
        c.setdefault(i["properties"]["sat:relative_orbit"], [set(), set()])[f >= corte].add(f)
    orb = max(c, key=lambda o: min(len(c[o][0]), len(c[o][1])))
    print("órbitas (antes, después):", {o: (len(a), len(b)) for o, (a, b) in c.items()}, "→", orb, flush=True)
    return orb


def en19() -> None:
    F = {str(f["attributes"]["reach_id"]): f for f in json.loads((D / "sword.json").read_text())}
    for nom, rid in (("varas", "61204300081"), ("achi", "61204300061"), ("margento", "61204500031")):
        eje = LineString(max(F[rid]["geometry"]["paths"], key=len))
        largo, zona = float(F[rid]["attributes"]["reach_len"]), eje.buffer(0.7 * KM)
        bb = list(zona.bounds)
        its = [i for i in stac("landsat-c2-l2", "2014-01-01/2026-12-20", bb, {"query": {"eo:cloud_cover": {"lt": 70}, "platform": {"in": ["landsat-8", "landsat-9"]}}})]

        def f(it):
            def banda(k):
                return leer(firmar("landsat-c2-l2", it["assets"][k]["href"]), bb)
            r = banda("qa_pixel")
            if r is None:
                return None
            q, t, crs = r
            z = dentro(zona, q.shape, t, crs)
            ok = (q & 0b11111) == 0                          # relleno, nube dilatada, cirro, nube, sombra
            if (ok & z).sum() < 0.95 * z.sum():              # nublada: no se bajan las otras bandas
                return None
            b = {k: banda(k)[0] for k in ("green", "red", "nir08", "swir16")}
            g, r_, n, s = (b[k] * 2.75e-5 - 0.2 for k in ("green", "red", "nir08", "swir16"))
            agua = ((g - s) / (g + s + 1e-9) > 0) & z
            lab, _ = ndimage.label(agua, np.ones((3, 3)))
            tocan = np.unique(lab[dentro(eje.buffer(0.06 * KM), z.shape, t, crs) & agua])
            rio = np.isin(lab, tocan[tocan > 0])
            px = abs(t.a * t.e)
            arena = z & ~agua & ((n - r_) / (n + r_ + 1e-9) < 0.2) & dentro(eje.buffer(0.45 * KM), z.shape, t, crs)
            return [(it["properties"]["datetime"][:10], it["id"], round(rio.sum() * px / largo, 1), round(arena.sum() * px / largo, 1), int(z.sum()))]
        correr(f, its, f"en19_{nom}", ["fecha", "id", "ancho_m", "arena_m", "n_pix"])


def en20() -> None:
    pueblos = {"guaranda": (-74.535799, 8.4674975), "achi": (-74.5557643, 8.5689588)}
    F = {str(f["attributes"]["reach_id"]): f for f in json.loads((D / "sword.json").read_text())}
    eje = unary_union([LineString(max(F[r]["geometry"]["paths"], key=len)) for r in ("61204300081", "61204300071", "61204300061", "61204300051", "61204300041")])
    cauce = eje.buffer(0.45 * KM)
    zonas = {}
    for n, p in pueblos.items():
        c = Point(p).buffer(5 * KM).difference(cauce)
        partes = sorted(c.geoms, key=lambda g: g.centroid.x) if isinstance(c, MultiPolygon) else [c]
        zonas[n] = c
        zonas[n + "_occidente"] = partes[0] if len(partes) == 1 else unary_union([g for g in partes if g.centroid.x < p[0]] or [partes[0]])
    for k in range(4):                                       # el interior, en cuatro cuadros
        x, y = -75.12 + 0.2 * (k % 2), 8.15 + 0.225 * (k // 2)
        zonas[f"interior_{k}"] = box(x, y, x + 0.2, y + 0.225)
    pb = list(unary_union([zonas["guaranda"], zonas["achi"]]).bounds)
    its = [i for i in stac("sentinel-1-rtc", "2014-10-01/2026-12-20", pb) if "vv" in i["assets"]]
    orb = _orbita(its, "2021-08-27")
    sel = [i for i in its if i["properties"]["sat:relative_orbit"] == orb]
    v = {i["id"]: i for i in sel + [i for i in stac("sentinel-1-rtc", "2014-10-01/2026-12-20", [-75.12, 8.15, -74.72, 8.60], {"query": {"sat:relative_orbit": {"eq": orb}}}) if "vv" in i["assets"]]}
    alto = _dias("0025027270", 1, 1)
    tareas = [(i, n) for i in v.values() if i["properties"]["datetime"][:10] in alto for n, g in zonas.items() if shape(i["geometry"]).contains(g)]

    def f(x):
        it, n = x
        q = urllib.parse.urlencode({"collection": "sentinel-1-rtc", "item": it["id"], "assets": "vv", "asset_as_band": "true", "expression": f"where(vv<{10 ** -1.8:.6f},1,0)", "max_size": 2048})
        cuerpo = json.dumps({"type": "Feature", "properties": {}, "geometry": mapping(zonas[n].simplify(0.0003))}).encode()
        r = json.load(urllib.request.urlopen(urllib.request.Request(f"{PC}/data/v1/item/statistics?{q}", cuerpo, {"Content-Type": "application/json"}), timeout=60))
        s = next(iter(r["properties"]["statistics"].values()))
        return [(it["properties"]["datetime"][:10], n, round(s["mean"], 5), int(s["valid_pixels"]), round(s["valid_percent"], 1))]
    correr(f, tareas, "en20", ["fecha", "zona", "frac_agua", "n", "valido_pct"], 10)


def _poligono(e) -> Polygon:
    if e["type"] == "way":
        return Polygon([(p["lon"], p["lat"]) for p in e["geometry"]]).buffer(0)
    ls = [LineString([(p["lon"], p["lat"]) for p in m["geometry"]]) for m in e["members"] if m.get("role") == "outer" and m.get("geometry")]
    return unary_union(list(polygonize(unary_union(ls)))).buffer(0)


def en17() -> None:
    C = {e["id"]: e for e in json.loads((D / "cienagas.json").read_text())}
    cien = {n: _poligono(C[i]) for n, i in (("ayapel", 2719492), ("iguana", 51713793), ("montecristo", 86251219), ("floral", 3905), ("arcial", 21176098))}
    print({n: round(g.area * 110.6 * 109.4, 1) for n, g in cien.items()}, "km²")
    bb = {n: list(g.buffer(15 * KM).bounds) for n, g in cien.items()}
    todo = unary_union([box(*b) for b in bb.values()])
    B = list(todo.bounds)
    lst = {i["id"].split(".")[1]: i for i in stac("modis-11A2-061", "2001-01-01/2026-12-20", B) if i["id"].startswith("MOD") and ".h10v08." in i["id"]}
    ref = {i["id"].split(".")[1]: i for i in stac("modis-09A1-061", "2001-01-01/2026-12-20", B) if i["id"].startswith("MOD") and ".h10v08." in i["id"]}
    claves = sorted(set(lst) & set(ref))

    def f(k):
        T = leer(firmar("modis-11A2-061", lst[k]["assets"]["LST_Day_1km"]["href"]), B)
        G = leer(firmar("modis-09A1-061", ref[k]["assets"]["sur_refl_b04"]["href"]), B)
        W = leer(firmar("modis-09A1-061", ref[k]["assets"]["sur_refl_b06"]["href"]), B)
        if T is None or G is None or W is None:
            return None
        a, t, crs = T
        g, tg, cg = G
        w = W[0]
        fecha = datetime.strptime(k[1:], "%Y%j").date().isoformat()
        sal = []
        for n, p in cien.items():
            m = dentro(p, g.shape, tg, cg) & (g > 0) & (w > 0)
            tot = dentro(p, g.shape, tg, cg).sum()
            if m.sum() < 0.8 * tot:
                continue
            fr = float((g[m] > w[m]).mean())
            tv = []
            for lo, hi in ((0, 1), (1, 3), (5, 15)):
                an = p.buffer(hi * KM).difference(p.buffer(lo * KM))
                z = dentro(an, a.shape, t, crs)
                v = z & (a > 0)
                tv.append(round(float(a[v].mean()) * 0.02 - 273.15, 3) if v.sum() >= 0.5 * z.sum() else "")
            sal.append((fecha, n, round(fr, 4), *tv))
        return sal
    correr(f, claves, "en17", ["fecha", "cienaga", "frac_agua", "t_0_1", "t_1_3", "t_5_15"])


def en21() -> None:
    F = json.loads((D / "sword.json").read_text())
    ids = [str(f["attributes"]["reach_id"]) for f in F if str(f["attributes"]["reach_id"])[:6] in ("612043", "612044", "612045", "612020") and float(f["attributes"]["width"]) >= 80]

    def f(i):
        q = urllib.parse.urlencode({"feature": "Reach", "feature_id": i, "start_time": "2023-07-01T00:00:00Z", "end_time": "2026-12-20T00:00:00Z",
                                    "output": "geojson", "fields": "reach_id,time_str,wse,slope,width,reach_q,crid"})
        try:
            d = json.load(urllib.request.urlopen("https://soto.podaac.earthdatacloud.nasa.gov/hydrocron/v1/timeseries?" + q, timeout=100))
        except urllib.error.HTTPError as e:
            if e.code == 400:
                return None
            raise
        return [tuple(x["properties"].get(k) for k in ("reach_id", "time_str", "wse", "slope", "width", "reach_q", "crid")) for x in d["results"]["geojson"]["features"]]
    correr(f, ids, "en21", ["tramo", "fecha", "wse", "pendiente", "ancho", "calidad", "crid"], 8)


def en22() -> None:
    F = {str(f["attributes"]["reach_id"]): f for f in json.loads((D / "sword.json").read_text())}
    for nom, rid, est in (("varas", "61204300081", "0025027200"), ("achi", "61204300061", "0025027160"), ("margento", "61204500031", "0025027050")):
        eje = LineString(max(F[rid]["geometry"]["paths"], key=len))
        largo, zona = float(F[rid]["attributes"]["reach_len"]), eje.buffer(0.7 * KM)
        bb = list(zona.bounds)
        its = [i for i in stac("sentinel-1-rtc", "2014-10-01/2026-12-20", bb) if "vv" in i["assets"]]
        orb, bajo = _orbita(its, "2021-09-01"), _dias(est, -1, 0)

        def f(it):
            r = leer(firmar("sentinel-1-rtc", it["assets"]["vv"]["href"]), bb, 2)
            if r is None:
                return None
            a, t, crs = r
            z = dentro(zona, a.shape, t, crs)
            if (z & (a > 0)).sum() < 0.98 * z.sum():
                return None
            agua = z & (a > 0) & (ndimage.uniform_filter(np.where(a > 0, a, 1.0), 3) < 10 ** -1.8)
            lab, _ = ndimage.label(agua, np.ones((3, 3)))
            tocan = np.unique(lab[dentro(eje.buffer(0.06 * KM), z.shape, t, crs) & agua])
            return [(it["properties"]["datetime"][:10], it["id"], round(np.isin(lab, tocan[tocan > 0]).sum() * abs(t.a * t.e) / largo, 1))]
        correr(f, [i for i in its if i["properties"]["sat:relative_orbit"] == orb and i["properties"]["datetime"][:10] in bajo], f"en22_{nom}", ["fecha", "id", "ancho_m"], 8)


if __name__ == "__main__":
    {"en17": en17, "en19": en19, "en20": en20, "en21": en21, "en22": en22}[sys.argv[1]]()
