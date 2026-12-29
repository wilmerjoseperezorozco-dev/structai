"""Consolidación unidimensional multicapa por volúmenes finitos con integración exacta en el tiempo.

mv_i·∂u/∂t = ∂/∂z(cv_i·mv_i·∂u/∂z), u = exceso de presión de poros. Discretizado en celdas, el sistema C·u' = −K·u se
resuelve por descomposición espectral (K simétrica tridiagonal): sin error de paso de tiempo, solo error espacial.
Carga instantánea: u(0) = Δσ de cada capa. Referencia: Terzaghi (1943); NSR-10 Título H (H.4.9).
"""
from __future__ import annotations

import math
import numbers
from typing import Sequence

import numpy as np
from scipy.linalg import eigh_tridiagonal

_REF = "Terzaghi / NSR-10 Título H (H.4.9)"
_MAX_CAPAS = 20
_MAX_NODOS = 400
# #757: la base de autovectores ocupa n² float64. Medido en local (100 tiempos): 2000 celdas → 0,4 s y 31 MiB;
# 4000 → 1,7 s y 123 MiB; 8000 (20 capas × 400, antes admitido) → 10 s y 491 MiB. Se rechaza antes de asignar.
MAX_CELDAS_TOTALES = 2000


def _requerir(condicion: bool, mensaje: str) -> None:
    if not condicion:
        raise ValueError(f"{mensaje} ({_REF}).")


def _magnitud(v: object) -> bool:
    """Real finito y no booleano (#697): True no es 1 m, 1 m²/día ni 1 día."""
    return isinstance(v, numbers.Real) and not isinstance(v, bool) and math.isfinite(v)


def consolidacion_multicapa(capas: Sequence[dict], *, tiempos_dias: Sequence[float], drenaje_superior: bool,
                            drenaje_inferior: bool, nodos_por_capa: int) -> dict:
    """capas de arriba hacia abajo: espesor_m, cv_m2_dia, mv_kpa_inv, delta_sigma_kpa. Devuelve grado y asentamiento(t)."""
    _requerir(drenaje_superior or drenaje_inferior, "Se requiere al menos un borde con drenaje")
    _requerir(1 <= len(capas) <= _MAX_CAPAS, f"Se admiten entre 1 y {_MAX_CAPAS} capas")
    _requerir(isinstance(nodos_por_capa, int) and not isinstance(nodos_por_capa, bool)
              and 4 <= nodos_por_capa <= _MAX_NODOS, f"nodos_por_capa debe ser un entero entre 4 y {_MAX_NODOS}")
    _requerir(len(capas) * nodos_por_capa <= MAX_CELDAS_TOTALES,
              f"Malla de {len(capas)} capas × {nodos_por_capa} celdas = {len(capas) * nodos_por_capa} celdas supera el "
              f"límite de recursos de {MAX_CELDAS_TOTALES} (no es un límite físico): reduzca nodos_por_capa")
    tiempos = list(tiempos_dias)
    _requerir(all(_magnitud(x) for x in tiempos),                 # #697: antes de convertir, [True] pasaba como [1.0]
              f"Los tiempos deben ser números reales finitos (no booleanos); se recibió {tiempos!r}")
    t = np.asarray(tiempos, dtype=float)
    _requerir(t.size >= 1 and bool(np.all(t >= 0)) and bool(np.all(np.diff(t) > 0)),
              "Los tiempos deben ser finitos, no negativos y estrictamente crecientes")
    dz, kp, mv, u0 = [], [], [], []
    for c in capas:
        h, cv, m, d = c["espesor_m"], c["cv_m2_dia"], c["mv_kpa_inv"], c["delta_sigma_kpa"]
        for nombre, v in (("espesor", h), ("cv", cv), ("mv", m)):
            _requerir(_magnitud(v) and v > 0, f"{nombre} de la capa debe ser finito y positivo; se recibió {v!r}")
        _requerir(_magnitud(d) and d >= 0, f"Δσ de la capa debe ser finito y no negativo; se recibió {d!r}")
        dz += [h / nodos_por_capa] * nodos_por_capa
        kp += [cv * m] * nodos_por_capa          # k/γw
        mv += [m] * nodos_por_capa
        u0 += [d] * nodos_por_capa
    dz, kp, mv, u0 = map(np.asarray, (dz, kp, mv, u0))
    n = dz.size
    cap = mv * dz
    g = 1.0 / (dz[:-1] / (2 * kp[:-1]) + dz[1:] / (2 * kp[1:]))      # conductancia entre celdas contiguas
    diag = np.zeros(n)
    diag[:-1] += g
    diag[1:] += g
    if drenaje_superior:
        diag[0] += kp[0] / (dz[0] / 2.0)
    if drenaje_inferior:
        diag[-1] += kp[-1] / (dz[-1] / 2.0)
    s = 1.0 / np.sqrt(cap)
    lam, vec = eigh_tridiagonal(diag * s * s, -g * s[:-1] * s[1:])
    coef = vec.T @ (u0 / s)                                          # C^{1/2}·u0 proyectado
    peso = vec.T @ (cap * s)                                         # Σ cap·u = peso · (e^{-λt}·coef): O(n) por tiempo
    del vec
    final = float(np.sum(cap * u0))
    pc = peso * coef
    asent_arr = np.clip(np.asarray([final - float(np.dot(np.exp(-lam * ti), pc)) for ti in t]), 0.0, final)
    asent_arr[t == 0.0] = 0.0                                        # condición inicial: la resta dejaba ruido de redondeo (#136)
    grado = (asent_arr / final).tolist() if final > 0 else [0.0] * t.size
    return {"tiempos_dias": t.tolist(), "asentamiento_m": asent_arr.tolist(), "grado": grado, "asentamiento_final_m": final,
            "celdas_totales": int(n)}
