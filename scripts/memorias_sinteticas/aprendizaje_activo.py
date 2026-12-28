"""Confiabilidad con kriging y aprendizaje activo (#307). Funciones puras: solo numpy y scipy.

Método: AK-MCS (Echard, Gayton y Lemaire, 2011, doi:10.1016/j.strusafe.2011.01.002) sobre una población de muestreo por
importancia. El kriging predice el signo de g en cada punto; U = |media| / desviación dice en cuál es más dudoso, y solo ahí
se llama a la función real. Si quedan puntos con U < 2 al agotar el cupo de llamadas, **no hay resultado**.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.linalg import cho_solve, cholesky, solve_triangular
from scipy.optimize import minimize
from scipy.special import ndtri

U_MIN = 2.0
CONFIRMACIONES = 3        # veces seguidas que debe cumplirse U ≥ 2: con pocos puntos el kriging se cree seguro antes de tiempo
PEPITA = 1e-10
LOG_L = (math.log(0.2), math.log(200.0))


@dataclass(frozen=True)
class Resultado:
    pf: float | None            # None: no convergió
    beta: float | None
    cov: float | None
    llamadas: int
    convergio: bool
    u_min: float


class Kriging:
    """Kriging ordinario, núcleo gaussiano anisótropo, máxima verosimilitud concentrada con gradiente analítico."""

    def __init__(self, x: np.ndarray, y: np.ndarray, log_l: np.ndarray | None = None):
        self.x, self.m0, self.s0 = x, float(y.mean()), float(y.std()) or 1.0
        self.y = (y - self.m0) / self.s0
        self.d2 = (x[:, None, :] - x[None, :, :]) ** 2
        inicios = [np.full(x.shape[1], math.log(3.0))] + ([] if log_l is None else [log_l])
        mejor = min((minimize(self._nlml, t, jac=True, method="L-BFGS-B", bounds=[LOG_L] * x.shape[1],
                              options={"maxiter": 60}) for t in inicios), key=lambda r: r.fun)
        self.log_l = mejor.x
        self._fijar(self.log_l)

    def _fijar(self, t):
        n = len(self.y)
        self.k = np.exp(-0.5 * (self.d2 @ np.exp(-2 * t)))
        self.c = cholesky(self.k + PEPITA * np.eye(n), lower=True)
        self.ki1 = cho_solve((self.c, True), np.ones(n))
        self.mu = float(self.ki1 @ self.y / self.ki1.sum())
        self.a = cho_solve((self.c, True), self.y - self.mu)
        self.s2 = max(float((self.y - self.mu) @ self.a / n), 1e-300)

    def _nlml(self, t):
        n = len(self.y)
        try:
            self._fijar(t)
        except np.linalg.LinAlgError:
            return 1e10, np.zeros_like(t)
        f = 0.5 * n * math.log(self.s2) + float(np.log(np.diag(self.c)).sum())
        w = cho_solve((self.c, True), np.eye(n)) - np.outer(self.a, self.a) / self.s2
        grad = 0.5 * np.einsum("ij,ijk->k", w * self.k, self.d2) * np.exp(-2 * t)
        return f, grad

    def predecir(self, z: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        e = np.exp(-self.log_l)
        a, b = z * e, self.x * e
        d = np.maximum((a * a).sum(1)[:, None] + (b * b).sum(1)[None, :] - 2 * a @ b.T, 0.0)
        r = np.exp(-0.5 * d)
        v = solve_triangular(self.c, r.T, lower=True)
        var = 1 - (v * v).sum(0) + (1 - r @ self.ki1) ** 2 / self.ki1.sum()
        return self.m0 + self.s0 * (self.mu + r @ self.a), self.s0 * np.sqrt(np.maximum(self.s2 * var, 1e-24))


def estimar(g, poblacion: np.ndarray, pesos: np.ndarray, *, n_inicial: int, max_llamadas: int, rng) -> Resultado:
    """Pf = media de pesos·1[g<0] sobre la población, con el signo de g tomado del kriging y de los puntos ya calculados."""
    n = len(poblacion)
    if len(pesos) != n or not 2 <= n_inicial <= min(n, max_llamadas):
        raise ValueError("población, pesos o número inicial de puntos incoherentes")
    idx = list(rng.choice(n, n_inicial, replace=False))
    signo = np.zeros(n)
    y = np.asarray(g(poblacion[idx]), float)
    signo[idx] = np.where(y < 0, -1.0, 1.0)
    x = poblacion[idx]
    log_l, u_min, seguidas = None, 0.0, 0
    while True:
        if not np.all(np.isfinite(y)):
            raise ValueError("la función de estado límite dio un valor no finito")
        km = Kriging(x, y, log_l)
        log_l = km.log_l
        media, desv = km.predecir(poblacion)
        u = np.where(signo != 0, np.inf, np.abs(media) / desv)
        k = int(np.argmin(u))
        u_min = float(u[k])
        seguidas = seguidas + 1 if u_min >= U_MIN and np.any(signo < 0) else 0
        if seguidas >= CONFIRMACIONES or len(idx) == n:
            break
        if len(idx) >= max_llamadas:
            return Resultado(None, None, None, len(idx), False, u_min)
        yk = float(np.asarray(g(poblacion[k:k + 1]))[0])
        idx.append(k)
        signo[k] = -1.0 if yk < 0 else 1.0
        x, y = np.vstack([x, poblacion[k]]), np.append(y, yk)
    falla = np.where(signo != 0, signo < 0, media < 0)
    iw = falla * pesos
    pf = float(iw.mean())
    if pf <= 0:
        return Resultado(None, None, None, len(idx), False, u_min)      # ninguna falla en la población: no es Pf = 0
    cov = float(iw.std(ddof=1) / (math.sqrt(n) * pf))
    return Resultado(pf, float(-ndtri(min(pf, 1 - 1e-16))), cov, len(idx), True, u_min)


def form_amortiguado(g, dim: int, *, h: float = 1e-4, max_iter: int = 100, radio: float = 24.0) -> tuple[np.ndarray, bool, int]:
    """Punto de diseño con paso HL-RF recortado hasta que baje ½|u|² + c|g| (idea de Zhang y Der Kiureghian): (u*, convergió, llamadas).

    El paso completo puede oscilar sin fin cuando g es el mínimo de dos modos de falla. En una arista así puede volver
    `convergió = False` con un punto útil: quien lo use para muestrear debe juzgarlo por el CoV del muestreo."""
    u, n, escala = np.zeros(dim), 0, 1.0
    for k in range(max_iter):
        gv = np.asarray(g(np.vstack([u, u + h * np.eye(dim)])), float)
        n += dim + 1
        g0, grad = float(gv[0]), (gv[1:] - gv[0]) / h
        n2 = float(grad @ grad)
        if n2 == 0 or not math.isfinite(n2):
            return u, False, n
        if k == 0:
            escala = abs(g0) or 1.0
        paso = (grad @ u - g0) / n2 * grad - u
        en_borde = abs(g0) < 1e-3 * escala
        if np.linalg.norm(paso) < 1e-3 and en_borde:
            return u, True, n
        c = 2 * max(np.linalg.norm(u), np.linalg.norm(u + paso)) / math.sqrt(n2)
        actual, s = 0.5 * u @ u + c * abs(g0), 1.0
        while s > 1e-4:
            v = u + s * paso
            n += 1
            if 0.5 * v @ v + c * abs(float(np.asarray(g(v[None]))[0])) < actual:
                break
            s /= 2
        else:
            return u, False, n
        u = v
        if np.linalg.norm(u) > radio:
            return u, False, n
    return u, False, n


def costo_de_equilibrio(cpu_ref: float, cpu_ak: float, llamadas_ref: float, llamadas_ak: float) -> float | None:
    """Segundos por llamada a partir de los cuales el kriging cuesta menos que la referencia. None si no ahorra llamadas."""
    if llamadas_ref <= llamadas_ak:
        return None
    return max((cpu_ak - cpu_ref) / (llamadas_ref - llamadas_ak), 0.0)
