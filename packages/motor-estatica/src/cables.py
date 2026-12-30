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
    if abs(b.y - a.y) > 1e-9 * max(L, 1) and s.longitud_m is None:
        raise ValueError("Catenaria con apoyos a distinta altura: declare longitud_m (la flecha a mitad de luz no fija "
                         "la curva)")
    if s.flecha_m is not None:
        return _catenaria_simetrica(s, L)
    return _catenaria_longitud(s, L)


def _biseccion(g, lo: float, hi: float) -> float:
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if g(mid) > 0 else (lo, mid)
    return (lo + hi) / 2


def _catenaria_longitud(s: CableCatenaria, L: float) -> ValorCable:
    """Apoyos a cualquier altura con la longitud S dada: √(S² − h²) = 2c·senh(L/2c); x0 = xm − c·atanh(h/S)."""
    a, b, w0, S = s.apoyo_a, s.apoyo_b, s.w0_kn_m, s.longitud_m
    h = b.y - a.y
    cuerda = math.hypot(L, h)
    if S <= cuerda * (1 + 1e-9):
        raise ValueError(f"La longitud del cable ({S:g} m) debe superar la cuerda entre apoyos ({cuerda:.6g} m)")
    obj = math.sqrt(S * S - h * h)

    def g(c):                                        # > 0 mientras c sea pequeño (curva demasiado larga)
        return 2 * c * math.sinh(L / (2 * c)) - obj
    lo, hi = L / 2 / 700, 1.0
    while g(hi) > 0:
        hi *= 2
    c = _biseccion(g, lo, hi)
    xm = a.x + L / 2
    x0 = xm - c * math.atanh(h / S)
    k = a.y - c * math.cosh((a.x - x0) / c)
    y = lambda x: c * math.cosh((x - x0) / c) + k  # noqa: E731
    ua, ub = (a.x - x0) / c, (b.x - x0) / c
    H = w0 * c
    ra_ = ReaccionCable(rx_kn=-H, ry_kn=-H * math.sinh(ua), tension_kn=H * math.cosh(ua))
    rb_ = ReaccionCable(rx_kn=H, ry_kn=H * math.sinh(ub), tension_kn=H * math.cosh(ub))
    tmax = max(ra_.tension_kn, rb_.tension_kn)
    pend = h / L
    xd = min(max(x0 + c * math.asinh(pend), a.x), b.x)
    flecha = a.y + pend * (xd - a.x) - y(xd)
    # Chequeos independientes por integración numérica (Simpson): longitud y abscisa del centro de gravedad.
    n = 2000
    xs = np.linspace(a.x, b.x, n + 1)
    ds = np.cosh((xs - x0) / c)
    wsim = np.ones(n + 1); wsim[1:-1:2] = 4; wsim[2:-1:2] = 2
    largo_num = float((wsim * ds).sum() * (L / n) / 3)
    xg = float((wsim * ds * xs).sum() * (L / n) / 3) / largo_num
    if abs(largo_num - S) > 1e-6 * S:
        raise ValueError(f"Abstención: la longitud integrada ({largo_num:.6g} m) no coincide con la declarada")
    geo = [Punto(x=float(x), y=float(y(x))) for x in np.linspace(a.x, b.x, 21)]
    h_par = (w0 * S / L) * L ** 2 / (8 * flecha) if flecha > 0 else None
    acc = [(v3(xg, 0), v3(0, -w0 * S), v3(0, 0)), (v3(a.x, a.y), v3(ra_.rx_kn, ra_.ry_kn), v3(0, 0)),
           (v3(b.x, b.y), v3(rb_.rx_kn, rb_.ry_kn), v3(0, 0))]
    pasos = [f"y = c·cosh((x − x0)/c) + k. Luz L = {L:g} m, desnivel h = {h:g} m, longitud S = {S:g} m.",
             f"√(S² − h²) = 2c·senh(L/2c) → c = {c:.6g} m (bisección); x0 = xm − c·atanh(h/S) = {x0:.6g} m.",
             f"H = w0·c = {H:.4g} kN; T = H·cosh((x − x0)/c): TA = {ra_.tension_kn:.4g} kN, TB = {rb_.tension_kn:.4g} kN.",
             f"Flecha máxima bajo la cuerda en x = {xd:.4g} m (donde y' = pendiente de la cuerda): {flecha:.4g} m.",
             f"Integración numérica: longitud {largo_num:.6g} m y centro de gravedad en x = {xg:.6g} m."]
    return _cerrar(ValorCable(modo="catenaria", tension_horizontal_kn=H, tension_max_kn=tmax, reaccion_a=ra_,
                              reaccion_b=rb_, longitud_m=S, flecha_max_bajo_cuerda_m=flecha, geometria=geo,
                              parabola_equivalente_h_kn=h_par, equilibrio=equilibrio_3d(acc), pasos=pasos))


def _catenaria_simetrica(s: CableCatenaria, L: float) -> ValorCable:
    a, b = s.apoyo_a, s.apoyo_b
    w0, d = s.w0_kn_m, s.flecha_m

    def g(c):
        return 2 * c * math.sinh(L / (4 * c)) ** 2 - d          # cosh(x) − 1 = 2·senh²(x/2): no cancela con flechas pequeñas (#1238)
    lo, hi = L / 2 / 700, 1.0                       # cosh(700) es el límite del punto flotante
    while g(hi) > 0:
        hi *= 2
    c = _biseccion(g, lo, hi)
    h = w0 * c
    largo = 2 * c * math.sinh(L / (2 * c))
    tmax = w0 * (c + d)
    v = w0 * largo / 2
    ra_ = ReaccionCable(rx_kn=-h, ry_kn=v, tension_kn=math.hypot(h, v))
    rb_ = ReaccionCable(rx_kn=h, ry_kn=v, tension_kn=math.hypot(h, v))
    xm = a.x + L / 2
    xs = np.linspace(a.x, b.x, 21)
    geo = [Punto(x=float(x), y=float(a.y - d + 2 * c * math.sinh((x - xm) / (2 * c)) ** 2)) for x in xs]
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
