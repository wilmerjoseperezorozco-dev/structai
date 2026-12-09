"""#607 (rescate de RVI-HE5-274): diafragma rígido frente a semirrígido en sistemas con muros.

Prerregistro: validacion/PRERREGISTRO_HE5B_MUROS_607.md, fijado y publicado en #607 antes de comparar.

Modelos elásticos (NSR-10 A.3.2.1, p. A-41):
- `muros`: los muros toman la fuerza horizontal y no hay pórtico resistente a momentos, solo columnas de gravedad
  sin vigas a momento. Representa el sistema de muros de carga (A.3.2.1.1) y el combinado (a) (A.3.2.1.2 a).
- `portico_muros`: pórtico resistente a momentos más muros. Representa el combinado (b) (A.3.2.1.2 b) y el dual
  (A.3.2.1.4). Los dos comparten el mismo modelo elástico; el requisito dual del 25 % es de diseño del pórtico,
  no de rigidez.

Muro: columna ancha en el punto medio del vano, con brazos rígidos que van a los dos nodos del vano en cada piso.
Inercia fisurada 0,70·Ig (sensibilidad: corrección por cortante de un voladizo de altura total).

Uso:
  python -I validacion/he5b_muros_607.py --conteo        # malla y tiempo de un modelo; no compara
  python -I validacion/he5b_muros_607.py                 # malla de búsqueda + held-out -> he5b_muros_607_resultados.json
"""
from __future__ import annotations

import itertools
import json
import math
import sys
import time
from pathlib import Path

from scipy.stats import binom

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI.parents[1] / "contrato-motor"))
sys.path.insert(0, str(AQUI))

from src.contrato_3d import _geopot  # noqa: E402
from src.portico3d import Caso3D, Diafragma, Elemento3D, Membrana, Nodo3D, Portico3D  # noqa: E402
from he6_qi_deriva import EC, GC, H, c_inicial, rect, _redondear, wilson  # noqa: E402

SALIDA = AQUI / "he5b_muros_607_resultados.json"
NX = 3
NU = 0.2
TW = 0.20                                   # espesor de muro (m)
FC_MURO = 0.70                              # inercia efectiva de muro no fisurado (C.10.10.4.1 a)
RIGIDO_BRAZO = 10.0                         # brazo = 10 × (A, I en el plano) del muro
UMBRAL = 0.05
AA, PERFIL = 0.25, "D"
SISTEMAS = ("muros", "portico_muros")
DISPOSICIONES = ("extremos", "nucleo", "extremos_centro")
BUSQUEDA = {"N": (3, 6, 10), "L": (4.0, 6.0, 8.0), "NY": (3, 4, 5, 6, 7, 8, 9), "t": (0.05, 0.10, 0.15)}
HELDOUT = {"N": (4, 8), "L": (5.0, 7.0), "NY": (4, 5, 7), "t": (0.08, 0.12)}
FACTOR_E = {"principal": 0.5, "sens_025": 0.25, "sens_100": 1.0}
ALFA_HOLM = 0.05 / 28


def muros_de(disp: str, xs, ys):
    """Lista de muros (dirección, extremo a, extremo b); cada muro ocupa un vano."""
    lx, ly, j = xs[-1], ys[-1], (len(ys) - 2) // 2          # j: vano central en Y
    ext = [("x", (xs[1], 0.0), (xs[2], 0.0)), ("x", (xs[1], ly), (xs[2], ly)),
           ("y", (0.0, ys[j]), (0.0, ys[j + 1])), ("y", (lx, ys[j]), (lx, ys[j + 1]))]
    if disp == "extremos":
        return ext
    if disp == "extremos_centro":
        jm = (len(ys) - 1) // 2
        return ext + [("x", (xs[1], ys[jm]), (xs[2], ys[jm]))]
    if disp == "nucleo":
        return [("x", (xs[1], ys[j]), (xs[2], ys[j])), ("x", (xs[1], ys[j + 1]), (xs[2], ys[j + 1])),
                ("y", (xs[1], ys[j]), (xs[1], ys[j + 1])), ("y", (xs[2], ys[j]), (xs[2], ys[j + 1]))]
    raise ValueError(disp)


def prop_muro(direccion: str, L: float, N: int, corte: bool):
    """A, Iy, Iz, J del muro como columna ancha (columna: Iz resiste X global, Iy resiste Y global)."""
    A, _, _, J = rect(TW, L)
    I_plano, I_fuera = FC_MURO * TW * L**3 / 12, FC_MURO * L * TW**3 / 12
    if corte:                                # voladizo de altura total: δ = PH³/3EI + 1,2·PH/GA
        htot = N * H
        I_plano /= 1 + 3 * EC * I_plano * 1.2 / (GC * A * htot**2)
    Iy, Iz = (I_fuera, I_plano) if direccion == "x" else (I_plano, I_fuera)
    return A, Iy, Iz, J, I_plano


def modelo(sistema, disp, N, L, ny, t, rigido, fe, corte=False):
    xs = [L * i for i in range(NX + 1)]
    ys = [L * j for j in range(ny + 1)]
    muros = muros_de(disp, xs, ys)
    bahias_muro = {(a, b) for _, a, b in muros} | {(b, a) for _, a, b in muros}
    c = c_inicial(N, L)
    hv = max(_redondear(L / 12), 0.30)
    bv = max(0.25, _redondear(hv / 2))
    Av, Ivf, Ivd, Jv = rect(bv, hv)
    Ac, Ic, _, Jc = rect(c, c)
    nodos, els, apoyos, dia, mem, pisos = [], [], {}, [], [], []
    prev = None
    for nv in range(N + 1):
        fila = {}
        for x in xs:
            for y in ys:
                fila[(x, y)] = len(nodos)
                nodos.append(Nodo3D(x, y, nv * H))
        for w, (d, a, b) in enumerate(muros):
            fila[("muro", w)] = len(nodos)
            nodos.append(Nodo3D((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, nv * H))
        if nv == 0:
            apoyos.update({k: (True,) * 6 for k in fila.values()})
        else:
            for p, k in fila.items():
                if p[0] == "muro":
                    d, a, b = muros[p[1]]
                    A, Iy, Iz, J, Ip = prop_muro(d, L, N, corte)
                    els.append(("muro", nv, p, Elemento3D(prev[p], k, EC, GC, A, Iy, Iz, J)))
                    for extremo in (a, b):       # brazos rígidos en el plano del muro
                        els.append(("brazo", nv, p, Elemento3D(k, fila[extremo], EC, GC, RIGIDO_BRAZO * A,
                                                               RIGIDO_BRAZO * Ip, RIGIDO_BRAZO * Ip, RIGIDO_BRAZO * Ip)))
                else:
                    els.append(("col", nv, p, Elemento3D(prev[p], k, EC, GC, Ac, 0.70 * Ic, 0.70 * Ic, Jc)))
            if sistema == "portico_muros":
                for y in ys:
                    for a, b in zip(xs, xs[1:]):
                        if ((a, y), (b, y)) not in bahias_muro:
                            els.append(("viga", nv, None, Elemento3D(fila[(a, y)], fila[(b, y)], EC, GC, Av, 0.35 * Ivd, 0.35 * Ivf, Jv)))
                for x in xs:
                    for a, b in zip(ys, ys[1:]):
                        if ((x, a), (x, b)) not in bahias_muro:
                            els.append(("viga", nv, None, Elemento3D(fila[(x, a)], fila[(x, b)], EC, GC, Av, 0.35 * Ivd, 0.35 * Ivf, Jv)))
            if rigido:
                dia.append(Diafragma(f"P{nv}", tuple(fila.values()), xs[-1] / 2, ys[-1] / 2))
            else:
                for i in range(NX):
                    for j in range(ny):
                        mem.append(Membrana((fila[(xs[i], ys[j])], fila[(xs[i + 1], ys[j])], fila[(xs[i + 1], ys[j + 1])],
                                             fila[(xs[i], ys[j + 1])]), fe * EC, NU, t))
            pisos.append(fila)
        prev = fila
    m = Portico3D(nodos, [e for *_, e in els], apoyos, dia, mem)
    return m, els, pisos, xs, ys, muros


def fuerzas_piso(gp, N):
    alturas = tuple(H * (i + 1) for i in range(N))
    T = gp.cu(AA, gp.coef_fv(AA, PERFIL)) * gp.periodo_aproximado(alturas[-1], "muros")
    return list(gp.distribuir_fuerzas(1000.0, tuple(1.0 for _ in range(N)), alturas, T))


def respuesta(mod, fs, direccion, rigido):
    """Cortantes de muro en la dirección de la carga, derivas por línea vertical y razón A.3.6.7.2(a) por piso."""
    m, els, pisos, xs, ys, muros = mod
    d = 0 if direccion == "x" else 1
    if rigido:
        caso = Caso3D(direccion, maestros={f"P{i + 1}": ((F, 0, 0) if d == 0 else (0, F, 0)) for i, F in enumerate(fs)})
    else:
        lx, ly = xs[-1], ys[-1]
        nod = {}
        for i, F in enumerate(fs):
            for p, k in pisos[i].items():
                if p[0] == "muro":
                    continue
                x, y = p
                tx = (0.5 if x in (0, lx) else 1.0) / (len(xs) - 1)
                ty = (0.5 if y in (0, ly) else 1.0) / (len(ys) - 1)
                v = [0.0] * 6
                v[d] = F * tx * ty
                nod[k] = tuple(v)
        caso = Caso3D(direccion, nodales=nod)
    r = m.resolver(caso)
    comp = 1 if d == 0 else 2
    v_muro = {}
    for idx, (tipo, nv, p, _) in enumerate(els):
        if tipo == "muro" and muros[p[1]][0] == direccion:
            v_muro[(nv, p)] = float(r.f_extremos[idx][comp])
    deriva, razon = {}, {}
    for nv, fila in enumerate(pisos, start=1):
        abajo = pisos[nv - 2] if nv > 1 else None
        for p, k in fila.items():
            u0 = r.u[abajo[p], d] if abajo else 0.0
            deriva[(nv, p)] = float(r.u[k, d] - u0)
        us = [abs(r.u[k, d]) for p, k in fila.items() if p[0] != "muro"]
        razon[nv] = float(max(us) / (sum(us) / len(us)))
    return v_muro, deriva, razon


def _err_por_piso(vr: dict, vs: dict) -> float:
    peor = 0.0
    for nv in {k[0] for k in vr}:
        ks = [k for k in vr if k[0] == nv]
        ref = max(abs(vr[k]) for k in ks)
        if ref > 0:
            peor = max(peor, max(abs(vs[k] - vr[k]) for k in ks) / ref)
    return peor


def _err_deriva(dr: dict, ds: dict) -> float:
    peor = 0.0
    for nv in {k[0] for k in dr}:
        ks = [k for k in dr if k[0] == nv]
        a, b = max(abs(dr[k]) for k in ks), max(abs(ds[k]) for k in ks)
        peor = max(peor, abs(b - a) / a)
    return peor


def evaluar(gp, sistema, disp, N, L, ny, t, fe, corte=False):
    fs = fuerzas_piso(gp, N)
    mr = modelo(sistema, disp, N, L, ny, t, True, fe, corte)
    ms = modelo(sistema, disp, N, L, ny, t, False, fe, corte)
    fila = {"sistema": sistema, "disposicion": disp, "N": N, "L": L, "ny": ny, "aspecto": ny / NX, "t": t}
    em = []
    for d in ("x", "y"):
        vr, dr, _ = respuesta(mr, fs, d, True)
        vs, ds, rz = respuesta(ms, fs, d, False)
        fila[f"error_V_{d}"] = _err_por_piso(vr, vs)
        fila[f"error_deriva_{d}"] = _err_deriva(dr, ds)
        fila[f"razon_A3672a_{d}"] = max(rz.values())
        em += [fila[f"error_V_{d}"], fila[f"error_deriva_{d}"]]
    fila["error_max"] = max(em)
    fila["flexible_A3672a"] = bool(max(fila["razon_A3672a_x"], fila["razon_A3672a_y"]) > 2.0)
    return fila


def resumen(filas):
    n = len(filas)
    if n == 0:
        return {"n": 0}
    k = sum(f["error_max"] >= UMBRAL for f in filas)
    ic = wilson(k, n)
    ver = "CONFIRMADA" if ic[1] < 0.10 else ("REFUTADA" if ic[0] > 0.10 else "NO CONCLUYENTE")
    errs = sorted(f["error_max"] for f in filas)
    return {"n": n, "n_error_mayor_igual_5pct": int(k), "proporcion": k / n, "ic95_wilson": ic, "veredicto": ver,
            "p_binomial_H0_pi_ge_010": float(binom.cdf(k, n, 0.10)),
            "error_mediana": errs[n // 2], "error_max": errs[-1],
            "n_flexibles_A3672a": int(sum(f["flexible_A3672a"] for f in filas))}


def dominios_candidatos():
    """Familia de dominios fijada en el prerregistro: aspecto ≤ a, t ≥ t0, N ≤ n0, disposición en S."""
    for a, t0, n0, S in itertools.product((1.0, 2.0, 8 / 3), (0.05, 0.10, 0.15), (3, 6, 10),
                                          (DISPOSICIONES, ("extremos",), ("nucleo",), ("extremos_centro",),
                                           ("extremos", "extremos_centro"))):
        yield {"aspecto_max": a, "t_min": t0, "N_max": n0, "disposiciones": list(S)}


def en_dominio(f, D):
    return (f["aspecto"] <= D["aspecto_max"] + 1e-9 and f["t"] >= D["t_min"] - 1e-9 and f["N"] <= D["N_max"]
            and f["disposicion"] in D["disposiciones"])


def elegir_dominio(filas):
    """El dominio candidato con más edificios en que se cumplen las dos condiciones:
    - proporción observada ≤ 5 %;
    - límite superior de Wilson < 0,10.
    Empates: más disposiciones, luego mayor aspecto."""
    mejor = None
    for D in dominios_candidatos():
        sub = [f for f in filas if en_dominio(f, D)]
        if len(sub) < 30:
            continue
        r = resumen(sub)
        if r["proporcion"] <= 0.05 and r["ic95_wilson"][1] < 0.10:
            clave = (r["n"], len(D["disposiciones"]), D["aspecto_max"])
            if mejor is None or clave > mejor[0]:
                mejor = (clave, D, r)
    return None if mejor is None else {"dominio": mejor[1], "busqueda": mejor[2]}


def malla(g):
    return list(itertools.product(SISTEMAS, DISPOSICIONES, g["N"], g["L"], g["NY"], g["t"]))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    gp = _geopot()
    if "--conteo" in sys.argv:
        t0 = time.time()
        m, *_ = modelo("portico_muros", "extremos_centro", 10, 8.0, 9, 0.05, False, 0.5)
        print("búsqueda:", len(malla(BUSQUEDA)), "| held-out:", len(malla(HELDOUT)), "| nodos del mayor:", len(m.nodos),
              "| cond:", f"{m.numero_condicion():.2e}", "| tiempo de un modelo:", round(time.time() - t0, 1), "s")
        return
    out = {"prerregistro": "validacion/PRERREGISTRO_HE5B_MUROS_607.md"}
    corridas = [("principal", 0.5, False), ("sens_025", 0.25, False), ("sens_100", 1.0, False), ("sens_corte", 0.5, True)]
    for nombre, fe, corte in corridas:
        t0 = time.time()
        filas = [evaluar(gp, *p, fe, corte) for p in malla(BUSQUEDA)]
        held = [evaluar(gp, *p, fe, corte) for p in malla(HELDOUT)] if nombre == "principal" else []
        res = {"factor_E_losa": fe, "correccion_corte_muro": corte}
        for s in SISTEMAS:
            fs_ = [f for f in filas if f["sistema"] == s]
            prin = [f for f in fs_ if f["aspecto"] < 3]
            r = {"resumen_aspecto_menor_3": resumen(prin), "resumen_aspecto_3": resumen([f for f in fs_ if f["aspecto"] == 3]),
                 "por_disposicion": {d: resumen([f for f in prin if f["disposicion"] == d]) for d in DISPOSICIONES},
                 "por_espesor": {str(t): resumen([f for f in prin if f["t"] == t]) for t in BUSQUEDA["t"]},
                 "por_aspecto": {f"{a / NX:.2f}": resumen([f for f in fs_ if f["ny"] == a]) for a in BUSQUEDA["NY"]},
                 "por_pisos": {str(n): resumen([f for f in prin if f["N"] == n]) for n in BUSQUEDA["N"]}}
            if nombre == "principal":
                dom = elegir_dominio(prin)
                r["dominio"] = dom
                if dom:
                    hs = [f for f in held if f["sistema"] == s and en_dominio(f, dom["dominio"])]
                    rh = resumen(hs)
                    r["heldout_en_dominio"] = rh
                    r["dominio_confirmado"] = bool(rh.get("n", 0) >= 30 and rh["proporcion"] <= 0.05
                                                   and rh["ic95_wilson"][1] < 0.10
                                                   and rh["p_binomial_H0_pi_ge_010"] < ALFA_HOLM)
                r["heldout_todo"] = resumen([f for f in held if f["sistema"] == s and f["aspecto"] < 3])
            res[s] = r
        res["edificios"] = filas
        if held:
            res["edificios_heldout"] = held
        out[nombre] = res
        print(nombre, round(time.time() - t0), "s",
              {s: res[s]["resumen_aspecto_menor_3"] for s in SISTEMAS}, flush=True)
        SALIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
