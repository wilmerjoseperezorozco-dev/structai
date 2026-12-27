"""Estimador de Pf corregido para la confiabilidad de pórticos (#307, F3b-2). Funciones puras: solo numpy y scipy.

La F3b muestrea alrededor del punto de FORM. En columnas donde se cruzan dos modos de falla ese punto oscila y la muestra queda
mal centrada. Aquí se busca un punto por modo, con paso recortado si el normal no converge, y se muestrea la mezcla de todos.
`direccional` estima lo mismo sin usar ningún punto de FORM: sirve para comprobarlo.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.special import ndtri
from scipy.stats import chi2

import aprendizaje_activo as ak

MARGEN = 1.0                # puntos hasta techo + MARGEN acompañan a los que están dentro del techo
SEPARACION = 0.5            # dos puntos más cerca que esto cuentan como uno


def mezcla(g_u, centros: list[np.ndarray], n: int, rng) -> tuple[float, float]:
    """(Pf, CoV) muestreando a partes iguales de N(centro, I). Peso = φ(u) / media de φ(u − centro): insesgado con cualquier centro."""
    c = np.array(centros)
    dim = c.shape[1]
    quien = np.arange(n) % len(c)
    u = c[quien] + rng.standard_normal((n, dim))
    expo = u @ c.T - 0.5 * (c * c).sum(1)                       # log φ(u − c_j)/φ(u)
    m = expo.max(1)
    w = np.exp(-m) / np.exp(expo - m[:, None]).mean(1)
    iw = (g_u(u) < 0) * w
    pf = float(iw.mean())
    var = sum(iw[quien == j].var(ddof=1) * (quien == j).sum() for j in range(len(c))) / n ** 2      # estratos por centro
    return pf, math.sqrt(var) / pf if pf > 0 else math.inf


def centros(modos, dim: int, form) -> tuple[list[np.ndarray], bool]:
    """Un punto de diseño por modo; `form(g)` → (u*, convergió) es el normal y el recortado entra solo si aquel falla."""
    pts, todos = [], True
    for g in modos:
        u, ok = form(g)
        if not ok:
            u, ok, _ = ak.form_amortiguado(g, dim)
        todos &= ok
        if np.all(np.isfinite(u)) and all(np.linalg.norm(u - p) > SEPARACION for p in pts):
            pts.append(u)
    return pts, todos


def direccional(g_u, dim: int, n: int, rng, *, r_max: float = 9.0, paso: float = 0.15) -> tuple[float, float]:
    """(Pf, CoV) por muestreo direccional: en cada dirección al azar, probabilidad χ² más allá del primer cruce de g = 0.

    Supone que tras el primer cruce no se vuelve a la zona segura; si se volviera, sobrestima Pf."""
    d = rng.standard_normal((n, dim))
    d /= np.linalg.norm(d, axis=1)[:, None]
    vivos, bajo = np.arange(n), np.zeros(n)
    alto = np.full(n, np.inf)
    for r in np.arange(paso, r_max + paso / 2, paso):
        falla = g_u(d[vivos] * r) < 0
        alto[vivos[falla]] = r
        bajo[vivos[falla]] = r - paso
        vivos = vivos[~falla]
        if not len(vivos):
            break
    k = np.flatnonzero(np.isfinite(alto))
    a, b = bajo[k], alto[k]
    for _ in range(12):
        m = (a + b) / 2
        f = g_u(d[k] * m[:, None]) < 0 if len(k) else np.zeros(0, bool)
        a, b = np.where(f, a, m), np.where(f, m, b)
    p = np.zeros(n)
    p[k] = chi2.sf(((a + b) / 2) ** 2, dim)
    pf = float(p.mean())
    return pf, float(p.std(ddof=1) / (math.sqrt(n) * pf)) if pf > 0 else math.inf


def beta_elemento(modos, dim: int, form, rng, *, techo: float, n: int, n_rep: int, cov_max: float) -> dict:
    """modos[0] es la g completa (falla si es negativa); los demás son sus modos por separado y solo sirven para centrar la muestra."""
    g = modos[0]
    pts, conv = centros(modos, dim, form)
    segura = float(g(np.zeros((1, dim)))[0]) >= 0
    cerca = [p for p in pts if np.linalg.norm(p) <= techo] if segura else pts
    if cerca and segura:                                        # con un punto dudoso dentro del techo, el de otro modo apenas afuera
        cerca = [p for p in pts if np.linalg.norm(p) <= techo + MARGEN]            # puede ser el bueno (columna 237-24 de #307)
    if not cerca:
        if conv:
            return {"beta": techo, "techo": True, "cov": 0.0, "impreciso": False, "form": True, "centros": pts}
        cerca = [np.zeros(dim)]                                 # nada confiable: Monte Carlo directo de resguardo
        pf, cov = mezcla(g, cerca, n, rng)
        if pf <= 0:
            return {"beta": techo, "techo": True, "cov": 0.0, "impreciso": False, "form": False, "centros": pts}
    else:
        pf, cov = mezcla(g, cerca, n, rng)
        if cov > cov_max:
            pf, cov = mezcla(g, cerca, n_rep, rng)
        if pf <= 0:
            return {"beta": techo, "techo": True, "cov": cov, "impreciso": True, "form": conv, "centros": pts}
    b = float(-ndtri(min(pf, 1 - 1e-16)))
    return {"beta": min(b, techo), "techo": b >= techo, "cov": cov, "impreciso": cov > cov_max, "form": conv, "centros": pts}
