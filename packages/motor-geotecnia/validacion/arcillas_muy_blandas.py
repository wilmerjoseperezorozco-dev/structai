"""¿Se queda corta la fórmula de Azzouz en arcillas muy blandas? (PREREGISTRO_ARCILLAS_MUY_BLANDAS_2026-12.md)

  --extraer  lee el registro público neerlandés BRO BHR-GT (CC0) y guarda un extracto local, que no se versiona.
  --contar   solo variables de ENTRADA (vacíos, zona, cargas) y potencia. No calcula ningún Cc.
  --medir    la medida. Solo después de publicar el preregistro.

El Cc se calcula aquí con la curva de cada ensayo. No se usa la columna `strain_point24hours`: unos laboratorios anotan ahí la
deformación acumulada y otros la de cada paso. La última lectura de la curva de tiempo sí es siempre la acumulada.
"""
from __future__ import annotations

import argparse
import json
import math
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
ARCILLAS = {"klei", "zwakZandigeKlei", "sterkZandigeKlei"}
GS_SUPUESTA = 2.65                      # sin medida; si la real es menor, e0 sale alto y la razón baja: va contra la hipótesis
GS_MIN, E_MIN, E_MAX = 2.3, 2.5, 6.0    # por debajo de 2,3 el sólido es sobre todo orgánico
E_NORMAL = (0.7, 1.5)
SATURACION = (0.85, 1.10)
MALLA_KM, MIN_ZONA = 10, 3
RAZON_VENTANA = 2.0                     # la ventana de tres puntos debe abarcar al menos el doble de carga
DEFORMACION_MIN = 1.0                   # %; unos ensayos anotan la deformación como fracción (0,5 por 50 %) y se descartan
N_SORTEOS, SEMILLA, UMBRAL = 20_000, 20261229, 1.2
DESFASES = (1.0, 1.1, 1.2, 1.3, 1.37, 1.5, 1.75)


def cc_azzouz(e0: float) -> float:
    """Azzouz, Krizek y Corotis (1976): Cc = 0,40 (e0 − 0,25)."""
    return 0.40 * (e0 - 0.25)


def vacios(w_pct: float, densidad: float, gs: float | None) -> tuple[float, float]:
    """Relación de vacíos y grado de saturación con humedad (%), densidad húmeda (g/cm³) y gravedad específica."""
    g = GS_SUPUESTA if gs is None else gs
    e = g * (1 + w_pct / 100) / densidad - 1
    return e, (g * w_pct / 100 / e if e > 0 else math.inf)


def envolvente(puntos) -> list[tuple[float, float]]:
    """Puntos (carga, deformación %) que superan toda carga anterior: deja fuera descargas y recargas."""
    sal, tope = [], 0.0
    for s, e in puntos:
        if s is not None and e is not None and s > tope:
            sal.append((float(s), float(e)))
            tope = s
    return sal


def duplicar_carga(env) -> list[tuple[float, float]]:
    """Curva continua (velocidad controlada) leída en cargas que se duplican, contadas desde la máxima."""
    if len(env) < 3:
        return []
    s, e = np.array(env).T
    k = [s[-1] / 2 ** i for i in range(int(math.log2(s[-1] / s[0])) + 1)][::-1]
    return [(float(x), float(y)) for x, y in zip(k, np.interp(np.log(k), np.log(s), e))]


def pendientes(env) -> list[float]:
    """Pendiente (deformación unitaria por ciclo log10) de cada ventana de tres cargas seguidas."""
    sal = []
    for i in range(len(env) - 2):
        s, e = np.array(env[i:i + 3]).T
        if s[-1] / s[0] >= RAZON_VENTANA:
            sal.append(float(np.polyfit(np.log10(s), e / 100, 1)[0]))
    return sal


def cc_medido(env, e0: float, cual: str = "maxima") -> float | None:
    p = pendientes(env)
    m = (max(p) if cual == "maxima" else p[-1]) if p else None
    return (1 + e0) * m if m and m > 0 else None


def grupo(x: dict) -> str | None:
    """«blanda», «normal» o nada. Solo mira variables de entrada."""
    if x["suelo"] not in ARCILLAS or not x["w"] or not x["densidad"] or (x["gs"] is not None and x["gs"] < GS_MIN):
        return None
    if x["organica"] == "sterkOrganisch" or x["irregular"] == "ja":
        return None
    e, sr = vacios(x["w"], x["densidad"], x["gs"])
    if not SATURACION[0] <= sr <= SATURACION[1]:
        return None
    return "blanda" if E_MIN <= e < E_MAX else "normal" if E_NORMAL[0] <= e < E_NORMAL[1] else None


def zona(x: dict, km: float = MALLA_KM) -> tuple[int, int]:
    return int(x["x"] // (km * 1000)), int(x["y"] // (km * 1000))


def _filas(c, sql: str):
    c.row_factory = sqlite3.Row
    return (dict(r) for r in c.execute(sql))


def extraer(ruta: Path) -> list[dict]:
    c = sqlite3.connect(f"file:{ruta.as_posix()}?mode=ro", uri=True)
    unico = {}
    for n, col in (("water_content", "w"), ("volumetric_mass_density", "densidad"), ("volumetric_mass_density_solids", "gs")):
        if col == "w":
            q = ("select d.investigated_interval_fk k, r.water_content v from determination_result r "
                 "join water_content_determination d on r.water_content_determination_fk=d.water_content_determination_pk")
        else:
            q = f"select investigated_interval_fk k, {n} v from {n}_determination"
        unico[col] = {}
        for r in _filas(c, q):
            unico[col].setdefault(r["k"], r["v"])
    donde = {r["b"]: (float(r["x"]), float(r["y"])) for r in _filas(c, (
        "select d.borehole_research_fk b, x_or_lon x, y_or_lat y from bro_point p join bro_location l on p.bro_location_fk=l.bro_location_pk "
        "join delivered_location d on l.delivered_location_fk=d.delivered_location_pk"))}
    ens = list(_filas(c, (
        "select s.settlement_characteristics_determination_pk id, s.determination_method metodo, s.irregular_result irregular, "
        "i.investigated_interval_pk k, i.begin_depth z1, i.end_depth z2, a.borehole_research_fk b from settlement_characteristics_determination s "
        "join investigated_interval i on s.investigated_interval_fk=i.investigated_interval_pk "
        "join borehole_sample_analysis a on i.borehole_sample_analysis_fk=a.borehole_sample_analysis_pk")))
    perfs = {e["b"] for e in ens}
    capas, material = defaultdict(list), {}
    for r in _filas(c, (
            "select s.borehole_research_fk b, l.upper_boundary u, l.lower_boundary o, so.geotechnical_soil_name n, so.organic_matter_content_class m "
            "from borehole_sample_description s join descriptive_borehole_log g on g.borehole_sample_description_fk=s.borehole_sample_description_pk "
            "join layer l on l.descriptive_borehole_log_fk=g.descriptive_borehole_log_pk join soil so on so.layer_fk=l.layer_pk")):
        if r["b"] in perfs and r["u"] is not None:
            capas[r["b"]].append(r)
    for r in _filas(c, "select investigated_interval_fk k, geotechnical_soil_name n, organic_matter_content_class m from investigated_material"):
        material[r["k"]] = r
    pasos, de_paso = defaultdict(list), {}
    for r in _filas(c, "select determination_step_pk p, settlement_characteristics_determination_fk e, step_number n, vertical_stress s from determination_step"):
        pasos[r["e"]].append(r)
        de_paso[r["p"]] = r
    curva = {r["f"]: r["p"] for r in _filas(c, "select height_change_during_settlement_pk f, determination_step_fk p from height_change_during_settlement")}
    ultima = {}
    c.row_factory = None
    for f, t, e in c.execute("select height_change_during_settlement_fk, elapsed_time, vertical_strain from height_at_specific_state"):
        if e is not None and (f not in ultima or t >= ultima[f][0]):
            ultima[f] = (t, e)
    fin = {curva[f]: e for f, (_, e) in ultima.items()}
    continua = {f: p for f, p in c.execute("select stress_change_during_settlement_pk, determination_step_fk from stress_change_during_settlement")}
    tope, pts = {}, defaultdict(list)                       # solo se guardan los puntos que suben un 2 % la carga máxima del paso
    for f, t, s, e in c.execute("select stress_change_during_settlement_fk, elapsed_time, vertical_effective_stress, vertical_strain from stress_at_specific_settlement"):
        if s is not None and e is not None and s > 1.0 and s > 1.02 * tope.get(f, 0.0):
            tope[f] = s
            pts[continua[f]].append((s, e))
    sal = []
    for e in ens:
        z = (e["z1"] + (e["z2"] or e["z1"])) / 2
        capa = next((q for q in capas[e["b"]] if q["u"] <= z < (q["o"] if q["o"] is not None else math.inf)), None)
        m = material.get(e["k"])
        suelo = (m and m["n"]) or (capa and capa["n"])
        orden = sorted(pasos[e["id"]], key=lambda q: q["n"])
        por_carga = "Belasting" in e["metodo"]
        puntos = [(q["s"], fin.get(q["p"])) for q in orden] if por_carga else [p for q in orden for p in pts.get(q["p"], [])]
        env = envolvente(puntos)
        sal.append({"perforacion": e["b"], "x": donde[e["b"]][0], "y": donde[e["b"]][1], "z": z, "suelo": suelo, "organica": (m and m["m"]) or (capa and capa["m"]),
                    "irregular": e["irregular"], "metodo": "por_carga" if por_carga else "velocidad", **{k: v.get(e["k"]) for k, v in unico.items()},
                    "env": env if por_carga else duplicar_carga(env)})
    return sal


def por_zona(muestras: list[dict], km: float = MALLA_KM) -> dict:
    z = defaultdict(list)
    for m in muestras:
        z[zona(m, km)].append(m["y_ln"])
    return {k: float(np.median(v)) for k, v in z.items() if len(v) >= MIN_ZONA}


def _medianas(v: np.ndarray, rng) -> np.ndarray:
    return np.median(v[rng.integers(0, len(v), (N_SORTEOS, len(v)))], axis=1)


def resumen(zonas: dict, rng) -> dict | None:
    """Mediana de zonas y límites unilaterales del 95 %, remuestreando zonas completas."""
    if len(zonas) < 5:
        return None
    v = np.array(list(zonas.values()))
    b = _medianas(v, rng)
    return {"zonas": len(v), "razon": math.exp(np.median(v)), "inf95": math.exp(np.quantile(b, 0.05)), "sup95": math.exp(np.quantile(b, 0.95)),
            "zonas_se_queda_corta": int(np.sum(v > 0))}


def contraste(blandas: dict, normales: dict, rng) -> dict:
    """Cuánto más corta se queda en las blandas que en las normales: cociente de medianas de zona."""
    a, b = np.array(list(blandas.values())), np.array(list(normales.values()))
    d = _medianas(a, rng) - _medianas(b, rng)
    return {"zonas": [len(a), len(b)], "razon": math.exp(np.median(a) - np.median(b)), "inf95": math.exp(np.quantile(d, 0.05)), "sup95": math.exp(np.quantile(d, 0.95))}


def veredicto(r: dict) -> str:
    if r["razon"] >= UMBRAL and r["inf95"] > 1:
        return "CONFIRMADA"
    return "EN_CONTRA" if r["sup95"] < UMBRAL else "NO_CONCLUYENTE"


def potencia(n: int, de: float, rng, repeticiones: int = 600) -> dict:
    """Con n zonas y esa dispersión, qué parte de las veces sale cada veredicto si el desfase real fuera f."""
    sal = {}
    for f in DESFASES:
        c = Counter()
        for _ in range(repeticiones):
            v = rng.normal(math.log(f), de, n)
            b = np.median(v[rng.integers(0, n, (400, n))], axis=1)
            c[veredicto({"razon": math.exp(np.median(v)), "inf95": math.exp(np.quantile(b, 0.05)), "sup95": math.exp(np.quantile(b, 0.95))})] += 1
        sal[str(f)] = {k: c[k] / repeticiones for k in ("CONFIRMADA", "NO_CONCLUYENTE", "EN_CONTRA")}
    return sal


VARIANTES = {                            # solo describen: ninguna cambia un veredicto
    "por_carga": lambda m: m["metodo"] == "por_carga",
    "velocidad": lambda m: m["metodo"] == "velocidad",
    "gs_medida": lambda m: m["gs"] is not None,
    "sin_organica": lambda m: m["organica"] == "nietOrganisch",
}


def utiles(ens: list[dict], g: str) -> list[dict]:
    """Ensayos del grupo con al menos una ventana de carga válida. Sin copias ni deformaciones anotadas como fracción."""
    vistas, sal = set(), []
    for x in ens:
        k = (x["perforacion"], x["z"], x["w"], x["densidad"], x["metodo"])
        s = [p[0] for p in x["env"]]
        if grupo(x) != g or k in vistas or not x["env"] or x["env"][-1][1] < DEFORMACION_MIN or not any(c / a >= RAZON_VENTANA for a, c in zip(s, s[2:])):
            continue
        vistas.add(k)
        sal.append(x)
    return sal


def contar(ens: list[dict], de: float) -> dict:
    sal = {"ensayos": len(ens)}
    for g in ("blanda", "normal"):
        u = utiles(ens, g)
        n = {km: Counter(zona(x, km) for x in u) for km in (5, 10, 20)}
        e = [vacios(x["w"], x["densidad"], x["gs"])[0] for x in u]
        sal[g] = {"ensayos": len(u), "perforaciones": len({x["perforacion"] for x in u}), "metodo": dict(Counter(x["metodo"] for x in u)),
                  "gs_medida": sum(x["gs"] is not None for x in u), "organica": dict(Counter(str(x["organica"]) for x in u)),
                  "vacios_p5_p50_p95": [float(v) for v in np.percentile(e, (5, 50, 95))],
                  "zonas_con_3_o_mas": {str(km): sum(v >= MIN_ZONA for v in c.values()) for km, c in n.items()},
                  "ensayos_en_esas_zonas": sum(v for v in n[MALLA_KM].values() if v >= MIN_ZONA)}
    nz = sal["blanda"]["zonas_con_3_o_mas"][str(MALLA_KM)]
    return sal | {"dispersion_supuesta": de, "potencia": potencia(nz, de, np.random.default_rng(SEMILLA))}


def medir(ens: list[dict]) -> dict:
    rng = np.random.default_rng(SEMILLA)

    def muestras(g: str, cual: str = "maxima") -> list[dict]:
        sal = []
        for x in utiles(ens, g):
            e0 = vacios(x["w"], x["densidad"], x["gs"])[0]
            cc = cc_medido(x["env"], e0, cual)
            if cc is not None:
                p = pendientes(x["env"])
                sal.append({**x, "y_ln": math.log(cc / cc_azzouz(e0)), "ultima_es_maxima": p[-1] == max(p)})
        return sal

    b, n = muestras("blanda"), muestras("normal")
    zb, zn = por_zona(b), por_zona(n)
    h1, h2 = resumen(zb, rng), contraste(zb, zn, rng)
    var = {k: resumen(por_zona([m for m in b if f(m)]), rng) for k, f in VARIANTES.items()}
    var["pendiente_final"] = resumen(por_zona(muestras("blanda", "final")), rng)
    var |= {f"malla_{km}_km": resumen(por_zona(b, km), rng) for km in (5, 20)}
    q = np.percentile([m["y_ln"] for m in b], (5, 25, 50, 75, 95))
    return {"blandas": {"ensayos": len(b), **h1}, "normales": {"ensayos": len(n), **resumen(zn, rng)}, "blandas_frente_a_normales": h2,
            "veredictos": {"H1": veredicto(h1), "H2": veredicto(h2)}, "variantes": var,
            "por_muestra_p5_p25_p50_p75_p95": [math.exp(v) for v in q], "pendiente_maxima_al_final": float(np.mean([m["ultima_es_maxima"] for m in b])),
            "por_zona": sorted(math.exp(v) for v in zb.values())}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--extracto", type=Path, required=True, help="JSON local; no se versiona")
    m = ap.add_mutually_exclusive_group(required=True)
    m.add_argument("--extraer", type=Path, metavar="GPKG")
    m.add_argument("--contar", type=float, metavar="DISPERSION", help="desviación entre zonas, en logaritmo natural")
    m.add_argument("--medir", action="store_true")
    a = ap.parse_args()
    if a.extraer:
        d = extraer(a.extraer)
        a.extracto.write_text(json.dumps(d), encoding="utf-8")
        print("ensayos extraídos:", len(d))
        return
    ens = json.loads(a.extracto.read_text(encoding="utf-8"))
    d = json.loads(json.dumps(medir(ens) if a.medir else contar(ens, a.contar)), parse_float=lambda v: round(float(v), 4))
    (AQUI / f"arcillas_muy_blandas_{'resultados' if a.medir else 'conteo'}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(d, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
