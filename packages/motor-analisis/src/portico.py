"""Análisis matricial de pórticos planos por el método de rigidez directa (elementos de viga-columna 1D, Euler-Bernoulli).

3 grados de libertad por nodo (ux, uy, rz). Unidades consistentes: kN, m (E en kN/m², A en m², I en m⁴).
Convención de signos de los diagramas (vigas horizontales): momento positivo = tracción en la fibra inferior (sagging),
cortante positivo = el de una reacción izquierda hacia arriba, axial positivo = tracción.

Liberaciones de extremo (#1240): `rotula_i` / `rotula_j` anulan el momento en ese extremo por condensación estática
de la rigidez local y de las fuerzas de empotramiento. Un nudo al que todas sus barras llegan articuladas y sin
restricción de giro no tiene rigidez rotacional: su giro se excluye del sistema (no hay momento que lo active).

Alcance: elementos prismáticos, cargas nodales y uniformes transversales sobre elementos horizontales, apoyos
rígidos (ux, uy, rz restringidos o libres). Sin efectos de segundo orden, sin deformación por cortante, sin
no linealidad del material: los efectos de agrietamiento se representan reduciendo I desde fuera.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class Nodo:
    x: float
    y: float


@dataclass(frozen=True)
class Elemento:
    i: int
    j: int
    E: float
    A: float
    I: float
    rotula_i: bool = False
    rotula_j: bool = False

    @property
    def liberados(self) -> list[int]:
        return [k for k, r in ((2, self.rotula_i), (5, self.rotula_j)) if r]


@dataclass
class Caso:
    """Un caso de carga (D, L, E...): cargas nodales (fx, fy, mz) y uniformes hacia abajo w (kN/m) por elemento."""
    nombre: str
    nodales: dict[int, tuple[float, float, float]] = field(default_factory=dict)
    uniformes: dict[int, float] = field(default_factory=dict)
    # Fuerzas de empotramiento adicionales en ejes locales por elemento (temperatura, errores de fabricación, #1240 F2)
    empotramiento_extra: dict[int, np.ndarray] = field(default_factory=dict)


@dataclass(frozen=True)
class ResultadoCaso:
    nombre: str
    u: np.ndarray                 # (n, 3) desplazamientos globales
    reacciones: dict[int, tuple[float, float, float]]
    f_extremos: dict[int, np.ndarray]   # fuerzas sobre el elemento en ejes locales [N1,V1,M1,N2,V2,M2]
    q_local: dict[int, float]
    u_local: dict[int, np.ndarray] = field(default_factory=dict)   # [u1,v1,θ1,u2,v2,θ2] locales (θ propio si rótula)


class Portico:
    def __init__(self, nodos: list[Nodo], elementos: list[Elemento], apoyos: dict[int, tuple[bool, bool, bool]]):
        if not apoyos:
            raise ValueError("El modelo necesita al menos un apoyo")
        fuera = sorted(k for k in apoyos if not 0 <= k < len(nodos))                 # #1240: −1 se leía como «el último nodo»
        if fuera:
            raise ValueError(f"Apoyos en nodos inexistentes: {fuera} (hay {len(nodos)} nodos, del 0 al {len(nodos) - 1})")
        self.nodos, self.elementos, self.apoyos = nodos, elementos, apoyos
        if not all(math.isfinite(v) for nd in nodos for v in (nd.x, nd.y)):          # #682: NaN <= 0 es falso
            raise ValueError("Las coordenadas de los nodos deben ser finitas")
        for e in elementos:
            if not (0 < e.E < math.inf and 0 < e.A < math.inf and 0 < e.I < math.inf):
                raise ValueError("E, A e I deben ser positivos y finitos")
            if e.i == e.j or self.longitud(e) <= 0:
                raise ValueError("Elemento de longitud nula")
        self._K = self._ensamblar()
        llegan: dict[int, list[bool]] = {}
        for e in elementos:
            llegan.setdefault(e.i, []).append(e.rotula_i)
            llegan.setdefault(e.j, []).append(e.rotula_j)
        self.giro_liberado = sorted(n for n, rs in llegan.items() if all(rs) and not (n in apoyos and apoyos[n][2]))
        self._libres = np.array([3 * n + k for n in range(len(nodos)) for k in range(3)
                                 if not (n in apoyos and apoyos[n][k]) and not (k == 2 and n in self.giro_liberado)],
                                dtype=int)
        if self._libres.size and np.linalg.cond(self._K[np.ix_(self._libres, self._libres)]) > 1e14:
            raise ValueError("Modelo inestable o mal restringido (matriz de rigidez singular)")

    # ---- geometría y matrices -------------------------------------------------
    def longitud(self, e: Elemento) -> float:
        a, b = self.nodos[e.i], self.nodos[e.j]
        return math.hypot(b.x - a.x, b.y - a.y)

    def _angulo(self, e: Elemento) -> float:
        a, b = self.nodos[e.i], self.nodos[e.j]
        return math.atan2(b.y - a.y, b.x - a.x)

    @staticmethod
    def _k_local(e: Elemento, L: float) -> np.ndarray:
        EA, EI = e.E * e.A / L, e.E * e.I
        a, b, c, d = 12 * EI / L**3, 6 * EI / L**2, 4 * EI / L, 2 * EI / L
        return np.array([[EA, 0, 0, -EA, 0, 0],
                         [0, a, b, 0, -a, b],
                         [0, b, c, 0, -b, d],
                         [-EA, 0, 0, EA, 0, 0],
                         [0, -a, -b, 0, a, -b],
                         [0, b, d, 0, -b, c]])

    @staticmethod
    def _condensar(e: Elemento, k: np.ndarray, f0: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Condensación estática de los giros liberados: k_c = k − k_·r k_rr⁻¹ k_r·, f_c = f0 − k_·r k_rr⁻¹ f0_r."""
        r = e.liberados
        if not r:
            return k, f0
        a = k[:, r] @ np.linalg.inv(k[np.ix_(r, r)])
        kc, fc = k - a @ k[r, :], f0 - a @ f0[r]
        kc[r, :] = 0.0
        kc[:, r] = 0.0
        fc[r] = 0.0
        return kc, fc

    def k_elemento(self, e: Elemento) -> np.ndarray:
        L = self.longitud(e)
        return self._condensar(e, self._k_local(e, L), np.zeros(6))[0]

    def _T(self, e: Elemento) -> np.ndarray:
        c, s = math.cos(self._angulo(e)), math.sin(self._angulo(e))
        R = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
        T = np.zeros((6, 6))
        T[:3, :3], T[3:, 3:] = R, R
        return T

    def _gdl(self, e: Elemento) -> list[int]:
        return [3 * e.i, 3 * e.i + 1, 3 * e.i + 2, 3 * e.j, 3 * e.j + 1, 3 * e.j + 2]

    def _ensamblar(self) -> np.ndarray:
        K = np.zeros((3 * len(self.nodos),) * 2)
        for e in self.elementos:
            T = self._T(e)
            kg = T.T @ self.k_elemento(e) @ T
            g = self._gdl(e)
            K[np.ix_(g, g)] += kg
        return K

    # ---- solución -------------------------------------------------------------
    def _q_local(self, idx: int, w_abajo: float) -> float:
        ang = self._angulo(self.elementos[idx])
        if abs(math.sin(ang)) > 1e-9:
            raise ValueError("Las cargas uniformes solo se admiten en elementos horizontales")
        return -w_abajo * math.cos(ang)       # local +y coincide con +y global (ang=0) y se invierte si ang=pi

    @staticmethod
    def _f0(q: float, L: float) -> np.ndarray:
        """Reacciones de empotramiento sobre el elemento por carga uniforme local q."""
        return np.array([0.0, -q * L / 2, -q * L**2 / 12, 0.0, -q * L / 2, q * L**2 / 12])

    def _f0_total(self, idx: int, qs: dict[int, float], extra: dict[int, np.ndarray], L: float) -> np.ndarray:
        f0 = self._f0(qs[idx], L) if idx in qs else np.zeros(6)
        return f0 + extra[idx] if idx in extra else f0

    def resolver(self, caso: Caso) -> ResultadoCaso:
        n = len(self.nodos)
        F = np.zeros(3 * n)
        for nodo, (fx, fy, mz) in caso.nodales.items():
            if mz and nodo in self.giro_liberado:
                raise ValueError(f"Mecanismo: momento aplicado en el nudo {nodo}, al que todas las barras llegan "
                                 "articuladas y sin restricción de giro")
            F[3 * nodo: 3 * nodo + 3] += (fx, fy, mz)
        qs: dict[int, float] = {idx: self._q_local(idx, w) for idx, w in caso.uniformes.items()}
        extra = caso.empotramiento_extra
        for idx in sorted(set(qs) | set(extra)):
            e = self.elementos[idx]
            L = self.longitud(e)
            f0g = self._T(e).T @ self._condensar(e, self._k_local(e, L), self._f0_total(idx, qs, extra, L))[1]
            F[self._gdl(e)] -= f0g           # carga nodal equivalente = -T'·f0
        u = np.zeros(3 * n)
        lib = self._libres
        if lib.size:
            u[lib] = np.linalg.solve(self._K[np.ix_(lib, lib)], F[lib])
        R = self._K @ u - F
        fext, uloc = {}, {}
        for idx, e in enumerate(self.elementos):
            L = self.longitud(e)
            q = qs[idx] if idx in qs else 0.0          # elemento sin carga uniforme: q = 0 exacto
            k, f0 = self._k_local(e, L), self._f0_total(idx, qs, extra, L)
            kc, fc = self._condensar(e, k, f0)
            ul = self._T(e) @ u[self._gdl(e)]
            r = e.liberados
            if r:   # giro propio del extremo articulado: k_rr·u_r = −(k_r,f·u_f + f0_r)
                f_ = [m for m in range(6) if m not in r]
                ul[r] = np.linalg.solve(k[np.ix_(r, r)], -(k[np.ix_(r, f_)] @ ul[f_] + f0[r]))
            fext[idx] = kc @ ul + fc
            uloc[idx] = ul
        reac = {nodo: tuple(float(R[3 * nodo + k]) if self.apoyos[nodo][k] else 0.0 for k in range(3))
                for nodo in self.apoyos}
        return ResultadoCaso(caso.nombre, u.reshape(n, 3), reac, fext, qs, uloc)

    # ---- diagramas ------------------------------------------------------------
    def diagrama(self, r: ResultadoCaso, idx: int, xs: np.ndarray) -> dict[str, np.ndarray]:
        """N(x), V(x), M(x) a lo largo del elemento (x desde el nodo i, en m)."""
        f = r.f_extremos[idx]
        q = r.q_local.get(idx, 0.0)
        xs = np.asarray(xs, dtype=float)
        return {"N": -f[0] * np.ones_like(xs),
                "V": f[1] + q * xs,
                "M": -f[2] + f[1] * xs + q * xs**2 / 2}

    def deformada(self, r: ResultadoCaso, idx: int, xs: np.ndarray) -> np.ndarray:
        """Desplazamiento transversal local v(x): Hermite con los giros propios de cada extremo + solución particular
        de la uniforme q·x²(L − x)²/(24EI)."""
        e = self.elementos[idx]
        L, ul, q = self.longitud(e), r.u_local[idx], r.q_local.get(idx, 0.0)
        z = np.asarray(xs, dtype=float) / L
        h = (1 - 3 * z**2 + 2 * z**3, L * (z - 2 * z**2 + z**3), 3 * z**2 - 2 * z**3, L * (z**3 - z**2))
        return (h[0] * ul[1] + h[1] * ul[2] + h[2] * ul[4] + h[3] * ul[5]
                + q * (z * L)**2 * (L - z * L)**2 / (24 * e.E * e.I))

    def flecha_vertical_max(self, r: ResultadoCaso) -> float:
        """Mayor |desplazamiento vertical| de nudos y tramos (#1240). En cada barra es un polinomio de grado ≤ 4 en x: se
        ajusta con 5 puntos (exacto) y se evalúa donde su derivada es cero."""
        peor = float(np.max(np.abs(r.u[:, 1])))
        z = np.linspace(0.0, 1.0, 5)
        for idx, e in enumerate(self.elementos):
            t, ul = self._angulo(e), r.u_local[idx]
            y = (math.sin(t) * (ul[0] + (ul[3] - ul[0]) * z) + math.cos(t) * self.deformada(r, idx, z * self.longitud(e)))
            pol = np.polyfit(z, y, 4)
            if float(np.sum(np.abs(pol))) <= peor:                                  # cota del máximo en 0 ≤ z ≤ 1
                continue
            crit = [c.real for c in np.roots(np.polyder(pol)) if abs(c.imag) < 1e-9 and 0 < c.real < 1]
            peor = max([peor, *(abs(float(np.polyval(pol, c))) for c in crit)])
        return peor

    def puntos_notables(self, r: ResultadoCaso, idx: int) -> dict[str, list[float]]:
        """Exactos (M es a lo sumo cuadrático): x de V = 0, x de |M| máximo y puntos de inflexión (M = 0 con cambio
        de signo) dentro del elemento."""
        f, q, L = r.f_extremos[idx], r.q_local.get(idx, 0.0), self.longitud(self.elementos[idx])
        m = lambda x: -f[2] + f[1] * x + q * x**2 / 2
        v0 = [-f[1] / q] if q and 0 < -f[1] / q < L else []
        cand = [0.0, L] + v0
        xm = max(cand, key=lambda x: abs(m(x)))
        escala = max(abs(m(x)) for x in cand) or 1.0
        raices = np.roots([q / 2, f[1], -f[2]]) if q else (np.array([f[2] / f[1]]) if f[1] else np.array([]))
        infl = sorted(float(x.real) for x in np.atleast_1d(raices) if abs(x.imag) < 1e-12 and 1e-9 * L < x.real < L * (1 - 1e-9)
                      and abs(m(x.real - 1e-6 * L) - m(x.real + 1e-6 * L)) > 1e-12 * escala)
        return {"v_cero": v0, "m_max": [xm, m(xm)], "inflexion": infl}
