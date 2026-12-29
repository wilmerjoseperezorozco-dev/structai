"""#602: análisis preregistrado (comentario 7526732010 de #602, congelado el 2026-12-08 antes de ver datos).

Calibración: las 257 estaciones de #151. Held-out: estaciones con n ≥ 30 y rep > 0,10, delineadas con la misma tubería.
Estratos por p90 de pendiente: montaña > 15 %, intermedio 5–15 %, llanura < 5 %.
Modelos por estrato (ajustados solo con la calibración): ME (ln Q = ln a + b ln A + c ln P) y B0-E (mediana de Q/A);
B0 nacional como referencia.
Confirmatoria única: T = 10, held-out, montaña; d = mediana|ε|(B0-E) − mediana|ε|(ME); bootstrap pareado por bloques de
1° × 1°, 10 000 réplicas, semilla 602; p = fracción de réplicas con d ≤ 0. Éxito: IC95 de d > 0, lo mismo frente a B0
nacional, y p que sobrevive a Holm en la familia de 28 de #601. Estrato con n < 30 en el held-out: «no medible».

Uso: python scripts/hidro/rescate_602_analisis.py  → scripts/hidro/rescate_602_resultados.json
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).resolve().parent
T_TODOS = (2, 5, 10, 25, 50)
N_MIN = 30
B = 10_000
SEMILLA = 602
FAMILIA_HOLM = 28
ALFA = 0.05
KM_EXCLUSION = 50.0


def estrato(p90: float) -> str:
    return "montana" if p90 > 15 else ("llanura" if p90 < 5 else "intermedio")


def cargar():
    fq = {e["codigo"]: e for e in json.loads((AQUI.parent / "satelite" / "frecuencia_crecientes_ideam.json").read_text(encoding="utf-8"))}
    orig = pd.read_csv(AQUI / "cuencas_estaciones.csv", dtype={"codigo": str})
    cal257 = set(orig[(orig["variante"] == "r1500") & orig["motivo_exclusion"].isna()]["codigo"]) & \
        {c for c, e in fq.items() if e["rep"] <= 0.10 and e["n"] >= 30}
    assert len(cal257) == 257, len(cal257)
    df = pd.read_csv(AQUI / "rescate_602_cuencas.csv", dtype={"codigo": str, "depto": str})
    excl = df[df["motivo_exclusion"].notna() & (df["motivo_exclusion"] != "")]
    df = df[df["motivo_exclusion"].isna() | (df["motivo_exclusion"] == "")].copy()
    df = df[(df["conjunto"] == "heldout") | df["codigo"].isin(cal257)].drop_duplicates("codigo")
    for t in T_TODOS:
        df[f"q{t}"] = [float(fq[c]["q_gev"][str(t)]) for c in df["codigo"]]
    df["estrato"] = [estrato(v) for v in df["pend_p90_pct"]]
    df["estrato_media"] = [estrato(v) for v in df["pend_media_pct"]]
    df["bloque"] = [f"{math.floor(a)}_{math.floor(o)}" for a, o in zip(df["lat"], df["lon"])]
    return df, excl, cal257


def ajustar_me(c: pd.DataFrame, t: int):
    X = np.column_stack([np.ones(len(c)), np.log(c["area_km2"]), np.log(c["lluvia_media_mm"])])
    beta, *_ = np.linalg.lstsq(X, np.log(c[f"q{t}"]), rcond=None)
    return beta


def predecir_me(beta, h: pd.DataFrame):
    return np.exp(beta[0] + beta[1] * np.log(h["area_km2"]) + beta[2] * np.log(h["lluvia_media_mm"]))


def errores(cal: pd.DataFrame, held: pd.DataFrame, t: int, col_estrato: str, e: str) -> dict | None:
    c, h = cal[cal[col_estrato] == e], held[held[col_estrato] == e]
    if len(h) == 0 or len(c) < 4:
        return None
    q_obs = h[f"q{t}"].to_numpy()
    eps_me = np.log(predecir_me(ajustar_me(c, t), h) / q_obs)
    eps_b0e = np.log(np.median(c[f"q{t}"] / c["area_km2"]) * h["area_km2"].to_numpy() / q_obs)
    eps_b0 = np.log(np.median(cal[f"q{t}"] / cal["area_km2"]) * h["area_km2"].to_numpy() / q_obs)
    return {"n_cal": int(len(c)), "n_held": int(len(h)), "bloques": h["bloque"].to_numpy(),
            "me": np.abs(eps_me.to_numpy() if hasattr(eps_me, "to_numpy") else eps_me),
            "b0e": np.abs(eps_b0e), "b0": np.abs(eps_b0)}


def bootstrap(err: dict, base: str, rng) -> dict:
    """d = mediana|ε|(base) − mediana|ε|(ME), remuestreo pareado de bloques espaciales."""
    bloques = np.unique(err["bloques"])
    idx = {b: np.flatnonzero(err["bloques"] == b) for b in bloques}
    d0 = float(np.median(err[base]) - np.median(err["me"]))
    ds = np.empty(B)
    for k in range(B):
        sel = np.concatenate([idx[b] for b in rng.choice(bloques, size=len(bloques), replace=True)])
        ds[k] = np.median(err[base][sel]) - np.median(err["me"][sel])
    return {"d": d0, "ic95": [float(np.percentile(ds, 2.5)), float(np.percentile(ds, 97.5))],
            "p_unilateral": float(np.mean(ds <= 0)), "n_bloques": int(len(bloques))}


def resumen(err: dict) -> dict:
    return {"n_cal": err["n_cal"], "n_held": err["n_held"], "medible": err["n_held"] >= N_MIN,
            **{f"factor_tipico_{m}": float(np.exp(np.median(err[m]))) for m in ("me", "b0e", "b0")}}


def cv_calibracion(cal: pd.DataFrame, t: int, col: str, e: str) -> dict | None:
    """Secundaria: validación ciega dentro de las 257 con exclusión de 50 km y misma corriente (protocolo de #151)."""
    c = cal[cal[col] == e].reset_index(drop=True)
    if len(c) < 10:
        return None
    lat, lon = np.radians(c["lat"].to_numpy()), np.radians(c["lon"].to_numpy())
    me, b0e = [], []
    for i in range(len(c)):
        dist = 6371 * np.arccos(np.clip(np.sin(lat[i]) * np.sin(lat) + np.cos(lat[i]) * np.cos(lat) * np.cos(lon - lon[i]), -1, 1))
        tr = c[(dist > KM_EXCLUSION) & (c["corriente"] != c.loc[i, "corriente"])]
        if len(tr) < 4:
            continue
        q = c.loc[i, f"q{t}"]
        me.append(abs(math.log(float(predecir_me(ajustar_me(tr, t), c.loc[[i]]).iloc[0]) / q)))
        b0e.append(abs(math.log(float(np.median(tr[f"q{t}"] / tr["area_km2"])) * c.loc[i, "area_km2"] / q)))
    return {"n": len(me), "factor_tipico_me": float(np.exp(np.median(me))), "factor_tipico_b0e": float(np.exp(np.median(b0e)))}


def main():
    df, excl, cal257 = cargar()
    cal, held = df[df["codigo"].isin(cal257)], df[df["conjunto"] == "heldout"]
    rng = np.random.default_rng(SEMILLA)
    out = {"preregistro": "https://github.com/wilmerjoseperezorozco-dev/structai/issues/602#issuecomment-7526732010",
           "n_calibracion": int(len(cal)), "n_heldout": int(len(held)),
           "heldout_excluidas": excl[excl["conjunto"] == "heldout"]["motivo_exclusion"].value_counts().to_dict(),
           "estratos_p90": {"calibracion": cal["estrato"].value_counts().to_dict(), "heldout": held["estrato"].value_counts().to_dict()},
           "estratos_media": {"calibracion": cal["estrato_media"].value_counts().to_dict(),
                              "heldout": held["estrato_media"].value_counts().to_dict()}}
    # Confirmatoria única
    err = errores(cal, held, 10, "estrato", "montana")
    conf = {"resumen": resumen(err)} if err else {"resumen": None}
    if err and err["n_held"] >= N_MIN:
        conf["frente_b0e"] = bootstrap(err, "b0e", rng)
        conf["frente_b0_nacional"] = bootstrap(err, "b0", rng)
        umbral = ALFA / FAMILIA_HOLM
        conf["umbral_holm_primero"] = umbral
        conf["exito"] = bool(conf["frente_b0e"]["ic95"][0] > 0 and conf["frente_b0_nacional"]["ic95"][0] > 0
                             and max(conf["frente_b0e"]["p_unilateral"], conf["frente_b0_nacional"]["p_unilateral"]) < umbral)
    else:
        conf["exito"] = None
        conf["nota"] = "no medible: menos de 30 estaciones de montaña en el held-out"
    out["confirmatoria_T10_montana"] = conf
    # Secundarias exploratorias
    sec = {}
    for col in ("estrato", "estrato_media"):
        for t in T_TODOS:
            for e in ("montana", "intermedio", "llanura"):
                r = errores(cal, held, t, col, e)
                if r:
                    sec[f"{col}|T{t}|{e}"] = resumen(r)
    out["secundarias_heldout"] = sec
    out["secundarias_cv_calibracion"] = {f"T{t}|{e}": cv_calibracion(cal, t, "estrato", e)
                                         for t in T_TODOS for e in ("montana", "intermedio", "llanura")}
    (AQUI / "rescate_602_resultados.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out["confirmatoria_T10_montana"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
