"""Armaduras espaciales por el método de los nudos (#1238): 3 ecuaciones por nudo (ΣFx = ΣFy = ΣFz = 0).

Con j nudos, m barras y r reacciones: m + r < 3j o rango incompleto → mecanismo o inestable; m + r > 3j con rango
completo → hiperestática; m + r = 3j con rango completo → isostática. El chequeo independiente es el equilibrio global
de la armadura completa (ΣF = 0 y ΣM = 0 respecto al origen) con las reacciones obtenidas.
"""
from __future__ import annotations

import math

import numpy as np

from .cuerpos import TOL_RANGO, TOL_RESIDUO
from .equilibrio3d import equilibrio_3d
from .schemas import Abstencion, Determinacion, FuerzaBarra
from .schemas_f4 import ReaccionNudo3D, SolicitudArmadura3D, ValorArmadura3D


def _unit(v) -> np.ndarray:
    a = np.array([v.x, v.y, v.z], dtype=float)
    return a / np.linalg.norm(a)


def _perpendiculares(d: np.ndarray) -> list[np.ndarray]:
    aux = np.array([1.0, 0, 0]) if abs(d[0]) < 0.9 else np.array([0, 1.0, 0])
    e1 = np.cross(d, aux); e1 /= np.linalg.norm(e1)
    return [e1, np.cross(d, e1)]


def resolver(sol: SolicitudArmadura3D) -> tuple[ValorArmadura3D, float]:
    nn = len(sol.nudos)
    xyz = np.array([[p.x, p.y, p.z] for p in sol.nudos], dtype=float)
    lc = max(float(np.ptp(xyz, axis=0).max()), 1.0)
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
            if float(np.linalg.norm(xyz[k] - xyz[m])) <= 1e-9 * lc:
                raise ValueError(f"Los nudos {k} y {m} coinciden")
    if len({a.nudo for a in sol.apoyos}) != len(sol.apoyos):
        raise ValueError("Hay dos apoyos en el mismo nudo")
    if any(a.nudo >= nn for a in sol.apoyos) or any(c.nudo >= nn for c in sol.cargas):
        raise ValueError("Apoyo o carga en un nudo inexistente")

    neq = 3 * nn
    cols, largos = [], []
    for b in sol.barras:
        e = xyz[b.j] - xyz[b.i]
        L = float(np.linalg.norm(e)); e = e / L
        largos.append(L)
        v = np.zeros(neq); v[3 * b.i:3 * b.i + 3] = e; v[3 * b.j:3 * b.j + 3] = -e
        cols.append(v)
    meta = []
    for a in sol.apoyos:
        if a.tipo == "rotula":
            dirs = list(np.eye(3))
        elif a.tipo == "guia":
            dirs = _perpendiculares(_unit(a.direccion))
        else:
            dirs = [_unit(a.direccion)]
        for d in dirs:
            v = np.zeros(neq); v[3 * a.nudo:3 * a.nudo + 3] = d
            cols.append(v); meta.append((a.nudo, d))
    bvec = np.zeros(neq)
    for c in sol.cargas:
        bvec[3 * c.nudo:3 * c.nudo + 3] -= (c.fx_kn, c.fy_kn, c.fz_kn)
    A = np.column_stack(cols)
    nunk = A.shape[1]
    sv = np.linalg.svd(A, compute_uv=False)
    rango = int(np.sum(sv > TOL_RANGO * sv.max()))
    cond = float(sv.max() / sv[rango - 1]) if rango else math.inf
    m, r, j = len(sol.barras), len(meta), nn
    pasos = [f"DCL: {j} nudos, {m} barras, {r} reacciones. Cada nudo: ΣFx = ΣFy = ΣFz = 0.",
             f"Incógnitas m + r = {nunk}; ecuaciones 3j = {neq}; rango de la matriz = {rango}."]
    grado = nunk - neq
    if rango < neq:
        expl = (f"Mecanismo: m + r = {nunk} < 3j = {neq}." if nunk < neq else
                "Geométricamente inestable: las barras o los apoyos no restringen todos los movimientos (nudos "
                "coplanares sin rigidez fuera del plano, reacciones que cortan un mismo eje).")
        pasos.append(expl)
        return ValorArmadura3D(
            determinacion=Determinacion(clasificacion="inestable", incognitas=nunk, ecuaciones=neq,
                                        rango_matriz_equilibrio=rango, grado_hiperestaticidad=grado, explicacion=expl),
            abstencion=Abstencion(regla="mecanismo", motivo=expl,
                                  que_hacer="Forme tetraedros (cada nudo nuevo con 3 barras no coplanares) y restrinja "
                                            "los seis movimientos de cuerpo rígido."),
            pasos=pasos), cond
    if nunk > neq:
        expl = f"Hiperestática de grado {grado}: m + r = {nunk} > 3j = {neq}; las fuerzas dependen de EA."
        pasos.append(expl)
        return ValorArmadura3D(
            determinacion=Determinacion(clasificacion="hiperestatica", incognitas=nunk, ecuaciones=neq,
                                        rango_matriz_equilibrio=rango, grado_hiperestaticidad=grado, explicacion=expl),
            abstencion=Abstencion(regla="hiperestatica", motivo=expl,
                                  que_hacer="Quite las barras o apoyos redundantes, o resuélvala por rigidez (#1240)."),
            pasos=pasos), cond
    x = np.linalg.solve(A, bvec)
    escala = max(float(np.abs(bvec).max()), 1e-12)
    res = float(np.abs(A @ x - bvec).max() / escala)
    tol_nula = 1e-9 * max(escala, 1.0)
    barras = []
    for k, bb in enumerate(sol.barras):
        f = float(x[k])
        estado = "fuerza_nula" if abs(f) <= tol_nula else ("traccion" if f > 0 else "compresion")
        barras.append(FuerzaBarra(barra=k, i=bb.i, j=bb.j, longitud_m=largos[k],
                                  fuerza_kn=0.0 if estado == "fuerza_nula" else f, estado=estado))
    reac: dict[int, np.ndarray] = {}
    for (nudo, d), val in zip(meta, x[m:]):
        reac[nudo] = reac.get(nudo, np.zeros(3)) + d * float(val)
    reacciones = [ReaccionNudo3D(nudo=k, rx_kn=float(v[0]), ry_kn=float(v[1]), rz_kn=float(v[2]))
                  for k, v in sorted(reac.items())]
    acc = [(xyz[c.nudo], np.array([c.fx_kn, c.fy_kn, c.fz_kn]), np.zeros(3)) for c in sol.cargas]
    acc += [(xyz[q.nudo], np.array([q.rx_kn, q.ry_kn, q.rz_kn]), np.zeros(3)) for q in reacciones]
    eq = equilibrio_3d(acc)
    pasos += [f"Reacción en el nudo {q.nudo}: ({q.rx_kn:.4g}, {q.ry_kn:.4g}, {q.rz_kn:.4g}) kN" for q in reacciones]
    pasos += [f"Barra {fb.barra} ({fb.i}–{fb.j}): {fb.fuerza_kn:.4g} kN, {fb.estado.replace('_', ' ')}" for fb in barras]
    pasos.append(f"Chequeo independiente de la armadura completa: residuo relativo de ΣF y ΣM {eq.residuo_relativo:.1e}.")
    if not eq.cierra or res > TOL_RESIDUO:
        raise ValueError(f"Abstención: el equilibrio no cierra (global {eq.residuo_relativo:.2e}, nudos {res:.2e})")
    return ValorArmadura3D(
        determinacion=Determinacion(clasificacion="isostatica", incognitas=nunk, ecuaciones=neq,
                                    rango_matriz_equilibrio=rango, grado_hiperestaticidad=0,
                                    explicacion="Isostática: m + r = 3j y la matriz de equilibrio tiene rango completo."),
        barras=barras, reacciones=reacciones, barras_fuerza_nula=[fb.barra for fb in barras if fb.estado == "fuerza_nula"],
        equilibrio=eq, residuo_nudos_max=res, pasos=pasos), cond
