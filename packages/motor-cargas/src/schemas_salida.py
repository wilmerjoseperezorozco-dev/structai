"""Motor de cargas: esquemas de SALIDA totalmente tipados (#444, #356).

Los modelos prohíben claves extra y valores no finitos: si el motor agrega o renombra una clave sin declararla aquí,
la respuesta falla y la prueba lo detecta. Las claves condicionales son Optional y el router usa
response_model_exclude_unset=True, así que una clave ausente en el motor sigue ausente en la respuesta.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402


class _Valor(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class SaludCargas(BaseModel):
    estado: str
    motor: str
    capitulos: List[str]
    no_expuesto: List[str]


class Partida(_Valor):
    concepto: str
    carga_kn_m2: float
    referencia: str
    origen: Literal["tabla", "calculado", "declarado"]


class ReduccionCargaViva(_Valor):
    aplica: bool
    motivo: str
    area_influencia_m2: float
    pisos_soportados: int
    factor: float = Field(description="L/L₀ final, con el tope de B.4.5.1.1 ya aplicado")
    tope_inferior: float
    carga_kn_m2: float


class CoeficientePiso(_Valor):
    piso: int = Field(description="i: 1 es el piso más bajo, n el más alto")
    r: float


class Combinaciones(_Valor):
    servicio_d_mas_l_kn_m2: float
    u_1_4d_kn_m2: float
    u_1_2d_1_6l_kn_m2: float
    gobierna: str = Field(description="'1.4D' o '1.2D+1.6L'")


class ValorAvaluo(_Valor):
    g_m_s2: float
    partidas_muerta: List[Partida]
    peso_propio_losa_kn_m2: float
    sobreimpuesta_kn_m2: float = Field(description="Carga muerta sin el peso propio de la losa")
    carga_muerta_kn_m2: float
    uso: str
    carga_viva_minima_kn_m2: float
    carga_viva_kn_m2: float = Field(description="L₀: la mayor entre la mínima de tabla y la esperada declarada")
    reduccion: Optional[ReduccionCargaViva] = Field(None, description="Solo si se pidió (B.4.5.1)")
    carga_viva_cubierta_kn_m2: Optional[float] = Field(None, description="Solo si se pidió (B.4.2.1-2)")
    coeficientes_reduccion_pisos: Optional[List[CoeficientePiso]] = Field(
        None, description="Solo con 5 pisos o más (B.4.5.2)")
    combinaciones: Combinaciones


class ResultadoAvaluo(ResultadoMotor):
    valor: ValorAvaluo


class ItemCatalogo(_Valor):
    referencia: str
    unidad: str
    valor: Optional[float] = Field(None, description="Ausente en muros por espesor y en la cubierta que hereda")
    valores_por_espesor_mm: Optional[Dict[str, float]] = None


class CatalogoCargas(_Valor):
    elementos_horizontales: Dict[str, ItemCatalogo]
    elementos_verticales: Dict[str, ItemCatalogo]
    minimos_alternativos: Dict[str, Dict[str, float]]
    usos_carga_viva: Dict[str, float]
    cubiertas: Dict[str, ItemCatalogo]
