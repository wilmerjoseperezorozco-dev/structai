"""Curva σ–ε de un ensayo de tracción (#1239): E, fluencia al 0,2 %, fu, ductilidad, resiliencia y tenacidad.

Ductilidad μ = εrotura/εy con εy = fy/E. Clasificación: dúctil si la deformación a la rotura es ≥ 5 % (criterio
habitual de los textos de mecánica de materiales, p. ej. Beer & Johnston; no es un valor normativo).
"""
from __future__ import annotations

import numpy as np

from .schemas import SolicitudMaterial, ValorMaterial

DESFASE = 0.002
UMBRAL_DUCTIL = 0.05
TOL_LINEAL = 0.05          # desvío máximo de un punto respecto a la recta, como fracción del mayor esfuerzo del tramo


def resolver(s: SolicitudMaterial) -> ValorMaterial:
    e = np.array([p.deformacion for p in s.puntos])
    sg = np.array([p.esfuerzo_mpa for p in s.puntos])
    if e[0] != 0 or sg[0] != 0:
        raise ValueError("La curva debe empezar en (0, 0)")
    if np.any(np.diff(e) <= 0):
        raise ValueError("Las deformaciones deben ser estrictamente crecientes")
    fu = float(sg.max())
    if fu <= 0:
        raise ValueError("La curva no tiene esfuerzos positivos")
    # Tramo elástico: los puntos seguidos desde el origen bajo 0,5·fu, sin los del final que ya se apartan de la recta. Con un
    # endurecimiento grande, 0,5·fu puede quedar por encima de la fluencia y la meseta bajaba E hasta 85 % (#1239).
    sobre = np.nonzero(sg > 0.5 * fu)[0]
    bajo = int(sobre[0]) - 1                          # cuántos puntos después del origen quedan bajo 0,5·fu
    n = bajo
    while n >= 1:
        x, y = e[1:n + 1], sg[1:n + 1]
        E = float((x * y).sum() / (x ** 2).sum())
        if n == 1 or float(np.abs(y - E * x).max()) <= TOL_LINEAL * float(y.max()):
            break
        n -= 1
    if n >= 1:
        metodo = f"mínimos cuadrados por el origen con los {n} punto(s) lineales bajo 0,5·fu"
        if n < bajo:
            metodo += f"; {bajo - n} descartado(s) por apartarse de la recta"
    else:
        E = float(sg[1] / e[1])
        metodo = "pendiente del primer tramo"
    if not E > 0:
        raise ValueError("Abstención: el comienzo de la curva no toma carga (holgura del ensayo), así que no hay tramo elástico para "
                         "calcular E. Corrija el origen de las deformaciones")
    g = sg - E * (e - DESFASE)
    fy = ey_int = None
    for i in range(len(e) - 1):
        if g[i] > 0 >= g[i + 1]:
            t = g[i] / (g[i] - g[i + 1])
            ey_int = float(e[i] + t * (e[i + 1] - e[i]))
            fy = float(sg[i] + t * (sg[i + 1] - sg[i]))
            break
    tenac = float(np.sum((sg[1:] + sg[:-1]) / 2 * np.diff(e)))
    erot = float(e[-1])
    k = int(sg.argmax())
    pasos = [f"E = {E:.6g} MPa ({metodo}).", f"fu = {fu:.4g} MPa a ε = {e[k]:.4g}; rotura a ε = {erot:.4g}.",
             f"Tenacidad (área bajo la curva, trapecios) = {tenac:.4g} MJ/m³."]
    if fy is not None:
        pasos.insert(1, f"Fluencia al 0,2 %: la recta σ = E(ε − 0,002) corta la curva en ε = {ey_int:.4g}, fy = {fy:.4g} MPa.")
    else:
        pasos.insert(1, "La recta paralela al 0,2 % no corta la curva antes de la rotura: no hay fluencia definida "
                        "(comportamiento frágil).")
    mu = erot / (fy / E) if fy else None
    res = fy ** 2 / (2 * E) if fy else None
    if mu is not None:
        pasos.append(f"Ductilidad μ = εrot/(fy/E) = {mu:.4g}; módulo de resiliencia fy²/(2E) = {res:.4g} MJ/m³.")
    return ValorMaterial(e_mpa=E, fy_mpa=fy, deformacion_fluencia=ey_int, fu_mpa=fu, deformacion_fu=float(e[k]),
                         deformacion_rotura=erot, ductilidad=mu, modulo_resiliencia_mpa=res, tenacidad_mpa=tenac,
                         clasificacion="ductil" if erot >= UMBRAL_DUCTIL else "fragil", pasos=pasos)
