"""#603 — EXPLORATORIO. No forma parte del preregistro y no cambia la confirmatoria.

Ningún parámetro de la confirmatoria se ajusta aquí: k = 0,90, las ventanas L5/L1/API15, el held-out y los
criterios siguen fijos en rescate_603_analisis.py. Lo que sale de aquí son hipótesis para una prueba futura,
con su propio preregistro.

Subcomandos (uso: python scripts/satelite/rescate_603_exploratorio.py SUBCOMANDO):

- `tabla`: escribe la tabla compacta rescate_603_valores_eventos.csv. Tiene una fila por par municipio-día de los
  catálogos (movimientos en masa e inundaciones) con P(t−19..t+1), L5, L1 y API15. Se hace así para que no haga
  falta volver a descargar CHIRPS para auditar o rehacer el análisis.
- `utc`: revisa si el día CHIRPS queda corrido respecto a la fecha del reporte, por ejemplo en aguaceros nocturnos
  que caen en el día UTC siguiente (Colombia está en UTC−5). Calcula el perfil de AUC por desfase −3..+3 y las
  variantes de 48 h, incluida P(t+1).
- `inundaciones`: compara la señal CHIRPS de las crecientes rápidas (creciente súbita y avenida torrencial)
  frente a las inundaciones en capitales y área metropolitana (proxy de arroyos urbanos) y frente al resto de
  inundaciones (sobre todo ribereñas y lentas). Mide detectabilidad, no sesgo: sin pluviómetros no se mide la
  subestimación en sí.

Salida: rescate_603_exploratorio.json (+ rescate_603_eventos_inundacion.csv y rescate_603_valores_eventos.csv).
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import rescate_603_analisis as ra  # noqa: E402

SALIDA = AQUI / "rescate_603_exploratorio.json"
INUND = AQUI / "rescate_603_eventos_inundacion.csv"
TABLA = AQUI / "rescate_603_valores_eventos.csv"
RAPIDA = {"CRECIENTE SUBITA", "AVENIDA TORRENCIAL"}
LENTA = {"INUNDACION", "INUNDACIoN"}
# Capitales departamentales del Caribe y el área metropolitana de Barranquilla, como proxy de arroyos urbanos.
# El dato de UNGRD es municipal, no de la zona urbana: la clase es aproximada.
URBANO = {"08001", "08758", "08433", "08573", "13001", "47001", "23001", "70001", "20001", "44001"}
B = 2000


def _guardar(clave: str, valor) -> None:
    out = json.loads(SALIDA.read_text(encoding="utf-8")) if SALIDA.exists() else {
        "aviso": "EXPLORATORIO: fuera del preregistro de #603; no modifica la confirmatoria ni sus parámetros."}
    out[clave] = valor
    SALIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")


def eventos_inundacion() -> list[dict]:
    """Pares municipio-día de inundación del Caribe 2019–2024 (UNGRD, solo lectura). Se guarda en caché en CSV."""
    if INUND.exists():
        return list(csv.DictReader(INUND.open(encoding="utf-8")))
    import _datos_caribe as dc
    sb, filas, ini = dc._sb(), set(), 0
    while True:
        p = sb.table("ungrd_emergencias").select("evento,codigo_municipio,fecha").range(ini, ini + 999).execute().data or []
        for f in p:
            m, ev = str(f["codigo_municipio"]).zfill(5), (f["evento"] or "").strip()
            if m[:2] not in ra.CARIBE or not f["fecha"] or not "2019" <= str(f["fecha"])[:4] <= "2024":
                continue
            if ev in RAPIDA:
                clase = "rapida"
            elif ev in LENTA:
                clase = "inundacion_urbana" if m in URBANO else "inundacion_resto"
            else:
                continue
            filas.add((clase, m, str(f["fecha"])[:10]))
        if len(p) < 1000:
            break
        ini += 1000
    with INUND.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["clase", "codigo_municipio", "fecha"])
        w.writerows(sorted(filas))
    return list(csv.DictReader(INUND.open(encoding="utf-8")))


def _serie_disponible():
    """Serie 1998–2024 si ya está el archivo 1998–2018; si no, solo la 2019–2024 del repo."""
    if (AQUI / "chirps_diario_colombia_1998_2018.json").exists():
        return ra.series()
    b = json.loads((AQUI / "chirps_diario_colombia.json").read_text(encoding="utf-8"))
    return [dt.date.fromisoformat(d) for d in b["dias"]], {m: np.asarray(v, float) for m, v in b["municipios"].items()}


def tabla() -> None:
    dias, ser = ra.series()
    idx = {d: i for i, d in enumerate(dias)}
    filas = [dict(e, tipo="movimiento_en_masa") for e in csv.DictReader((AQUI / "rescate_603_eventos.csv").open(encoding="utf-8"))]
    filas += [{"catalogo": "ungrd", "region": "Caribe", "conjunto": "exploratorio", "codigo_municipio": e["codigo_municipio"],
               "fecha": e["fecha"], "tipo": e["clase"]} for e in eventos_inundacion()]
    cab = ["catalogo", "region", "conjunto", "tipo", "codigo_municipio", "fecha"] + \
          [f"P_t{'m' if j < 0 else 'p'}{abs(j)}" for j in range(-19, 2)] + ["L5", "L1", "API15_k090", "con_serie"]
    pred = {}
    with TABLA.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(cab)
        for e in filas:
            m, i = e["codigo_municipio"], idx.get(dt.date.fromisoformat(e["fecha"]))
            base = [e["catalogo"], e["region"], e["conjunto"], e["tipo"], m, e["fecha"]]
            if m not in ser or i is None or i < 19 or i + 1 >= len(dias):
                w.writerow(base + [""] * 24 + [0])
                continue
            if m not in pred:
                pred[m] = ra.predictores(ser[m], ra.K)
            p = ser[m]
            w.writerow(base + [f"{v:.1f}" for v in p[i - 19:i + 2]] +
                       [f"{pred[m]['L5'][i]:.1f}", f"{pred[m]['L1'][i]:.1f}", f"{pred[m]['API15'][i]:.2f}", 1])
    print(f"{TABLA.name}: {len(filas)} filas")


def _ventanas(p: np.ndarray) -> dict[str, np.ndarray]:
    """Variantes para el día t. Las que usan P(t+1) no sirven para alerta en tiempo real: son diagnóstico."""
    n = len(p)
    out = {f"P(t{d:+d})": np.full(n, np.nan) for d in range(-3, 4)}
    for d in range(-3, 4):
        lo, hi = max(0, -d), min(n, n - d)
        out[f"P(t{d:+d})"][lo:hi] = p[lo + d:hi + d]
    s2 = np.full(n, np.nan)
    s2[1:] = p[1:] + p[:-1]                                                  # s2[t] = P(t−1) + P(t)
    l5 = np.full(n, np.nan)
    l5[4:] = np.lib.stride_tricks.sliding_window_view(p, 5).sum(1)
    out["L5 [t−4,t]"] = l5
    out["L5+ [t−3,t+1]"] = np.concatenate([l5[1:], [np.nan]])
    out["L6 [t−4,t+1]"] = l5 + out["P(t+1)"]
    m2 = np.full(n, np.nan)                                                  # máx de sumas de 48 h dentro de [t−4, t]
    m2[4:] = np.lib.stride_tricks.sliding_window_view(s2[1:], 4).max(1)
    out["L1_48 [t−4,t]"] = m2
    m2p = np.full(n, np.nan)                                                 # ídem dentro de [t−4, t+1]
    m2p[4:n - 1] = np.lib.stride_tricks.sliding_window_view(s2[1:], 5).max(1)[:n - 5]
    out["L1_48+ [t−4,t+1]"] = m2p
    out["P48 = P(t)+P(t+1)"] = np.concatenate([s2[1:], [np.nan]])
    out["L1 [t−4,t]"] = np.r_[np.full(4, np.nan), np.lib.stride_tricks.sliding_window_view(p, 5).max(1)]
    l30 = np.full(n, np.nan)
    l30[29:] = np.lib.stride_tricks.sliding_window_view(p, 30).sum(1)
    out["L30 [t−29,t]"] = l30
    return out


def _pos_neg(dias, ser, eventos, ini: str, fin: str, region: set):
    """Valores de cada variante en los eventos y en los negativos (mismo periodo, sin ±7 días de eventos)."""
    idx = {d: i for i, d in enumerate(dias)}
    a, b = idx[dt.date.fromisoformat(ini)], idx[dt.date.fromisoformat(fin)]
    evm = defaultdict(set)
    for e in eventos:
        i = idx.get(dt.date.fromisoformat(e["fecha"]))
        if i is not None:
            evm[e["codigo_municipio"]].add(i)
    pos, neg, mp, mn, claves = defaultdict(list), defaultdict(list), [], [], []
    for m, p in ser.items():
        if m[:2] not in region:
            continue
        v = _ventanas(p)
        mask = np.zeros(len(p), bool)
        mask[a:b + 1] = True
        for i in evm.get(m, ()):
            mask[max(0, i - ra.EXCLUSION_DIAS):i + ra.EXCLUSION_DIAS + 1] = False
        for i in sorted(evm.get(m, ())):
            if a <= i <= b:
                for k, arr in v.items():
                    pos[k].append(arr[i])
                mp.append(m)
                claves.append((m, dias[i].isoformat()))
        for k, arr in v.items():
            neg[k].append(arr[mask])
        mn.append(np.full(int(mask.sum()), m))
    return ({k: np.asarray(x) for k, x in pos.items()}, {k: np.concatenate(x) for k, x in neg.items()},
            np.asarray(mp), np.concatenate(mn), claves)


def _auc_ic(pv, nv, mp, mn, rng) -> dict:
    okp, okn = np.isfinite(pv), np.isfinite(nv)
    pv, nv, mp, mn = pv[okp], nv[okn], mp[okp], mn[okn]
    muns = np.unique(np.concatenate([mp, mn]))
    ip = {m: np.flatnonzero(mp == m) for m in muns}
    ineg = {m: np.flatnonzero(mn == m) for m in muns}
    bs = []
    for _ in range(B):
        sel = rng.choice(muns, len(muns), replace=True)
        x = np.concatenate([ip[m] for m in sel])
        y = np.concatenate([ineg[m] for m in sel])
        if len(x) and len(y):
            bs.append(ra.auc(pv[x], nv[y]))
    return {"n": int(len(pv)), "auc": round(ra.auc(pv, nv), 3),
            "ic95": [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]}


def utc() -> None:
    dias, ser = ra.series()
    ev = list(csv.DictReader((AQUI / "rescate_603_eventos.csv").open(encoding="utf-8")))
    car = [e for e in ev if e["region"] == "Caribe"]
    rng = np.random.default_rng(6031)
    res = {"nota": "Las variantes con t+1 usan lluvia posterior a la fecha del reporte: diagnóstico del desfase, no alerta."}
    for nombre, (ini, fin), sub in (
            ("calibracion_desinventar_1998_2017", ("1998-01-21", "2017-12-31"), [e for e in car if e["catalogo"] == "desinventar"]),
            ("calibracion_ungrd_2019_2022", ("2019-01-01", "2022-12-31"), [e for e in car if e["catalogo"] == "ungrd" and e["conjunto"] == "calibracion"]),
            ("heldout_ungrd_2023_2024", ("2023-01-01", "2024-12-30"), [e for e in car if e["conjunto"] == "heldout"])):
        excl = [e for e in car if e["catalogo"] == sub[0]["catalogo"]]       # excluir ±7 d de cualquier evento del catálogo
        pos, neg, mp, mn, _ = _pos_neg(dias, ser, excl, ini, fin, ra.CARIBE)
        res[nombre] = {k: _auc_ic(pos[k], neg[k], mp, mn, rng) for k in pos}
        # fracción de eventos con más lluvia en t+1 que en t, frente a la misma fracción en los negativos
        res[nombre]["frac_P(t+1)>P(t)"] = {"eventos": round(float(np.mean(pos["P(t+1)"] > pos["P(t+0)"])), 3),
                                          "negativos": round(float(np.nanmean(neg["P(t+1)"] > neg["P(t+0)"])), 3)}
    _guardar("utc_48h", res)
    print(json.dumps(res, ensure_ascii=False, indent=1))


def inundaciones() -> None:
    dias, ser = _serie_disponible()
    ev = eventos_inundacion()
    rng = np.random.default_rng(6032)
    res = {"nota": ("Detectabilidad de la señal CHIRPS por clase, no sesgo: sin pluviómetros no se mide la subestimación. "
                    "Las clases salen de la etiqueta UNGRD; «urbana» es el municipio capital o metropolitano, no la zona urbana."),
           "n_pares": {c: sum(e["clase"] == c for e in ev) for c in ("rapida", "inundacion_urbana", "inundacion_resto")}}
    for clase in ("rapida", "inundacion_urbana", "inundacion_resto"):
        sub = [e for e in ev if e["clase"] == clase]
        pos, neg, mp, mn, orden = _pos_neg(dias, ser, ev, "2019-01-30", "2024-12-30", ra.CARIBE)  # negativos sin ±7 d de ninguna inundación
        claves = {(e["codigo_municipio"], e["fecha"]) for e in sub}
        sel = np.array([o in claves for o in orden])
        r = {k: _auc_ic(pos[k][sel], neg[k], mp[sel], mn, rng)
             for k in ("P(t+0)", "P48 = P(t)+P(t+1)", "P(t+1)", "L1 [t−4,t]", "L1_48+ [t−4,t+1]", "L5 [t−4,t]", "L30 [t−29,t]")}
        pmax = np.nanmax(np.column_stack([pos["P(t-1)"][sel], pos["P(t+0)"][sel], pos["P(t+1)"][sel]]), 1)
        r["frac_seco_CHIRPS_max(t-1..t+1)<1mm"] = round(float(np.mean(pmax < 1)), 3)
        r["frac_seco_negativos"] = round(float(np.nanmean(np.nanmax(np.column_stack(
            [neg["P(t-1)"], neg["P(t+0)"], neg["P(t+1)"]]), 1) < 1)), 3)
        r["mediana_P48_mm"] = round(float(np.nanmedian(pos["P48 = P(t)+P(t+1)"][sel])), 1)
        r["p90_P48_negativos_mm"] = round(float(np.nanpercentile(neg["P48 = P(t)+P(t+1)"], 90)), 1)
        res[clase] = r
    _guardar("inundaciones_rapidas_vs_lentas", res)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"tabla": tabla, "utc": utc, "inundaciones": inundaciones}[sys.argv[1]]()
