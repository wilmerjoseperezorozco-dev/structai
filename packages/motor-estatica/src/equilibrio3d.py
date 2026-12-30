"""Chequeo independiente de equilibrio en el espacio: ΣF = 0 y ΣM = 0 de cargas + reacciones (#1245)."""
from __future__ import annotations

import numpy as np

from .schemas_f3 import Equilibrio3D

TOLERANCIA = 1e-6


def equilibrio_3d(acciones: list[tuple[np.ndarray, np.ndarray, np.ndarray]]) -> Equilibrio3D:
    """acciones: (punto, fuerza, par). Residuo normalizado por la suma de magnitudes, como en el caso plano:
    los momentos se juzgan desde el centro de los puntos con carga, para que no dependan del origen (#1245)."""
    f = np.zeros(3); m = np.zeros(3); sf = 0.0; sm = 0.0
    ml = np.zeros(3)
    acciones = [a for a in acciones if np.any(a[1]) or np.any(a[2])]
    puntos = np.array([p for p, _, _ in acciones]) if acciones else np.zeros((1, 3))
    centro = (puntos.min(axis=0) + puntos.max(axis=0)) / 2
    brazo = max(float(np.linalg.norm(puntos - centro, axis=1).max()), 1.0)
    for p, fu, pa in acciones:
        f += fu; m += np.cross(p, fu) + pa
        local = np.cross(p - centro, fu)
        ml += local + pa
        sf += float(np.abs(fu).sum()); sm += float(np.abs(local).sum() + np.abs(pa).sum())
    sm = max(sm, sf * brazo)
    rel = 0.0 if sf == 0 and sm == 0 else max(float(np.abs(f).max()) / sf if sf else 0.0,
                                               float(np.abs(ml).max()) / sm if sm else 0.0)
    return Equilibrio3D(suma_f_kn=[float(v) for v in f], suma_m_knm=[float(v) for v in m], residuo_relativo=rel,
                        tolerancia_relativa=TOLERANCIA, cierra=bool(rel <= TOLERANCIA))


def v3(x: float, y: float, z: float = 0.0) -> np.ndarray:
    return np.array([x, y, z], dtype=float)
