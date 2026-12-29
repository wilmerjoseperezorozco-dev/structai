"""Análisis matricial de pórticos espaciales (3D) por rigidez directa, con diafragmas rígidos por piso (#274, F1).

6 grados de libertad por nodo (ux, uy, uz, rx, ry, rz). Unidades consistentes: kN, m (E y G en kN/m², A en m², I y J en m⁴).
Ejes locales del elemento: x del nodo i al j.
  Elemento no vertical: z_local = x × Z_global (horizontal) e y_local = z_local × x (en el plano vertical que contiene
  al elemento). En una viga horizontal, Iz resiste la flexión vertical (eje fuerte si el alma es vertical).
  Elemento vertical (columna): y_local = X_global, z_local = x × y. Así, en una columna, Iz resiste el desplazamiento
  en X global e Iy el desplazamiento en Y global. Si la barra se aparta menos de 4,5e-5 rad de la vertical se trata como
  vertical, con X_global proyectado sobre su plano normal para que los ejes sigan siendo perpendiculares (#1639).
  `eje_ref` (opcional) reemplaza la referencia: y_local se toma en el plano (x, eje_ref).
Diafragma rígido (NSR-10 A.3.6.7.2 b): los nodos del piso comparten ux, uy y rz de un nodo maestro (centro de masa):
  ux_s = ux_m − (y_s − y_m)·rz_m,  uy_s = uy_m + (x_s − x_m)·rz_m,  rz_s = rz_m.
Diafragma semirrígido (F3, HE5): `Membrana` = losa en su plano, cuadrilátero de 4 nodos en estado plano de esfuerzos con
modos incompatibles (QM6: Wilson 1973 / Taylor-Beresford-Wilson 1976), que representa exactamente la flexión pura en
rectángulos. Aporta rigidez solo a ux, uy de sus nodos; la rigidez fuera del plano la dan vigas y columnas.
Alcance: elementos prismáticos de Euler-Bernoulli, material lineal, sin segundo orden ni deformación por cortante.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
from scipy.linalg import LinAlgError, cho_factor
from scipy.linalg.lapack import dpocon

COND_MAX = 1e14


@dataclass(frozen=True)
class Nodo3D:
    x: float
    y: float
    z: float


@dataclass(frozen=True)
class Elemento3D:
    i: int
    j: int
    E: float
    G: float
    A: float
    Iy: float
    Iz: float
    J: float
    eje_ref: Optional[tuple[float, float, float]] = None


@dataclass(frozen=True)
class Diafragma:
    """Piso con diafragma rígido: nodos esclavos y posición (x, y) del nodo maestro (centro de masa)."""
    nombre: str
    nodos: tuple[int, ...]
    x_cm: float
    y_cm: float


@dataclass(frozen=True)
class Membrana:
    """Losa en su plano: 4 nodos a la misma cota, en sentido antihorario en planta. E (kN/m²), nu, espesor t (m)."""
    nodos: tuple[int, int, int, int]
    E: float
    nu: float
    t: float


def k_membrana(xy: np.ndarray, E: float, nu: float, t: float) -> np.ndarray:
    """Rigidez 8×8 (u1, v1, …, u4, v4) del cuadrilátero QM6 con los 4 modos incompatibles condensados."""
    if not (np.all(np.isfinite(xy)) and 0 < E < math.inf and 0 < t < math.inf and 0 <= nu < 0.5):       # #682
        raise ValueError("Membrana: coordenadas finitas, E y t positivos y finitos, 0 ≤ nu < 0,5")
    D = E / (1 - nu**2) * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2]])
    sx = np.array([-1, 1, 1, -1], float)
    sy = np.array([-1, -1, 1, 1], float)

    def jac(xi, eta):
        dxi = 0.25 * sx * (1 + sy * eta)
        deta = 0.25 * sy * (1 + sx * xi)
        return np.array([dxi @ xy[:, 0], dxi @ xy[:, 1]]), np.array([deta @ xy[:, 0], deta @ xy[:, 1]]), dxi, deta

    # #727: en el Q4 bilineal det(J) es afín en (ξ, η); revisarlo solo en Gauss deja pasar elementos plegados o
    # cóncavos. Con det(J) > 0 en las cuatro esquinas lo es en todo el elemento (convexo y antihorario).
    for xi_c, eta_c in zip(sx, sy):
        a, b, _, _ = jac(xi_c, eta_c)
        if np.linalg.det(np.array([a, b])) <= 0:
            raise ValueError(f"Membrana cóncava, plegada o con nodos fuera de orden antihorario: det(J) <= 0 en la esquina "
                             f"(ξ, η) = ({xi_c:+.0f}, {eta_c:+.0f}); nodos {xy.tolist()}")
    a0, b0, _, _ = jac(0.0, 0.0)
    J0 = np.array([a0, b0])
    det0 = np.linalg.det(J0)
    K = np.zeros((12, 12))
    g = 1 / math.sqrt(3)
    for xi in (-g, g):
        for eta in (-g, g):
            a, b, dxi, deta = jac(xi, eta)
            J = np.array([a, b])
            det = np.linalg.det(J)
            if det <= 0:
                raise ValueError("Membrana con nodos fuera de orden antihorario o geometría degenerada")
            dN = np.linalg.solve(J, np.vstack([dxi, deta]))                       # (2, 4): d/dx, d/dy
            dP = np.linalg.solve(J0, np.array([[-2 * xi, 0.0], [0.0, -2 * eta]])) * det0 / det   # modos 1−ξ², 1−η²
            B = np.zeros((3, 12))
            B[0, 0:8:2], B[1, 1:8:2] = dN[0], dN[1]
            B[2, 0:8:2], B[2, 1:8:2] = dN[1], dN[0]
            B[0, 8:10], B[2, 8:10] = dP[0], dP[1]
            B[1, 10:12], B[2, 10:12] = dP[1], dP[0]
            K += B.T @ D @ B * det * t
    Kcc, Kci, Kii = K[:8, :8], K[:8, 8:], K[8:, 8:]
    return Kcc - Kci @ np.linalg.solve(Kii, Kci.T)


@dataclass
class Caso3D:
    nombre: str
    nodales: dict[int, tuple[float, float, float, float, float, float]] = field(default_factory=dict)
    maestros: dict[str, tuple[float, float, float]] = field(default_factory=dict)   # diafragma → (Fx, Fy, Mz)
    uniformes: dict[int, tuple[float, float, float]] = field(default_factory=dict)   # elemento → (wx, wy, wz) kN/m global
    # elemento → ((wz pico kN/m, rampa a en m), ...): sube de 0 al pico en a, se mantiene y baja a 0 en los últimos a metros.
    # a = L/2 es un triángulo y a = 0 una uniforme (#1588: carga de una losa en dos direcciones)
    trapecios: dict[int, tuple[tuple[float, float], ...]] = field(default_factory=dict)


def _vector(v, n: int, nombre: str) -> np.ndarray:
    """v como n números finitos: un NaN se propagaría a todo el modelo sin aviso (#682)."""
    a = np.asarray(v, float)
    if a.shape != (n,) or not np.all(np.isfinite(a)):
        raise ValueError(f"{nombre}: se esperan {n} números finitos y se recibió {v!r}")
    return a


def integrales_trapecio(x, L: float, a: float):
    """(∫q, ∬q) de 0 a x para un trapecio simétrico de pico 1 y rampa a: cortante y momento que quita la carga."""
    if a == 0.0:
        return x, x**2 / 2
    r = lambda t, n: np.maximum(t, 0.0) ** n  # noqa: E731
    return ((r(x, 2) - r(x - a, 2) - r(x - (L - a), 2)) / (2 * a),
            (r(x, 3) - r(x - a, 3) - r(x - (L - a), 3)) / (6 * a))


@dataclass(frozen=True)
class Resultado3D:
    nombre: str
    u: np.ndarray                              # (n, 6) desplazamientos globales de los nodos
    maestros: dict[str, tuple[float, float, float]]   # diafragma → (ux, uy, rz) del centro de masa
    reacciones: dict[int, np.ndarray]
    f_extremos: dict[int, np.ndarray]          # fuerzas sobre el elemento en ejes locales (12)


class Portico3D:
    def __init__(self, nodos: list[Nodo3D], elementos: list[Elemento3D], apoyos: dict[int, tuple[bool, ...]],
                 diafragmas: list[Diafragma] | None = None, membranas: list[Membrana] | None = None):
        if not apoyos:
            raise ValueError("El modelo necesita al menos un apoyo")
        self.nodos, self.elementos, self.apoyos = nodos, elementos, apoyos
        self.diafragmas = list(diafragmas or [])
        n = len(nodos)
        if not all(math.isfinite(v) for nd in nodos for v in (nd.x, nd.y, nd.z)):    # #682: NaN <= 0 es falso
            raise ValueError("Las coordenadas de los nodos deben ser finitas")
        for k, r in apoyos.items():
            if not (0 <= k < n) or len(r) != 6:
                raise ValueError("Cada apoyo debe referir un nodo existente y dar 6 restricciones (ux, uy, uz, rx, ry, rz)")
        for e in elementos:
            if not (0 <= e.i < n and 0 <= e.j < n) or e.i == e.j or self.longitud(e) <= 0:
                raise ValueError("Elemento con nodos inexistentes o de longitud nula")
            if not all(0 < v < math.inf for v in (e.E, e.G, e.A, e.Iy, e.Iz, e.J)):
                raise ValueError("E, G, A, Iy, Iz y J deben ser positivos y finitos")
        self.membranas = list(membranas or [])
        for mb in self.membranas:
            if len(mb.nodos) != 4 or len(set(mb.nodos)) != 4 or not all(0 <= k < n for k in mb.nodos):
                raise ValueError("Una membrana necesita 4 nodos distintos y existentes")
            if len({round(nodos[k].z, 6) for k in mb.nodos}) != 1:
                raise ValueError("Los nodos de una membrana deben estar a la misma cota")
            if not (0 < mb.E < math.inf and 0 < mb.t < math.inf and 0 <= mb.nu < 0.5):
                raise ValueError("Membrana: E y t positivos y finitos, 0 ≤ nu < 0,5")
        vistos: set[int] = set()
        nombres = set()
        for d in self.diafragmas:
            if d.nombre in nombres:
                raise ValueError(f"Diafragma repetido: {d.nombre}")
            nombres.add(d.nombre)
            if len(d.nodos) < 1:
                raise ValueError("Un diafragma necesita al menos un nodo")
            zs = {round(nodos[k].z, 6) for k in d.nodos}
            if len(zs) != 1:
                raise ValueError(f"Los nodos del diafragma {d.nombre} deben estar a la misma cota")
            for k in d.nodos:
                if k in vistos:
                    raise ValueError("Un nodo no puede pertenecer a dos diafragmas")
                if k in apoyos and any(apoyos[k][g] for g in (0, 1, 5)):
                    raise ValueError("Un nodo de diafragma no puede restringir ux, uy ni rz (los gobierna el maestro)")
                vistos.add(k)
        # el modelo no cambia tras construirse (su rigidez ya está ensamblada): cada barra se gira y se arma una sola vez
        self._giros: dict[tuple, tuple[np.ndarray, np.ndarray]] = {}
        self._rigideces: dict[tuple, np.ndarray] = {}
        self._C, self._nred, self._maestro_idx = self._restricciones()
        self._K = self._ensamblar()
        self._Kr = self._C.T @ self._K @ self._C
        self._cond = 1.0
        if self._nred:
            # Cholesky + estimación LAPACK del número de condición (norma 1): O(n³/3), sin SVD
            try:
                c, _ = cho_factor(self._Kr)
            except LinAlgError:
                raise ValueError("Modelo inestable o mal restringido (matriz de rigidez no definida positiva)")
            rcond, info = dpocon(np.triu(c), np.abs(self._Kr).sum(axis=0).max())
            self._cond = 1.0 / rcond if rcond > 0 else float("inf")
            if self._cond > COND_MAX:
                raise ValueError("Modelo inestable o mal restringido (matriz de rigidez singular)")

    # ---- geometría y matrices -------------------------------------------------
    def longitud(self, e: Elemento3D) -> float:
        a, b = self.nodos[e.i], self.nodos[e.j]
        return math.dist((a.x, a.y, a.z), (b.x, b.y, b.z))

    def rotacion(self, e: Elemento3D) -> np.ndarray:
        return self._giro(e)[0]

    def _T(self, e: Elemento3D) -> np.ndarray:
        return self._giro(e)[1]

    def _giro(self, e: Elemento3D) -> tuple[np.ndarray, np.ndarray]:
        """(R 3×3, T 12×12) de la barra, de solo lectura."""
        clave = (e.i, e.j, None if e.eje_ref is None else tuple(e.eje_ref))
        if clave not in self._giros:
            R = self._calcular_rotacion(e)
            T = np.zeros((12, 12))
            for b in range(4):
                T[3 * b:3 * b + 3, 3 * b:3 * b + 3] = R
            R.setflags(write=False)
            T.setflags(write=False)
            self._giros[clave] = (R, T)
        return self._giros[clave]

    def _k(self, e: Elemento3D) -> np.ndarray:
        """Rigidez local de la barra, de solo lectura."""
        clave = (e.i, e.j, e.E, e.G, e.A, e.Iy, e.Iz, e.J)
        if clave not in self._rigideces:
            k = self.k_local(e, self.longitud(e))
            k.setflags(write=False)
            self._rigideces[clave] = k
        return self._rigideces[clave]

    def _calcular_rotacion(self, e: Elemento3D) -> np.ndarray:
        a, b = self.nodos[e.i], self.nodos[e.j]
        x = np.array([b.x - a.x, b.y - a.y, b.z - a.z]) / self.longitud(e)
        if e.eje_ref is not None:
            v = _vector(e.eje_ref, 3, "eje_ref")
            z = np.cross(x, v)
            if np.linalg.norm(z) < 1e-9:
                raise ValueError("eje_ref no puede ser paralelo al elemento")
            z /= np.linalg.norm(z)
            y = np.cross(z, x)
        elif abs(x[2]) > 1 - 1e-9:           # vertical
            y = np.array([1.0, 0.0, 0.0]) - x[0] * x
            y /= np.linalg.norm(y)
            z = np.cross(x, y)
        else:
            z = np.cross(x, [0.0, 0.0, 1.0])
            z /= np.linalg.norm(z)
            y = np.cross(z, x)
        return np.vstack([x, y, z])

    @staticmethod
    def k_local(e: Elemento3D, L: float) -> np.ndarray:
        k = np.zeros((12, 12))
        EA, GJ = e.E * e.A / L, e.G * e.J / L
        k[0, 0] = k[6, 6] = EA
        k[0, 6] = -EA
        k[3, 3] = k[9, 9] = GJ
        k[3, 9] = -GJ
        a, b, c, d = 12 * e.E * e.Iz / L**3, 6 * e.E * e.Iz / L**2, 4 * e.E * e.Iz / L, 2 * e.E * e.Iz / L
        k[1, 1] = k[7, 7] = a
        k[1, 7] = -a
        k[1, 5] = k[1, 11] = b
        k[5, 7] = k[7, 11] = -b
        k[5, 5] = k[11, 11] = c
        k[5, 11] = d
        a, b, c, d = 12 * e.E * e.Iy / L**3, 6 * e.E * e.Iy / L**2, 4 * e.E * e.Iy / L, 2 * e.E * e.Iy / L
        k[2, 2] = k[8, 8] = a
        k[2, 8] = -a
        k[2, 4] = k[2, 10] = -b
        k[4, 8] = k[8, 10] = b
        k[4, 4] = k[10, 10] = c
        k[4, 10] = d
        return np.triu(k) + np.triu(k, 1).T

    def _gdl(self, e: Elemento3D) -> list[int]:
        return [6 * e.i + k for k in range(6)] + [6 * e.j + k for k in range(6)]

    def _ensamblar(self) -> np.ndarray:
        K = np.zeros((6 * len(self.nodos),) * 2)
        for e in self.elementos:
            T = self._T(e)
            g = self._gdl(e)
            K[np.ix_(g, g)] += T.T @ self._k(e) @ T
        for mb in self.membranas:
            xy = np.array([[self.nodos[k].x, self.nodos[k].y] for k in mb.nodos])
            g = [6 * k + c for k in mb.nodos for c in (0, 1)]
            K[np.ix_(g, g)] += k_membrana(xy, mb.E, mb.nu, mb.t)
        return K

    def _restricciones(self):
        """u_completo = C · u_reducido (apoyos eliminados, esclavos expresados con su maestro)."""
        n = len(self.nodos)
        esclavo = {k: d for d in self.diafragmas for k in d.nodos}
        idx = 0
        mapa: dict[int, int] = {}
        for nodo in range(n):
            for g in range(6):
                if nodo in esclavo and g in (0, 1, 5):
                    continue
                if nodo in self.apoyos and self.apoyos[nodo][g]:
                    continue
                mapa[6 * nodo + g] = idx
                idx += 1
        maestro_idx = {}
        for d in self.diafragmas:
            maestro_idx[d.nombre] = (idx, idx + 1, idx + 2)
            idx += 3
        C = np.zeros((6 * n, idx))
        for gfull, r in mapa.items():
            C[gfull, r] = 1.0
        for k, d in esclavo.items():
            mx, my, mr = maestro_idx[d.nombre]
            dx, dy = self.nodos[k].x - d.x_cm, self.nodos[k].y - d.y_cm
            C[6 * k, mx], C[6 * k, mr] = 1.0, -dy
            C[6 * k + 1, my], C[6 * k + 1, mr] = 1.0, dx
            C[6 * k + 5, mr] = 1.0
        return C, idx, maestro_idx

    # ---- cargas de elemento ---------------------------------------------------
    def _f0(self, e: Elemento3D, w_global) -> np.ndarray:
        """Fuerzas de empotramiento (ejes locales) por carga uniforme w (kN/m, ejes globales)."""
        L = self.longitud(e)
        qx, qy, qz = self.rotacion(e) @ _vector(w_global, 3, "carga uniforme")
        f = np.zeros(12)
        f[0] = f[6] = -qx * L / 2
        f[1], f[5], f[7], f[11] = -qy * L / 2, -qy * L**2 / 12, -qy * L / 2, qy * L**2 / 12
        f[2], f[4], f[8], f[10] = -qz * L / 2, qz * L**2 / 12, -qz * L / 2, -qz * L**2 / 12
        return f

    def _f0_trapecio(self, e: Elemento3D, pico: float, a: float) -> np.ndarray:
        """Empotramiento por un trapecio simétrico vertical: el de la uniforme de igual total, con los momentos por
        (1 − 2r² + r³)/(1 − r), r = a/L. Triángulo (r = 1/2): 1,25, es decir 5·W·L/48 en vez de W·L/12."""
        L = self.longitud(e)
        if abs(self.nodos[e.i].z - self.nodos[e.j].z) > 1e-9:
            raise ValueError("Las cargas trapezoidales solo se admiten en elementos horizontales")
        if not (math.isfinite(pico) and math.isfinite(a) and 0.0 <= a <= L / 2 + 1e-9):
            raise ValueError("Trapecio: pico finito y rampa entre 0 y L/2")
        r = a / L
        f = self._f0(e, (0.0, 0.0, pico * (1 - r)))
        f[[4, 5, 10, 11]] *= (1 - 2 * r**2 + r**3) / (1 - r)
        return f

    # ---- solución -------------------------------------------------------------
    def _barra(self, idx: int) -> Elemento3D:
        """La barra cargada. Un índice negativo sería, en Python, la última barra (#1640)."""
        if not 0 <= idx < len(self.elementos):
            raise ValueError(f"Carga en elemento inexistente: {idx}")
        return self.elementos[idx]

    def resolver(self, caso: Caso3D) -> Resultado3D:
        n = len(self.nodos)
        F = np.zeros(6 * n)
        for nodo, v in caso.nodales.items():
            if not 0 <= nodo < n:
                raise ValueError(f"Carga en nodo inexistente: {nodo}")
            F[6 * nodo:6 * nodo + 6] += _vector(v, 6, "carga nodal")
        f0s = {}
        for idx, w in caso.uniformes.items():
            e = self._barra(idx)
            f0 = self._f0(e, w)
            f0s[idx] = f0
            F[self._gdl(e)] -= self._T(e).T @ f0
        for idx, partes in caso.trapecios.items():
            if not partes:
                continue
            e = self._barra(idx)
            f0 = sum(self._f0_trapecio(e, pico, a) for pico, a in partes)
            f0s[idx] = f0s[idx] + f0 if idx in f0s else f0
            F[self._gdl(e)] -= self._T(e).T @ f0
        Fr = self._C.T @ F
        for nombre, fuerzas in caso.maestros.items():
            if nombre not in self._maestro_idx:
                raise ValueError(f"Diafragma inexistente: {nombre}")
            fx, fy, mz = _vector(fuerzas, 3, "fuerza en el maestro")
            a, b, c = self._maestro_idx[nombre]
            Fr[a] += fx
            Fr[b] += fy
            Fr[c] += mz
        ur = np.linalg.solve(self._Kr, Fr) if self._nred else np.zeros(0)
        u = self._C @ ur
        R = self._K @ u - F
        reac = {k: np.where(np.array(r, bool), R[6 * k:6 * k + 6], 0.0) for k, r in self.apoyos.items()}
        fext = {}
        for idx, e in enumerate(self.elementos):
            f = self._k(e) @ (self._T(e) @ u[self._gdl(e)])
            fext[idx] = f + f0s[idx] if idx in f0s else f
        maes = {nm: (float(ur[a]), float(ur[b]), float(ur[c])) for nm, (a, b, c) in self._maestro_idx.items()}
        return Resultado3D(caso.nombre, u.reshape(n, 6), maes, reac, fext)

    def numero_condicion(self) -> float:
        """Estimación LAPACK (dpocon) del número de condición en norma 1 de la rigidez reducida."""
        return float(self._cond)
