"""Armaduras planas por el método de los nudos, con el de las secciones y las barras nulas por inspección (#1238).

Cada nudo aporta 2 ecuaciones (ΣFx = 0, ΣFy = 0); las incógnitas son la fuerza axial de cada barra (> 0 tracción) y
las reacciones. Con j nudos, m barras y r reacciones: m + r < 2j o rango incompleto → mecanismo; m + r > 2j con rango
completo → hiperestática (interna o externa); m + r = 2j con rango completo → isostática, solución única. Resolver
todos los nudos a la vez equivale a recorrerlos uno a uno con el método de los nudos, o a cortar con el de secciones.
"""
from __future__ import annotations

import math

import numpy as np

from .schemas import (Abstencion, BarraNulaInspeccion, Determinacion, FuerzaBarra, FuerzaCorte, ReaccionNudo, SeccionArmadura,
                      SolicitudArmadura, ValorArmadura)
from contrato_motor.equilibrio import equilibrio_2d  # noqa: E402  (schemas pone contrato-motor en sys.path)
from .cuerpos import TOL_RANGO, TOL_RESIDUO, _u  # noqa: E402


def resolver(sol: SolicitudArmadura) -> tuple[ValorArmadura, float]:
    nn = len(sol.nudos)
    xy = np.array([[p.x, p.y] for p in sol.nudos], dtype=float)
    lc = max(float(np.ptp(xy, axis=0).max()), 1.0)
    pares = set()
    for k, b in enumerate(sol.barras):
        if b.i >= nn or b.j >= nn:
            raise ValueError(f"Barra {k}: referencia un nudo inexistente")
        if b.i == b.j:
            raise ValueError(f"Barra {k}: une un nudo consigo mismo")
        par = tuple(sorted((b.i, b.j)))
        if par in pares:
            raise ValueError(f"Barra {k}: está repetida (nudos {par[0]} y {par[1]})")
        pares.add(par)
    for k in range(nn):
        for m in range(k + 1, nn):
            if math.hypot(*(xy[k] - xy[m])) <= 1e-9 * lc:
                raise ValueError(f"Los nudos {k} y {m} coinciden")
    if len({a.nudo for a in sol.apoyos}) != len(sol.apoyos):
        raise ValueError("Hay dos apoyos en el mismo nudo")
    for a in sol.apoyos:
        if a.nudo >= nn:
            raise ValueError(f"Apoyo en el nudo inexistente {a.nudo}")
    for c in sol.cargas:
        if c.nudo >= nn:
            raise ValueError(f"Carga en el nudo inexistente {c.nudo}")

    neq = 2 * nn
    cols: list[np.ndarray] = []
    largos = []
    for b in sol.barras:
        e = xy[b.j] - xy[b.i]
        L = float(np.hypot(*e)); e = e / L
        largos.append(L)
        v = np.zeros(neq)
        v[2 * b.i:2 * b.i + 2] = e          # en tracción la barra tira del nudo i hacia j
        v[2 * b.j:2 * b.j + 2] = -e
        cols.append(v)
    meta_r = []
    for a in sol.apoyos:
        dirs = [_u(a.angulo_grados)] if a.tipo == "rodillo" else [np.array([1.0, 0.0]), np.array([0.0, 1.0])]
        for d in dirs:
            v = np.zeros(neq); v[2 * a.nudo:2 * a.nudo + 2] = d
            cols.append(v); meta_r.append((a.nudo, d))
    b = np.zeros(neq)
    for c in sol.cargas:
        b[2 * c.nudo] -= c.fx_kn
        b[2 * c.nudo + 1] -= c.fy_kn
    A = np.column_stack(cols)
    nunk = A.shape[1]
    sv = np.linalg.svd(A, compute_uv=False)
    rango = int(np.sum(sv > TOL_RANGO * sv.max()))
    cond = float(sv.max() / sv[rango - 1]) if rango else math.inf
    m, r, j = len(sol.barras), len(meta_r), nn
    pasos = [f"DCL: {j} nudos, {m} barras, {r} reacciones. Cada nudo: ΣFx = 0 y ΣFy = 0.",
             f"Incógnitas m + r = {m} + {r} = {nunk}; ecuaciones 2j = {neq}; rango de la matriz = {rango}."]
    grado = nunk - neq
    if rango < neq:
        expl = (f"Mecanismo: m + r = {nunk} < 2j = {neq}." if nunk < neq else
                "Geométricamente inestable: aunque m + r ≥ 2j, las barras o reacciones no restringen todos los "
                "movimientos (nudos alineados sin triangulación, reacciones concurrentes o paralelas).")
        pasos.append(expl)
        return ValorArmadura(
            determinacion=Determinacion(clasificacion="inestable", incognitas=nunk, ecuaciones=neq,
                                        rango_matriz_equilibrio=rango, grado_hiperestaticidad=grado, explicacion=expl),
            abstencion=Abstencion(regla="mecanismo", motivo=expl,
                                  que_hacer="Triangule la armadura (cada panel con su diagonal) y restrinja los tres "
                                            "movimientos de cuerpo rígido con apoyos no concurrentes."),
            pasos=pasos), cond
    if nunk > neq:
        expl = (f"Hiperestática de grado {grado}: m + r = {nunk} > 2j = {neq}. La fuerza en las barras redundantes "
                "depende de su rigidez axial (EA).")
        pasos.append(expl)
        return ValorArmadura(
            determinacion=Determinacion(clasificacion="hiperestatica", incognitas=nunk, ecuaciones=neq,
                                        rango_matriz_equilibrio=rango, grado_hiperestaticidad=grado, explicacion=expl),
            abstencion=Abstencion(regla="hiperestatica", motivo=expl,
                                  que_hacer="Quite las barras o apoyos redundantes si sobran, o resuélvala con rigidez "
                                            "(elementos biarticulados, #1240)."),
            pasos=pasos), cond

    x = np.linalg.solve(A, b)
    escala = max(float(np.abs(b).max()), 1e-12)
    res = float(np.abs(A @ x - b).max() / escala) if np.abs(b).max() > 0 else float(np.abs(A @ x - b).max())
    tol_nula = 1e-9 * max(escala, 1.0)
    barras = []
    for k, bb in enumerate(sol.barras):
        f = float(x[k])
        estado = "fuerza_nula" if abs(f) <= tol_nula else ("traccion" if f > 0 else "compresion")
        barras.append(FuerzaBarra(barra=k, i=bb.i, j=bb.j, longitud_m=largos[k], fuerza_kn=0.0 if estado == "fuerza_nula" else f,
                                  estado=estado))
    reac: dict[int, np.ndarray] = {}
    for (nudo, d), val in zip(meta_r, x[m:]):
        reac[nudo] = reac.get(nudo, np.zeros(2)) + d * float(val)
    reacciones = [ReaccionNudo(nudo=k, rx_kn=float(v[0]), ry_kn=float(v[1])) for k, v in sorted(reac.items())]
    eq = equilibrio_2d([(xy[c.nudo][0], xy[c.nudo][1], c.fx_kn, c.fy_kn, 0.0) for c in sol.cargas],
                       [(xy[r.nudo][0], xy[r.nudo][1], r.rx_kn, r.ry_kn, 0.0) for r in reacciones])
    pasos.append("Isostática: se resuelven las 2j ecuaciones de nudo a la vez (equivale al método de los nudos).")
    pasos += [f"Reacción en el nudo {r.nudo}: Rx = {r.rx_kn:.4g} kN, Ry = {r.ry_kn:.4g} kN" for r in reacciones]
    pasos += [f"Barra {fb.barra} ({fb.i}–{fb.j}): {fb.fuerza_kn:.4g} kN, {fb.estado.replace('_', ' ')}" for fb in barras]
    pasos.append(f"Chequeo independiente de la armadura completa: ΣFx = {eq.suma_fx_kn:.3g}, ΣFy = {eq.suma_fy_kn:.3g}, "
                 f"ΣM = {eq.suma_m_knm:.3g} (residuo relativo {eq.residuo_relativo:.1e}).")
    if not eq.cierra or res > TOL_RESIDUO:
        raise ValueError(f"Abstención: el equilibrio no cierra (residuo global {eq.residuo_relativo:.2e}, en nudos "
                         f"{res:.2e}); el sistema está mal condicionado.")
    nulas = [fb.barra for fb in barras if fb.estado == "fuerza_nula"]
    insp = inspeccion_fuerza_nula(sol, xy)
    if not {i.barra for i in insp} <= set(nulas):
        raise ValueError("Abstención: las reglas de inspección marcan como nula una barra con fuerza: revise la geometría")
    if insp:
        pasos.append("Por inspección (sin resolver): " + "; ".join(
            f"barra {i.barra} en el nudo {i.nudo} ({i.regla.replace('_', ' ')})" for i in insp))
    seccion = _secciones(sol, xy, x[:m], reacciones) if sol.corte else None
    if seccion:
        pasos += seccion.pasos
    return ValorArmadura(
        determinacion=Determinacion(clasificacion="isostatica", incognitas=nunk, ecuaciones=neq,
                                    rango_matriz_equilibrio=rango, grado_hiperestaticidad=0,
                                    explicacion="Isostática: m + r = 2j y la matriz de equilibrio tiene rango completo."),
        barras=barras, reacciones=reacciones, barras_fuerza_nula=nulas, fuerza_nula_por_inspeccion=insp,
        seccion=seccion, equilibrio=eq, residuo_nudos_max=res, pasos=pasos), cond


def _colineales(e1: np.ndarray, e2: np.ndarray) -> bool:
    return abs(float(e1[0] * e2[1] - e1[1] * e2[0])) <= 1e-9


def inspeccion_fuerza_nula(sol: SolicitudArmadura, xy: np.ndarray) -> list[BarraNulaInspeccion]:
    """Reglas de nudo, aplicadas una y otra vez quitando las barras ya nulas, en nudos sin carga ni apoyo."""
    cargados = {c.nudo for c in sol.cargas if (c.fx_kn, c.fy_kn) != (0.0, 0.0)} | {a.nudo for a in sol.apoyos}
    activas = set(range(len(sol.barras)))
    salida: list[BarraNulaInspeccion] = []
    cambio = True
    while cambio:
        cambio = False
        for n in range(len(sol.nudos)):
            if n in cargados:
                continue
            inc = [k for k in sorted(activas) if n in (sol.barras[k].i, sol.barras[k].j)]
            dirs = {}
            for k in inc:
                b = sol.barras[k]
                e = xy[b.j if b.i == n else b.i] - xy[n]
                dirs[k] = e / np.hypot(*e)
            nuevas: list[tuple[int, str]] = []
            if len(inc) == 2 and not _colineales(dirs[inc[0]], dirs[inc[1]]):
                nuevas = [(k, "dos_barras_no_colineales") for k in inc]
            elif len(inc) == 3:
                for a_, b_, c_ in ((0, 1, 2), (0, 2, 1), (1, 2, 0)):
                    if _colineales(dirs[inc[a_]], dirs[inc[b_]]) and not _colineales(dirs[inc[a_]], dirs[inc[c_]]):
                        nuevas = [(inc[c_], "tres_barras_dos_colineales")]
                        break
            for k, regla in nuevas:
                salida.append(BarraNulaInspeccion(barra=k, nudo=n, regla=regla))
                activas.discard(k)
                cambio = True
    return salida


def _secciones(sol: SolicitudArmadura, xy: np.ndarray, fuerzas: np.ndarray, reacciones) -> SeccionArmadura:
    """Método de las secciones: ΣFx, ΣFy y ΣM del lado aislado, con las barras cortadas como incógnitas."""
    corte = sol.corte
    lado = set(corte.nudos_lado)
    if any(n >= len(sol.nudos) for n in lado):
        raise ValueError("Corte: hay nudos inexistentes en nudos_lado")
    if len(set(corte.barras)) != len(corte.barras) or any(k >= len(sol.barras) for k in corte.barras):
        raise ValueError("Corte: barras repetidas o inexistentes")
    cruzan = {k for k, b in enumerate(sol.barras) if (b.i in lado) != (b.j in lado)}
    if cruzan != set(corte.barras):
        raise ValueError(f"Corte: la sección debe cortar exactamente las barras que unen el lado con el resto; cruzan "
                         f"{sorted(cruzan)}")
    if len(lado) == len(sol.nudos):
        raise ValueError("Corte: el lado aislado no puede contener todos los nudos")
    filas = []
    for k in corte.barras:
        b = sol.barras[k]
        dentro, fuera = (b.i, b.j) if b.i in lado else (b.j, b.i)
        e = xy[fuera] - xy[dentro]
        e = e / np.hypot(*e)
        p = xy[dentro]
        filas.append([e[0], e[1], p[0] * e[1] - p[1] * e[0]])   # la barra en tracción tira del lado hacia afuera
    A = np.array(filas).T
    if np.linalg.matrix_rank(A, tol=1e-9) < len(corte.barras):
        raise ValueError("Corte: las barras cortadas son concurrentes o paralelas y la sección no las determina")
    ext = [(xy[c.nudo], np.array([c.fx_kn, c.fy_kn])) for c in sol.cargas if c.nudo in lado]
    ext += [(xy[r.nudo], np.array([r.rx_kn, r.ry_kn])) for r in reacciones if r.nudo in lado]
    bvec = -np.array([sum(f[0] for _, f in ext), sum(f[1] for _, f in ext),
                      sum(p[0] * f[1] - p[1] * f[0] for p, f in ext)])
    x, *_ = np.linalg.lstsq(A, bvec, rcond=None)
    escala = max(float(np.abs(bvec).max()), float(np.abs(A * x).max()) if len(x) else 0.0, 1e-12)
    res = float(np.abs(A @ x - bvec).max()) / escala
    dif = max(abs(float(x[i]) - float(fuerzas[k])) for i, k in enumerate(corte.barras))
    if res > TOL_RESIDUO or dif > TOL_RESIDUO * max(escala, 1.0):
        raise ValueError(f"Abstención: el método de las secciones no coincide con el de los nudos (residuo {res:.2e}, "
                         f"diferencia {dif:.2e} kN)")
    pasos = [f"Sección: se aíslan los nudos {sorted(lado)} y se cortan las barras {corte.barras}; cargas y reacciones "
             "del lado aislado, más una fuerza de tracción supuesta en cada barra cortada.",
             "ΣFx = 0, ΣFy = 0, ΣM(origen) = 0 → " + ", ".join(
                 f"F{k} = {float(x[i]):.4g} kN" for i, k in enumerate(corte.barras)),
             f"Comprobación cruzada con el método de los nudos: diferencia máxima {dif:.2e} kN."]
    return SeccionArmadura(barras=[FuerzaCorte(barra=k, fuerza_kn=float(x[i])) for i, k in enumerate(corte.barras)],
                           diferencia_max_con_nudos_kn=dif, residuo_relativo=res, pasos=pasos)
