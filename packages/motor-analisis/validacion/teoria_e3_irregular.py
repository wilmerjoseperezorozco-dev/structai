"""Teoría E, prueba E3 (#642): ¿R_piso sigue decidiendo en plantas irregulares y núcleos reales?

Prerregistro: validacion/PRERREGISTRO_TEORIA_E3.md (publicado antes de generar estos edificios).

Irregularidades (NSR-10 Tabla A.3-6, p. A-50): planta en L (retroceso en esquina, 2P), abertura de losa
(discontinuidad del diafragma, 3P) y muros asimétricos o núcleo excéntrico (torsional, 1P).

R_piso se aplica tal como lo haría un ingeniero a mano, con la regla general congelada en `r_piso_general`:
- apoyos = posiciones de los muros paralelos a la carga sobre el eje perpendicular;
- luz y peralte = rectángulo envolvente de la planta (la L y la abertura NO se descuentan);
- n_muros = muros paralelos a la carga; R* = 0,008451, reajustado con esta regla sobre los datos de HE5b2 (teoria_e3_ajuste.json).
Fe de erratas: `teoria_e_rigidez.soportes` (E1/E2) corría un vano los muros del núcleo con ny impar y el muro central de
extremos_centro con ny par; esta regla lee la posición real de los muros.

Uso:  python -I validacion/teoria_e3_irregular.py          -> teoria_e3_resultados.json
"""
from __future__ import annotations

import itertools
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
sys.path.insert(0, str(AQUI))

import he5b_muros_607 as hm  # noqa: E402
import he5b2_muros_607 as h2  # noqa: E402
import teoria_e_rigidez as te  # noqa: E402
from he6_qi_deriva import EC, GC, H, c_inicial, rect, _redondear  # noqa: E402
from src.portico3d import Caso3D, Diafragma, Elemento3D, Membrana, Nodo3D, Portico3D  # noqa: E402

SALIDA = AQUI / "teoria_e3_resultados.json"
NX = 3
FORMAS = ("rectangular", "L")
DISPOSICIONES = ("extremos", "nucleo", "nucleo_excentrico", "asimetrico")
ABERTURA = (False, True)
MALLA = {"N": (4, 8), "L": (5.0, 6.5), "NY": (4, 6), "t": (0.08, 0.12)}
FE, TW = 0.5, 0.20


def vanos(forma: str, ny: int) -> set[tuple[int, int]]:
    """Vanos (i, j) con losa. La L quita el último vano en X de la mitad superior en Y."""
    todos = {(i, j) for i in range(NX) for j in range(ny)}
    if forma == "L":
        todos -= {(NX - 1, j) for j in range(math.ceil(ny / 2), ny)}
    return todos


def muros_irr(disp: str, L: float, ny: int):
    """(dirección, extremo a, extremo b) de cada muro de un vano."""
    lx, ly = NX * L, ny * L
    j = (ny - 2) // 2
    if disp == "extremos":
        return [("x", (L, 0.0), (2 * L, 0.0)), ("x", (L, ly), (2 * L, ly)),
                ("y", (0.0, j * L), (0.0, (j + 1) * L)), ("y", (lx, j * L), (lx, (j + 1) * L))]
    if disp == "nucleo":
        return [("x", (L, j * L), (2 * L, j * L)), ("x", (L, (j + 1) * L), (2 * L, (j + 1) * L)),
                ("y", (L, j * L), (L, (j + 1) * L)), ("y", (2 * L, j * L), (2 * L, (j + 1) * L))]
    if disp == "nucleo_excentrico":          # caja de escaleras y ascensor contra el borde x = 0
        return [("x", (0.0, j * L), (L, j * L)), ("x", (0.0, (j + 1) * L), (L, (j + 1) * L)),
                ("y", (0.0, j * L), (0.0, (j + 1) * L)), ("y", (L, j * L), (L, (j + 1) * L))]
    if disp == "asimetrico":                 # muros solo en dos bordes (x = 0 y y = 0): torsión en planta
        return [("x", (0.0, 0.0), (L, 0.0)), ("x", (L, 0.0), (2 * L, 0.0)),
                ("y", (0.0, 0.0), (0.0, L)), ("y", (0.0, j * L), (0.0, (j + 1) * L))]
    raise ValueError(disp)


def vano_abierto(disp: str, ny: int) -> tuple[int, int]:
    """Vano sin losa: el hueco del núcleo (ascensor) o un vano de escalera junto al centro."""
    j = (ny - 2) // 2
    return {"nucleo": (1, j), "nucleo_excentrico": (0, j)}.get(disp, (1, j + 1))


def r_piso_general(muros, d: str, N: int, L: float, ny: int, t: float, fe: float, tw: float) -> float:
    """Regla general congelada: apoyos en los muros paralelos a la carga, rectángulo envolvente."""
    if d == "y":
        S, B = NX * L, ny * L
        sop = sorted({round((a[0] + b[0]) / 2, 9) for dd, a, b in muros if dd == "y"})
    else:
        S, B = ny * L, NX * L
        sop = sorted({round((a[1] + b[1]) / 2, 9) for dd, a, b in muros if dd == "x"})
    nw = sum(1 for dd, *_ in muros if dd == d)
    c = te.flecha_viga(S, B, t, fe * EC, sop) / S
    F = np.arange(1, N + 1, dtype=float)
    F *= 1000.0 / F.sum()
    EI = nw * EC * hm.FC_MURO * tw * L**3 / 12
    salto = c * np.abs(np.diff(np.concatenate([[0.0], F])))
    return float(salto.max() / te.deriva_muro_max(N, EI, F))


def modelo_irr(sistema, forma, disp, abertura, N, L, ny, t, rigido, fe=FE, tw=TW):
    xs = [L * i for i in range(NX + 1)]
    ys = [L * j for j in range(ny + 1)]
    vs = vanos(forma, ny)
    losa = vs - ({vano_abierto(disp, ny)} if abertura else set())
    puntos = sorted({(xs[i + di], ys[j + dj]) for i, j in vs for di in (0, 1) for dj in (0, 1)})
    muros = muros_irr(disp, L, ny)
    bahias_muro = {(a, b) for _, a, b in muros} | {(b, a) for _, a, b in muros}
    area = {p: 0.0 for p in puntos}
    for i, j in vs:                              # área tributaria: 1/4 de cada vano con piso
        for di in (0, 1):
            for dj in (0, 1):
                area[(xs[i + di], ys[j + dj])] += L * L / 4
    a_tot = sum(area.values())
    xcm = sum(p[0] * a for p, a in area.items()) / a_tot
    ycm = sum(p[1] * a for p, a in area.items()) / a_tot
    c = c_inicial(N, L)
    hv = max(_redondear(L / 12), 0.30)
    bv = max(0.25, _redondear(hv / 2))
    Av, Ivf, Ivd, Jv = rect(bv, hv)
    Ac, Ic, _, Jc = rect(c, c)
    hm_tw = hm.TW
    hm.TW = tw
    try:
        props = {w: hm.prop_muro(d, L, N, False) for w, (d, _, _) in enumerate(muros)}
    finally:
        hm.TW = hm_tw
    nodos, els, apoyos, dia, mem, pisos = [], [], {}, [], [], []
    prev = None
    vigas = [((a, y), (b, y)) for y in ys for a, b in zip(xs, xs[1:])] + [((x, a), (x, b)) for x in xs for a, b in zip(ys, ys[1:])]
    vigas = [(p, q) for p, q in vigas if p in area and q in area]
    for nv in range(N + 1):
        fila = {}
        for p in puntos:
            fila[p] = len(nodos)
            nodos.append(Nodo3D(p[0], p[1], nv * H))
        for w, (d, a, b) in enumerate(muros):
            fila[("muro", w)] = len(nodos)
            nodos.append(Nodo3D((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, nv * H))
        if nv == 0:
            apoyos.update({k: (True,) * 6 for k in fila.values()})
        else:
            for p, k in fila.items():
                if p[0] == "muro":
                    d, a, b = muros[p[1]]
                    A, Iy, Iz, J, Ip = props[p[1]]
                    els.append(("muro", nv, p, Elemento3D(prev[p], k, EC, GC, A, Iy, Iz, J)))
                    for extremo in (a, b):
                        R = hm.RIGIDO_BRAZO
                        els.append(("brazo", nv, p, Elemento3D(k, fila[extremo], EC, GC, R * A, R * Ip, R * Ip, R * Ip)))
                else:
                    els.append(("col", nv, p, Elemento3D(prev[p], k, EC, GC, Ac, 0.70 * Ic, 0.70 * Ic, Jc)))
            if sistema == "portico_muros":
                for p, q in vigas:
                    if (p, q) not in bahias_muro:
                        els.append(("viga", nv, None, Elemento3D(fila[p], fila[q], EC, GC, Av, 0.35 * Ivd, 0.35 * Ivf, Jv)))
            if rigido:
                dia.append(Diafragma(f"P{nv}", tuple(fila.values()), xcm, ycm))
            else:
                for i, j in sorted(losa):
                    mem.append(Membrana((fila[(xs[i], ys[j])], fila[(xs[i + 1], ys[j])], fila[(xs[i + 1], ys[j + 1])],
                                         fila[(xs[i], ys[j + 1])]), fe * EC, hm.NU, t))
            pisos.append(fila)
        prev = fila
    m = Portico3D(nodos, [e for *_, e in els], apoyos, dia, mem)
    return m, els, pisos, area, a_tot, muros


def respuesta_irr(mod, fs, direccion, rigido):
    m, els, pisos, area, a_tot, muros = mod
    d = 0 if direccion == "x" else 1
    if rigido:
        caso = Caso3D(direccion, maestros={f"P{i + 1}": ((F, 0, 0) if d == 0 else (0, F, 0)) for i, F in enumerate(fs)})
    else:
        nod = {}
        for i, F in enumerate(fs):
            for p, k in pisos[i].items():
                if p[0] == "muro":
                    continue
                v = [0.0] * 6
                v[d] = F * area[p] / a_tot
                nod[k] = tuple(v)
        caso = Caso3D(direccion, nodales=nod)
    r = m.resolver(caso)
    comp = 1 if d == 0 else 2
    v_muro = {(nv, p): float(r.f_extremos[idx][comp]) for idx, (tipo, nv, p, _) in enumerate(els)
              if tipo == "muro" and muros[p[1]][0] == direccion}
    deriva, razon = {}, {}
    for nv, fila in enumerate(pisos, start=1):
        abajo = pisos[nv - 2] if nv > 1 else None
        for p, k in fila.items():
            deriva[(nv, p)] = float(r.u[k, d] - (r.u[abajo[p], d] if abajo else 0.0))
        us = [abs(r.u[k, d]) for p, k in fila.items() if p[0] != "muro"]
        razon[nv] = float(max(us) / (sum(us) / len(us)))
    return v_muro, deriva, razon


def evaluar(gp, sistema, forma, disp, abertura, N, L, ny, t):
    fs = hm.fuerzas_piso(gp, N)
    vb = sum(fs)
    mr = modelo_irr(sistema, forma, disp, abertura, N, L, ny, t, True)
    ms = modelo_irr(sistema, forma, disp, abertura, N, L, ny, t, False)
    fila = {"sistema": sistema, "forma": forma, "disposicion": disp, "abertura": abertura, "N": N, "L": L, "ny": ny,
            "t": t, "fe": FE, "tw": TW}
    for d in ("x", "y"):
        vr, dr, _ = respuesta_irr(mr, fs, d, True)
        vs, ds, rz = respuesta_irr(ms, fs, d, False)
        fila[f"error_V_{d}"] = h2.err_cortante_norm(vr, vs, vb)
        fila[f"error_deriva_{d}"] = h2.err_deriva_norm(dr, ds)
        fila[f"razon_A3672a_{d}"] = max(rz.values())
        fila[f"R_piso_{d}"] = r_piso_general(mr[5], d, N, L, ny, t, FE, TW)
    return fila


def criterios(edificios: list[dict], r_estrella: float) -> dict:
    """Mismos criterios E1/E2 de la prueba anterior (te.criterios), con R_piso de la regla general."""
    rng = np.random.default_rng(te.SEMILLA)
    ed, lr, rz, y = [], [], [], []
    for n, f in enumerate(edificios):
        for di in "xy":
            ed.append(n)
            lr.append(math.log(f[f"R_piso_{di}"]))
            rz.append(f[f"razon_A3672a_{di}"])
            y.append(max(f[f"error_V_{di}"], f[f"error_deriva_{di}"]) >= hm.UMBRAL)
    ed, lr, rz, y = map(np.array, (ed, lr, rz, y))
    auc_r, auc_z = te.auc(lr[y], lr[~y]), te.auc(rz[y], rz[~y])
    pred = lr > math.log(r_estrella)
    sens, esp = float(pred[y].mean()), float((~pred[~y]).mean())
    br, bd = [], []
    for _ in range(te.B_BOOT):
        s = rng.integers(0, len(edificios), size=len(edificios))
        idx = np.concatenate([np.flatnonzero(ed == i) for i in s])
        yy = y[idx]
        if yy.all() or (~yy).all():
            continue
        a1 = te.auc(lr[idx][yy], lr[idx][~yy])
        br.append(a1)
        bd.append(a1 - te.auc(rz[idx][yy], rz[idx][~yy]))
    li_r, li_d = float(np.percentile(br, 2.5)), float(np.percentile(bd, 2.5))
    bacc = (sens + esp) / 2
    return {"n_edificios": len(edificios), "n_filas": int(len(y)), "n_error_ge_5pct": int(y.sum()),
            "E3_1": {"auc_R_piso": auc_r, "ic95": [li_r, float(np.percentile(br, 97.5))], "sensibilidad": sens,
                     "especificidad": esp, "exactitud_balanceada": bacc,
                     "cumple": bool(auc_r >= te.AUC_MIN and li_r > te.AUC_LI_MIN and bacc >= te.BACC_MIN)},
            "E3_2": {"auc_razon_A3672a_MEF": auc_z, "delta_auc": auc_r - auc_z,
                     "ic95_delta": [li_d, float(np.percentile(bd, 97.5))], "cumple": bool(li_d > -te.MARGEN_NI)},
            "replicas_validas": len(br)}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    aj = json.loads((AQUI / "teoria_e3_ajuste.json").read_text(encoding="utf-8"))
    gp = hm._geopot()
    t0 = time.time()
    edificios = [evaluar(gp, s, fo, d, ab, *v) for s, fo, d, ab, v in
                 itertools.product(hm.SISTEMAS, FORMAS, DISPOSICIONES, ABERTURA, itertools.product(*MALLA.values()))]
    res = {"prerregistro": "validacion/PRERREGISTRO_TEORIA_E3.md", "R_estrella": aj["R_estrella"],
           "segundos": round(time.time() - t0), **criterios(edificios, aj["R_estrella"]), "edificios": edificios}
    SALIDA.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "edificios"}, ensure_ascii=False, indent=1, default=float))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
