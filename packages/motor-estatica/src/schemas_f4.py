"""Armaduras espaciales (#1238, cierre): entradas y salidas tipadas."""
from __future__ import annotations

from typing import Annotated, List, Literal, Optional

from pydantic import Field, model_validator

from .schemas import (Abstencion, Barra, Determinacion, FuerzaBarra, MagnitudFinita, ResultadoMotor, _Entrada,
                      _Salida)
from .schemas_f3 import Equilibrio3D, Vector

CARGA_MAX_KN = 1e6      # tope de robustez de la entrada, no un límite físico


class ApoyoNudo3D(_Entrada):
    nudo: int = Field(..., ge=0)
    tipo: Literal["rotula", "guia", "rodillo"] = Field(
        ..., description="rotula: Rx, Ry, Rz; guia: 2 reacciones perpendiculares a la dirección libre; rodillo: 1 "
                         "reacción en la dirección dada (normal a la superficie)")
    direccion: Optional[Vector] = Field(None, description="guia: dirección en que el nudo puede moverse; rodillo: "
                                                          "dirección de la reacción. Prohibida en la rótula")

    @model_validator(mode="after")
    def _dir(self):
        if (self.tipo == "rotula") != (self.direccion is None):
            raise ValueError(f"Apoyo en el nudo {self.nudo}: la rótula no lleva dirección; guía y rodillo la exigen")
        if self.direccion is not None and (self.direccion.x, self.direccion.y, self.direccion.z) == (0, 0, 0):
            raise ValueError(f"Apoyo en el nudo {self.nudo}: dirección nula")
        return self


class CargaNudo3D(_Entrada):
    nudo: int = Field(..., ge=0)
    fx_kn: Annotated[MagnitudFinita, Field(ge=-CARGA_MAX_KN, le=CARGA_MAX_KN)]
    fy_kn: Annotated[MagnitudFinita, Field(ge=-CARGA_MAX_KN, le=CARGA_MAX_KN)]
    fz_kn: Annotated[MagnitudFinita, Field(ge=-CARGA_MAX_KN, le=CARGA_MAX_KN)]


class SolicitudArmadura3D(_Entrada):
    nudos: List[Vector] = Field(..., min_length=2, max_length=300)
    barras: List[Barra] = Field(..., min_length=1, max_length=900)
    apoyos: List[ApoyoNudo3D] = Field(..., min_length=1, max_length=50)
    cargas: List[CargaNudo3D] = Field(default_factory=list, max_length=300)


class ReaccionNudo3D(_Salida):
    nudo: int
    rx_kn: float
    ry_kn: float
    rz_kn: float


class ValorArmadura3D(_Salida):
    determinacion: Determinacion
    abstencion: Optional[Abstencion] = None
    barras: Optional[List[FuerzaBarra]] = None
    reacciones: Optional[List[ReaccionNudo3D]] = None
    barras_fuerza_nula: Optional[List[int]] = None
    equilibrio: Optional[Equilibrio3D] = None
    residuo_nudos_max: Optional[float] = None
    pasos: List[str]


class ResultadoArmadura3D(ResultadoMotor):
    valor: ValorArmadura3D
