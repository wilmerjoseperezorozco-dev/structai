"""Índice de estabilidad Q y magnificador δs = 1/(1 − Q) de los entrepisos (C.10.10.7, A.6.2.3.2).

δs amplifica las fuerzas internas de las cargas laterales en las columnas y también en las vigas: C.10.10.7.1 exige diseñar
los elementos a flexión para los momentos magnificados de las columnas del nudo. Hasta el #559 solo llegaba a las columnas."""
from __future__ import annotations

import math
from typing import Sequence

import numpy as np

Q_SIN_AMPLIFICAR = 0.05              # C.10.10.5.2: con Q ≤ 0,05 el entrepiso es arriostrado
Q_MAX = 1.0 / 3.0                    # δs ≤ 1,5 (C.10.10.7.3); por encima, análisis de segundo orden


def q_entrepisos(gravedad_kn, fuerzas_e_kn, ux_m, alturas_m) -> np.ndarray:
    """Q = ΣPu·Δo/(Vus·ℓc) por entrepiso, de abajo hacia arriba. Admite un eje previo de secciones: (..., pisos).

    gravedad_kn: carga 1,2D + 1,0L que baja por cada entrepiso; ux_m: desplazamiento de cada nivel por E."""
    p, fe, ux = (np.asarray(x, dtype=float) for x in (gravedad_kn, fuerzas_e_kn, ux_m))
    v = np.abs(np.cumsum(fe[..., ::-1], axis=-1)[..., ::-1])     # Q es una magnitud: no depende del sentido del sismo (#559)
    d = np.abs(np.diff(np.concatenate([np.zeros((*ux.shape[:-1], 1)), ux], axis=-1), axis=-1))
    den = v * np.asarray(alturas_m, dtype=float)
    # con deriva y sin cortante Q crece sin límite: no es cero (#559). Infinito lo descarta, porque pasa de Q_MAX
    return np.where(den > 0, p * d / np.where(den > 0, den, 1.0), np.where(p * d > 0, math.inf, 0.0))


def delta_s(q):
    """1/(1 − Q) si Q > 0,05; 1 si no. Infinito si Q > 1/3: el método no aplica y la sección se descarta."""
    q = np.asarray(q, dtype=float)
    r = np.where(q > Q_SIN_AMPLIFICAR, 1.0 / (1.0 - np.minimum(q, 0.99)), 1.0)
    r = np.where(q > Q_MAX, math.inf, r)
    return r if r.ndim else float(r)


def delta_nudo(q: Sequence[float], nivel: int) -> float:
    """δs de las vigas del nivel (1 = primer nivel elevado): el mayor de los entrepisos de abajo y de arriba del nudo."""
    return delta_s(max(q[nivel - 1:nivel + 1]))
