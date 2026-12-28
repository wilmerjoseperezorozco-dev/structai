"""Equilibrio de un cuerpo rígido en el espacio (#1238 F3): 6 ecuaciones, ΣF = 0 y ΣM = 0.

Mismo criterio que en el plano: el rango de la matriz de equilibrio (6 × incógnitas) decide si es isostático,
hiperestático o un mecanismo (por ejemplo, todas las reacciones cortan un mismo eje).
"""
from __future__ import annotations

import math

import numpy as np

from .equilibrio3d import equilibrio_3d
from .cuerpos import sensibilidad
from .schemas import Abstencion, Determinacion
from .schemas_f3 import Reaccion3D, SolicitudCuerpo3D, ValorCuerpo3D

TOL_RANGO = 1e-9


def _unit(v) -> np.ndarray:
    a = np.array([v.x, v.y, v.z], dtype=float)
    n = float(np.linalg.norm(a))
    if n == 0:
        raise ValueError("Una dirección es el vector nulo")
    return a / n


def _perpendiculares(e: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    aux = np.array([1.0, 0, 0]) if abs(e[0]) < 0.9 else np.array([0, 1.0, 0])
    p = np.cross(e, aux); p /= np.linalg.norm(p)
    return p, np.cross(e, p)


def resolver(s: SolicitudCuerpo3D) -> tuple[ValorCuerpo3D, float]:
    if len({a.id for a in s.apoyos}) != len(s.apoyos):
        raise ValueError("Hay dos apoyos con el mismo id")
    pts = [np.array([a.punto.x, a.punto.y, a.punto.z]) for a in s.apoyos] + \
          [np.array([f.punto.x, f.punto.y, f.punto.z]) for f in s.fuerzas]
    todos = np.vstack(pts)
    ref = todos.mean(axis=0)
    lc = max(float(np.ptp(todos, axis=0).max()), 1.0)
    cols, meta = [], []
    E = np.eye(3)
    for a in s.apoyos:
        p = np.array([a.punto.x, a.punto.y, a.punto.z])
        fuerzas, momentos = [], []
        if a.tipo in ("rotula", "empotramiento", "bisagra"):
            fuerzas = list(E)
        if a.tipo == "empotramiento":
            momentos = list(E)
        if a.tipo == "bisagra":
            momentos = list(_perpendiculares(_unit(a.direccion)))
        if a.tipo == "cojinete":
            fuerzas = list(_perpendiculares(_unit(a.direccion)))
        if a.tipo in ("biela", "cable", "rodillo"):
            fuerzas = [_unit(a.direccion)]
        for f in fuerzas:
            cols.append(np.concatenate([f, np.cross(p - ref, f) / lc])); meta.append((a, "f", f))
        for mo in momentos:
            cols.append(np.concatenate([np.zeros(3), mo / lc])); meta.append((a, "m", mo))
    b = np.zeros(6)
    for f in s.fuerzas:
        p = np.array([f.punto.x, f.punto.y, f.punto.z]); F = np.array([f.fuerza_kn.x, f.fuerza_kn.y, f.fuerza_kn.z])
        b -= np.concatenate([F, np.cross(p - ref, F) / lc])
    for c in s.pares:
        b -= np.concatenate([np.zeros(3), np.array([c.momento_knm.x, c.momento_knm.y, c.momento_knm.z]) / lc])
    A = np.column_stack(cols)
    n = A.shape[1]
    sv = np.linalg.svd(A, compute_uv=False)
    rango = int(np.sum(sv > TOL_RANGO * sv.max()))
    pasos = [f"DCL: {len(s.apoyos)} apoyo(s) con {n} incógnita(s); 6 ecuaciones (ΣF = 0, ΣM = 0); rango {rango}."]
    if rango < 6:
        expl = ("Mecanismo: faltan restricciones." if n < 6 else
                "Geometría inestable: las reacciones cortan un mismo eje o son paralelas y no impiden algún giro o "
                "traslación.")
        pasos.append(expl)
        return ValorCuerpo3D(determinacion=Determinacion(clasificacion="inestable", incognitas=n, ecuaciones=6,
                                                         rango_matriz_equilibrio=rango, grado_hiperestaticidad=n - 6,
                                                         explicacion=expl),
                             abstencion=Abstencion(regla="mecanismo", motivo=expl,
                                                   que_hacer="Restrinja las 3 traslaciones y los 3 giros con apoyos "
                                                             "que no corten todos un mismo eje."), pasos=pasos), 0.0
    if n > 6:
        expl = f"Hiperestático de grado {n - 6}: la estática sola no reparte las reacciones."
        pasos.append(expl)
        return ValorCuerpo3D(determinacion=Determinacion(clasificacion="hiperestatica", incognitas=n, ecuaciones=6,
                                                         rango_matriz_equilibrio=rango, grado_hiperestaticidad=n - 6,
                                                         explicacion=expl),
                             abstencion=Abstencion(regla="hiperestatica", motivo=expl,
                                                   que_hacer="Quite restricciones redundantes o use un análisis por "
                                                             "rigidez (POST /analisis/edificio-3d/fhe para pórticos)."),
                             pasos=pasos), 0.0
    x = np.linalg.solve(A, b)
    l_real = float(np.ptp(todos, axis=0).max())
    kappa = sensibilidad(A, range(3, 6), lc / l_real if l_real > 0 else 1.0)
    det = Determinacion(clasificacion="isostatica", incognitas=6, ecuaciones=6, rango_matriz_equilibrio=6,
                        grado_hiperestaticidad=0, explicacion="Isostático: 6 incógnitas y rango completo.")
    reac, acc = [], []
    for a in s.apoyos:
        F = np.zeros(3); Mo = np.zeros(3); ax = None
        for (aa, clase, d), val in zip(meta, x):
            if aa is a:
                if clase == "f":
                    F += d * val
                    if a.tipo in ("biela", "cable", "rodillo"):
                        ax = float(val)
                else:
                    Mo += d * val
        if a.tipo == "cable" and ax is not None and ax < -1e-9 * max(float(np.abs(b).max()), 1.0):
            expl = f"El cable {a.id} resulta en compresión ({ax:.4g} kN)."
            pasos.append(expl)
            return ValorCuerpo3D(determinacion=det, abstencion=Abstencion(
                regla="cable_en_compresion", motivo=expl, que_hacer="Use una biela o revise geometría y cargas."),
                pasos=pasos), kappa
        reac.append(Reaccion3D(apoyo=a.id, tipo=a.tipo, fuerza_kn=[float(v) for v in F], momento_knm=[float(v) for v in Mo],
                               axial_kn=ax))
        acc.append((np.array([a.punto.x, a.punto.y, a.punto.z]), F, Mo))
    acc += [(np.array([f.punto.x, f.punto.y, f.punto.z]), np.array([f.fuerza_kn.x, f.fuerza_kn.y, f.fuerza_kn.z]),
             np.zeros(3)) for f in s.fuerzas]
    acc += [(np.zeros(3), np.zeros(3), np.array([c.momento_knm.x, c.momento_knm.y, c.momento_knm.z])) for c in s.pares]
    eq = equilibrio_3d(acc)
    pasos += [f"{r.apoyo} ({r.tipo}): F = ({r.fuerza_kn[0]:.4g}, {r.fuerza_kn[1]:.4g}, {r.fuerza_kn[2]:.4g}) kN, "
              f"M = ({r.momento_knm[0]:.4g}, {r.momento_knm[1]:.4g}, {r.momento_knm[2]:.4g}) kN·m" for r in reac]
    pasos.append(f"Chequeo independiente: residuo relativo {eq.residuo_relativo:.1e}.")
    if not eq.cierra:
        raise ValueError(f"Abstención: el equilibrio no cierra (residuo {eq.residuo_relativo:.2e})")
    return ValorCuerpo3D(determinacion=det, reacciones=reac, equilibrio=eq, pasos=pasos), kappa
