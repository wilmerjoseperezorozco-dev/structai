"""Verificación de equilibrio global (#1245): ningún análisis sale sin cerrar ΣF = 0 y ΣM = 0.

Es el chequeo con que se cierra cualquier ejercicio de estática: las reacciones deben equilibrar las cargas aplicadas.
Aquí se calcula desde las cargas y las reacciones tal como las entrega el motor, sin reusar su sistema de ecuaciones,
así que también detecta un error de ensamblaje, de signos o de cargas equivalentes.

Convención: fuerzas en kN y momentos en kN·m; `suma_m_knm` se toma respecto al origen global, en sentido antihorario
positivo (eje z saliente). Cada fuerza se aplica en su punto: M_z = x·Fy − y·Fx + Mz.
"""
from __future__ import annotations

import math
from typing import Iterable, Tuple

from pydantic import BaseModel, ConfigDict

TOLERANCIA_RELATIVA = 1e-6     # ≈ 6 cifras: el solver resuelve con doble precisión y número de condición acotado
TOLERANCIA_MAXIMA = 0.01

Fuerza2D = Tuple[float, float, float, float, float]   # (x, y, Fx, Fy, Mz)


class EquilibrioGlobal2D(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    suma_fx_kn: float
    suma_fy_kn: float
    suma_m_knm: float
    escala_fuerza_kn: float
    escala_momento_knm: float
    residuo_relativo: float
    tolerancia_relativa: float
    cierra: bool


def equilibrio_2d(cargas: Iterable[Fuerza2D], reacciones: Iterable[Fuerza2D],
                  tolerancia: float = TOLERANCIA_RELATIVA) -> EquilibrioGlobal2D:
    """Residuo ΣF y ΣM de cargas + reacciones. El residuo relativo se normaliza por la suma de magnitudes (escala del
    problema), para que un pórtico de 10 kN y uno de 10 000 kN se juzguen igual."""
    if not 0 < tolerancia <= TOLERANCIA_MAXIMA:
        raise ValueError(f"la tolerancia debe estar entre 0 y {TOLERANCIA_MAXIMA:g}: con más, un desequilibrio real pasaría por cierre")
    fx = fy = m = ml = sf = sm = 0.0
    brazo = 0.0
    todas = [*cargas, *reacciones]
    con_accion = [t for t in todas if any(t[2:])]             # un punto sin carga no agranda la escala de momentos (#1245)
    xs, ys = [t[0] for t in con_accion] or [0.0], [t[1] for t in con_accion] or [0.0]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    for x, y, px, py, mz in con_accion:
        fx += px
        fy += py
        m += x * py - y * px + mz
        dx, dy = x - cx, y - cy                              # el residuo se juzga desde el centro: no depende del origen (#1245)
        brazo = max(brazo, math.hypot(dx, dy))
        ml += dx * py - dy * px + mz
        sf += abs(px) + abs(py)
        sm += abs(dx * py) + abs(dy * px) + abs(mz)
    sm = max(sm, sf * max(brazo, 1.0))
    if sf == 0.0 and sm == 0.0:
        rel = 0.0
    else:
        rel = max(abs(fx) / sf if sf else 0.0, abs(fy) / sf if sf else 0.0, abs(ml) / sm if sm else 0.0)
    return EquilibrioGlobal2D(suma_fx_kn=fx, suma_fy_kn=fy, suma_m_knm=m, escala_fuerza_kn=sf, escala_momento_knm=sm,
                              residuo_relativo=rel, tolerancia_relativa=tolerancia, cierra=bool(rel <= tolerancia))
