"""Salida tipada de motor-columnas (#490 F0): ninguna salida genérica; extra=forbid."""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ResultadoColumna(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    familia: Literal["acero_laminado", "cfst", "madera", "guadua", "concreto"]
    base: Literal["LRFD", "ASD"] = Field(description="LRFD: resistencia de diseño φPn frente a cargas mayoradas. "
                                                    "ASD: carga admisible frente a cargas de servicio. No son comparables entre sí sin combinar cargas.")
    capacidad_kN: float = Field(gt=0, description="φPn (LRFD) o carga admisible Pa (ASD)")
    nominal_kN: Optional[float] = Field(default=None, gt=0, description="Pn nominal (solo LRFD)")
    phi: Optional[float] = Field(default=None, gt=0, le=1)
    pcr_euler_kN: float = Field(gt=0, description="Carga crítica elástica de Euler π²EI/(KL)² con la rigidez de la familia")
    fraccion_euler: float = Field(gt=0, description="nominal (o admisible) / Pcr de Euler; siempre < 1")
    esbeltez: float = Field(gt=0, description="medida de esbeltez de la norma de la familia (KL/r, ℓe/r o ℓe/(r√12))")
    esbeltez_maxima: float = Field(gt=0)
    regimen: Literal["inelastico", "elastico", "corta", "intermedia", "larga", "sin_magnificar", "magnificada"]
    clase_seccion: Optional[Literal["compacta", "no_compacta", "esbelta"]] = None
    area_mm2: float = Field(gt=0)
    i_min_mm4: float = Field(gt=0)
    numerales: List[str]
    supuestos: List[str]
