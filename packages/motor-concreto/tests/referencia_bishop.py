"""Bishop simplificado de referencia para #1430: no comparte código con el motor ni usa su búsqueda.

El arco se define por sus dos puntos en el terreno y su flecha; el peso, la presión de poros y el momento se integran con Gauss-Legendre
por tramos entre quiebres (el motor usa 60 dovelas), el FS sale por punto fijo (el motor usa Newton) y el mínimo, por evolución
diferencial (el motor usa rejilla y Nelder-Mead). Sin grieta de tracción.
"""
import math

import numpy as np
from scipy.optimize import differential_evolution

G, W = np.polynomial.legendre.leggauss(40)


def fs_arco(X, Y, x1, y1, x2, y2, z, s, ya, q, qx, kh, ymin, rmax):
    ch = math.hypot(x2 - x1, y2 - y1)
    f = z * ch
    R = (ch * ch / 4 + f * f) / (2 * f)
    nx, ny = -(y2 - y1) / ch, (x2 - x1) / ch
    xc, yc = (x1 + x2) / 2 + nx * (R - f), (y1 + y2) / 2 + ny * (R - f)
    if R > rmax or y1 > yc or y2 > yc or (xc > x1 and yc - R < -ymin):
        return 1e3
    cortes = [x1, x2, *X, *qx]
    if ya is not None:
        if abs(ya - yc) < R:
            medio = math.sqrt(R * R - (ya - yc) ** 2)
            cortes += [xc - medio, xc + medio]
        cortes.append(float(np.interp(ya, Y, X)))
    cortes = sorted({v for v in cortes if x1 <= v <= x2})
    x = np.concatenate([(a + b) / 2 + (b - a) / 2 * G for a, b in zip(cortes, cortes[1:])])
    b = np.concatenate([(b - a) / 2 * W for a, b in zip(cortes, cortes[1:])])
    yb = yc - np.sqrt(np.maximum(R * R - (x - xc) ** 2, 0))
    yt = np.interp(x, X, Y)
    if (yt - yb).min() < -1e-6:
        return 1e3
    if ya is None:
        w, u = s.gamma * (yt - yb), 0 * x
    else:
        w = s.gamma * np.maximum(yt - np.maximum(yb, ya), 0) + s.gamma_saturado * np.maximum(np.minimum(yt, ya) - yb, 0)
        u = 9.81 * np.maximum(np.minimum(ya, yt) - yb, 0)
    w = w + q * ((x >= qx[0]) & (x <= qx[1]))
    sa = (x - xc) / R
    ca, t = np.sqrt(np.maximum(1 - sa ** 2, 1e-12)), math.tan(math.radians(s.phi_deg))
    m = (b * w * sa).sum() + kh * (b * w * (yc - (yt + yb) / 2)).sum() / R
    if m <= 1e-9:
        return 1e3
    num = b * (s.c_kpa + np.maximum(w - u, 0) * t)
    F = 3 * float(num.sum() / m) + 1e-9
    for _ in range(4000):
        F2 = float((num / np.maximum(ca + sa * t / F, 0.2)).sum() / m)
        if abs(F2 - F) < 1e-9 or F2 < 1e-3:
            break
        F = F2
    return F2 if F2 < 1e-3 or (ca + sa * t / F2).min() > 0.2 else 1e3


def fs_minimo(p, s, H, ya=None, q=0.0, qx=(0.0, 0.0), kh=0.0, semillas=(1, 2)):
    X, Y = np.array(p.xs), np.array(p.ys)
    P = np.array([(-4 * H, 0.0), *zip(X[1:-1], Y[1:-1]), (p.x_cresta + 6 * H, H)])
    S = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])

    def objetivo(v):
        x1, y1, x2, y2 = (float(np.interp(v[i], S, P[:, j])) for i in (0, 1) for j in (0, 1))
        if math.hypot(x2 - x1, y2 - y1) < 0.1 * H or x2 <= x1 or y2 <= y1:
            return 1e3
        return fs_arco(X, Y, x1, y1, x2, y2, v[2], s, ya, q, qx, kh, 1.2 * H, 15 * max(H, p.x_cresta))
    limites = [(0, S[-2]), (S[1], S[-1]), (0.005, 0.6)]
    return min(differential_evolution(objetivo, limites, seed=k, popsize=15, maxiter=80, tol=1e-7).fun for k in semillas)
