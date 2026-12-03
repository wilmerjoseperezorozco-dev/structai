"""Motor de concreto: esquemas de SALIDA totalmente tipados para viga y columna (#445, #356).

Los modelos prohíben claves extra y valores no finitos: si el motor agrega o renombra una clave sin declararla aquí, la
respuesta falla y la prueba lo detecta.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402


class _Valor(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class VerificacionSalida(_Valor):
    nombre: str
    demanda: float
    capacidad: float
    unidad: str
    cumple: bool
    norma: str
    nota: str


class ArmadoViga(_Valor):
    barra: str = Field(description="Número de la barra longitudinal (#)")
    n_superior: int
    n_inferior: int
    as_superior_mm2: float
    as_inferior_mm2: float
    estribo: str
    s_confinamiento_mm: float = Field(description="En 2h desde cada cara (DMO/DES); igual al central en DMI")
    s_centro_mm: float
    n_estribos: int
    verificaciones: List[VerificacionSalida]


class ValorVigaConcreto(_Valor):
    b_mm: float
    h_mm: float
    nivel: str
    factible: bool
    armados: List[ArmadoViga] = Field(description="Todos los armados que cumplen, de menor a mayor acero longitudinal")


class PuntoInteraccion(_Valor):
    phi_pn_kn: float
    phi_mn_kn_m: float


class ArmadoColumna(_Valor):
    barra: str
    n_por_cara: int
    n_barras: int
    ast_mm2: float
    cuantia: float
    estribo: str
    s_confinamiento_mm: float
    s_fuera_mm: float
    lo_mm: float = Field(description="Longitud de la zona confinada; 0 en DMI")
    n_estribos: int
    verificaciones: List[VerificacionSalida]


class ValorColumnaConcreto(_Valor):
    h_mm: float
    b_mm: float
    nivel: str
    esbeltez_klu_r: float
    factible: bool
    armados: List[ArmadoColumna] = Field(description="Todos los armados que cumplen, de menor a mayor área de acero")
    diagrama_primer_armado: Optional[List[PuntoInteraccion]] = Field(
        None, description="Frontera φPn–φMn del armado más liviano (ausente si ninguno cumple)")


class ResultadoVigaConcreto(ResultadoMotor):
    valor: ValorVigaConcreto


class ResultadoColumnaConcreto(ResultadoMotor):
    valor: ValorColumnaConcreto
