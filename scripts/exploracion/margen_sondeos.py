"""#308 D2: ¿cuánto margen le queda a un método aprendido para decidir dónde perforar el siguiente sondeo?

Lote de 40 x 30 m con 30 pilotes en arcilla blanda. ln(Su/Su_medio) es un campo gaussiano; en algunos escenarios puede haber además un
lente blando oculto. Tras los 4 sondeos iniciales se pueden hacer hasta 2 más. Cada pilote se diseña con su posterior.

Pérdida: metros de pilote de más, y 19 veces los metros que falten (la decisión óptima es el percentil 95 del largo requerido).
El valor de cada estrategia se calcula con la MISMA tabla de escenarios de medición (preposterior), así que las diferencias no
traen ruido de muestreo entre estrategias. El óptimo se busca a dos pasos entre todas las posiciones candidatas: es el techo de
cualquier política aprendida dentro de este modelo (con dos sondeos, 12 posiciones y N_Y mediciones posibles por sondeo).

Uso:  python scripts/exploracion/margen_sondeos.py COV THETA_M LENTE(0|1) LOTES [SEMILLA]
THETA_M = 0 significa escala de fluctuación desconocida (10, 30 u 80 m con igual probabilidad).
"""
from __future__ import annotations

import functools
import json
import os
import sys

import numpy as np

ANCHO, LARGO = 40.0, 30.0
RUIDO = 0.10                         # desviación de ln Su medido por sondeo (promedio en profundidad)
FALTA = 19.0                         # penalización relativa por metro faltante: percentil 95
P_LENTE, R_LENTE, F_LENTE = 0.5, 8.0, 0.5
N_Y = 8                              # mediciones posibles por sondeo, equiprobables
PRECIO_M, PRECIO_SONDEO_M = 812_627.0, 970_000.0      # INVIAS 2026-1, como en H1 y H7 (perforación: referencia alta)
Q_KN = 600.0
INICIALES = np.array([[10, 7.5], [30, 7.5], [10, 22.5], [30, 22.5]], float)


def _malla(nx, ny, m=3.0):
    return np.array([[x, y] for y in np.linspace(m, LARGO - m, ny) for x in np.linspace(m, ANCHO - m, nx)])


PILOTES, CANDIDATOS = _malla(6, 5), _malla(4, 3)
Z = np.linspace(np.log(0.12), np.log(6.0), 57)        # malla de ln F


@functools.lru_cache(maxsize=1)
def capacidad_por_factor() -> tuple[np.ndarray, np.ndarray]:
    """Largos (m) y capacidad admisible (kN) del motor de pilotes para cada factor de Su; excavado de 0,5 m, FS de la NSR-10."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "packages", "motor-pilotes"))
    from src.axial import Estrato, Pilote
    from src.mixto import capacidad_mixta
    largos = np.arange(3.0, 80.01, 1.0)

    def q(f, L):
        capas = [Estrato(espesor_m=1.0, gamma_kn_m3=16.0, gamma_sat_kn_m3=16.5, comportamiento="no_drenado",
                         su_kpa=f * (20.0 + 2.0 * (z + 0.5))) for z in range(90)]
        return capacidad_mixta(capas, Pilote(seccion="circular", ancho_m=0.5, longitud_m=float(L), tipo="excavado"),
                               nivel_freatico_m=1.0, combinacion="cm_cv_normal")["q_adm_kn"]
    return largos, np.array([[q(float(np.exp(z)), L) for L in largos] for z in Z])


def largo_requerido() -> np.ndarray:
    """Largo (m) que pide el motor de pilotes para cada factor de Su."""
    largos, cap = capacidad_por_factor()
    return np.array([np.interp(Q_KN, c, largos) for c in cap])


def tabla_perdida(L: np.ndarray) -> np.ndarray:
    d = L[:, None] - L[None, :]                       # diseñado - requerido
    return np.where(d >= 0, d, -FALTA * d)


class Modelo:
    """Mezcla de gaussianas: cada modo es una escala de fluctuación y un lente (o ninguno)."""

    def __init__(self, cov, thetas, lente, L):
        self.s2 = np.log(1 + cov * cov)
        self.thetas, self.T = thetas, tabla_perdida(L).astype(np.float32)
        self.pts = np.vstack([INICIALES, CANDIDATOS, PILOTES])
        self.nI, self.nC = len(INICIALES), len(CANDIDATOS)
        d = np.linalg.norm(self.pts[:, None] - self.pts[None], axis=2)
        self.C = [self.s2 * np.exp(-2 * d / t) for t in thetas]
        base = np.full(len(self.pts), -self.s2 / 2)
        medias, pesos = [base], [1 - P_LENTE if lente else 1.0]
        if lente:
            centros = _malla(6, 4, 4.0)
            for c in centros:
                dentro = np.linalg.norm(self.pts - c, axis=1) <= R_LENTE
                medias.append(base + dentro * np.log(F_LENTE))
                pesos.append(P_LENTE / len(centros))
        self.mu, self.lw = np.array(medias), np.log(pesos) - np.log(len(thetas))
        self._k = {}

    def _kr(self, S):
        if S not in self._k:
            i, out = list(S), []
            for C in self.C:
                K = C[np.ix_(i, i)] + RUIDO ** 2 * np.eye(len(i))
                inv = np.linalg.inv(K)
                G = C[:, i] @ inv
                out.append((G, np.maximum(np.diag(C) - np.sum(G * C[:, i], axis=1), 1e-9), inv, np.linalg.slogdet(K)[1]))
            self._k[S] = out
        return self._k[S]

    def posterior(self, S, Y):
        """Y (n, |S|) -> pesos (n, modos), medias (n, modos, puntos), varianzas (modos, puntos)."""
        W, M, V = [], [], []
        for G, v, inv, ld in self._kr(S):
            r = Y[:, None, :] - self.mu[None][:, :, list(S)]
            W.append(self.lw - 0.5 * (ld + np.einsum("nmi,ij,nmj->nm", r, inv, r)))
            M.append(self.mu[None] + r @ G.T)
            V.append(np.repeat(v[None], len(self.mu), 0))
        w = np.concatenate(W, 1)
        w = np.exp(w - w.max(1, keepdims=True))
        return w / w.sum(1, keepdims=True), np.concatenate(M, 1), np.concatenate(V, 0)

    def _masa(self, S, Y):
        w, m, v = self.posterior(S, Y)
        a = self.nI + self.nC
        q = np.zeros((len(Y), len(PILOTES), len(Z)), np.float32)
        for j in range(w.shape[1]):
            if w[:, j].max() < 1e-4:
                continue
            u = (Z.astype(np.float32) - m[:, j, a:, None].astype(np.float32)) ** 2 / (-2 * v[j, a:, None]).astype(np.float32)
            p = np.exp(u)
            q += (w[:, j, None, None] / np.maximum(p.sum(2, keepdims=True), 1e-30)).astype(np.float32) * p
        return q

    def perdida(self, S, Y) -> np.ndarray:
        """Pérdida esperada total (m) con la mejor decisión por pilote."""
        return (self._masa(S, Y) @ self.T.T).min(2).sum(1)

    def perdida_largo_unico(self, S, Y) -> np.ndarray:
        return (self._masa(S, Y) @ self.T.T).sum(1).min(1)

    def mediciones(self, S, y, c) -> np.ndarray:
        """N_Y mediciones equiprobables en el candidato c dada la información (S, y)."""
        w, m, v = self.posterior(S, y[None])
        mm, sd = m[0, :, c], np.sqrt(v[:, c] + RUIDO ** 2)
        g = np.linspace((mm - 4 * sd).min(), (mm + 4 * sd).max(), 800)
        d = (w[0, :, None] / sd[:, None] * np.exp(-0.5 * ((g - mm[:, None]) / sd[:, None]) ** 2)).sum(0)
        F = np.cumsum(d) / d.sum()
        return np.interp((np.arange(N_Y) + 0.5) / N_Y, F, g)

    def varianza_pilotes(self, S) -> float:
        a = self.nI + self.nC
        return float(np.mean([v[a:].sum() for _, v, _, _ in self._kr(S)]))


def _inicio(M: Modelo, r: np.random.Generator):
    """Mediciones simuladas en los 4 sondeos iniciales."""
    j = r.choice(len(M.lw), p=np.exp(M.lw) / np.exp(M.lw).sum())
    C = M.C[r.integers(len(M.C))]
    I = tuple(range(M.nI))
    K = C[np.ix_(I, I)] + RUIDO ** 2 * np.eye(M.nI)
    y0 = M.mu[j][list(I)] + np.linalg.cholesky(K) @ r.standard_normal(M.nI)
    return y0, I, [M.nI + k for k in range(M.nC)], j


def lote(M: Modelo, r: np.random.Generator) -> dict:
    """Un lote: se simulan las 4 mediciones iniciales y se valora cada estrategia para 0, 1 y 2 sondeos más."""
    y0, I, cand, _ = _inicio(M, r)
    L0 = float(M.perdida(I, y0[None])[0])
    L1, W = np.zeros((M.nC, N_Y)), np.full((M.nC, N_Y, M.nC), np.inf)
    for a, ca in enumerate(cand):
        Sa = I + (ca,)
        ya = np.array([np.append(y0, v) for v in M.mediciones(I, y0, ca)])
        L1[a] = M.perdida(Sa, ya)
        for i in range(N_Y):
            for b, cb in enumerate(cand):
                if b != a:
                    yb = np.array([np.append(ya[i], v) for v in M.mediciones(Sa, ya[i], cb)])
                    W[a, i, b] = M.perdida(Sa + (cb,), yb).mean()
    v1, pares = L1.mean(1), W.mean(1)
    g = int(v1.argmin())
    m1 = min(range(M.nC), key=lambda a: M.varianza_pilotes(I + (cand[a],)))
    m2 = min((b for b in range(M.nC) if b != m1), key=lambda b: M.varianza_pilotes(I + (cand[m1], cand[b])))
    Q = W.min(2).mean(1)
    fuera = ~np.eye(M.nC, dtype=bool)
    cs = [n * PRECIO_SONDEO_M / PRECIO_M for n in (10, 20, 30)]                     # costo de un sondeo en metros de pilote
    neto = {}
    for prof, c in zip((10, 20, 30), cs):
        sig = np.minimum(L1, c + W.min(2))                                          # tras el primero, parar o seguir
        opt = min(L0, float((c + sig.mean(1)).min()))
        goloso = L0 if c + v1[g] >= L0 else float(c + sig[g].mean())
        neto[str(prof)] = {"parar": L0, "goloso": goloso, "optimo": opt, "fijo_1": c + float(v1[m1]), "fijo_2": 2 * c + float(pares[m1, m2])}
    return {"sin_mas": L0, "largo_unico": float(M.perdida_largo_unico(I, y0[None])[0]), "uno_max_duda": float(v1[m1]), "uno_optimo": float(v1[g]),
            "azar": float(pares[fuera].mean()), "max_duda": float(pares[m1, m2]), "mejor_fijo": float(pares.min()),
            "goloso": float(Q[g]), "optimo": float(Q.min()), "neto": neto}


def tres_sondeos(M: Modelo, r: np.random.Generator) -> dict:
    """Goloso contra óptimo con 3 sondeos más (recursión completa; conviene N_Y pequeño)."""
    y0, I, cand, _ = _inicio(M, r)

    def valor(S, y, k):
        """(óptimo, goloso, valor a un paso del mejor) con k sondeos por hacer desde (S, y)."""
        opt, uno, gol = [], [], []
        for c in (c for c in cand if c not in S):
            ys = np.array([np.append(y, v) for v in M.mediciones(S, y, c)])
            uno.append(M.perdida(S + (c,), ys).mean())
            if k > 1:
                h = [valor(S + (c,), v, k - 1) for v in ys]
                opt.append(np.mean([x[0] for x in h]))
                gol.append(np.mean([x[1] for x in h]))
        g = int(np.argmin(uno))
        return (min(opt), gol[g]) if k > 1 else (uno[g], uno[g])
    o, g = valor(I, y0, 3)
    return {"sin_mas": float(M.perdida(I, y0[None])[0]), "goloso": float(g), "optimo": float(o)}


def contraste_terrenos(M: Modelo, r: np.random.Generator, S: tuple, n: int) -> dict:
    """Validación por otro camino: se simulan n terrenos completos, se diseña con lo medido y se cuenta la pérdida REAL."""
    a, real, prev, cortos = M.nI + M.nC, [], [], []
    for _ in range(n):
        j, C = r.choice(len(M.lw), p=np.exp(M.lw) / np.exp(M.lw).sum()), M.C[r.integers(len(M.C))]
        f = M.mu[j] + np.linalg.cholesky(C + 1e-9 * np.eye(len(C))) @ r.standard_normal(len(C))
        y = f[list(S)] + RUIDO * r.standard_normal(len(S))
        E = M._masa(S, y[None])[0] @ M.T.T
        d = E.argmin(1)
        z = np.abs(Z[None] - f[a:, None]).argmin(1)
        prev.append(float(E.min(1).sum()))
        real.append(float(M.T[d, z].sum()))
        cortos.append(float(np.mean(z < d)))                    # menos Su que la supuesta: pilote corto
    dif = np.array(real) - np.array(prev)
    return {"previsto": float(np.mean(prev)), "real": float(np.mean(real)), "error_estandar": float(dif.std(ddof=1) / np.sqrt(n)),
            "pilotes_cortos": float(np.mean(cortos))}


def pilote_de_prueba(cov: float, theta: float, r: np.random.Generator, lotes: int = 4000, lam: float = 1.45) -> dict:
    """Supuesto de H1: la prueba de carga de UN pilote representa a los 30. Aquí la resistencia varía dentro del lote.

    corto = pilote cuya capacidad real es menor que el 80 % de la que mostró el de prueba (el mismo umbral de H1). `lam` es la mediana
    aproximada de medido/predicho en arcilla (H1). El ahorro es en longitud y no descuenta el precio de la prueba.
    """
    s2 = np.log(1 + cov * cov)
    d = np.linalg.norm(PILOTES[:, None] - PILOTES[None], axis=2)
    A = np.linalg.cholesky(s2 * np.exp(-2 * d / theta) + 1e-9 * np.eye(len(PILOTES)))
    f = r.standard_normal((lotes, len(PILOTES))) @ A.T
    centro = int(np.argmin(np.linalg.norm(PILOTES - [ANCHO / 2, LARGO / 2], axis=1)))
    largos, cap = capacidad_por_factor()
    q0 = cap[np.abs(Z).argmin()]
    i = int(np.searchsorted(q0, Q_KN))
    raz = np.exp(np.interp(f, Z, np.log(cap[:, i] / q0[i])))      # capacidad de cada pilote / capacidad con Su medio
    rel = raz / raz[:, [centro]]
    p5 = float(np.quantile(rel, 0.05))
    ahorro = {n: 1 - float(np.interp(Q_KN * 0.8 / (lam * x), q0, largos)) / float(np.interp(Q_KN, q0, largos)) for n, x in (("h1", 1.0), ("con_variabilidad", p5))}
    return {"cov": cov, "theta": theta, "pilotes_cortos": float(np.mean(rel < 0.8)), "lotes_con_alguno_corto": float(np.mean((rel < 0.8).any(1))),
            "percentil_5": p5, "ahorro_h1": ahorro["h1"], "ahorro_con_variabilidad": ahorro["con_variabilidad"]}


def correr(cov, theta, lente, lotes, semilla=0) -> dict:
    L = largo_requerido()
    M = Modelo(cov, [theta] if theta else [10.0, 30.0, 80.0], bool(lente), L)
    r = np.random.default_rng([308, semilla, int(cov * 100), int(theta), int(lente)])
    return {"cov": cov, "theta": theta, "lente": int(lente), "largo_medio_m": float(np.interp(0.0, Z, L)), "lotes": [lote(M, r) for _ in range(lotes)]}


if __name__ == "__main__":
    a = sys.argv
    print(json.dumps(correr(float(a[1]), float(a[2]), int(a[3]), int(a[4]), int(a[5]) if len(a) > 5 else 0)))
