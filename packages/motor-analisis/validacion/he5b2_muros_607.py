"""#607, HE5b2: diafragma rígido frente a semirrígido en sistemas con muros, con métrica normalizada.

Prerregistro: validacion/PRERREGISTRO_HE5B2_MUROS_607.md (comentario 7537309762 de #607), fijado antes de correr.
Reutiliza el modelo de HE5b (he5b_muros_607.py) sin cambios y agrega:
- métrica nueva: cortante de muro / cortante basal y deriva / deriva máxima del edificio;
- held-out nuevo, disjunto de la búsqueda y del held-out de HE5b;
- sensibilidad de malla: losa con 2×2 membranas QM6 por vano (solo semirrígido, solo held-out).

Uso:
  python -I validacion/he5b2_muros_607.py --conteo     # tamaños y tiempo; no compara
  python -I validacion/he5b2_muros_607.py              # -> he5b2_muros_607_resultados.json
"""
from __future__ import annotations

import itertools
import json
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

import he5b_muros_607 as hm  # noqa: E402
from he5b_muros_607 import Caso3D, Membrana, Nodo3D, Portico3D  # noqa: E402

SALIDA = AQUI / "he5b2_muros_607_resultados.json"
HELDOUT2 = {"N": (5, 7, 9), "L": (4.5, 5.5, 6.5, 7.5), "NY": (4, 5, 6, 7, 8), "t": (0.07, 0.09, 0.13)}
ALFA_HOLM = 0.05 / 29
UMBRAL = hm.UMBRAL


# --- métrica nueva -------------------------------------------------------------------------------------------

def err_cortante_norm(vr: dict, vs: dict, v_basal: float) -> float:
    """máx sobre pisos y muros paralelos a la carga de |V_semi − V_rígido| / V_basal."""
    return max(abs(vs[k] - vr[k]) for k in vr) / v_basal


def err_deriva_norm(dr: dict, ds: dict) -> float:
    """máx sobre pisos de |máx_líneas Δ_semi − máx_líneas Δ_rígido| / máx_pisos máx_líneas Δ_rígido."""
    pisos = sorted({k[0] for k in dr})
    a = {nv: max(abs(dr[k]) for k in dr if k[0] == nv) for nv in pisos}
    b = {nv: max(abs(ds[k]) for k in ds if k[0] == nv) for nv in pisos}
    return max(abs(b[nv] - a[nv]) for nv in pisos) / max(a.values())


# --- malla fina 2×2 ------------------------------------------------------------------------------------------

def _rd(p):
    return (round(p[0], 6), round(p[1], 6))


def modelo_fino(sistema, disp, N, L, ny, t, fe):
    """Semirrígido con 2×2 membranas por vano. Los nodos de medio borde de un vano con muro son el nodo del muro.
    Los nodos que solo tienen losa se restringen fuera del plano (uz, rx, ry, rz): la QM6 no aporta esos grados."""
    m, els, pisos, xs, ys, muros = hm.modelo(sistema, disp, N, L, ny, t, False, fe)
    nodos = list(m.nodos)
    apoyos = dict(m.apoyos)
    finos = []
    xf = [round(L * i / 2, 6) for i in range(2 * hm.NX + 1)]
    yf = [round(L * j / 2, 6) for j in range(2 * ny + 1)]
    mem = []
    for nv, fila in enumerate(pisos, start=1):
        malla = {}
        for (d, a, b), w in zip(muros, range(len(muros))):
            malla[_rd(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))] = fila[("muro", w)]
        for p, k in fila.items():
            if p[0] != "muro":
                malla[_rd(p)] = k
        for x in xf:
            for y in yf:
                if (x, y) not in malla:
                    malla[(x, y)] = len(nodos)
                    nodos.append(Nodo3D(x, y, nv * hm.H))
                    apoyos[malla[(x, y)]] = (False, False, True, True, True, True)
        for i in range(2 * hm.NX):
            for j in range(2 * ny):
                mem.append(Membrana((malla[(xf[i], yf[j])], malla[(xf[i + 1], yf[j])], malla[(xf[i + 1], yf[j + 1])],
                                     malla[(xf[i], yf[j + 1])]), fe * hm.EC, hm.NU, t))
        finos.append(malla)
    mf = Portico3D(nodos, m.elementos, apoyos, [], mem)
    return mf, els, pisos, xs, ys, muros, finos, xf, yf


def cargas_finas(finos, xf, yf, fs, d):
    """Fuerza de cada piso repartida por área tributaria en la malla fina."""
    lx, ly = xf[-1], yf[-1]
    nod = {}
    for F, malla in zip(fs, finos):
        for (x, y), k in malla.items():
            tx = (0.5 if x in (0, lx) else 1.0) / (len(xf) - 1)
            ty = (0.5 if y in (0, ly) else 1.0) / (len(yf) - 1)
            v = [0.0] * 6
            v[d] = F * tx * ty
            nod[k] = tuple(v)
    return nod


def respuesta_fina(modf, fs, direccion):
    m, els, pisos, xs, ys, muros, finos, xf, yf = modf
    d = 0 if direccion == "x" else 1
    r = m.resolver(Caso3D(direccion, nodales=cargas_finas(finos, xf, yf, fs, d)))
    comp = 1 if d == 0 else 2
    v_muro = {(nv, p): float(r.f_extremos[idx][comp])
              for idx, (tipo, nv, p, _) in enumerate(els) if tipo == "muro" and muros[p[1]][0] == direccion}
    deriva, razon = {}, {}
    for nv, fila in enumerate(pisos, start=1):
        abajo = pisos[nv - 2] if nv > 1 else None
        for p, k in fila.items():
            deriva[(nv, p)] = float(r.u[k, d] - (r.u[abajo[p], d] if abajo else 0.0))
        us = [abs(r.u[k, d]) for p, k in fila.items() if p[0] != "muro"]
        razon[nv] = float(max(us) / (sum(us) / len(us)))
    return v_muro, deriva, razon


# --- evaluación ----------------------------------------------------------------------------------------------

def evaluar(gp, sistema, disp, N, L, ny, t, fe, fino=False):
    fs = hm.fuerzas_piso(gp, N)
    vb = sum(fs)
    mr = hm.modelo(sistema, disp, N, L, ny, t, True, fe)
    ms = modelo_fino(sistema, disp, N, L, ny, t, fe) if fino else hm.modelo(sistema, disp, N, L, ny, t, False, fe)
    fila = {"sistema": sistema, "disposicion": disp, "N": N, "L": L, "ny": ny, "aspecto": ny / hm.NX, "t": t,
            "malla": "2x2" if fino else "1x1"}
    em, ev = [], []
    for d in ("x", "y"):
        vr, dr, _ = hm.respuesta(mr, fs, d, True)
        vs, ds, rz = respuesta_fina(ms, fs, d) if fino else hm.respuesta(ms, fs, d, False)
        fila[f"error_V_{d}"] = err_cortante_norm(vr, vs, vb)
        fila[f"error_deriva_{d}"] = err_deriva_norm(dr, ds)
        fila[f"razon_A3672a_{d}"] = max(rz.values())
        fila[f"viejo_V_{d}"] = hm._err_por_piso(vr, vs)
        fila[f"viejo_deriva_{d}"] = hm._err_deriva(dr, ds)
        em += [fila[f"error_V_{d}"], fila[f"error_deriva_{d}"]]
        ev += [fila[f"viejo_V_{d}"], fila[f"viejo_deriva_{d}"]]
    fila["error_max"] = max(em)
    fila["error_max_viejo"] = max(ev)
    fila["flexible_A3672a"] = bool(max(fila["razon_A3672a_x"], fila["razon_A3672a_y"]) > 2.0)
    return fila


def resumen(filas):
    r = hm.resumen(filas)
    if r.get("n"):
        r["norma_permite_rigido_y_error_ge_5pct"] = int(sum((not f["flexible_A3672a"]) and f["error_max"] >= UMBRAL
                                                            for f in filas))
    return r


def confirmado(rh):
    return bool(rh.get("n", 0) >= 30 and rh["proporcion"] <= 0.05 and rh["ic95_wilson"][1] < 0.10
                and rh["p_binomial_H0_pi_ge_010"] < ALFA_HOLM)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    gp = hm._geopot()
    held_malla = hm.malla(HELDOUT2)
    if "--conteo" in sys.argv:
        t0 = time.time()
        mf = modelo_fino("portico_muros", "extremos_centro", 9, 7.5, 8, 0.07, 0.5)
        print("búsqueda:", len(hm.malla(hm.BUSQUEDA)), "| held-out nuevo:", len(held_malla),
              "| nodos del mayor fino:", len(mf[0].nodos), "| tiempo de uno fino:", round(time.time() - t0, 1), "s")
        return
    out = {"prerregistro": "validacion/PRERREGISTRO_HE5B2_MUROS_607.md", "alfa_holm": ALFA_HOLM}
    for nombre, fe in (("principal", 0.5), ("sens_025", 0.25), ("sens_100", 1.0)):
        t0 = time.time()
        filas = [evaluar(gp, *p, fe) for p in hm.malla(hm.BUSQUEDA)]
        res = {"factor_E_losa": fe}
        held, held_f = [], []
        if nombre == "principal":
            held = [evaluar(gp, *p, fe) for p in held_malla]
            print("held-out 1x1 listo", round(time.time() - t0), "s", flush=True)
            held_f = [evaluar(gp, *p, fe, fino=True) for p in held_malla]
        for s in hm.SISTEMAS:
            prin = [f for f in filas if f["sistema"] == s and f["aspecto"] < 3]
            r = {"resumen_aspecto_menor_3": resumen(prin),
                 "por_disposicion": {d: resumen([f for f in prin if f["disposicion"] == d]) for d in hm.DISPOSICIONES},
                 "por_espesor": {str(t): resumen([f for f in prin if f["t"] == t]) for t in hm.BUSQUEDA["t"]},
                 "por_pisos": {str(n): resumen([f for f in prin if f["N"] == n]) for n in hm.BUSQUEDA["N"]}}
            if nombre == "principal":
                hs = [f for f in held if f["sistema"] == s]
                hf = [f for f in held_f if f["sistema"] == s]
                r["heldout_todo_1x1"] = resumen(hs)
                r["heldout_todo_2x2"] = resumen(hf)
                dom = hm.elegir_dominio(prin)
                r["dominio"] = dom
                if dom:
                    rh = resumen([f for f in hs if hm.en_dominio(f, dom["dominio"])])
                    rf = resumen([f for f in hf if hm.en_dominio(f, dom["dominio"])])
                    r["heldout_en_dominio_1x1"], r["heldout_en_dominio_2x2"] = rh, rf
                    r["dominio_confirmado_1x1"], r["dominio_confirmado_2x2"] = confirmado(rh), confirmado(rf)
                    r["sensible_a_malla"] = r["dominio_confirmado_1x1"] != r["dominio_confirmado_2x2"]
                    r["dominio_confirmado"] = r["dominio_confirmado_1x1"] and not r["sensible_a_malla"]
                else:
                    r["sensible_a_malla"] = r["heldout_todo_1x1"]["veredicto"] != r["heldout_todo_2x2"]["veredicto"]
                    r["dominio_confirmado"] = False
            res[s] = r
        res["edificios"] = filas
        if held:
            res["edificios_heldout_1x1"], res["edificios_heldout_2x2"] = held, held_f
        out[nombre] = res
        print(nombre, round(time.time() - t0), "s",
              {s: (res[s]["resumen_aspecto_menor_3"]["n_error_mayor_igual_5pct"], res[s]["resumen_aspecto_menor_3"]["veredicto"],
                   res[s].get("dominio"), res[s].get("dominio_confirmado")) for s in hm.SISTEMAS}, flush=True)
        SALIDA.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
