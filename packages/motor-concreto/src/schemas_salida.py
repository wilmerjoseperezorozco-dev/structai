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


# ── Losa maciza en una dirección (#445 F3a) ─────────────────────────────────

class SeccionLosa(_Valor):
    ubicacion: str
    denominador: float = Field(description="Mu = wu·ℓ²/denominador")
    luz_m: float = Field(description="ℓn del vano, promedio de los adyacentes en apoyos interiores, o ℓn + h en vano simple")
    mu_kn_m_por_m: float
    barra: str
    d_mm: float
    as_requerida_mm2_m: Optional[float] = None
    as_minima_mm2_m: float
    separacion_mm: Optional[float] = None
    as_provista_mm2_m: Optional[float] = None
    phi_mn_kn_m_por_m: Optional[float] = None


class CortanteLosa(_Valor):
    ubicacion: str
    factor: float = Field(description="Vu = factor·wu·ℓn/2 (1,15 en el extremo junto al primer apoyo interior)")
    vu_kn_por_m: float
    phi_vc_kn_por_m: float
    cumple: bool


class RefuerzoRetraccion(_Valor):
    cuantia: float
    as_mm2_m: float
    barra: str
    separacion_mm: float
    as_provista_mm2_m: float


class ValorLosaUnaDireccion(_Valor):
    espesor_mm: float
    espesor_minimo_tabla_mm: float
    carga_muerta_kn_m2: float = Field(description="Peso propio + carga muerta adicional")
    carga_viva_kn_m2: float
    wu_kn_m2: float
    metodo: str
    factible: bool
    motivo_no_factible: Optional[str] = None
    secciones: List[SeccionLosa]
    cortantes: List[CortanteLosa]
    refuerzo_retraccion: Optional[RefuerzoRetraccion] = None


class ResultadoLosaUnaDireccion(ResultadoMotor):
    valor: ValorLosaUnaDireccion
