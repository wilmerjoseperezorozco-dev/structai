"""Placa delgada por elementos finitos con aberturas, apoyos lineales y columnas (refs #1591, #1593).

Elemento rectangular ACM (12 grados) en una malla alineada con todos los bordes de aberturas, apoyos y columnas. Las columnas son
resortes repartidos en su huella: k = Ec/altura, que da la rigidez axial real y EI/altura de giro (menor que la real de 3 a 4·EI/altura).
Unidades: m, kN, kN·m/m. Momento positivo: tracción abajo.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Sequence, Tuple

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu

_EXP = ((0, 0), (1, 0), (0, 1), (2, 0), (1, 1), (0, 2), (3, 0), (2, 1), (1, 2), (0, 3), (3, 1), (1, 3))
Rect = Tuple[float, float, float, float]            # x0, y0, x1, y1


def _d(c: int, k: int) -> float:
    return math.prod(range(c - k + 1, c + 1)) if k <= c else 0.0


def _fila(x: float, y: float, dx: int, dy: int) -> np.ndarray:
    return np.array([_d(a, dx) * _d(b, dy) * (x ** (a - dx) if a >= dx else 0.0) * (y ** (b - dy) if b >= dy else 0.0) for a, b in _EXP])


def _elemento(a: float, b: float, nu: float):
    """(K para D = 1, matriz de masa ∫NᵀN, ∫N, curvaturas en el centro)"""
    C = np.array([_fila(x, y, *o) for x, y in ((0, 0), (a, 0), (a, b), (0, b)) for o in ((0, 0), (1, 0), (0, 1))])
    Ci = np.linalg.inv(C)
    Dm = np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    g, wg = np.polynomial.legendre.leggauss(4)
    K, M, f = np.zeros((12, 12)), np.zeros((12, 12)), np.zeros(12)
    for gx, wx in zip(g, wg):
        for gy, wy in zip(g, wg):
            x, y, w = a * (1 + gx) / 2, b * (1 + gy) / 2, wx * wy * a * b / 4
            B = np.array([_fila(x, y, 2, 0), _fila(x, y, 0, 2), 2 * _fila(x, y, 1, 1)])
            N = _fila(x, y, 0, 0)
            K += w * B.T @ Dm @ B
            M += w * np.outer(N, N)
            f += w * N
    B0 = np.array([_fila(a / 2, b / 2, 2, 0), _fila(a / 2, b / 2, 0, 2), 2 * _fila(a / 2, b / 2, 1, 1)])
    return Ci.T @ K @ Ci, Ci.T @ M @ Ci, Ci.T @ f, -Dm @ B0 @ Ci


def _lineas(largo: float, marcas: Sequence[float], h: float) -> np.ndarray:
    m = sorted({0.0, largo, *(min(max(v, 0.0), largo) for v in marcas)})
    m = [m[0]] + [b for a, b in zip(m, m[1:]) if b - a > 1e-6]
    out = [0.0]
    for a, b in zip(m, m[1:]):
        n = max(1, math.ceil((b - a) / h - 1e-9))
        out += [a + (b - a) * i / n for i in range(1, n + 1)]
    return np.array(out)


@dataclass
class ResultadoPlaca:
    xs: np.ndarray
    ys: np.ndarray
    w: np.ndarray                          # flecha en los nudos (m), hacia abajo; nan donde no hay losa
    m: np.ndarray                          # (3, nx, ny): Mx, My, Mxy en el centro de cada elemento; nan en aberturas
    reaccion_apoyos_kn: List[float]        # una por apoyo lineal; los nudos compartidos se reparten por igual
    columnas: List[Tuple[float, float, float]] = field(default_factory=list)      # (N, Mx, My) sobre el centro de cada una
    residuo: float = 0.0


def resolver(lx: float, ly: float, D: float, nu: float, q: float, apoyos: Sequence[Rect], columnas: Sequence[Rect], k_col: float,
             aberturas: Sequence[Rect], h: float) -> ResultadoPlaca:
    """Placa [0, lx] × [0, ly]. `apoyos`: segmentos paralelos a los ejes con w = 0. `columnas` y `aberturas`: rectángulos."""
    rect = [*apoyos, *columnas, *aberturas]
    xs = _lineas(lx, [v for r in rect for v in (r[0], r[2])], h)
    ys = _lineas(ly, [v for r in rect for v in (r[1], r[3])], h)
    nx, ny = len(xs) - 1, len(ys) - 1
    cx, cy = (xs[1:] + xs[:-1]) / 2, (ys[1:] + ys[:-1]) / 2
    CX, CY = np.meshgrid(cx, cy, indexing="ij")

    def dentro(r):
        return (CX > r[0]) & (CX < r[2]) & (CY > r[1]) & (CY < r[3])
    hueco = np.zeros((nx, ny), bool)
    for r in aberturas:
        hueco |= dentro(r)
    en_col = [dentro(r) & ~hueco for r in columnas]
    es_col = np.any(en_col, axis=0) if columnas else np.zeros((nx, ny), bool)
    cache: Dict[Tuple[float, float], tuple] = {}
    filas, cols, vals = [], [], []
    N = (nx + 1) * (ny + 1)
    F = np.zeros(3 * N)
    I, J = np.nonzero(~hueco)
    a, b = np.diff(xs)[I], np.diff(ys)[J]
    base = I * (ny + 1) + J
    nud = np.stack([base, base + ny + 1, base + ny + 2, base + 1], 1)
    gl = (nud[:, :, None] * 3 + np.arange(3)).reshape(len(base), 12)
    clave = np.round(np.stack([a, b], 1), 9)
    tam, inv = np.unique(clave, axis=0, return_inverse=True)
    inv = inv.ravel()
    M = np.full((3, nx, ny), np.nan)
    for t, (ea, eb) in enumerate(tam):
        cache[t] = _elemento(ea, eb, nu)
        e = np.nonzero(inv == t)[0]
        Ke, Me, fe, _ = cache[t]
        kk = (k_col * es_col[I[e], J[e]])[:, None, None] * Me + D * Ke
        filas.append(np.repeat(gl[e], 12, 1).ravel())
        cols.append(np.tile(gl[e], (1, 12)).ravel())
        vals.append(kk.ravel())
        np.add.at(F, gl[e].ravel(), np.tile(q * fe, len(e)))
    K = coo_matrix((np.concatenate(vals), (np.concatenate(filas), np.concatenate(cols))), shape=(3 * N, 3 * N)).tocsr()
    activo = np.zeros(N, bool)
    activo[nud.ravel()] = True
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    X, Y = X.ravel(), Y.ravel()
    fijo = np.zeros((N, 3), bool)
    fijo[~activo] = True
    tol = 1e-7
    en_apoyo = []
    for x0, y0, x1, y1 in apoyos:
        s = activo & (X >= x0 - tol) & (X <= x1 + tol) & (Y >= y0 - tol) & (Y <= y1 + tol)
        en_apoyo.append(s)
        fijo[s, 0] = True
        fijo[s, 1 if y1 - y0 <= tol else 2] = True                    # sin flecha a lo largo del apoyo: giro nulo en ese sentido
    lib = ~fijo.ravel()
    u = np.zeros(3 * N)
    lu = splu(K[lib][:, lib].tocsc())
    u[lib] = lu.solve(F[lib])
    if not np.isfinite(u).all():
        raise ValueError("La losa no está bien apoyada: el modelo es inestable. Agregue apoyos.")
    R = (K @ u - F).reshape(N, 3)[:, 0]
    veces = np.sum(en_apoyo, axis=0) if en_apoyo else np.zeros(N)
    reac = [float((-R[s] / veces[s]).sum()) for s in en_apoyo]
    colres = []
    U = u[gl]
    for t in range(len(tam)):
        e = np.nonzero(inv == t)[0]
        M[:, I[e], J[e]] = D * (cache[t][3] @ U[e].T)
    for c, s in zip(columnas, en_col):
        n = mx = my = 0.0
        ccx, ccy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
        for e in np.nonzero(s[I, J])[0]:
            _, Me, _, _ = cache[inv[e]]
            fz = k_col * Me @ U[e]                                    # fuerzas nodales equivalentes, incluidos sus pares
            px = X[nud[e]] - ccx
            py = Y[nud[e]] - ccy
            n += fz[0::3].sum()
            mx += (fz[0::3] * px).sum() + fz[1::3].sum()
            my += (fz[0::3] * py).sum() + fz[2::3].sum()
        colres.append((float(n), float(mx), float(my)))
    carga = q * float((a * b).sum())
    total = sum(reac) + sum(c[0] for c in colres)
    w = np.where(activo, u[0::3], np.nan).reshape(nx + 1, ny + 1)
    return ResultadoPlaca(xs, ys, w, M, reac, colres, abs(total / carga - 1))


def wood_armer(m: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(abajo x, abajo y, arriba x, arriba y): momentos de diseño ≥ 0 que cubren el de torsión con barras en x y en y."""
    mx, my, t = m[0], m[1], np.abs(m[2])

    def cara(ax, ay):
        x, y = ax + t, ay + t
        with np.errstate(divide="ignore", invalid="ignore"):
            y2 = np.where(ax != 0, ay + t ** 2 / np.abs(ax), 0.0)
            x2 = np.where(ay != 0, ax + t ** 2 / np.abs(ay), 0.0)
        x, y = np.where(x < 0, 0.0, x), np.where(x < 0, y2, y)
        x, y = np.where((y < 0) & (ax + t >= 0), x2, x), np.where(y < 0, 0.0, y)
        return np.maximum(x, 0.0), np.maximum(y, 0.0)
    bx, by = cara(mx, my)
    tx, ty = cara(-mx, -my)
    return bx, by, tx, ty


def promedio_en_franja(campo: np.ndarray, cortes: np.ndarray, ancho: float) -> np.ndarray:
    """Promedio móvil de `campo` (elementos) a lo largo del eje 1, en una franja de `ancho` centrada; las aberturas (nan) no cuentan
    y cortan la franja: solo se promedia el tramo de losa continua donde está el elemento."""
    n = campo.shape[1]
    c, L = (cortes[1:] + cortes[:-1]) / 2, np.diff(cortes)
    out = np.full_like(campo, np.nan)
    for i in range(campo.shape[0]):
        fila = campo[i]
        ok = ~np.isnan(fila)
        ini = 0
        while ini < n:
            if not ok[ini]:
                ini += 1
                continue
            fin = ini
            while fin < n and ok[fin]:
                fin += 1
            a0, a1 = cortes[ini], cortes[fin]
            f, l = fila[ini:fin], L[ini:fin]
            ac = np.r_[0.0, np.cumsum(f * l)]
            b = min(ancho, a1 - a0)
            lo = np.clip(c[ini:fin] - b / 2, a0, a1 - b)
            out[i, ini:fin] = (np.interp(lo + b, cortes[ini:fin + 1], ac) - np.interp(lo, cortes[ini:fin + 1], ac)) / b
            ini = fin
    return out
