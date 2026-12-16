"""Salida tipada del edificio 3D por fuerza horizontal equivalente (#1202, oleada 1; regla de salida tipada).

`edificio_3d_fhe_contrato` devuelve `ResultadoMotor` con `valor` en dict. Aquí `valor` se declara campo por campo con
`extra="forbid"`: si el motor agrega o renombra una clave sin declararla, la respuesta falla y la prueba del router lo
detecta, en vez de perder el campo en silencio.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402


class _Valor(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class FilaDeriva3D(_Valor):
    caso: str = Field(description="Ex+e, Ex-e, Ey+e o Ey-e: dirección de la fuerza y lado al que se corre la masa (±5 %)")
    piso: str
    deriva_m: float = Field(description="Deriva de piso evaluada con la regla de `regla`, incluida δpd")
    deriva_cm_m: float = Field(description="Deriva del centro de masa, sin P-Δ")
    deriva_relativa: float = Field(description="factor de fisuración × deriva / hpi")
    uso_limite: float = Field(description="deriva_relativa / límite de la Tabla A.6.4-1")
    regla: str
    Qi: float = Field(description="Índice de estabilidad A.6.2-2")
    deriva_p_delta_m: float
    factor_fuerzas_p_delta: Optional[float] = Field(description="1/(1−Qi) de A.6.2.3.2; null si Qi > 0,30")
    p_delta: Literal["no", "incluido", "inestable"]


class AmplificacionTorsional(_Valor):
    x: List[float] = Field(description="Ax por piso para la fuerza en X (A.3.6-2)")
    y: List[float]


class ValorFHE3D(_Valor):
    derivas: List[FilaDeriva3D]
    uso_max_limite: float
    cumple_deriva: Optional[bool] = Field(description="null si algún Qi > 0,30: la deriva queda NO VERIFICADA")
    estado_p_delta: Literal["no_requerido", "incluido", "inestable_no_verificado"]
    sin_limite_un_piso: bool
    un_piso: bool
    limite_deriva: float
    factor_fisuradas: float
    irregularidad_torsional: Literal["ninguna", "1aP", "1bP"]
    razon_torsional_max: float
    Ax: AmplificacionTorsional
    iteraciones_Ax: int
    Qi_max: float


class ResultadoFHE3D(ResultadoMotor):
    valor: ValorFHE3D
