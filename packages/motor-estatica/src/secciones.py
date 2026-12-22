"""Centroide e inercias de secciones compuestas (#1238 F3), con el teorema de los ejes paralelos.

Polígonos por la fórmula del área con signo (exacta para rectángulos, triángulos y cualquier polígono simple);
círculos con A = πr², I = πr⁴/4. Los huecos restan. Las inercias se entregan respecto a los ejes centroidales.
"""
from __future__ import annotations

import math

import numpy as np

from .schemas_f3 import ParteSalida, SolicitudSeccion, ValorSeccion


TOL_GEOM = 1e-7          # relativa al tamaño de la sección: contacto y tangencia se admiten


def _exigir_simple(v: np.ndarray, k: int) -> None:
    """Rechaza vértices repetidos y polígonos que se cortan o se tocan a sí mismos (#1333)."""
    n, w = len(v), np.roll(v, -1, axis=0)
    tam = float(np.ptp(v, axis=0).max())
    if tam <= 0 or np.hypot(*(w - v).T).min() <= 1e-12 * tam:
        raise ValueError(f"Parte {k}: el polígono tiene vértices consecutivos repetidos")
    cruz = lambda o, a, b: (a[..., 0] - o[..., 0]) * (b[..., 1] - o[..., 1]) - (a[..., 1] - o[..., 1]) * (b[..., 0] - o[..., 0])  # noqa: E731
    i, j = np.triu_indices(n, 1)
    ajenas = (j - i > 1) & ~((i == 0) & (j == n - 1))
    i, j = i[ajenas], j[ajenas]
    a, b, c, d, tol = v[i], w[i], v[j], w[j], 1e-12 * tam ** 2
    d1, d2, d3, d4 = cruz(a, b, c), cruz(a, b, d), cruz(c, d, a), cruz(c, d, b)
    propio = (np.minimum(d1, d2) < -tol) & (np.maximum(d1, d2) > tol) & (np.minimum(d3, d4) < -tol) & (np.maximum(d3, d4) > tol)

    def toca(o, e, q, dd):                    # q sobre el segmento o–e
        dentro = np.all((q >= np.minimum(o, e) - 1e-12 * tam) & (q <= np.maximum(o, e) + 1e-12 * tam), axis=1)
        return (np.abs(dd) <= tol) & dentro
    if np.any(propio | toca(a, b, c, d1) | toca(a, b, d, d2) | toca(c, d, a, d3) | toca(c, d, b, d4)):
        raise ValueError(f"Parte {k}: el polígono se corta o se toca a sí mismo; dé los vértices en orden por el contorno")
    # aristas vecinas plegadas una sobre otra
    ant = np.roll(v, 1, axis=0)
    if np.any((np.abs(cruz(v, ant, w)) <= tol) & (((ant - v) * (w - v)).sum(axis=1) > 0)):
        raise ValueError(f"Parte {k}: el polígono tiene una arista que se devuelve sobre la anterior")


def _tramos(figura, y: float) -> list[tuple[float, float]]:
    """Intervalos de x que ocupa la figura a la altura y."""
    if isinstance(figura, tuple):
        cx, cy, r = figura
        d = r * r - (y - cy) ** 2
        return [(cx - math.sqrt(d), cx + math.sqrt(d))] if d > 0 else []
    y0, y1 = figura[:, 1], np.roll(figura[:, 1], -1)
    corta = (y0 <= y) != (y1 <= y)
    x0, x1 = figura[corta, 0], np.roll(figura[:, 0], -1)[corta]
    xs = np.sort(x0 + (y - y0[corta]) * (x1 - x0) / (y1[corta] - y0[corta]))
    return list(zip(xs[::2].tolist(), xs[1::2].tolist()))


def _exigir_partes_coherentes(solidos: list, huecos: list) -> None:
    """Sólidos sin traslape, huecos dentro de los sólidos y sin traslape entre sí (#1333).

    Barrido por rectas horizontales: 12 alturas entre cada par de ordenadas de vértices o de extremos de círculos (al menos
    240 en total). A cada altura se comparan los intervalos de x. Un sólido puede tocar a otro y un hueco puede tocar el borde;
    un traslape más angosto que TOL_GEOM veces el tamaño de la sección no se detecta."""
    if len(solidos) + len(huecos) == 1:
        return
    ys = set()
    for _, f in solidos + huecos:
        ys |= {f[1] - f[2], f[1], f[1] + f[2]} if isinstance(f, tuple) else set(f[:, 1].tolist())
    ys = np.array(sorted(ys))
    tam = float(ys[-1] - ys[0])
    por = max(12, math.ceil(240 / max(len(ys) - 1, 1)))
    frac = (np.arange(por) + 0.5) / por
    tol = TOL_GEOM * tam
    for y0, y1 in zip(ys, ys[1:]):
        if y1 - y0 <= 1e-9 * tam:
            continue
        for y in (y0 + frac * (y1 - y0)).tolist():
            union: list[list[float]] = []
            for grupo, que in ((solidos, "sólidos"), (huecos, "huecos")):
                tr = sorted((a, b, k) for k, f in grupo for a, b in _tramos(f, y))
                for (_, b, k), (c, _, m) in zip(tr, tr[1:]):
                    if c < b - tol:
                        raise ValueError(f"Las partes {min(k, m)} y {max(k, m)} ({que}) se superponen "
                                         f"cerca de y = {y:.4g} m: el traslape se contaría dos veces")
                if que == "sólidos":
                    for a, b, _ in tr:
                        if union and a <= union[-1][1] + tol:
                            union[-1][1] = max(union[-1][1], b)
                        else:
                            union.append([a, b])
                else:
                    for a, b, k in tr:
                        if not any(p - tol <= a and b <= q + tol for p, q in union):
                            raise ValueError(f"El hueco {k} sale de la parte sólida cerca de y = {y:.4g} m")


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
    partes, solidos, huecos = [], [], []
    xmin = ymin = math.inf; xmax = ymax = -math.inf
    for k, p in enumerate(s.partes):
        if p.forma == "circulo":
            r = p.radio_m
            A, cx, cy, ix, iy, ixy = math.pi * r ** 2, p.centro.x, p.centro.y, math.pi * r ** 4 / 4, math.pi * r ** 4 / 4, 0.0
            bb = (cx - r, cx + r, cy - r, cy + r)
            figura = (cx, cy, r)
        else:
            if p.forma == "rectangulo":
                c, b, h = p.centro, p.b_m, p.h_m
                v = np.array([[c.x - b / 2, c.y - h / 2], [c.x + b / 2, c.y - h / 2], [c.x + b / 2, c.y + h / 2],
                              [c.x - b / 2, c.y + h / 2]])
            else:
                v = np.array([[q.x, q.y] for q in p.vertices])
                _exigir_simple(v, k)
            A, cx, cy, ix, iy, ixy = _poligono(v)
            bb = (v[:, 0].min(), v[:, 0].max(), v[:, 1].min(), v[:, 1].max())
            figura = v
        (huecos if p.hueco else solidos).append((k, figura))
        sg = -1.0 if p.hueco else 1.0
        partes.append(ParteSalida(indice=k, forma=p.forma, hueco=p.hueco, area_m2=sg * A, xc_m=cx, yc_m=cy,
                                  ix_propio_m4=sg * ix, iy_propio_m4=sg * iy, ixy_propio_m4=sg * ixy))
        if not p.hueco:
            xmin, xmax, ymin, ymax = min(xmin, bb[0]), max(xmax, bb[1]), min(ymin, bb[2]), max(ymax, bb[3])
    if all(p.hueco for p in partes):
        raise ValueError("La sección solo tiene huecos")
    _exigir_partes_coherentes(solidos, huecos)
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
