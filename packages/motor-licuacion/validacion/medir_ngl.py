"""#330: motor-licuacion v1 (M0) y v2 (V2) frente a casos de la base NGL independientes de Cetin et al. (2018).

Datos: NGL Database Data Tables (DesignSafe PRJ-6435, DOI 10.17603/ds2-cpfr-c782, ODC-BY 1.0; Ulmer et al. 2023,
Brandenberg et al. 2020, Zimmaro et al. 2019 y la fuente de cada caso). Las tablas NO se versionan.
Reglas fijadas en docs/memoria_calculo/PRERREGISTRO_330_LICUACION_V2_NGL.md, antes de correr.

Uso:  python -I packages/motor-licuacion/validacion/medir_ngl.py <carpeta con los CSV de NGL> [--solo-estructura]
Salida: data/licuacion/f2_330/{sondeos_330.csv, resultados_330.json}
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "packages" / "motor-licuacion"))
from src import spt  # noqa: E402

GAMMA_SOBRE_NF = 18.0       # kN/m³, HIPÓTESIS declarada
GAMMA_BAJO_NF = 19.0        # kN/m³, HIPÓTESIS declarada
GAMMA_W = 9.81
PA = 101.325
Z_MAX_EVAL = 20.0
PI_PLASTICO = 7.0
USCS_PLASTICO = ("CL", "CH", "OH", "OL", "MH")
SEMILLA, REMUESTREOS = 3300, 2000

# Sismos de Cetin et al. (2018) (año + palabra del nombre en NGL), con sus réplicas de la misma secuencia.
SISMOS_CETIN = [("tohnankai", "1944"), ("kobe", "1995"), ("hyogo", "1995"), ("miyagi", "1978"), ("loma", "1989"),
                ("nihonkai", "1983"), ("niigata", "1964"), ("superstition", "1987"), ("elmore", "1987"),
                ("imperial", "1979"), ("tangshan", "1976"), ("westmorland", "1981"), ("tokachi-oki", "1968"),
                ("argentina", "1977"), ("caucete", "1977"), ("haicheng", "1975"), ("guatemala", "1976"),
                ("kushiro", "1993"), ("northridge", "1994"), ("fukui", "1948"), ("san fernando", "1971"),
                ("luzon", "1990"), ("mid-chiba", "1980")]
PREFERENCIA_PGA = ("RotD50", "GeoMean")


def leer(carpeta: Path, nombre: str) -> list[dict]:
    with (carpeta / f"{nombre}.csv").open(encoding="utf-8-sig") as f:
        return [{k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]


def num(x: str) -> float | None:
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def es_cetin(evento: dict) -> bool:
    n, y = evento["EVNT_NM"].lower(), evento["EVNT_YR"]
    return any(k in n and y == a for k, a in SISMOS_CETIN)


def pga(filas: list[dict]) -> float | None:
    """RotD50, si no GeoMean, si no la mayor componente horizontal; con varios valores, la mediana."""
    pg = [g for g in filas if g["GMIM_TYPE"] == "PGA" and g["GMIM_UNIT"].strip() == "g" and num(g["GMIM_VALUE"])]
    for comp in PREFERENCIA_PGA:
        v = [num(g["GMIM_VALUE"]) for g in pg if g["GMIM_COMP"] == comp]
        if v:
            return statistics.median(v)
    v = [num(g["GMIM_VALUE"]) for g in pg if g["GMIM_COMP"] not in ("V", "UP", "Z")]
    return max(v) if v else None


def c_r(longitud_barra_m: float) -> float:
    """Corrección por longitud de barra (Youd et al. 2001, tabla 2)."""
    if longitud_barra_m < 4.0:
        return 0.75
    if longitud_barra_m < 6.0:
        return 0.85
    if longitud_barra_m < 10.0:
        return 0.95
    return 1.0


def esfuerzos(z: float, nf: float) -> tuple[float, float]:
    sv = GAMMA_SOBRE_NF * min(z, nf) + GAMMA_BAJO_NF * max(0.0, z - nf)
    return sv, sv - GAMMA_W * max(0.0, z - nf)


def construir(carpeta: Path) -> tuple[list[dict], dict]:
    """Sondeos evaluables, cada uno con su observación, sismo, amax, Mw, NF y muestras SPT ya corregidas a (N1)60."""
    ev = {e["EVNT_ID"]: e for e in leer(carpeta, "EVNT")}
    tests = {t["TEST_ID"]: t for t in leer(carpeta, "TEST") if t["TEST_TYPE"] == "BORH"}
    por_sitio = defaultdict(list)
    for t in tests.values():
        por_sitio[t["SITE_ID"]].append(t["TEST_ID"])
    samp_test = {s["SAMP_ID"]: s["TEST_ID"] for s in leer(carpeta, "SAMP_TEST")}
    spec_samp = {s["SPEC_ID"]: s["SAMP_ID"] for s in leer(carpeta, "SPEC")}
    fc = defaultdict(list)
    for x in leer(carpeta, "INDX"):
        if num(x["INDX_FINE"]) is not None and x["SPEC_ID"] in spec_samp:
            fc[spec_samp[x["SPEC_ID"]]].append(num(x["INDX_FINE"]))
    pi = defaultdict(list)
    for p in leer(carpeta, "PLAS"):
        ll, pl = num(p["PLAS_LL"]), num(p["PLAS_PL"])
        if ll is not None and pl is not None and p["SPEC_ID"] in spec_samp:
            pi[spec_samp[p["SPEC_ID"]]].append(ll - pl)
    estratos = defaultdict(list)
    for s in leer(carpeta, "STRA"):
        estratos[s["TEST_ID"]].append(s)
    nf = defaultdict(list)
    for w in leer(carpeta, "WATR"):
        if num(w["WATR_DPTH"]) is not None:
            nf[w["TEST_ID"]].append(num(w["WATR_DPTH"]))
    spt_por_test = defaultdict(list)
    for i in leer(carpeta, "ISPT"):
        t = samp_test.get(i["SAMP_ID"])
        if t in tests and num(i["ISPT_NVAL"]) is not None and num(i["ISPT_TOP"]) is not None:
            spt_por_test[t].append(i)
    gm = defaultdict(list)
    for g in leer(carpeta, "GMIM"):
        gm[g["FLDO_ID"]].append(g)
    evid = defaultdict(list)
    for m in leer(carpeta, "FLDM"):
        evid[m["FLDO_ID"]].append(m["FLDM_SFEV"])

    sondeos, conteo = [], defaultdict(int)
    for o in leer(carpeta, "FLDO"):
        e = ev[o["EVNT_ID"]]
        if es_cetin(e):
            conteo["obs_excluida_sismo_cetin"] += 1
            continue
        a, mw = pga(gm[o["FLDO_ID"]]), num(e["EVNT_MAG"])
        sf = [x for x in evid[o["FLDO_ID"]] if x in ("0", "1")]
        if a is None or mw is None or not sf or not por_sitio.get(o["SITE_ID"]):
            conteo["obs_sin_pga_mw_evidencia_o_sondeo"] += 1
            continue
        if not (spt.MW_MIN <= mw <= spt.MW_MAX):
            conteo["obs_mw_fuera_de_dominio"] += 1
            continue
        for tid in por_sitio[o["SITE_ID"]]:
            if not spt_por_test[tid]:
                continue
            if not nf[tid]:
                conteo["sondeo_sin_nivel_freatico"] += 1
                continue
            sondeos.append({"fldo": o["FLDO_ID"], "test": tid, "sismo": f"{e['EVNT_YR']} {e['EVNT_NM']}", "mw": mw,
                            "mag_tipo": e["MAG_TY"], "amax": a, "nf": statistics.median(nf[tid]),
                            "evidencia": "1" in sf, "spt": spt_por_test[tid], "estratos": estratos[tid]})
    return sondeos, {"fc": fc, "pi": pi, "conteo": dict(conteo)}


def uscs_en(estratos: list[dict], z: float) -> str:
    for s in estratos:
        a, b = num(s["STRA_TOP"]), num(s["STRA_BASE"])
        if a is not None and b is not None and a <= z < b:
            return s["STRA_USCS"].upper()
    return ""


def evaluar_sondeo(s: dict, aux: dict) -> dict:
    """FS de M0 y V2 en cada muestra evaluable; el sondeo predice licuación si alguna tiene FS < 1."""
    fs0, fs2, n_eval, n_fc35, motivos = [], [], 0, 0, defaultdict(int)
    for i in s["spt"]:
        z, n = num(i["ISPT_TOP"]), num(i["ISPT_NVAL"])
        if z <= s["nf"] or z > Z_MAX_EVAL:
            motivos["seca_o_profunda"] += 1
            continue
        finos = aux["fc"].get(i["SAMP_ID"])
        if not finos:
            motivos["sin_fc"] += 1
            continue
        f = statistics.median(finos)
        ip = aux["pi"].get(i["SAMP_ID"])
        if (ip and statistics.median(ip) > PI_PLASTICO) or uscs_en(s["estratos"], z).startswith(USCS_PLASTICO):
            motivos["plastico"] += 1
            continue
        sv, sve = esfuerzos(z, s["nf"])
        er = num(i["ISPT_ERAT"])
        barra = num(i["ISPT_RODL"]) or z + 1.5
        n160 = n * min((PA / sve) ** 0.5, 1.7) * ((er / 60.0) if er else 1.0) * c_r(barra)
        try:
            n_cs, _ = spt.corregir_finos(n1_60=n160, finos_pct=min(f, 100.0))
            fs0.append(spt.factor_seguridad_estrato(n1_60cs=n_cs, amax_g=s["amax"], sigma_v_kpa=sv,
                                                    sigma_v_efectivo_kpa=sve, z_m=z, mw=s["mw"]))
            v2, _ = spt.factor_seguridad_estrato_v2(n1_60=n160, finos_pct=min(f, 100.0), amax_g=s["amax"], sigma_v_kpa=sv,
                                                    sigma_v_efectivo_kpa=sve, z_m=z, mw=s["mw"])
            fs2.append(v2)
        except ValueError:
            motivos["rechazada_por_el_motor"] += 1
            continue
        n_eval += 1
        n_fc35 += f >= 35.0
    return {"fldo": s["fldo"], "test": s["test"], "sismo": s["sismo"], "mw": s["mw"], "mag_tipo": s["mag_tipo"],
            "amax": s["amax"], "nf": s["nf"], "evidencia": s["evidencia"], "n_evaluadas": n_eval, "n_fc35": n_fc35,
            "fs_min_m0": min(fs0) if fs0 else None, "fs_min_v2": min(fs2) if fs2 else None, **dict(motivos)}


def _tasa(filas, brazo, evid):
    sel = [f for f in filas if f["evidencia"] == evid]
    return (sum((f[f"fs_min_{brazo}"] < 1.0) == evid for f in sel) / len(sel)) if sel else None


def bootstrap(filas: list[dict], fn) -> list[float]:
    rng = random.Random(SEMILLA)
    grupos = defaultdict(list)
    for f in filas:
        grupos[f["sismo"]].append(f)
    claves, vals = list(grupos), []
    for _ in range(REMUESTREOS):
        muestra = [f for k in rng.choices(claves, k=len(claves)) for f in grupos[k]]
        v = fn(muestra)
        if v is not None:
            vals.append(v)
    vals.sort()
    return [vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]] if vals else [None, None]


def resumir(filas: list[dict]) -> dict:
    ev = [f for f in filas if f["n_evaluadas"] > 0]
    out = {"sondeos_evaluables": len(ev), "con_evidencia": sum(f["evidencia"] for f in ev),
           "sin_evidencia": sum(not f["evidencia"] for f in ev), "sismos": len({f["sismo"] for f in ev})}
    for b in ("m0", "v2"):
        sens = _tasa(ev, b, True)
        ic = bootstrap(ev, lambda m, b=b: _tasa(m, b, True))
        out[f"sensibilidad_{b}"] = {"valor": sens, "ic95": ic, "no_detectados_ic95_sup": 1 - ic[0] if ic[0] is not None else None}
        out[f"especificidad_{b}_descriptiva"] = {"valor": _tasa(ev, b, False), "ic95": bootstrap(ev, lambda m, b=b: _tasa(m, b, False))}
    out["dif_sensibilidad_v2_m0"] = {"valor": out["sensibilidad_v2"]["valor"] - out["sensibilidad_m0"]["valor"],
                                     "ic95": bootstrap(ev, lambda m: (_tasa(m, "v2", True) or 0) - (_tasa(m, "m0", True) or 0))}
    estratos = {"fc35": lambda f: f["n_fc35"] > 0, "mw_lt_7": lambda f: f["mw"] < 7.0, "sin_chichi": lambda f: "chi-chi" not in f["sismo"].lower(),
                "mag_no_mw": lambda f: f["mag_tipo"] != "Mw"}
    out["estratos"] = {}
    for k, cond in estratos.items():
        sub = [f for f in ev if cond(f)]
        out["estratos"][k] = {"n": len(sub), "n_evidencia": sum(f["evidencia"] for f in sub),
                              "sens_m0": _tasa(sub, "m0", True), "sens_v2": _tasa(sub, "v2", True),
                              "esp_m0": _tasa(sub, "m0", False), "esp_v2": _tasa(sub, "v2", False)}
    nd = [f for f in ev if f["evidencia"] and f["fs_min_v2"] >= 1.0]
    out["no_detectados_v2"] = [{k: f[k] for k in ("fldo", "test", "sismo", "mw", "amax", "nf", "n_evaluadas", "fs_min_m0", "fs_min_v2")} for f in nd]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("carpeta", type=Path)
    ap.add_argument("--solo-estructura", action="store_true", help="cuenta casos evaluables sin calcular FS")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    sondeos, aux = construir(a.carpeta)
    print(json.dumps(aux["conteo"], ensure_ascii=False))
    if a.solo_estructura:
        print(f"{len(sondeos)} sondeos con SPT y NF en {len({s['fldo'] for s in sondeos})} observaciones de "
              f"{len({s['sismo'] for s in sondeos})} sismos")
        return
    filas = [evaluar_sondeo(s, aux) for s in sondeos]
    out = RAIZ / "data" / "licuacion" / "f2_330"
    out.mkdir(parents=True, exist_ok=True)
    campos = sorted({k for f in filas for k in f})
    with (out / "sondeos_330.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(filas)
    res = resumir(filas)
    res["prerregistro"] = "docs/memoria_calculo/PRERREGISTRO_330_LICUACION_V2_NGL.md"
    res["exclusiones"] = aux["conteo"]
    (out / "resultados_330.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "no_detectados_v2"}, ensure_ascii=False, indent=1)[:4000])


if __name__ == "__main__":
    main()
