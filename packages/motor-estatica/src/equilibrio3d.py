"""Chequeo independiente de equilibrio en el espacio: ΣF = 0 y ΣM = 0 de cargas + reacciones (#1245)."""
from __future__ import annotations

import numpy as np

from .schemas_f3 import Equilibrio3D

TOLERANCIA = 1e-6


def equilibrio_3d(acciones: list[tuple[np.ndarray, np.ndarray, np.ndarray]]) -> Equilibrio3D:
    """acciones: (punto, fuerza, par). Residuo normalizado por la suma de magnitudes, como en el caso plano."""
    f = np.zeros(3); m = np.zeros(3); sf = 0.0; sm = 0.0
    brazo = max([float(np.linalg.norm(p)) for p, _, _ in acciones] + [1.0])
    for p, fu, pa in acciones:
        f += fu; m += np.cross(p, fu) + pa
        sf += float(np.abs(fu).sum()); sm += float(np.abs(np.cross(p, fu)).sum() + np.abs(pa).sum())
    sm = max(sm, sf * brazo)
    rel = 0.0 if sf == 0 and sm == 0 else max(float(np.abs(f).max()) / sf if sf else 0.0,
                                               float(np.abs(m).max()) / sm if sm else 0.0)
    return Equilibrio3D(suma_f_kn=[float(v) for v in f], suma_m_knm=[float(v) for v in m], residuo_relativo=rel,
                        tolerancia_relativa=TOLERANCIA, cierra=bool(rel <= TOLERANCIA))


def v3(x: float, y: float, z: float = 0.0) -> np.ndarray:
    return np.array([x, y, z], dtype=float)
