"""Optimización topológica 2D por SIMP modificado con criterio de optimalidad (#1195, F1).

Formulación de Andreassen et al. (2011), Struct. Multidisc. Optim. 43:1–16, §2–3, reimplementada desde las ecuaciones
(no es traducción del código MATLAB, que el DTU publica para la enseñanza):

  Ee(xe) = Emin + xe^p (E0 − Emin)                                   (1)
  min c = Uᵀ K U   s.a.  K U = F,  Σ xe ≤ f·N,  0 ≤ xe ≤ 1            (2)
  OC: xe ← clip(xe·Be^η, xe ± m, [0, 1]),  Be = −∂c/∂xe / (λ ∂V/∂xe)  (3)–(4), η = 1/2, m = 0,2
  parada: ‖Δx‖∞ < 0,01 ; λ por bisección hasta (l2 − l1)/(l1 + l2) < 1e-3

Malla: elementos Q4 cuadrados de lado 1, esfuerzo plano, espesor 1. La matriz de rigidez del elemento se integra con
cuadratura de Gauss 2×2 (exacta para Q4 bilineal en un cuadrado). Numeración: nodo (i, j) con i = fila desde ARRIBA y
j = columna, índice n = j·(nely+1) + i; grados de libertad 2n (x) y 2n+1 (y, positivo hacia arriba). Las densidades se
guardan como matriz (nely, nelx).

Esto es la F1: valida el optimizador contra el benchmark MBB publicado. NO diseña nada ni verifica la NSR-10 (eso es la
F2, ver docs/investigacion/TOPOLOGIA_PUNTAL_TENSOR_F0_2026-12.md).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal

import numpy as np
from scipy.sparse import coo_matrix, csc_matrix
from scipy.sparse.linalg import spsolve

Filtro = Literal["sensibilidad", "densidad"]

E0 = 1.0
EMIN = 1e-9
LIMITE_MOVIMIENTO = 0.2
AMORTIGUAMIENTO_ETA = 0.5
TOLERANCIA_CAMBIO = 0.01
TOLERANCIA_BISECCION = 1e-3
PISO_DENSIDAD_FILTRO = 1e-3      # max(1e-3, x) en el filtro de sensibilidad


def matriz_rigidez_q4(nu: float) -> np.ndarray:
    """K del elemento Q4 cuadrado de lado 1, E = 1, espesor 1, esfuerzo plano, por Gauss 2×2.

    Orden de nodos (antihorario, y hacia arriba): (−1,−1), (1,−1), (1,1), (−1,1) en coordenadas naturales;
    grados de libertad [u1, v1, u2, v2, u3, v3, u4, v4]."""
    if not (-1.0 < nu < 0.5):
        raise ValueError(f"Coeficiente de Poisson fuera de (−1; 0,5): {nu}")
    d = 1.0 / (1.0 - nu ** 2) * np.array([[1.0, nu, 0.0], [nu, 1.0, 0.0], [0.0, 0.0, (1.0 - nu) / 2.0]])
    xi_n = np.array([-1.0, 1.0, 1.0, -1.0])
    eta_n = np.array([-1.0, -1.0, 1.0, 1.0])
    jac = 0.5                     # lado 1 → x = ξ/2: dx/dξ = 1/2, det J = 1/4
    ke = np.zeros((8, 8))
    g = 1.0 / math.sqrt(3.0)
    for xi in (-g, g):
        for eta in (-g, g):
            dn_dxi = 0.25 * xi_n * (1.0 + eta * eta_n)
            dn_deta = 0.25 * eta_n * (1.0 + xi * xi_n)
            dn_dx, dn_dy = dn_dxi / jac, dn_deta / jac
            b = np.zeros((3, 8))
            b[0, 0::2] = dn_dx
            b[1, 1::2] = dn_dy
            b[2, 0::2] = dn_dy
            b[2, 1::2] = dn_dx
            ke += b.T @ d @ b * (jac * jac)
    return ke


@dataclass(frozen=True)
class Problema:
    nelx: int
    nely: int
    fraccion_volumen: float
    penalizacion: float
    radio_filtro: float
    filtro: Filtro
    cargas: tuple[tuple[int, float], ...]          # (grado de libertad, valor)
    gdl_fijos: tuple[int, ...]
    nu: float = 0.3
    max_iteraciones: int = 2000

    def __post_init__(self) -> None:
        for nombre in ("nelx", "nely", "max_iteraciones"):
            v = getattr(self, nombre)
            if isinstance(v, bool) or not isinstance(v, int) or v < 1:
                raise ValueError(f"{nombre} debe ser un entero ≥ 1; se recibió {v!r}")
        for nombre in ("fraccion_volumen", "penalizacion", "radio_filtro"):
            v = getattr(self, nombre)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                raise ValueError(f"{nombre} debe ser un número finito; se recibió {v!r}")
        if not 0.0 < self.fraccion_volumen < 1.0:
            raise ValueError(f"fraccion_volumen debe estar en (0, 1); se recibió {self.fraccion_volumen}")
        if self.penalizacion < 1.0:
            raise ValueError(f"penalizacion debe ser ≥ 1; se recibió {self.penalizacion}")
        if self.radio_filtro <= 1.0:
            raise ValueError(f"radio_filtro debe ser > 1 elemento para que el filtro actúe; se recibió {self.radio_filtro}")
        if self.filtro not in ("sensibilidad", "densidad"):
            raise ValueError(f"filtro desconocido: {self.filtro!r}")
        n_gdl = 2 * (self.nelx + 1) * (self.nely + 1)
        if not self.cargas:
            raise ValueError("El problema no tiene cargas")
        for g, v in self.cargas:
            if not 0 <= g < n_gdl or not math.isfinite(v):
                raise ValueError(f"Carga inválida en el grado de libertad {g}: {v}")
        if not self.gdl_fijos or any(not 0 <= g < n_gdl for g in self.gdl_fijos):
            raise ValueError("Apoyos vacíos o fuera de la malla")
        if set(self.gdl_fijos) & {g for g, _ in self.cargas}:
            raise ValueError("Hay una carga aplicada en un grado de libertad fijo")
        # #1195: con un movimiento de cuerpo rígido libre la matriz es singular y salía un cumplimiento enorme (1e15) como si valiera.
        xy = np.array([(g // 2 // (self.nely + 1), -(g // 2 % (self.nely + 1))) for g in self.gdl_fijos], float)
        en_x = np.array([g % 2 == 0 for g in self.gdl_fijos])
        rigidos = np.stack([en_x * 1.0, ~en_x * 1.0, np.where(en_x, -xy[:, 1], xy[:, 0])], axis=1)
        if np.linalg.matrix_rank(rigidos) < 3:
            raise ValueError("Los apoyos no impiden todos los movimientos de cuerpo rígido (dos desplazamientos y el giro): la estructura es "
                             "inestable")


def media_viga_mbb(nelx: int, nely: int, fraccion_volumen: float = 0.5, penalizacion: float = 3.0,
                   radio_filtro: float | None = None, filtro: Filtro = "sensibilidad") -> Problema:
    """Media viga MBB (Andreassen et al. 2011, Fig. 1): carga unitaria hacia abajo en el nodo superior izquierdo,
    simetría (u = 0) en todo el borde izquierdo y apoyo vertical en la esquina inferior derecha.
    radio_filtro por defecto = 0,04 · nelx (§3.4 del artículo)."""
    ultimo_nodo = (nelx + 1) * (nely + 1) - 1          # esquina inferior derecha
    return Problema(
        nelx=nelx, nely=nely, fraccion_volumen=fraccion_volumen, penalizacion=penalizacion,
        radio_filtro=0.04 * nelx if radio_filtro is None else radio_filtro, filtro=filtro,
        cargas=((1, -1.0),),
        gdl_fijos=tuple(sorted({2 * i for i in range(nely + 1)} | {2 * ultimo_nodo + 1})),
    )


@dataclass
class ResultadoSIMP:
    densidades: np.ndarray            # (nely, nelx), físicas
    cumplimiento: float
    iteraciones: int
    convergio: bool
    cambio_final: float
    fraccion_volumen_final: float
    historial_cumplimiento: list[float] = field(default_factory=list)


def _conectividad(nelx: int, nely: int) -> np.ndarray:
    """(nelx·nely, 8) grados de libertad por elemento, elementos en orden de columnas (e = j·nely + i)."""
    i = np.tile(np.arange(nely), nelx)
    j = np.repeat(np.arange(nelx), nely)
    n_bl = j * (nely + 1) + i + 1
    n_br = (j + 1) * (nely + 1) + i + 1
    n_tr = (j + 1) * (nely + 1) + i
    n_tl = j * (nely + 1) + i
    nodos = np.stack([n_bl, n_br, n_tr, n_tl], axis=1)
    return np.stack([2 * nodos, 2 * nodos + 1], axis=2).reshape(-1, 8)


def _matriz_filtro(nelx: int, nely: int, rmin: float) -> tuple[csc_matrix, np.ndarray]:
    """H_ef = max(0, rmin − dist(e, f)), vecindario de radio ceil(rmin) − 1; devuelve (H, Σ_f H_ef)."""
    r = math.ceil(rmin) - 1
    filas, cols, vals = [], [], []
    for j1 in range(nelx):
        for i1 in range(nely):
            e1 = j1 * nely + i1
            for j2 in range(max(j1 - r, 0), min(j1 + r + 1, nelx)):
                for i2 in range(max(i1 - r, 0), min(i1 + r + 1, nely)):
                    w = rmin - math.hypot(j1 - j2, i1 - i2)
                    if w > 0:
                        filas.append(e1)
                        cols.append(j2 * nely + i2)
                        vals.append(w)
    n = nelx * nely
    h = coo_matrix((vals, (filas, cols)), shape=(n, n)).tocsc()
    return h, np.asarray(h.sum(axis=1)).ravel()


def optimizar(p: Problema) -> ResultadoSIMP:
    n = p.nelx * p.nely
    n_gdl = 2 * (p.nelx + 1) * (p.nely + 1)
    ke = matriz_rigidez_q4(p.nu)
    edof = _conectividad(p.nelx, p.nely)
    ik = np.repeat(edof, 8, axis=1).ravel()
    jk = np.tile(edof, (1, 8)).ravel()
    f = np.zeros(n_gdl)
    for g, v in p.cargas:
        f[g] += v
    libres = np.setdiff1d(np.arange(n_gdl), np.array(p.gdl_fijos))
    h, hs = _matriz_filtro(p.nelx, p.nely, p.radio_filtro)

    x = np.full(n, p.fraccion_volumen)
    x_fis = x.copy()
    historial: list[float] = []
    cambio, it, c = 1.0, 0, float("nan")
    while cambio > TOLERANCIA_CAMBIO and it < p.max_iteraciones:
        it += 1
        rig = EMIN + x_fis ** p.penalizacion * (E0 - EMIN)
        k = coo_matrix(((ke.ravel()[None, :] * rig[:, None]).ravel(), (ik, jk)), shape=(n_gdl, n_gdl)).tocsc()
        u = np.zeros(n_gdl)
        u[libres] = spsolve(k[libres][:, libres], f[libres])
        ue = u[edof]
        ce = np.einsum("ij,jk,ik->i", ue, ke, ue)
        c = float(np.sum(rig * ce))
        historial.append(c)
        dc = -p.penalizacion * (E0 - EMIN) * x_fis ** (p.penalizacion - 1.0) * ce
        dv = np.ones(n)
        if p.filtro == "sensibilidad":
            dc = (h @ (x * dc)) / hs / np.maximum(PISO_DENSIDAD_FILTRO, x)
        else:
            dc = h @ (dc / hs)
            dv = h @ (dv / hs)
        l1, l2 = 0.0, 1e9
        while (l2 - l1) / (l1 + l2) > TOLERANCIA_BISECCION:
            lmid = 0.5 * (l1 + l2)
            factor = (np.maximum(-dc, 0.0) / dv / lmid) ** AMORTIGUAMIENTO_ETA
            x_nuevo = np.clip(np.clip(x * factor, x - LIMITE_MOVIMIENTO, x + LIMITE_MOVIMIENTO), 0.0, 1.0)
            x_fis = x_nuevo if p.filtro == "sensibilidad" else (h @ x_nuevo) / hs
            if x_fis.sum() > p.fraccion_volumen * n:
                l1 = lmid
            else:
                l2 = lmid
        cambio = float(np.max(np.abs(x_nuevo - x)))
        x = x_nuevo
    # El cumplimiento de la última vuelta es el de la densidad anterior: se recalcula con la que se entrega (#1195)
    rig = EMIN + x_fis ** p.penalizacion * (E0 - EMIN)
    k = coo_matrix(((ke.ravel()[None, :] * rig[:, None]).ravel(), (ik, jk)), shape=(n_gdl, n_gdl)).tocsc()
    kl = k[libres][:, libres]
    ul = spsolve(kl, f[libres])
    residuo = float(np.linalg.norm(kl @ ul - f[libres]) / np.linalg.norm(f[libres]))
    if not residuo < 1e-6:
        raise ValueError(f"Abstención: el equilibrio final no cierra (residuo relativo {residuo:.2g})")
    c = float(f[libres] @ ul)
    return ResultadoSIMP(
        densidades=x_fis.reshape(p.nelx, p.nely).T.copy(),
        cumplimiento=c, iteraciones=it, convergio=cambio <= TOLERANCIA_CAMBIO, cambio_final=cambio,
        fraccion_volumen_final=float(x_fis.mean()), historial_cumplimiento=historial,
    )
