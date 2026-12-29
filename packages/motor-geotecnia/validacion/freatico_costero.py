"""#432: efecto de subir el nivel freático en la capacidad portante y en la licuación, en el mismo sondeo.

Preregistro: docs/investigacion/PREREGISTRO_FREATICO_COSTERO_2026-12.md. Los cálculos son de motor-geotecnia y motor-licuacion.
Datos: NGL Database Data Tables (DesignSafe PRJ-6435, doi:10.17603/ds2-cpfr-c782, ODC-BY 1.0). No se versionan.
Uso: python packages/motor-geotecnia/validacion/freatico_costero.py CARPETA_NGL [resultado.json]
"""
from __future__ import annotations

import importlib.util
import json
import statistics
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np

PAQUETES = Path(__file__).resolve().parents[2]


def _paquete(alias: str, motor: str):
    """Carga `src` de un motor con otro nombre: los dos motores llaman igual a su paquete."""
    if alias not in sys.modules:
        ruta = PAQUETES / motor / "src"
        spec = importlib.util.spec_from_file_location(alias, ruta / "__init__.py", submodule_search_locations=[str(ruta)])
        sys.modules[alias] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[alias])
    return sys.modules[alias]


_paquete("geotecnia_src", "motor-geotecnia")
_paquete("licuacion_src", "motor-licuacion")
from geotecnia_src.portante import capacidad_portante_general  # noqa: E402
from licuacion_src.contrato_api import EstratoSPT, SolicitudLicuacionSPT, licuacion_spt_contrato  # noqa: E402

GAMMA_W, PA, Z_MAX, DF, APOYO = 9.81, 101.325, 20.0, 1.0, (0.5, 3.0)
PLASTICOS = ("CL", "CH", "OH", "OL", "MH")
ASCENSOS = (0.25, 0.5, 1.0)
CLASES = ("ninguno", "bajo", "alto", "muy alto")
REMUESTREOS = 10_000


@dataclass(frozen=True)
class Caso:
    b: float = 1.5
    amax: float = 0.16
    mw: float = 7.0
    gamma: float = 18.0
    gamma_sat: float = 19.0
    k_phi: float = 15.4


@dataclass(frozen=True)
class Muestra:
    z: float
    n: float          # golpes de campo
    er: float         # energía, %
    barra: float      # m
    finos: float | None
    plastica: bool


@dataclass(frozen=True)
class Sondeo:
    sitio: str
    taiwan: bool
    nf: float
    muestras: tuple[Muestra, ...]


def n1_60(m: Muestra, nf: float, c: Caso) -> float:
    """(N1)60 con el agua medida. No se recalcula al subirla: la densidad del suelo es la misma."""
    s = c.gamma * min(m.z, nf) + (c.gamma_sat - GAMMA_W) * max(0.0, m.z - nf)
    cr = 0.75 if m.barra < 4 else 0.85 if m.barra < 6 else 0.95 if m.barra < 10 else 1.0
    return min(m.n * min((PA / s) ** 0.5, 1.7) * m.er / 60 * cr, 100.0)


def friccion(n: float, k: float) -> float:
    return min((k * n) ** 0.5 + 20.0, 40.0)


def q_ultima(s: Sondeo, nf: float, c: Caso) -> float:
    phi = friccion(statistics.median(n1_60(m, s.nf, c) for m in s.muestras if APOYO[0] <= m.z <= APOYO[1]), c.k_phi)
    return capacidad_portante_general(c_kpa=0.0, phi_deg=phi, gamma_kn_m3=c.gamma, gamma_sat_kn_m3=c.gamma_sat, B_m=c.b, L_m=c.b, Df_m=DF,
                                      nivel_freatico_m=nf)["q_ult_kpa"]


def perfil(s: Sondeo, c: Caso) -> list[EstratoSPT]:
    """Estratos contiguos: cada muestra llega a la mitad de la vecina, máximo 1 m. Los huecos y lo plástico van como no evaluables."""
    ms = [m for m in s.muestras if 0 < m.z <= Z_MAX]
    out: list[EstratoSPT] = []

    def poner(a: float, b: float, n: float, f: float, evaluable: bool) -> None:
        if b - a > 1e-6:
            out.append(EstratoSPT(z_top_m=a, z_base_m=b, gamma_kn_m3=c.gamma, gamma_sat_kn_m3=c.gamma_sat, n1_60=n, finos_pct=f, no_plastico=evaluable))
    z = 0.0
    for i, m in enumerate(ms):
        a = max(z, m.z - 1.0, (ms[i - 1].z + m.z) / 2 if i else 0.0)
        b = min(m.z + 1.0, Z_MAX, (m.z + ms[i + 1].z) / 2 if i + 1 < len(ms) else Z_MAX)
        poner(z, a, 0.0, 0.0, False)
        poner(a, b, n1_60(m, s.nf, c), m.finos or 0.0, m.finos is not None and not m.plastica)
        z = max(z, b)
    return out


def licuacion(s: Sondeo, nf: float, c: Caso) -> tuple[float, str, bool]:
    """(LPI, clase, algún FS < 1)."""
    v = licuacion_spt_contrato(SolicitudLicuacionSPT(amax_g=c.amax, mw=c.mw, nivel_freatico_m=nf, estratos=perfil(s, c))).valor
    v = v if isinstance(v, dict) else v.model_dump()
    return v["lpi"], v["clasificacion_lpi"], v["fs_minimo"] is not None and v["fs_minimo"] < 1


def evaluar(s: Sondeo, c: Caso = Caso()) -> dict:
    q0, l0 = q_ultima(s, s.nf, c), licuacion(s, s.nf, c)
    out = {"sitio": s.sitio, "taiwan": s.taiwan, "clase0": l0[1], "fs1_0": l0[2]}
    for d in ASCENSOS:
        nf = max(s.nf - d, 0.0)
        q, li = q_ultima(s, nf, c), licuacion(s, nf, c)
        out[d] = {"perdida": 1 - q / q0, "no_cumple": 3.0 * q / q0 < 2.5, "empeora": CLASES.index(li[1]) > CLASES.index(l0[1]),
                  "delta_lpi": li[0] - l0[0], "nuevo_fs1": li[2] and not l0[2]}
    return out


def ic_sitios(sitio: np.ndarray, x: np.ndarray, semilla: int = 432) -> tuple[float, float]:
    """IC97,5 de la media, remuestreando sitios completos."""
    _, g = np.unique(sitio, return_inverse=True)
    n, suma = np.bincount(g), np.bincount(g, weights=x)
    i = np.random.default_rng(semilla).integers(0, len(n), (REMUESTREOS, len(n)))
    lo, hi = np.percentile(suma[i].sum(1) / n[i].sum(1), [1.25, 98.75])
    return float(lo), float(hi)


def veredicto(sitios: int, ic: tuple[float, float], umbral: float) -> str:
    if sitios < 30:
        return "NO_EVALUABLE"
    return "CONFIRMADA" if ic[0] > umbral else "NO_CONFIRMADA" if ic[1] <= umbral else "NO_CONCLUYENTE"


def resumir(filas: list[dict], d: float = 0.5) -> dict:
    s = np.array([f["sitio"] for f in filas])
    v = {k: np.array([float(f[d][k]) for f in filas]) for k in ("perdida", "no_cumple", "empeora", "delta_lpi", "nuevo_fs1")}
    diez = (v["perdida"] >= 0.10).astype(float)
    i1, i2, n = ic_sitios(s, diez), ic_sitios(s, v["empeora"] - v["no_cumple"]), len(set(s))
    r = lambda x: round(float(x), 4)  # noqa: E731
    return {"sondeos": len(s), "sitios": n, "perdida_q_mediana": r(np.median(v["perdida"])), "perdida_q_p10_p90": [r(x) for x in np.percentile(v["perdida"], [10, 90])],
            "H1": {"fraccion": r(diez.mean()), "ic97_5": [r(x) for x in i1], "veredicto": veredicto(n, i1, 0.5)},
            "H2": {"empeora_licuacion": r(v["empeora"].mean()), "no_cumple_portante": r(v["no_cumple"].mean()), "ambas": r((v["empeora"] * v["no_cumple"]).mean()),
                   "diferencia_ic97_5": [r(x) for x in i2], "veredicto": veredicto(n, i2, 0.0)},
            "delta_lpi_mediana_p90": [r(np.median(v["delta_lpi"])), r(np.percentile(v["delta_lpi"], 90))], "nuevo_fs_menor_1": r(v["nuevo_fs1"].mean())}


def cargar(carpeta: Path) -> list[Sondeo]:
    spec = importlib.util.spec_from_file_location("medir_ngl", PAQUETES / "motor-licuacion" / "validacion" / "medir_ngl.py")
    ngl = importlib.util.module_from_spec(spec)
    previo = sys.modules.get("src")
    sys.modules["src"] = sys.modules["licuacion_src"]
    spec.loader.exec_module(ngl)
    sys.modules.pop("src") if previo is None else sys.modules.__setitem__("src", previo)
    leer, num = lambda t: ngl.leer(carpeta, t), ngl.num
    pruebas = {t["TEST_ID"]: t["SITE_ID"] for t in leer("TEST") if t["TEST_TYPE"] == "BORH"}
    lugar = {s["SITE_ID"]: (num(s["SITE_LAT"]), num(s["SITE_LON"])) for s in leer("SITE")}
    de_muestra = {s["SAMP_ID"]: s["TEST_ID"] for s in leer("SAMP_TEST")}
    de_especimen = {s["SPEC_ID"]: s["SAMP_ID"] for s in leer("SPEC")}
    finos, ip, agua, estratos, golpes = (defaultdict(list) for _ in range(5))
    for x in leer("INDX"):
        if num(x["INDX_FINE"]) is not None:
            finos[de_especimen.get(x["SPEC_ID"])].append(num(x["INDX_FINE"]))
    for x in leer("PLAS"):
        ll, lp = num(x["PLAS_LL"]), num(x["PLAS_PL"])
        if ll is not None and lp is not None:
            ip[de_especimen.get(x["SPEC_ID"])].append(ll - lp)
    for x in leer("WATR"):
        if num(x["WATR_DPTH"]) is not None:
            agua[x["TEST_ID"]].append(num(x["WATR_DPTH"]))
    for x in leer("STRA"):
        estratos[x["TEST_ID"]].append(x)
    for x in leer("ISPT"):
        z, n = num(x["ISPT_TOP"]), num(x["ISPT_NVAL"])
        if z is not None and n is not None and n >= 0 and z > 0:
            golpes[de_muestra.get(x["SAMP_ID"])].append((z, n, x))
    out = []
    for t, sitio in pruebas.items():
        nf = statistics.median(agua[t]) if agua[t] else None
        if nf is None or not 0.5 <= nf <= 3.0:
            continue
        por_z: dict[float, Muestra] = {}
        for z, n, x in sorted(golpes[t], key=lambda g: g[0]):
            f, i = finos.get(x["SAMP_ID"]), ip.get(x["SAMP_ID"])
            plastica = bool(i and statistics.median(i) > 7) or ngl.uscs_en(estratos[t], z).startswith(PLASTICOS)
            por_z.setdefault(z, Muestra(z, n, num(x["ISPT_ERAT"]) or 60.0, num(x["ISPT_RODL"]) or z + 1.5, min(statistics.median(f), 100.0) if f else None, plastica))
        ms = tuple(por_z.values())
        zona = [m for m in ms if APOYO[0] <= m.z <= APOYO[1]]
        if sum(m.finos is not None and m.z <= Z_MAX for m in ms) < 3 or not any(m.finos is not None for m in zona):
            continue
        if any(m.plastica or (m.finos is not None and m.finos >= 50) for m in zona) or \
                any(ngl.uscs_en(estratos[t], z).startswith(PLASTICOS) for z in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0)):
            continue
        if all(m.n == 0 for m in zona):
            continue
        lat, lon = lugar[sitio]
        out.append(Sondeo(sitio, bool(lat and lon and 21 < lat < 26 and 119 < lon < 123), nf, ms))
    return out


def _tarea(x: tuple[Sondeo, Caso]) -> dict:
    return evaluar(*x)


def main() -> None:
    ss = cargar(Path(sys.argv[1]))
    casos = {"principal": Caso(), "B_1,0": Caso(b=1.0), "B_2,5": Caso(b=2.5), "amax_0,25": Caso(amax=0.25), "Mw_6,5": Caso(mw=6.5), "Mw_7,5": Caso(mw=7.5),
             "pesos_17_20": Caso(gamma=17.0, gamma_sat=20.0), "phi_con_20": Caso(k_phi=20.0)}
    with ProcessPoolExecutor(6) as ex:
        filas = {k: list(ex.map(_tarea, [(s, c) for s in ss], chunksize=8)) for k, c in casos.items()}
    p = filas["principal"]
    vistos: set[str] = set()
    uno = [f for f in p if not (f["sitio"] in vistos or vistos.add(f["sitio"]))]
    out = {"principal_0,5_m": resumir(p), "por_ascenso": {str(d): resumir(p, d) for d in (0.25, 1.0)},
           "clase_lpi_inicial": {c: sum(f["clase0"] == c for f in p) for c in CLASES}, "con_fs_menor_1_inicial": sum(f["fs1_0"] for f in p),
           "agua_medida_p10_p50_p90": [round(float(x), 2) for x in np.percentile([s.nf for s in ss], [10, 50, 90])],
           "sensibilidad": {k: resumir(v) for k, v in filas.items() if k != "principal"} | {"un_sondeo_por_sitio": resumir(uno), "sin_taiwan": resumir([f for f in p if not f["taiwan"]])}}
    texto = json.dumps(out, ensure_ascii=False, indent=1)
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(texto + "\n", encoding="utf-8", newline="\n")
    print(texto)


if __name__ == "__main__":
    main()
