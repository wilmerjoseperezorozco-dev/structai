"""Verificación de equilibrio global (#1245): ningún análisis sale sin cerrar ΣF = 0 y ΣM = 0.

Es el chequeo con que se cierra cualquier ejercicio de estática: las reacciones deben equilibrar las cargas aplicadas.
Aquí se calcula desde las cargas y las reacciones tal como las entrega el motor, sin reusar su sistema de ecuaciones,
así que también detecta un error de ensamblaje, de signos o de cargas equivalentes.

Convención: fuerzas en kN y momentos en kN·m; los momentos se toman respecto al origen global, en sentido antihorario
positivo (eje z saliente). Cada fuerza se aplica en su punto: M_z = x·Fy − y·Fx + Mz.
"""
from __future__ import annotations

import math
from typing import Iterable, Tuple

from pydantic import BaseModel, ConfigDict

TOLERANCIA_RELATIVA = 1e-6     # ≈ 6 cifras: el solver resuelve con doble precisión y número de condición acotado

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
    fx = fy = m = sf = sm = 0.0
    brazo = 0.0
    todas = [*cargas, *reacciones]
    for x, y, _, _, _ in todas:
        brazo = max(brazo, math.hypot(x, y))
    for x, y, px, py, mz in todas:
        fx += px
        fy += py
        mo = x * py - y * px + mz
        m += mo
        sf += abs(px) + abs(py)
        sm += abs(x * py) + abs(y * px) + abs(mz)
    sm = max(sm, sf * max(brazo, 1.0))
    if sf == 0.0 and sm == 0.0:
        rel = 0.0
    else:
        rel = max(abs(fx) / sf if sf else 0.0, abs(fy) / sf if sf else 0.0, abs(m) / sm if sm else 0.0)
    return EquilibrioGlobal2D(suma_fx_kn=fx, suma_fy_kn=fy, suma_m_knm=m, escala_fuerza_kn=sf, escala_momento_knm=sm,
                              residuo_relativo=rel, tolerancia_relativa=tolerancia, cierra=bool(rel <= tolerancia))
