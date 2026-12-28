"""Lectura de máximos anuales del IDEAM y ajuste GEV (protocolo §21), sin red ni base de datos."""
from __future__ import annotations

import csv
import math

import numpy as np
from scipy import stats


def leer(f):
    s = {}
    for r in csv.DictReader(open(f, encoding="utf-8")):
        try:
            s[int(r["fechaObservacion"][:4])] = float(r["valorObservado"])
        except (ValueError, KeyError):
            pass
    return s


def inicio_lmom(x):
    """Valores iniciales GEV por L-momentos (Hosking 1990); solo aceleran la maxima verosimilitud, no la cambian."""
    xs = np.sort(x); n = len(xs); j = np.arange(1, n + 1)
    b0 = xs.mean(); b1 = ((j - 1) / (n - 1) * xs).mean(); b2 = ((j - 1) * (j - 2) / ((n - 1) * (n - 2)) * xs).mean()
    l1, l2, l3 = b0, 2 * b1 - b0, 6 * b2 - 6 * b1 + b0
    t3 = l3 / l2 if l2 > 0 else 0.0
    z = 2 / (3 + t3) - np.log(2) / np.log(3)
    k = 7.8590 * z + 2.9554 * z * z
    if abs(k) < 1e-6:
        return 0.0, l1 - 0.5772 * l2 / np.log(2), l2 / np.log(2)
    g = math.gamma(1 + k)
    esc = l2 * k / ((1 - 2 ** (-k)) * g)
    return k, l1 - esc * (1 - g) / k, esc


def ajustar_gev(x):
    try:
        k, loc, sc = inicio_lmom(x)
        return stats.genextreme.fit(x, k, loc=loc, scale=max(sc, 1e-9))
    except Exception:
        return stats.genextreme.fit(x)


def q_gev(p, T):
    return stats.genextreme.ppf(1 - 1 / np.asarray(T, float), *p)
