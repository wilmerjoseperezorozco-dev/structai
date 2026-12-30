"""Flexión biaxial asimétrica, axial y cortante en secciones de rectángulos (#1239), con sección transformada.

Campo lineal σ = n·(N/A + a·X + b·Y) con X = x − x̄, Y = y − ȳ sobre la sección transformada al material del
primer rectángulo (n = E/E_ref). a y b salen de ∫σ·Y dA = −Mx y ∫σ·X dA = −My (Mx > 0 comprime arriba).
Cortante τ = V·Q/(I·b) solo si Ixy = 0 (la carga pasa por un eje principal); flujo q = V·Q/I en los cortes pedidos.
"""
from __future__ import annotations

import math

import numpy as np

from .schemas import CortanteAltura, EsfuerzoPunto, FlujoCorte, SolicitudFlexionSeccion, ValorFlexionSeccion


TOL_CONTACTO = 1e-9        # relativa al tamaño de la sección: dos rectángulos pueden tocarse


def _exigir_partes_coherentes(rs) -> tuple[list, list, dict]:
    """Cada punto de la sección tiene a lo sumo un material y ningún hueco está vacío (#1355).

    Los bordes de los rectángulos dividen el plano en celdas donde nada cambia, así que revisar el centro de cada celda es
    exacto. En cada una, los huecos quitan sólidos del mismo módulo; debe quedar uno o ninguno. Por eso una pieza de otro
    material dentro de la sección se declara con un hueco del material que reemplaza y encima el rectángulo del nuevo.
    Devuelve los cortes en x, en y, y qué rectángulo sólido ocupa cada celda (i, j) con material."""
    caja = [(r.x_mm - r.b_mm / 2, r.x_mm + r.b_mm / 2, r.y_mm - r.h_mm / 2, r.y_mm + r.h_mm / 2) for r in rs]
    tam = max(max(c[1] for c in caja) - min(c[0] for c in caja), max(c[3] for c in caja) - min(c[2] for c in caja))

    def cortes(i):
        orden, out = sorted(v for c in caja for v in c[i:i + 2]), []
        for v in orden:
            if not out or v - out[-1] > TOL_CONTACTO * tam:
                out.append(v)
        return out
    xs, ys, dueno = cortes(0), cortes(2), {}
    for i, (x0, x1) in enumerate(zip(xs, xs[1:])):
        x = (x0 + x1) / 2
        columna = [k for k, c in enumerate(caja) if c[0] < x < c[1]]
        for j, (y0, y1) in enumerate(zip(ys, ys[1:])):
            y = (y0 + y1) / 2
            aqui = [k for k in columna if caja[k][2] < y < caja[k][3]]
            solidos = [k for k in aqui if not rs[k].hueco]
            for k in (k for k in aqui if rs[k].hueco):
                igual = next((s for s in solidos if rs[s].e_mpa == rs[k].e_mpa), None)
                if igual is None:
                    raise ValueError(f"El hueco {k} sale de la parte sólida de su mismo material cerca de ({x:.4g}, {y:.4g}) mm")
                solidos.remove(igual)
            if len(solidos) > 1:
                raise ValueError(f"Los rectángulos {solidos[0]} y {solidos[1]} se superponen cerca de ({x:.4g}, {y:.4g}) mm y se "
                                 "contarían dos veces. Si uno está embebido en el otro, agregue un hueco con el e_mpa del "
                                 "material que reemplaza")
            if solidos:
                dueno[i, j] = solidos[0]
    return xs, ys, dueno


def _vertices(xs, ys, dueno) -> list[tuple[int, float, float]]:
    """(rectángulo, x, y) de los vértices reales de la parte con material de cada rectángulo (#1239). Un hueco en la orilla quita
    esquinas del rectángulo y crea otras. Un cruce de cortes es vértice si lo rodean 1 o 3 celdas propias, o 2 en diagonal."""
    out = []
    for k in sorted(set(dueno.values())):
        for i, x in enumerate(xs):
            for j, y in enumerate(ys):
                a, b, c, d = (dueno.get(p) == k for p in ((i - 1, j - 1), (i, j - 1), (i - 1, j), (i, j)))
                if (a + b + c + d) in (1, 3) or (a and d and not b and not c) or (b and c and not a and not d):
                    out.append((k, x, y))
    return out


def resolver(s: SolicitudFlexionSeccion) -> ValorFlexionSeccion:
    rs = s.rectangulos
    con_e = [r.e_mpa is not None for r in rs]
    if any(con_e) and not all(con_e):
        raise ValueError("e_mpa va en todos los rectángulos o en ninguno")
    eref = rs[0].e_mpa if all(con_e) else 1.0
    if rs[0].hueco:
        raise ValueError("El primer rectángulo (material de referencia) debe ser sólido")
    xs, ys, dueno = _exigir_partes_coherentes(rs)
    parts = []
    for r in rs:
        nmod = (r.e_mpa / eref) if r.e_mpa else 1.0
        sg = -1.0 if r.hueco else 1.0
        parts.append(dict(n=nmod, w=sg * nmod, b=r.b_mm, h=r.h_mm, x=r.x_mm, y=r.y_mm,
                          y0=r.y_mm - r.h_mm / 2, y1=r.y_mm + r.h_mm / 2, hueco=r.hueco))
    A = sum(p["w"] * p["b"] * p["h"] for p in parts)
    if A <= 0:
        raise ValueError("El área transformada neta es ≤ 0")
    xc = sum(p["w"] * p["b"] * p["h"] * p["x"] for p in parts) / A
    yc = sum(p["w"] * p["b"] * p["h"] * p["y"] for p in parts) / A
    ix = sum(p["w"] * (p["b"] * p["h"] ** 3 / 12 + p["b"] * p["h"] * (p["y"] - yc) ** 2) for p in parts)
    iy = sum(p["w"] * (p["h"] * p["b"] ** 3 / 12 + p["b"] * p["h"] * (p["x"] - xc) ** 2) for p in parts)
    ixy = sum(p["w"] * p["b"] * p["h"] * (p["x"] - xc) * (p["y"] - yc) for p in parts)
    if ix <= 0 or iy <= 0 or ix * iy - ixy ** 2 <= 0:
        raise ValueError("Inercias no positivas: revise huecos fuera de la sección")
    Mx, My, N, V = s.mx_knm * 1e6, s.my_knm * 1e6, s.n_kn * 1e3, s.vy_kn * 1e3
    a, b = np.linalg.solve(np.array([[ixy, ix], [iy, ixy]]), np.array([-Mx, -My]))
    sig = lambda p, x, y: p["n"] * (N / A + a * (x - xc) + b * (y - yc))  # noqa: E731
    esq = [EsfuerzoPunto(x_mm=x, y_mm=y, rectangulo=k, sigma_mpa=float(sig(parts[k], x, y)))
           for k, x, y in _vertices(xs, ys, dueno)]
    # chequeo independiente: integrar σ por rectángulo (lineal → exacto con el centroide y los momentos de área)
    n_rec = mx_rec = my_rec = 0.0
    for p in parts:
        ar = p["w"] * p["b"] * p["h"]
        s0 = N / A + a * (p["x"] - xc) + b * (p["y"] - yc)
        dx, dy = p["x"] - xc, p["y"] - yc
        n_rec += ar * s0
        mx_rec -= ar * s0 * dy + p["w"] * b * p["b"] * p["h"] ** 3 / 12
        my_rec -= ar * s0 * dx + p["w"] * a * p["h"] * p["b"] ** 3 / 12
    esc = max(abs(N), abs(Mx) / math.sqrt(ix / A), abs(My) / math.sqrt(iy / A), 1.0)
    res = max(abs(n_rec - N), abs(mx_rec - Mx) / math.sqrt(ix / A), abs(my_rec - My) / math.sqrt(iy / A)) / esc
    if res > 1e-9:
        raise ValueError(f"Abstención: la integración de σ no recupera las fuerzas aplicadas (residuo {res:.2e})")
    ang = None if a == 0 and b == 0 else math.degrees(math.atan2(-a, b))
    if ang is not None:
        ang = ang - 180 if ang > 90 else ang + 180 if ang <= -90 else ang
    pasos = [f"Sección transformada (n = E/E_ref): A = {A:.6g} mm², centroide ({xc:.4g}, {yc:.4g}) mm.",
             f"Ix = {ix:.6g}, Iy = {iy:.6g}, Ixy = {ixy:.6g} mm⁴.",
             f"σ = n·(N/A + a·X + b·Y) con a = {a:.4g}, b = {b:.4g} N/mm³ (de ∫σY dA = −Mx, ∫σX dA = −My)."]
    if ang is not None:
        pasos.append(f"Eje neutro a {ang:.3f}° del eje x.")

    def q_sobre(y):
        tot = 0.0
        for p in parts:
            lo, hi = max(y, p["y0"]), p["y1"]
            if hi > lo:
                tot += p["w"] * p["b"] * (hi - lo) * ((hi + lo) / 2 - yc)
        return tot

    def ancho(y):
        f = lambda yy: sum((-1 if p["hueco"] else 1) * p["b"] for p in parts if p["y0"] < yy < p["y1"])  # noqa: E731
        e = 1e-9 * max(p["y1"] - p["y0"] for p in parts)
        return min(f(y + e), f(y - e)) if any(abs(y - p["y0"]) < e or abs(y - p["y1"]) < e for p in parts) else f(y)

    cort = tmax = ytm = None
    ymin, ymax = min(p["y0"] for p in parts if not p["hueco"]), max(p["y1"] for p in parts if not p["hueco"])
    if abs(ixy) <= 1e-9 * math.sqrt(ix * iy):
        alt = sorted({ymin, ymax, yc, *[p["y0"] for p in parts], *[p["y1"] for p in parts],
                      *np.linspace(ymin, ymax, 21).tolist()})
        alt = [y for y in alt if ymin <= y <= ymax]
        cort = []
        # #1342: entre dos alturas donde cambia la geometría, b es constante y Q'(y) = −B(y)·(y − ȳ), con B el ancho
        # transformado: el único extremo interior posible es ȳ. Con los cambios de ancho (tomando el menor de los dos lados)
        # y ȳ en la lista, el máximo es exacto; las 21 alturas uniformes solo dibujan el diagrama.
        quiebres = sorted({y for p in parts for y in (p["y0"], p["y1"]) if ymin <= y <= ymax})
        for y0, y1 in zip(quiebres, quiebres[1:]):
            if V != 0 and y1 - y0 > 1e-9 * (ymax - ymin) and ancho((y0 + y1) / 2) <= 0:   # sin cortante, σ sí vale
                raise ValueError(f"Abstención: la sección no tiene material entre y = {y0:g} y {y1:g} mm; no hay por dónde pasar "
                                 "el flujo de cortante (revise los huecos o analice cada parte por separado)")
        for y in alt:
            w = ancho(y)
            qv = q_sobre(y)
            cort.append(CortanteAltura(y_mm=y, ancho_mm=w, q_mm3=qv, tau_mpa=V * qv / (ix * w) if w > 0 else 0.0))
        k = max(range(len(cort)), key=lambda i: abs(cort[i].tau_mpa))
        tmax, ytm = abs(cort[k].tau_mpa), cort[k].y_mm
        pasos.append(f"τ = V·Q/(I·b): máximo {tmax:.4g} MPa a y = {ytm:.4g} mm.")
    else:
        pasos.append("Ixy ≠ 0: τ = VQ/(Ib) no aplica (la carga no pasa por un eje principal); no se entrega cortante.")
    flujos = [FlujoCorte(y_mm=y, q_mm3=q_sobre(y), flujo_n_mm=V * q_sobre(y) / ix) for y in s.cortes_y_mm] or None
    if flujos and abs(ixy) > 1e-9 * math.sqrt(ix * iy):
        raise ValueError("El flujo de cortante q = VQ/I solo se entrega con Ixy = 0")
    for f in flujos or []:
        pasos.append(f"Corte en y = {f.y_mm:g} mm: Q = {f.q_mm3:.6g} mm³, q = VQ/I = {f.flujo_n_mm:.4g} N/mm.")
    pasos.append(f"Chequeo independiente: ∫σ dA, ∫σY dA, ∫σX dA recuperan N, Mx, My (residuo {res:.1e}).")
    return ValorFlexionSeccion(area_mm2=A, xc_mm=xc, yc_mm=yc, ix_mm4=ix, iy_mm4=iy, ixy_mm4=ixy, esfuerzos_esquinas=esq,
                        sigma_max_mpa=max(e.sigma_mpa for e in esq), sigma_min_mpa=min(e.sigma_mpa for e in esq),
                        eje_neutro_angulo_grados=ang, cortante=cort, tau_max_mpa=tmax, y_tau_max_mm=ytm, flujos=flujos,
                        residuo_relativo=res, pasos=pasos)
