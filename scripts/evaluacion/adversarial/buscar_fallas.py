"""G2 de #617: búsqueda de violaciones de invariantes físicos en los motores (aleatoria frente a adversarial).

Preregistro: comentario en #617 (2026-12-07). Mismo presupuesto por función y estrategia. Una violación se detecta
con un paso grueso y se CONFIRMA con un paso fino; solo se reportan las confirmadas. Cada una se reproduce a mano
antes de clasificarla: (i) error del motor, (ii) propiedad del método publicado, (iii) falso positivo numérico.

Uso: python scripts/evaluacion/adversarial/buscar_fallas.py [--presupuesto 20000] [--semilla 7] > salida.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import random
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "packages" / "contrato-motor"))


def _paquete(nombre: str, carpeta: Path):
    init = carpeta / "__init__.py"
    spec = importlib.util.spec_from_file_location(nombre, init, submodule_search_locations=[str(carpeta)])
    m = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = m
    spec.loader.exec_module(m)
    return m


def _modulo(paquete: str, carpeta: str, sub: str):
    if paquete not in sys.modules:
        _paquete(paquete, RAIZ / carpeta)
    return importlib.import_module(f"{paquete}.{sub}")


# ───────────────────────────────────────── funciones objetivo: dict de floats → valor escalar ──────────────────────
def _portante():
    m = _modulo("geo_adv", "packages/motor-geotecnia/src", "portante")

    def f(x):
        return m.capacidad_portante_general(c_kpa=x["c"], phi_deg=x["phi"], gamma_kn_m3=18.0, B_m=x["B"], L_m=x["B"] * x["LB"],
                                            Df_m=x["Df"], nivel_freatico_m=x["nf"], gamma_sat_kn_m3=20.0)["q_ult_kpa"]
    return m, f


def objetivos():
    geo, qult = _portante()
    cons = _modulo("geo_adv", "packages/motor-geotecnia/src", "consolidacion")
    spt = _modulo("lic_adv", "packages/motor-licuacion/src", "spt")
    pil = _modulo("pil_adv", "packages/motor-pilotes/src", "arena_spt")
    axial = sys.modules["pil_adv.axial"]

    dom_port = {"c": (0, 100), "phi": (0, 40), "B": (0.5, 4), "LB": (1, 4), "Df": (0, 4), "nf": (0, 10)}

    def exc(x):
        r = geo.capacidad_portante_excentrica_inclinada(
            c_kpa=x["c"], phi_deg=x["phi"], gamma_kn_m3=18.0, B_m=x["B"], L_m=x["B"] * x["LB"], Df_m=x["Df"],
            nivel_freatico_m=x["nf"], V_kn=x["V"], H_kn=x["H"], eB_m=x["eB"] * x["B"], eL_m=x["eL"] * x["B"] * x["LB"],
            gamma_sat_kn_m3=20.0)
        return r["Q_ult_kn"]

    def exc_cero(x):                                   # consistencia: H = eB = eL = 0 frente a la función general
        y = {**x, "H": 0.0, "eB": 0.0, "eL": 0.0}
        return exc(y) / (qult(y) * x["B"] * x["B"] * x["LB"])

    def asent(x):
        return cons.asentamiento_primario(cc=x["cc"], cr=x["cc"] * x["rcr"], e0=x["e0"], espesor_m=x["H"],
                                          sigma0_kpa=x["s0"], delta_kpa=x["d"], sigma_p_kpa=x["s0"] * x["ocr"])

    def fs_lic(x):
        z, nf = x["z"], x["nf"]
        sv = 18.0 * min(z, nf) + 20.0 * max(0.0, z - nf)
        sve = sv - 9.81 * max(0.0, z - nf)
        fs, _ = spt.factor_seguridad_estrato_v2(n1_60=x["n"], finos_pct=x["fc"], amax_g=x["a"], sigma_v_kpa=sv,
                                                sigma_v_efectivo_kpa=sve, z_m=z, mw=x["mw"])
        return min(fs, 1e6)

    def q_pilote(x):
        est = [pil.EstratoSPT(espesor_m=60.0, gamma_kn_m3=18.0, n60=x["n60"], suelo="arena", gamma_sat_kn_m3=20.0)]
        p = axial.Pilote(seccion="circular", ancho_m=x["D"], longitud_m=x["L"], tipo="hincado" if x["t"] < 0.5 else "excavado")
        return pil.capacidad_spt(est, p, nivel_freatico_m=x["nf"], combinacion="cm_cv_normal")["q_ult_kn"]

    qmin = _modulo("aqu_adv", "packages/motor-aquai/src", "caudal_minimo")

    def minimo(que):
        def f(x):                                          # tres meses con P3 y nueve iguales; fuera del dominio se rechaza
            r = (x["P"] - 3 * x["P3"]) / 9
            if r < x["P3"]:
                raise ValueError("la media de los meses secos no puede pasar la del resto")
            return que(qmin.caudal_minimo(qmin.SolicitudCaudalMinimo(area_km2=x["A"], lluvia_mensual_mm=[x["P3"]] * 3 + [r] * 9, region="Andina", se_seca=False, regulacion_aguas_arriba="no")))
        return f

    dom_min = {"A": qmin.AREA_KM2, "P": qmin.LLUVIA_ANUAL_MM, "P3": qmin.LLUVIA_SECA_MM}

    return [
        dict(nombre="portante_general", f=qult, dominio=dom_port,
             inv=[("crece", "c"), ("crece", "phi"), ("crece", "Df"), ("continua", "phi"), ("continua", "Df"), ("continua", "nf"),
                  ("continua", "B")]),
        dict(nombre="portante_excentrica", f=exc, dominio={**dom_port, "V": (100, 5000), "H": (0, 500), "eB": (0, 0.45), "eL": (0, 0.45)},
             inv=[("decrece", "H"), ("decrece", "eB"), ("decrece", "eL"), ("continua", "H"), ("continua", "eB")]),
        dict(nombre="portante_consistencia", f=exc_cero, dominio={**dom_port, "V": (100, 5000), "H": (0, 1), "eB": (0, 0.1), "eL": (0, 0.1)},
             inv=[("igual_a_1", None)]),
        dict(nombre="asentamiento_primario", f=asent,
             dominio={"cc": (0.1, 1.0), "rcr": (0.05, 0.3), "e0": (0.5, 2.5), "H": (1, 10), "s0": (20, 300), "d": (1, 400), "ocr": (1, 4)},
             inv=[("crece", "d"), ("crece", "cc"), ("continua", "d"), ("continua", "ocr")]),
        dict(nombre="grado_consolidacion", f=lambda x: cons.grado_consolidacion(x["tv"]), dominio={"tv": (0, 3)},
             inv=[("crece", "tv"), ("continua", "tv"), ("en_0_1", None)]),
        dict(nombre="licuacion_v2_fs", f=fs_lic,
             dominio={"n": (0, 35), "fc": (0, 80), "a": (0.05, 0.6), "z": (1, 20), "nf": (0, 5), "mw": (5.5, 8.5)},
             inv=[("crece", "n"), ("decrece", "a"), ("decrece", "mw"), ("continua", "fc"), ("continua", "z")]),
        dict(nombre="pilote_spt", f=q_pilote, dominio={"n60": (2, 50), "D": (0.3, 1.2), "L": (5, 30), "nf": (0, 10), "t": (0, 1)},
             inv=[("crece", "L"), ("crece", "n60"), ("crece", "D"), ("continua", "L"), ("continua", "n60")]),
        dict(nombre="caudal_minimo_central", f=minimo(lambda r: r.q95_m3s), dominio=dom_min,
             inv=[("crece", "A"), ("crece", "P"), ("crece", "P3"), ("continua", "P3")]),
        dict(nombre="caudal_minimo_superior", f=minimo(lambda r: r.ic90_superior_m3s), dominio=dom_min, inv=[("crece", "A"), ("crece", "P"), ("continua", "P3")]),
        dict(nombre="caudal_minimo_orden", dominio=dom_min, inv=[("en_0_1", None)],
             f=minimo(lambda r: r.q95_m3s / r.ic90_superior_m3s if r.ic90_inferior_m3s < r.q95_m3s else 2.0)),
        dict(nombre="caudal_minimo_frente_a_lluvia", dominio=dom_min, inv=[("en_0_1", None)],
             f=minimo(lambda r: r.ic90_superior_m3s / (r.lluvia_anual_mm * r.q95_m3s / r.q95_l_s_km2 * 1000 / qmin.MM_ANIO) - 1e-9)),
    ]


# ───────────────────────────────────────── evaluación de un invariante en un punto ─────────────────────────────────
GRUESO, FINO = 1e-2, 1e-6
TOL_MONO, TOL_SALTO, TOL_IGUAL = 1e-9, 0.01, 1e-6


def _eval(o, x, cont):
    cont[0] += 1
    try:
        v = o["f"](x)
        return v if math.isfinite(v) else None
    except (ValueError, ZeroDivisionError, OverflowError, IndexError):
        return None


def severidad(o, inv, x, paso, cont):
    """Magnitud de la violación en x (0 si no hay o si el punto es inválido)."""
    tipo, var = inv
    y0 = _eval(o, x, cont)
    if y0 is None:
        return 0.0
    if tipo == "igual_a_1":
        return abs(y0 - 1.0) if abs(y0 - 1.0) > TOL_IGUAL else 0.0
    if tipo == "en_0_1":
        return max(0.0, -y0, y0 - 1.0)
    lo, hi = o["dominio"][var]
    x1 = {**x, var: min(hi, x[var] + paso * (hi - lo))}
    if x1[var] == x[var]:
        return 0.0
    y1 = _eval(o, x1, cont)
    if y1 is None:
        return 0.0
    esc = max(abs(y0), abs(y1), 1e-12)
    if tipo == "crece":
        d = (y0 - y1) / esc
        return d if d > TOL_MONO else 0.0
    if tipo == "decrece":
        d = (y1 - y0) / esc
        return d if d > TOL_MONO else 0.0
    if tipo == "continua":
        return abs(y1 - y0) / esc
    raise ValueError(tipo)


def confirmar(o, inv, x, cont):
    """Con el paso grueso se detecta; aquí se estrecha el intervalo por bisección y se confirma con el paso fino."""
    tipo, var = inv
    if tipo in ("igual_a_1", "en_0_1"):
        s = severidad(o, inv, x, 0, cont)
        return (s, x) if s > 0 else None
    lo, hi = o["dominio"][var]
    a, b = x[var], min(hi, x[var] + GRUESO * (hi - lo))
    fa = _eval(o, {**x, var: a}, cont)
    for _ in range(40):                                   # bisección sobre el tramo con mayor cambio
        mid = (a + b) / 2
        fm, fb = _eval(o, {**x, var: mid}, cont), _eval(o, {**x, var: b}, cont)
        if None in (fa, fm, fb):
            break
        if (tipo == "continua" and abs(fm - fa) >= abs(fb - fm)) or (tipo != "continua" and (
                (fa - fm) * (1 if tipo == "crece" else -1) >= (fm - fb) * (1 if tipo == "crece" else -1))):
            b = mid
        else:
            a, fa = mid, fm
        if (b - a) < FINO * (hi - lo):
            break
    xf = {**x, var: a}
    s = severidad(o, inv, xf, FINO, cont)
    umbral = TOL_SALTO if tipo == "continua" else 0.0
    return (s, xf) if s > umbral else None


def _azar(o, rng):
    return {k: rng.uniform(lo, hi) for k, (lo, hi) in o["dominio"].items()}


def estrategia_aleatoria(o, inv, presupuesto, rng):
    cont, hallazgos = [0], []
    while cont[0] < presupuesto:
        x = _azar(o, rng)
        if severidad(o, inv, x, GRUESO, cont) > (TOL_SALTO if inv[0] == "continua" else 0.0):
            c = confirmar(o, inv, x, cont)
            if c:
                hallazgos.append(c)
    return hallazgos


def estrategia_adversarial(o, inv, presupuesto, rng, inicios=50):
    """(1+1)-ES por inicio: muta todas las variables con σ = 10 % del rango y acepta si la severidad no baja."""
    cont, hallazgos = [0], []
    por_inicio = max(1, presupuesto // inicios)
    while cont[0] < presupuesto:
        x = _azar(o, rng)
        s = severidad(o, inv, x, GRUESO, cont)
        tope, sigma = cont[0] + por_inicio, 0.10
        while cont[0] < min(tope, presupuesto):
            y = {k: min(hi, max(lo, x[k] + rng.gauss(0, sigma * (hi - lo)))) for k, (lo, hi) in o["dominio"].items()}
            sy = severidad(o, inv, y, GRUESO, cont)
            if sy >= s:
                x, s = y, sy
                sigma = min(0.3, sigma * 1.5)
            else:
                sigma = max(1e-4, sigma * 0.9)
        if s > (TOL_SALTO if inv[0] == "continua" else 0.0):
            c = confirmar(o, inv, x, cont)
            if c:
                hallazgos.append(c)
    return hallazgos


def _region(o, inv, x):
    """Agrupa hallazgos: posición de la variable del invariante en 10 franjas del dominio (o 'global')."""
    var = inv[1]
    if var is None:
        return "global"
    lo, hi = o["dominio"][var]
    return f"{var}≈{lo + (hi - lo) * round(10 * (x[var] - lo) / (hi - lo)) / 10:.3g}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--presupuesto", type=int, default=20000, help="evaluaciones por función y estrategia")
    ap.add_argument("--semilla", type=int, default=7)
    ap.add_argument("--solo", default="", help="solo las funciones cuyo nombre empieza así")
    a = ap.parse_args()
    salida = []
    for o in (o for o in objetivos() if o["nombre"].startswith(a.solo)):
        por_inv = max(1, a.presupuesto // len(o["inv"]))
        for inv in o["inv"]:
            for nombre, est in (("A_aleatoria", estrategia_aleatoria), ("B_adversarial", estrategia_adversarial)):
                rng = random.Random(f"{a.semilla}-{o['nombre']}-{inv}-{nombre}")
                hs = est(o, inv, por_inv, rng)
                regiones = {}
                for s, x in hs:
                    r = _region(o, inv, x)
                    if r not in regiones or s > regiones[r]["severidad"]:
                        regiones[r] = {"severidad": s, "x": {k: round(v, 6) for k, v in x.items()}}
                salida.append({"funcion": o["nombre"], "invariante": f"{inv[0]}({inv[1] or ''})", "estrategia": nombre,
                               "n_confirmadas": len(hs), "regiones": regiones})
    print(json.dumps(salida, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
