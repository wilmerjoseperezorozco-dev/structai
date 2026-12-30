"""motor-licuacion v2 frente a la base chilena de licuación en sismos de subducción (DesignSafe PRJ-3201).

Datos: Montalva et al. (2021), DOI 10.17603/ds2-g3yc-6z20. Las fichas NO se versionan.
Reglas fijadas en docs/investigacion/PREREGISTRO_LICUACION_CHILE_2026-12.md, antes de calcular ningún FS.

Uso:  python -I packages/motor-licuacion/validacion/medir_chile.py <zip de DesignSafe> --estructura   (solo cuenta)
      python -I packages/motor-licuacion/validacion/medir_chile.py <zip de DesignSafe> --medir        (corre el motor)
"""
from __future__ import annotations

import argparse
import io
import json
import math
import random
import re
import statistics
import sys
import zipfile
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "packages" / "motor-licuacion"))
from src import contrato_api as motor  # noqa: E402

AQUI = Path(__file__).resolve().parent
GAMMA, GAMMA_SAT = 18.0, 19.0          # kN/m³, HIPÓTESIS: las mismas de medir_ngl.py
GAMMA_W, PA = 9.81, 101.325
MAX_CAPAS = 40
Z_MAX = 20.0                           # m, el mismo corte de NGL y del LPI
N_RECHAZO = 50.0
IP_PLASTICO = 7.0
USCS_PLASTICO = ("CL", "CH", "OH", "OL", "MH")
FRACCION_FINOS = 0.8
FINOS_SIN_DATO = 5.0                   # %, arena limpia: el valor que menos resistencia da; solo en la comprobación
DIST_MAX_M = 300.0
LPI_ALTO, LPI_MUY_ALTO = 5.0, 15.0     # Iwasaki et al. (1978), los mismos cortes del motor
SEMILLA, REMUESTREOS = 20261229, 10000
# Sondeos repetidos entre sitios (mismos golpes): se conserva el sitio donde está el sondeo.
COPIAS = {("206", "1"), ("206", "2"), ("174", "1"), ("174", "2"), ("133", "2")}


def num(x) -> float | None:
    if x is None or isinstance(x, bool):
        return None
    try:
        v = float(str(x).replace(",", "."))
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def clave(x) -> str:
    v = num(x)
    return str(int(v)) if v is not None and v == int(v) else str(x).strip()


# ------------------------------------------------------------------------------------------------ lectura
def sondeos_de_ficha(spt: list[list], muestras: list[list]) -> dict[str, dict]:
    """{id: {lat, lon, nf, energia, golpes[(z0, z1, N)], muestras[(z0, z1, finos, uscs, ip)]}} de las dos hojas SPT."""
    corte = next(i for i, r in enumerate(spt) if "Nm" in r)
    ini = next(i for i, r in enumerate(spt) if "SPT_ID" in r)
    c, g = spt[ini].index("SPT_ID"), spt[corte].index("SPT_ID")
    out: dict[str, dict] = {}
    for r in spt[ini + 1:corte]:
        if r[c] is not None and clave(r[c]) != "-":
            out[clave(r[c])] = {"lat": num(r[c + 1]), "lon": num(r[c + 2]), "nf": num(r[c + 3]), "energia": num(r[c + 4]),
                                "golpes": [], "muestras": []}
    for r in spt[corte + 1:]:
        k, z0, z1, n = clave(r[g]), num(r[g + 1]), num(r[g + 2]), num(r[g + 6])
        if k in out and z0 is not None and n is not None:
            out[k]["golpes"].append((z0, z1 if z1 is not None and z1 > z0 else z0 + 0.45, n))
    sub = next(i for i, r in enumerate(muestras) if any("200" in str(x) for x in r))
    enc, col200 = muestras[sub - 1], next(j for j, x in enumerate(muestras[sub]) if "200" in str(x))
    c, u, p = (enc.index(t) for t in ("SPT_ID", "USCS Classification", "Plasticity Index (%)"))
    for r in muestras[sub + 1:]:
        k, z0, z1 = clave(r[c]), num(r[c + 1 + 1]), num(r[c + 3])
        if k in out and z0 is not None:
            out[k]["muestras"].append((z0, z1 if z1 is not None and z1 >= z0 else z0, num(r[col200]), str(r[u] or "").upper(), num(r[p])))
    for b in out.values():
        b["golpes"].sort()
    return out


def leer_zip(ruta: Path) -> dict[str, dict]:
    import openpyxl

    z = zipfile.ZipFile(ruta)
    base = next(n for n in z.namelist() if n.endswith("ChLIQ_DB.xlsx"))
    filas = list(openpyxl.load_workbook(io.BytesIO(z.read(base)), data_only=True)["Database"].iter_rows(values_only=True))
    e = filas[0]
    sitios = {}
    for r in filas[1:]:
        if r[0] is None:
            continue
        des, sismo = str(r[e.index("Site Performance")]), str(r[e.index("Seismic Event")])
        sitios[str(r[0]).zfill(2)] = {
            "licuo": True if des.startswith("Surface") else False if des.startswith("No visible") else None,
            "sismo": sismo, "mw": float(re.search(r"Mw\s*([\d.]+)", sismo)[1]), "pga": num(r[e.index("PGA - HQ (g)")]),
            "lat": num(r[e.index("Latitude")]), "lon": num(r[e.index("Longitude")]), "sondeos": {}}
    vistos = set()
    for n in z.namelist():                     # el ZIP trae cada ficha dos veces, idéntica
        m = re.search(r"ID_(\d+)\.xlsx$", n)
        if not m or m[1] in vistos:
            continue
        vistos.add(m[1])
        w = openpyxl.load_workbook(io.BytesIO(z.read(n)), data_only=True, read_only=True)
        hojas = [[list(r[:16]) for r in w[h].iter_rows(values_only=True, max_row=1500) if any(x is not None for x in r)]
                 for h in ("TEST_SPT", "TEST_SPT_SAMP")]
        sitios[m[1]]["sondeos"] = sondeos_de_ficha(*hojas)
    return sitios


# ------------------------------------------------------------------------------------------------ selección (sin FS)
def _medio(g) -> float:
    return (g[0] + g[1]) / 2.0


def muestra_en(b: dict, z: float) -> tuple | None:
    """Muestra con finos medidos cuyo tramo contiene la profundidad z."""
    return next((m for m in b["muestras"] if m[2] is not None and m[0] - 0.01 <= z <= m[1] + 0.01), None)


def perfil_completo(b: dict) -> bool:
    g = b["golpes"]
    if len(g) < 5 or g[0][0] > 2.0 or max(y[0] - x[0] for x, y in zip(g, g[1:])) > 2.0:
        return False
    fondo = max(x[1] for x in g)
    return fondo >= 10.0 or (fondo >= 5.0 and g[-1][2] >= N_RECHAZO)


def freatico_valido(b: dict) -> bool:
    """Mayor que cero (en esta base el 0 es una casilla sin dato) y por encima del fondo del sondeo."""
    return b["nf"] is not None and 0.0 < b["nf"] < max((x[1] for x in b["golpes"]), default=0.0)


def plastico(m: tuple | None) -> bool:
    return m is not None and ((m[4] is not None and m[4] > IP_PLASTICO) or m[3].startswith(USCS_PLASTICO))


def capas(b: dict) -> list[dict]:
    """Una capa por golpe hasta 20 m, con límites a media distancia; los finos son los de la muestra más cercana."""
    g = [x for x in b["golpes"] if _medio(x) <= Z_MAX]
    zs = [_medio(x) for x in g]
    out = []
    for i, x in enumerate(g):
        z = zs[i]
        arriba = 0.0 if i == 0 else (zs[i - 1] + z) / 2.0
        abajo = min(max(x[1], z + 0.05), Z_MAX) if i == len(g) - 1 else (z + zs[i + 1]) / 2.0
        propia = muestra_en(b, z)
        con = [m for m in b["muestras"] if m[2] is not None]
        m = propia or (min(con, key=lambda q: abs(_medio(q) - z)) if con else None)
        out.append({"z": z, "z0": arriba, "z1": abajo, "n": x[2], "finos": m[2] if m else FINOS_SIN_DATO,
                    "medido": propia is not None, "plastico": plastico(m)})
    out = [c for c in out if c["z1"] - c["z0"] > 1e-6]
    while len(out) > MAX_CAPAS:                # el motor admite 40: se unen las dos vecinas más delgadas, con el N menor
        i = min(range(len(out) - 1), key=lambda j: out[j + 1]["z1"] - out[j]["z0"])
        menor = min(out[i], out[i + 1], key=lambda c: c["n"])
        out[i:i + 2] = [{**menor, "z": (out[i]["z0"] + out[i + 1]["z1"]) / 2, "z0": out[i]["z0"], "z1": out[i + 1]["z1"]}]
    return out


def fraccion_finos(b: dict) -> float:
    """Parte de los golpes útiles (bajo el agua, ≤ 20 m y sin rechazo) con finos medidos a esa profundidad."""
    util = [c for c in capas(b) if c["z"] > b["nf"] and c["n"] < N_RECHAZO]
    return sum(c["medido"] for c in util) / len(util) if util else 0.0


def evaluable(b: dict) -> bool:
    """Queda al menos una capa saturada no plástica; si no, el método no aplica (misma exclusión que en NGL)."""
    return any(c["z"] > b["nf"] and not c["plastico"] for c in capas(b))


def distancia_m(s: dict, b: dict) -> float | None:
    if None in (s["lat"], s["lon"], b["lat"], b["lon"]):
        return None
    return math.hypot((b["lat"] - s["lat"]) * 111200.0, (b["lon"] - s["lon"]) * 111200.0 * math.cos(math.radians(s["lat"])))


def seleccionar(sitios: dict[str, dict], *, finos: bool = True, cerca: bool = False) -> dict[str, list[str]]:
    """{sitio: sondeos} que cumplen las reglas. `finos` separa el conjunto principal de la comprobación."""
    out: dict[str, list[str]] = {}
    for s, d in sorted(sitios.items()):
        vistos = set()
        for k, b in d["sondeos"].items():
            huella = tuple(x[2] for x in b["golpes"])
            if (s, k) in COPIAS or huella in vistos or not (perfil_completo(b) and freatico_valido(b) and evaluable(b)):
                continue
            if finos and fraccion_finos(b) < FRACCION_FINOS:
                continue
            if cerca and (distancia_m(d, b) or 0.0) > DIST_MAX_M:
                continue
            vistos.add(huella)
            out.setdefault(s, []).append(k)
    return out


# ------------------------------------------------------------------------------------------------ motor
def c_r(barra: float) -> float:
    """Longitud de barra (Youd et al. 2001, tabla 2), igual que en medir_ngl.py."""
    return 0.75 if barra < 4.0 else 0.85 if barra < 6.0 else 0.95 if barra < 10.0 else 1.0


def solicitud(b: dict, *, pga: float, mw: float, d_nf: float = 0.0, d_gamma: float = 0.0) -> motor.SolicitudLicuacionSPT:
    nf = max(0.1, b["nf"] + d_nf)
    estratos = []
    for c in capas(b):
        sv = (GAMMA + d_gamma) * min(c["z"], nf) + (GAMMA_SAT + d_gamma) * max(0.0, c["z"] - nf)
        sve = sv - GAMMA_W * max(0.0, c["z"] - nf)
        n160 = c["n"] * min((PA / sve) ** 0.5, 1.7) * ((b["energia"] or 60.0) / 60.0) * c_r(c["z"] + 1.5)
        estratos.append(motor.EstratoSPT(z_top_m=c["z0"], z_base_m=c["z1"], gamma_kn_m3=GAMMA + d_gamma,
                                         gamma_sat_kn_m3=GAMMA_SAT + d_gamma, n1_60=min(n160, 100.0),
                                         finos_pct=min(max(c["finos"], 0.0), 100.0), no_plastico=not c["plastico"]))
    return motor.SolicitudLicuacionSPT(amax_g=pga, mw=mw, nivel_freatico_m=nf, estratos=estratos)


def evaluar_sitio(d: dict, ids: list[str], f_pga: float = 1.0, **cambios) -> dict:
    """LPI del sitio = mediana de sus sondeos; FS < 1 en el sitio = lo dice al menos la mitad de sus sondeos."""
    lpi, fs = [], []
    for k in ids:
        v = motor.licuacion_spt_contrato(solicitud(d["sondeos"][k], pga=d["pga"] * f_pga, mw=d["mw"], **cambios)).valor
        lpi.append(v["lpi"])
        fs.append(v["fs_minimo"] is not None and v["fs_minimo"] < 1.0)
    return {"lpi": statistics.median(lpi), "fs": sum(fs) / len(fs) >= 0.5, "fs_alguno": any(fs), "sondeos_fs": fs}


# ------------------------------------------------------------------------------------------------ estadística
def cola_binomial(k: int, n: int, p: float) -> float:
    """P(X ≥ k) con X binomial(n, p)."""
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))


def intervalo_exacto(k: int, n: int, conf: float = 0.90) -> tuple[float, float]:
    """Clopper–Pearson por bisección."""
    a = (1 - conf) / 2

    def raiz(f):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if f(m) else (lo, m)
        return (lo + hi) / 2
    return (0.0 if k == 0 else raiz(lambda p: cola_binomial(k, n, p) < a),
            1.0 if k == n else raiz(lambda p: 1 - cola_binomial(k + 1, n, p) > a))


def auc(si: list[float], no: list[float]) -> float:
    return sum((a > b) + 0.5 * (a == b) for a in si for b in no) / (len(si) * len(no))


def p_permutacion(si: list[float], no: list[float], n: int = REMUESTREOS) -> float:
    rng, todo, obs = random.Random(SEMILLA), si + no, auc(si, no)
    cuenta = 0
    for _ in range(n):
        rng.shuffle(todo)
        cuenta += auc(todo[:len(si)], todo[len(si):]) >= obs - 1e-12
    return (cuenta + 1) / (n + 1)


def ganancia_lpi(si: list[dict], no: list[dict], n: int = REMUESTREOS) -> tuple[float, float, float]:
    """Diferencia de aciertos equilibrados (LPI > 5 menos FS < 1) y su IC90 remuestreando sitios por clase."""
    def g(a, b):
        ds = sum((x["lpi"] > LPI_ALTO) - x["fs"] for x in a) / len(a)
        de = sum((x["lpi"] <= LPI_ALTO) - (not x["fs"]) for x in b) / len(b)
        return (ds + de) / 2
    rng = random.Random(SEMILLA)
    v = sorted(g(rng.choices(si, k=len(si)), rng.choices(no, k=len(no))) for _ in range(n))
    return g(si, no), v[int(0.05 * n)], v[int(0.95 * n) - 1]


def limites_decision(n_si: int, n_no: int) -> dict:
    """Cuentas exactas que deciden H1 y H2, derivadas de los tamaños y no del resultado."""
    return {"H1_min_detectados": next(k for k in range(n_si + 1) if cola_binomial(k, n_si, 0.70) <= 0.10),
            "H2_min_reconocidos": next(k for k in range(n_no + 1) if cola_binomial(k, n_no, 0.50) <= 0.05),
            "H2_max_en_contra": max(k for k in range(n_no + 1) if 1 - cola_binomial(k + 1, n_no, 0.50) <= 0.05)}


def resumir(sitios: dict, sel: dict[str, list[str]], **cambios) -> dict:
    r = {s: evaluar_sitio(sitios[s], ids, **cambios) for s, ids in sel.items() if sitios[s]["licuo"] is not None}
    si = [v for s, v in r.items() if sitios[s]["licuo"]]
    no = [v for s, v in r.items() if not sitios[s]["licuo"]]
    lim = limites_decision(len(si), len(no))
    det, rec = sum(v["fs"] for v in si), sum(not v["fs"] for v in no)
    a = auc([v["lpi"] for v in si], [v["lpi"] for v in no])
    p = p_permutacion([v["lpi"] for v in si], [v["lpi"] for v in no])
    g = ganancia_lpi(si, no)
    ver = {"H1": "CONFIRMADA" if det >= lim["H1_min_detectados"] else "NO_CONFIRMADA",
           "H2": "CONFIRMADA" if rec >= lim["H2_min_reconocidos"] else "EN_CONTRA" if rec <= lim["H2_max_en_contra"] else "NO_CONCLUYENTE",
           "H3": "CONFIRMADA" if a >= 0.70 and p <= 0.05 else "NO_CONFIRMADA",
           "H4": "CONFIRMADA" if g[1] > 0 else "NO_CONFIRMADA"}
    return {"licuaron": len(si), "no_licuaron": len(no), "limites": lim, "veredictos": ver,
            "detectados_fs": det, "ic90_deteccion": intervalo_exacto(det, len(si)),
            "reconocidos_fs": rec, "ic90_reconocimiento": intervalo_exacto(rec, len(no)),
            "auc_lpi": a, "p_auc": p, "auc_solo_pga": auc(*[[sitios[s]["pga"] for s in r if sitios[s]["licuo"] is c] for c in (True, False)]), "ganancia_lpi": g,
            "lpi_mayor_5": [sum(v["lpi"] > LPI_ALTO for v in x) for x in (si, no)],
            "lpi_mayor_15": [sum(v["lpi"] > LPI_MUY_ALTO for v in x) for x in (si, no)],
            "algun_sondeo_fs": [sum(v["fs_alguno"] for v in x) for x in (si, no)],
            "sondeos_fs": [[sum(sum(v["sondeos_fs"]) for v in x), sum(len(v["sondeos_fs"]) for v in x)] for x in (si, no)],
            "lpi_mediana": [statistics.median(v["lpi"] for v in x) for x in (si, no)]}


def estructura(sitios: dict) -> dict:
    """Conteo sin tocar el motor: es lo único que se mira antes de publicar las reglas."""
    out = {}
    for nombre, op in (("principal", {}), ("comprobacion_sin_exigir_finos", {"finos": False}), ("principal_a_300_m", {"cerca": True})):
        sel = seleccionar(sitios, **op)
        c = Counter({True: "licuaron", False: "no_licuaron", None: "marginales"}[sitios[s]["licuo"]] for s in sel)
        out[nombre] = {"sitios": len(sel), **c, "sondeos": sum(map(len, sel.values())),
                       "sismos": dict(Counter(sitios[s]["sismo"] for s in sel)),
                       "limites": limites_decision(c["licuaron"], c["no_licuaron"]), "seleccion": sel}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("zip", type=Path)
    modo = ap.add_mutually_exclusive_group(required=True)
    modo.add_argument("--estructura", action="store_true")
    modo.add_argument("--medir", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    sitios, fijo = leer_zip(a.zip), AQUI / "chile_estructura.json"
    e = estructura(sitios)
    if a.estructura:
        fijo.write_text(json.dumps(e, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps({k: {x: y for x, y in v.items() if x != "seleccion"} for k, v in e.items()}, ensure_ascii=False, indent=1))
        return
    if json.loads(fijo.read_text(encoding="utf-8")) != e:
        raise SystemExit("La selección no coincide con la publicada en chile_estructura.json: no se mide.")
    sel = {k: v["seleccion"] for k, v in e.items()}
    res = {"principal": resumir(sitios, sel["principal"]),
           "comprobacion_sin_exigir_finos": resumir(sitios, sel["comprobacion_sin_exigir_finos"]),
           "principal_a_300_m": resumir(sitios, sel["principal_a_300_m"]),
           "solo_maule": resumir(sitios, {s: v for s, v in sel["principal"].items() if "Maule" in sitios[s]["sismo"]})}
    for nombre, op in (("pga_x0.8", {"f_pga": 0.8}), ("pga_x1.25", {"f_pga": 1.25}), ("agua_1m_arriba", {"d_nf": -1.0}),
                       ("agua_1m_abajo", {"d_nf": 1.0}), ("gamma_menos_1", {"d_gamma": -1.0}), ("gamma_mas_1", {"d_gamma": 1.0})):
        res[nombre] = resumir(sitios, sel["principal"], **op)
    (AQUI / "chile_resultados.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(res["principal"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
