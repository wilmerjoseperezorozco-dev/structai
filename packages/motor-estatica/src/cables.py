"""Cables (#1238 F3): cargas concentradas, carga uniforme por metro horizontal (parábola) y peso propio (catenaria).

Con solo cargas verticales la tensión horizontal H es la misma en todo el cable. Para las dos primeras, la flecha bajo
la cuerda en cualquier abscisa es M(x)/H, donde M(x) es el momento de una viga simplemente apoyada de la misma luz con
las mismas cargas (teorema general del cable). La catenaria se resuelve con y = c·cosh(x/c), H = w0·c.
"""
from __future__ import annotations

import math

import numpy as np

from .equilibrio3d import equilibrio_3d, v3
from .schemas import Punto
from .schemas_f3 import CableCatenaria, CableConcentradas, CableParabolico, ReaccionCable, TramoCable, ValorCable


def _span(a: Punto, b: Punto) -> tuple[float, float]:
    L = b.x - a.x
    if L <= 0:
        raise ValueError("El apoyo B debe estar a la derecha del apoyo A (x_B > x_A)")
    return L, (b.y - a.y) / L


def _reaccion(h: float, pendiente: float, lado: str) -> ReaccionCable:
    """Fuerza que el apoyo ejerce sobre el cable: en A tira hacia −x, en B hacia +x."""
    if lado == "a":
        rx, ry = -h, -h * pendiente
    else:
        rx, ry = h, h * pendiente
    return ReaccionCable(rx_kn=rx, ry_kn=ry, tension_kn=math.hypot(rx, ry))


def concentradas(s: CableConcentradas) -> ValorCable:
    a, b = s.apoyo_a, s.apoyo_b
    L, m = _span(a, b)
    xs = sorted(c.x_m for c in s.cargas)
    if len(set(xs)) != len(xs):
        raise ValueError("Dos cargas en la misma abscisa: súmelas en una")
    if xs[0] <= a.x or xs[-1] >= b.x:
        raise ValueError("Las cargas deben estar entre los apoyos")
    cargas = sorted(s.cargas, key=lambda c: c.x_m)
    ra = sum(c.p_kn * (b.x - c.x_m) for c in cargas) / L

    def M(x: float) -> float:
        return ra * (x - a.x) - sum(c.p_kn * (x - c.x_m) for c in cargas if c.x_m < x)

    k = s.punto_conocido
    if not any(abs(k.x - c.x_m) <= 1e-9 * max(L, 1) for c in cargas):
        raise ValueError("El punto conocido debe estar en la abscisa de una carga (vértice del cable)")
    cuerda = a.y + m * (k.x - a.x)
    if cuerda - k.y <= 0:
        raise ValueError("El punto conocido está sobre la cuerda AB: un cable con cargas hacia abajo cuelga por debajo")
    h = M(k.x) / (cuerda - k.y)
    pts = [Punto(x=a.x, y=a.y)] + [Punto(x=c.x_m, y=a.y + m * (c.x_m - a.x) - M(c.x_m) / h) for c in cargas] + \
          [Punto(x=b.x, y=b.y)]
    tramos = []
    for p, q in zip(pts, pts[1:]):
        pend = (q.y - p.y) / (q.x - p.x)
        tramos.append(TramoCable(x_inicio_m=p.x, x_fin_m=q.x, pendiente=pend, tension_kn=h * math.hypot(1, pend)))
    ra_, rb_ = _reaccion(h, tramos[0].pendiente, "a"), _reaccion(h, tramos[-1].pendiente, "b")
    acc = [(v3(c.x_m, 0), v3(0, -c.p_kn), v3(0, 0)) for c in cargas]
    acc += [(v3(a.x, a.y), v3(ra_.rx_kn, ra_.ry_kn), v3(0, 0)), (v3(b.x, b.y), v3(rb_.rx_kn, rb_.ry_kn), v3(0, 0))]
    # las cargas actúan en los vértices: para ΣM se ubican en su punto real
    acc[:len(cargas)] = [(v3(c.x_m, p.y), v3(0, -c.p_kn), v3(0, 0)) for c, p in zip(cargas, pts[1:-1])]
    flecha = max(a.y + m * (p.x - a.x) - p.y for p in pts)
    pasos = [f"Viga equivalente de luz {L:g} m: RA = {ra:.4g} kN; momento en x = {k.x:g}: M = {M(k.x):.4g} kN·m.",
             f"Flecha conocida bajo la cuerda: {cuerda - k.y:.4g} m → H = M/flecha = {h:.4g} kN.",
             *[f"Tramo {t.x_inicio_m:g}–{t.x_fin_m:g} m: pendiente {t.pendiente:.4g}, T = H·√(1+p²) = {t.tension_kn:.4g} kN"
               for t in tramos]]
    return _cerrar(ValorCable(modo="concentradas", tension_horizontal_kn=h, tension_max_kn=max(t.tension_kn for t in tramos),
                              reaccion_a=ra_, reaccion_b=rb_, longitud_m=sum(math.hypot(q.x - p.x, q.y - p.y) for p, q in
                                                                             zip(pts, pts[1:])),
                              flecha_max_bajo_cuerda_m=flecha, geometria=pts, tramos=tramos,
                              equilibrio=equilibrio_3d(acc), pasos=pasos))


def parabolico(s: CableParabolico) -> ValorCable:
    a, b = s.apoyo_a, s.apoyo_b
    L, m = _span(a, b)
    w, d = s.w_kn_m, s.flecha_m
    h = w * L ** 2 / (8 * d)
    pa, pb = m - w * L / (2 * h), m + w * L / (2 * h)
    xs = np.linspace(a.x, b.x, 201)
    ys = a.y + m * (xs - a.x) - w * (xs - a.x) * (b.x - xs) / (2 * h)
    dydx = m - w * (L - 2 * (xs - a.x)) / (2 * h)
    f = np.sqrt(1 + dydx ** 2)
    largo = float((xs[1] - xs[0]) / 3 * (f[0] + f[-1] + 4 * f[1:-1:2].sum() + 2 * f[2:-1:2].sum()))
    ra_, rb_ = _reaccion(h, pa, "a"), _reaccion(h, pb, "b")
    acc = [(v3(a.x + L / 2, 0), v3(0, -w * L), v3(0, 0)), (v3(a.x, a.y), v3(ra_.rx_kn, ra_.ry_kn), v3(0, 0)),
           (v3(b.x, b.y), v3(rb_.rx_kn, rb_.ry_kn), v3(0, 0))]
    pasos = [f"H = wL²/(8d) = {w:g}·{L:g}²/(8·{d:g}) = {h:.4g} kN.",
             f"Pendientes en los apoyos: y'A = {pa:.4g}, y'B = {pb:.4g}; T = H·√(1 + y'²).",
             f"TA = {ra_.tension_kn:.4g} kN, TB = {rb_.tension_kn:.4g} kN; longitud (Simpson) = {largo:.4g} m."]
    geo = [Punto(x=float(x), y=float(y)) for x, y in zip(xs[::10], ys[::10])]
    return _cerrar(ValorCable(modo="parabolico", tension_horizontal_kn=h, tension_max_kn=max(ra_.tension_kn, rb_.tension_kn),
                              reaccion_a=ra_, reaccion_b=rb_, longitud_m=largo, flecha_max_bajo_cuerda_m=d, geometria=geo,
                              equilibrio=equilibrio_3d(acc), pasos=pasos))


def catenaria(s: CableCatenaria) -> ValorCable:
    a, b = s.apoyo_a, s.apoyo_b
    L, m = _span(a, b)
    if abs(b.y - a.y) > 1e-9 * max(L, 1):
        raise ValueError("Catenaria con apoyos a distinta altura: no está implementada (use apoyos a la misma altura)")
    w0, d = s.w0_kn_m, s.flecha_m

    def g(c):
        return c * (math.cosh(L / (2 * c)) - 1) - d
    lo, hi = L / 2 / 700, 1.0                       # cosh(700) es el límite del punto flotante
    while g(hi) > 0:
        hi *= 2
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if g(mid) > 0 else (lo, mid)
    c = (lo + hi) / 2
    h = w0 * c
    largo = 2 * c * math.sinh(L / (2 * c))
    tmax = w0 * (c + d)
    v = w0 * largo / 2
    ra_ = ReaccionCable(rx_kn=-h, ry_kn=v, tension_kn=math.hypot(h, v))
    rb_ = ReaccionCable(rx_kn=h, ry_kn=v, tension_kn=math.hypot(h, v))
    xm = a.x + L / 2
    xs = np.linspace(a.x, b.x, 21)
    geo = [Punto(x=float(x), y=float(a.y - d + c * (math.cosh((x - xm) / c) - 1))) for x in xs]
    h_par = (w0 * largo / L) * L ** 2 / (8 * d)
    acc = [(v3(xm, 0), v3(0, -w0 * largo), v3(0, 0)), (v3(a.x, a.y), v3(ra_.rx_kn, ra_.ry_kn), v3(0, 0)),
           (v3(b.x, b.y), v3(rb_.rx_kn, rb_.ry_kn), v3(0, 0))]
    pasos = [f"d = c·(cosh(L/2c) − 1) con L = {L:g}, d = {d:g} → c = {c:.6g} m (bisección).",
             f"H = w0·c = {h:.4g} kN; longitud S = 2c·senh(L/2c) = {largo:.4g} m; Tmáx = w0·(c + d) = {tmax:.4g} kN.",
             f"Parábola con la misma carga total repartida en la luz: H = {h_par:.4g} kN "
             f"({100 * (h_par - h) / h:+.2f} % frente a la catenaria)."]
    return _cerrar(ValorCable(modo="catenaria", tension_horizontal_kn=h, tension_max_kn=tmax, reaccion_a=ra_,
                              reaccion_b=rb_, longitud_m=largo, flecha_max_bajo_cuerda_m=d, geometria=geo,
                              parabola_equivalente_h_kn=h_par, equilibrio=equilibrio_3d(acc), pasos=pasos))


def _cerrar(v: ValorCable) -> ValorCable:
    if not v.equilibrio.cierra:
        raise ValueError(f"Abstención: el equilibrio del cable no cierra (residuo {v.equilibrio.residuo_relativo:.2e})")
    v.pasos.append(f"Chequeo independiente: ΣF = ({v.equilibrio.suma_f_kn[0]:.3g}, {v.equilibrio.suma_f_kn[1]:.3g}) kN, "
                   f"ΣM = {v.equilibrio.suma_m_knm[2]:.3g} kN·m.")
    return v


def resolver(s) -> ValorCable:
    return {"concentradas": concentradas, "parabolico": parabolico, "catenaria": catenaria}[s.modo](s)
