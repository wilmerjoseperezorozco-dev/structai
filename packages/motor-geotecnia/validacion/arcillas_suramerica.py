"""¿Se comportan las arcillas de Brasil y Venezuela como las del resto del mundo? (PREREGISTRO_ARCILLAS_SURAMERICA_2026-12.md)

  --mundo   solo lee el resto del mundo y las variables de ENTRADA de Sudamérica: zonas, referencia, potencia. No mide nada suyo.
  --medir   la medida. Solo después de publicar el preregistro.

Datos locales (CC BY 4.0, no se versionan): CLAY-Cc/6/6203 (doi:10.17632/64mwjbfcpy.1) y CLAY/10/7490E (Mendeley f2m3xnzsvz).
Todo se compara por ZONA, no por muestra: las muestras de una zona no son independientes.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
SURAMERICA = {"brazil", "brasil", "colombia", "venezuela", "chile", "argentina", "peru", "ecuador", "uruguay", "bolivia", "paraguay",
              "guyana", "french guiana", "suriname"}
CORTES_E = (0.35, 0.7, 1.0, 1.5, 2.5, math.inf)      # tramos de relación de vacíos; por debajo de 0,35 la fórmula tiende a cero
MIN_ZONA = 3                                          # muestras mínimas para que una zona cuente
N_SORTEOS, SEMILLA, ALFA = 20_000, 20261229, 0.05
COBERTURA_MIN = 0.80
DESFASES = (1.2, 1.35, 1.5, 1.75, 2.0)


def norm(s) -> str:
    return " ".join(str(s or "").strip().lower().split())


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def cc_azzouz(e0: float) -> float:
    """Azzouz, Krizek y Corotis (1976), «todos los suelos naturales»: Cc = 0,40 (e0 − 0,25)."""
    return 0.40 * (e0 - 0.25)


def tramo(e0: float) -> int | None:
    return next((i for i in range(len(CORTES_E) - 1) if CORTES_E[i] <= e0 < CORTES_E[i + 1]), None)


def filas_cc(filas) -> list[dict]:
    """Muestras inalteradas con e0, Cc, país y lugar. Quita copias exactas y «Greece or USA», la muestra con que se ajustó Azzouz."""
    vistas, sal = set(), []
    for f in filas:
        pais, lugar, e0, cc = norm(f[1]), norm(f[2]), f[6], f[7]
        if not (pais and lugar and _num(e0) and _num(cc) and cc > 0) or norm(f[9]) == "yes" or pais == "greece or usa":
            continue
        if tuple(f[1:9]) in vistas or tramo(e0) is None:
            continue
        vistas.add(tuple(f[1:9]))
        sal.append({"pais": pais, "zona": (pais, lugar), "clase": tramo(e0), "y": math.log(cc / cc_azzouz(e0)), "origen": f[0] is not None})
    return sal


def filas_su(filas, col: dict) -> list[dict]:
    """su movilizada / σ'p, por tipo de ensayo. La razón no se corrige por plasticidad: la fórmula del libro es 0,22 constante."""
    vistas, sal = set(), []
    for f in filas:
        pais, lugar = norm(f[col["Country"]]), norm(f[col["City/location"]])
        su, sp, tipo = f[col["su(mob) (kPa)"]], f[col["sp' (kPa)"]], norm(f[col["su test type"]])
        if not (pais and lugar and tipo and _num(su) and _num(sp) and su > 0 and sp > 0) or tuple(f[1:]) in vistas:
            continue
        vistas.add(tuple(f[1:]))
        sal.append({"pais": pais, "zona": (pais, lugar), "clase": tipo, "y": math.log(su / sp / 0.22), "origen": True})
    return sal


def por_zona(muestras: list[dict]) -> dict:
    z = defaultdict(list)
    for m in muestras:
        z[m["zona"]].append(m)
    return {k: v for k, v in z.items() if len(v) >= MIN_ZONA}


def _cuantil_pesado(y, w, q: float) -> float:
    o = np.argsort(y)
    y, w = np.asarray(y, float)[o], np.asarray(w, float)[o]
    c = np.cumsum(w) / w.sum()
    return float(y[min(int(np.searchsorted(c, q - 1e-12)), len(y) - 1)])


def referencia(zonas: dict, excluir=None, min_zonas: int = 5) -> dict:
    """Por clase: percentiles 5, 50 y 95 con el mismo peso para cada zona. Clases con menos de 5 zonas no sirven de referencia."""
    y, w, k = defaultdict(list), defaultdict(list), Counter()
    for z, ms in zonas.items():
        if z == excluir:
            continue
        n = Counter(m["clase"] for m in ms)
        k.update(n.keys())
        for m in ms:
            y[m["clase"]].append(m["y"])
            w[m["clase"]].append(1.0 / n[m["clase"]])
    return {c: tuple(_cuantil_pesado(y[c], w[c], q) for q in (0.05, 0.5, 0.95)) for c in y if k[c] >= min_zonas}


def resumen_zona(ms: list[dict], ref: dict) -> dict | None:
    """Desfase mediano de la zona frente al mundo en su misma clase, y parte de sus muestras dentro de la banda del 90 %."""
    u = [m for m in ms if m["clase"] in ref]
    if len(u) < MIN_ZONA:
        return None
    return {"d": float(np.median([m["y"] - ref[m["clase"]][1] for m in u])),
            "cob": float(np.mean([ref[m["clase"]][0] <= m["y"] <= ref[m["clase"]][2] for m in u])),
            "clase": sorted(Counter(m["clase"] for m in u).items(), key=lambda x: (-x[1], str(x[0])))[0][0], "n": len(u)}


def resumenes_mundo(zonas: dict) -> dict:
    """Cada zona del mundo medida contra las demás, sin ella misma."""
    r = {z: resumen_zona(ms, referencia(zonas, excluir=z)) for z, ms in zonas.items()}
    return {z: v for z, v in r.items() if v is not None}


def sorteos(clases: list, mundo: list[dict], rng) -> tuple[np.ndarray, np.ndarray]:
    """Grupos de zonas del mundo al azar, con las mismas clases dominantes. Devuelve mediana de desfases y cobertura media."""
    d, c = [], []
    for k in clases:
        g = [m for m in mundo if m["clase"] == k]
        i = rng.integers(0, len(g), N_SORTEOS)
        d.append(np.array([m["d"] for m in g])[i])
        c.append(np.array([m["cob"] for m in g])[i])
    return np.median(d, axis=0), np.mean(c, axis=0)


def contraste(grupo: list[dict], mundo: list[dict], rng) -> dict:
    """S = mediana de los desfases del grupo. p bilateral: qué parte de los grupos al azar se aleja del cero tanto o más."""
    s0, c0 = sorteos([g["clase"] for g in grupo], mundo, rng)
    s, cob = float(np.median([g["d"] for g in grupo])), float(np.mean([g["cob"] for g in grupo]))
    return {"zonas": len(grupo), "razon": math.exp(s), "p": float((1 + np.sum(np.abs(s0) >= abs(s))) / (N_SORTEOS + 1)),
            "cobertura": cob, "p_cobertura": float((1 + np.sum(c0 <= cob)) / (N_SORTEOS + 1))}


def potencia(clases: list, mundo: list[dict], rng) -> dict:
    s0, c0 = sorteos(clases, mundo, rng)
    crit = float(np.quantile(np.abs(s0), 1 - ALFA))
    return {"razon_minima_significativa": math.exp(crit),
            "potencia": {str(f): float(np.mean(np.abs(s0 + math.log(f)) >= crit)) for f in DESFASES},
            "cobertura_mundo_media": float(c0.mean()), "cobertura_mundo_p5": float(np.quantile(c0, 0.05))}


def veredicto_desfase(r: dict) -> str:
    """No hay «en contra»: con tan pocas zonas, no ver diferencia no prueba que no exista."""
    return "CONFIRMADA" if r["p"] <= ALFA and abs(math.log(r["razon"])) >= math.log(1.2) else "NO_CONCLUYENTE"


def veredicto_cobertura(r: dict) -> str:
    if r["cobertura"] >= COBERTURA_MIN:
        return "CONFIRMADA"
    return "EN_CONTRA" if r["p_cobertura"] <= ALFA else "NO_CONCLUYENTE"


def paises(zonas: dict, rng, min_zonas: int = 5) -> dict:
    """Control: el mismo contraste con cada país del mundo frente a los demás. Dice cuán normal es que un país se aparte."""
    sal = {}
    for p, n in sorted(Counter(z[0] for z in zonas).items()):
        if n < min_zonas:
            continue
        resto = {z: v for z, v in zonas.items() if z[0] != p}
        ref, mundo = referencia(resto), list(resumenes_mundo(resto).values())
        g = [r for z, v in zonas.items() if z[0] == p and (r := resumen_zona(v, ref))]
        g = [x for x in g if any(m["clase"] == x["clase"] for m in mundo)]
        if len(g) >= min_zonas:
            sal[p] = contraste(g, mundo, rng)
    return sal


VARIANTES = {                                         # solo describen: ninguna cambia un veredicto
    "con_origen": lambda m: m["origen"],              # la fila dice de qué sitio o estudio viene
    "blandas_e_1_o_mas": lambda m: m["clase"] in (2, 3, 4),
    "sin_suelos_residuales": lambda m: "minas gerais" not in m["zona"][1] and m["zona"][1] != "brasilia",
    "solo_veleta": lambda m: m["clase"] == "vst",
}


def leer(ruta_cc: Path, ruta_su: Path) -> tuple[list, list]:
    import openpyxl
    a = list(openpyxl.load_workbook(ruta_cc, data_only=True, read_only=True)["CLAY_Cc_6"].iter_rows(values_only=True, max_col=12))
    b = list(openpyxl.load_workbook(ruta_su, data_only=True, read_only=True)["Sheet1"].iter_rows(values_only=True, max_col=21))
    return filas_cc(a[1:]), filas_su(b[1:], {norm_h: i for i, h in enumerate(b[0]) if (norm_h := str(h or "").strip())})


def analizar(muestras: list[dict], objetivo: set[str], medir: bool, variantes: tuple = ()) -> dict:
    rng = np.random.default_rng(SEMILLA)
    mundo = por_zona([m for m in muestras if m["pais"] not in SURAMERICA])
    ref, rm = referencia(mundo), list(resumenes_mundo(mundo).values())
    if medir:
        obj = por_zona([m for m in muestras if m["pais"] in objetivo])
    else:                                                       # se borra el resultado: solo quedan zona y clase
        obj = por_zona([{**m, "y": 0.0} for m in muestras if m["pais"] in objetivo])
    g = {z: r for z, ms in obj.items() if (r := resumen_zona(ms, ref))}
    sal = {"zonas_mundo": len(rm), "muestras_mundo": sum(map(len, mundo.values())),
           "referencia": {str(c): {"p5": math.exp(v[0]), "p50": math.exp(v[1]), "p95": math.exp(v[2])} for c, v in sorted(ref.items(), key=str)},
           "zonas_objetivo": {" · ".join(z): {"n": r["n"], "clase": str(r["clase"])} for z, r in sorted(g.items())}}
    if not medir:
        return sal | {"potencia": potencia([r["clase"] for r in g.values()], rm, rng), "paises_control": paises(mundo, rng)}
    r = contraste(list(g.values()), rm, rng)
    control = paises(mundo, rng)
    lejos = sum(abs(math.log(c["razon"])) >= abs(math.log(r["razon"])) for c in control.values())
    var = {}
    for v in variantes:
        gv = [x for ms in por_zona([m for ms in obj.values() for m in ms if VARIANTES[v](m)]).values() if (x := resumen_zona(ms, ref))]
        var[v] = contraste(gv, rm, rng) if gv else None
    return sal | {"contraste": r, "paises_igual_o_mas_lejos": f"{lejos} de {len(control)}", "variantes": var, "por_zona": {" · ".join(z): {"razon": math.exp(v["d"]), "cobertura": v["cob"], "n": v["n"]} for z, v in sorted(g.items())}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cc", type=Path, required=True)
    ap.add_argument("--su", type=Path, required=True)
    m = ap.add_mutually_exclusive_group(required=True)
    m.add_argument("--mundo", action="store_true")
    m.add_argument("--medir", action="store_true")
    a = ap.parse_args()
    cc, su = leer(a.cc, a.su)
    d = {"compresibilidad": analizar(cc, {"brazil"}, a.medir, ("con_origen", "blandas_e_1_o_mas", "sin_suelos_residuales")), "resistencia": analizar(su, {"brazil", "venezuela"}, a.medir, ("solo_veleta", "sin_suelos_residuales"))}
    if a.medir:
        d["veredictos"] = {"H1": veredicto_desfase(d["compresibilidad"]["contraste"]), "H2": veredicto_cobertura(d["compresibilidad"]["contraste"]),
                           "H3": veredicto_desfase(d["resistencia"]["contraste"])}
    red = json.loads(json.dumps(d), parse_float=lambda x: round(float(x), 4))
    (AQUI / f"arcillas_suramerica_{'resultados' if a.medir else 'mundo'}.json").write_text(json.dumps(red, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(red, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
