"""Centroide e inercias de secciones compuestas (#1238 F3), con el teorema de los ejes paralelos.

Polígonos por la fórmula del área con signo (exacta para rectángulos, triángulos y cualquier polígono simple);
círculos con A = πr², I = πr⁴/4. Los huecos restan. Las inercias se entregan respecto a los ejes centroidales.
"""
from __future__ import annotations

import math

import numpy as np

from .schemas_f3 import ParteSalida, SolicitudSeccion, ValorSeccion


def _poligono(v: np.ndarray) -> tuple[float, float, float, float, float, float]:
    """A, xc, yc, Ix, Iy, Ixy respecto a los ejes que pasan por el centroide de la figura (orientación cualquiera)."""
    x, y = v[:, 0], v[:, 1]
    x1, y1 = np.roll(x, -1), np.roll(y, -1)
    cr = x * y1 - x1 * y
    A = cr.sum() / 2
    if abs(A) <= 1e-15:
        raise ValueError("Un polígono tiene área nula (vértices alineados o repetidos)")
    cx = ((x + x1) * cr).sum() / (6 * A)
    cy = ((y + y1) * cr).sum() / (6 * A)
    ix0 = ((y ** 2 + y * y1 + y1 ** 2) * cr).sum() / 12
    iy0 = ((x ** 2 + x * x1 + x1 ** 2) * cr).sum() / 12
    ixy0 = ((x * y1 + 2 * x * y + 2 * x1 * y1 + x1 * y) * cr).sum() / 24
    sg = 1.0 if A > 0 else -1.0                     # horario → se invierte
    A, ix0, iy0, ixy0 = sg * A, sg * ix0, sg * iy0, sg * ixy0
    return A, cx, cy, ix0 - A * cy ** 2, iy0 - A * cx ** 2, ixy0 - A * cx * cy


def resolver(s: SolicitudSeccion) -> ValorSeccion:
    partes = []
    xmin = ymin = math.inf; xmax = ymax = -math.inf
    for k, p in enumerate(s.partes):
        if p.forma == "circulo":
            r = p.radio_m
            A, cx, cy, ix, iy, ixy = math.pi * r ** 2, p.centro.x, p.centro.y, math.pi * r ** 4 / 4, math.pi * r ** 4 / 4, 0.0
            bb = (cx - r, cx + r, cy - r, cy + r)
        else:
            if p.forma == "rectangulo":
                c, b, h = p.centro, p.b_m, p.h_m
                v = np.array([[c.x - b / 2, c.y - h / 2], [c.x + b / 2, c.y - h / 2], [c.x + b / 2, c.y + h / 2],
                              [c.x - b / 2, c.y + h / 2]])
            else:
                v = np.array([[q.x, q.y] for q in p.vertices])
            A, cx, cy, ix, iy, ixy = _poligono(v)
            bb = (v[:, 0].min(), v[:, 0].max(), v[:, 1].min(), v[:, 1].max())
        sg = -1.0 if p.hueco else 1.0
        partes.append(ParteSalida(indice=k, forma=p.forma, hueco=p.hueco, area_m2=sg * A, xc_m=cx, yc_m=cy,
                                  ix_propio_m4=sg * ix, iy_propio_m4=sg * iy, ixy_propio_m4=sg * ixy))
        if not p.hueco:
            xmin, xmax, ymin, ymax = min(xmin, bb[0]), max(xmax, bb[1]), min(ymin, bb[2]), max(ymax, bb[3])
    if all(p.hueco for p in partes):
        raise ValueError("La sección solo tiene huecos")
    A = sum(p.area_m2 for p in partes)
    if A <= 1e-15:
        raise ValueError(f"El área neta es {A:.4g} m² (≤ 0): los huecos son más grandes que la sección")
    xc = sum(p.area_m2 * p.xc_m for p in partes) / A
    yc = sum(p.area_m2 * p.yc_m for p in partes) / A
    ix = sum(p.ix_propio_m4 + p.area_m2 * (p.yc_m - yc) ** 2 for p in partes)
    iy = sum(p.iy_propio_m4 + p.area_m2 * (p.xc_m - xc) ** 2 for p in partes)
    ixy = sum(p.ixy_propio_m4 + p.area_m2 * (p.xc_m - xc) * (p.yc_m - yc) for p in partes)
    if ix <= 0 or iy <= 0 or ix * iy - ixy ** 2 <= 0:
        raise ValueError("Las inercias resultan no positivas: hay huecos fuera de la sección o superpuestos")
    centro, radio = (ix + iy) / 2, math.hypot((ix - iy) / 2, ixy)
    i1, i2 = centro + radio, centro - radio
    ang = math.degrees(0.5 * math.atan2(-2 * ixy, ix - iy))
    pasos = [f"Parte {p.indice} ({p.forma}{', hueco' if p.hueco else ''}): A = {p.area_m2:.6g} m², "
             f"centroide ({p.xc_m:.6g}, {p.yc_m:.6g}) m" for p in partes]
    pasos += [f"Centroide: x̄ = ΣA·x/ΣA = {xc:.6g} m, ȳ = ΣA·y/ΣA = {yc:.6g} m (A = {A:.6g} m²).",
              f"Ejes paralelos: Ix = Σ(Ix,i + Ai·dy²) = {ix:.6g} m⁴; Iy = {iy:.6g} m⁴; Ixy = {ixy:.6g} m⁴.",
              f"Principales (círculo de Mohr de inercias): I1 = {i1:.6g}, I2 = {i2:.6g} m⁴ a {ang:.3f}°."]
    return ValorSeccion(area_m2=A, xc_m=xc, yc_m=yc, ix_m4=ix, iy_m4=iy, ixy_m4=ixy, i1_m4=i1, i2_m4=i2,
                        angulo_principal_grados=ang, rx_m=math.sqrt(ix / A), ry_m=math.sqrt(iy / A),
                        sx_superior_m3=ix / (ymax - yc), sx_inferior_m3=ix / (yc - ymin),
                        sy_izquierdo_m3=iy / (xc - xmin), sy_derecho_m3=iy / (xmax - xc), partes=partes, pasos=pasos)
