"""
Modelos Pydantic — motor-estructural
Esquemas de request/response para el router FastAPI de StructAI.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, Optional

from pydantic import BaseModel, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402


class PropiedadesConcreto(BaseModel):
    fc:  float = Field(28.0,  description="Resistencia cilíndrica f'c [MPa]")
    fy:  float = Field(420.0, description="Fluencia del acero longitudinal [MPa]")
    b:   float = Field(300.0, description="Ancho de sección en el nudo [mm]")
    h:   float = Field(300.0, description="Altura de sección en el nudo [mm]")
    d:   float = Field(265.0, description="Peralte efectivo [mm]")
    Av:  float = Field(56.5,  description="Área de estribos (2 ramas Ø6) [mm²]")
    s:   float = Field(75.0,  description="Separación de estribos en zona confinada [mm]")


class CargasGravedad(BaseModel):
    peso_propio_losa:       float = Field(4.80, description="kN/m²")
    carga_muerta_adicional: float = Field(1.50, description="kN/m²")
    carga_viva_piso:        float = Field(2.00, description="kN/m²")
    tributaria_viga:        float = Field(4.00, description="m²")
    numero_pisos:           int   = Field(3,    description="Pisos que convergen al nudo")


class AnalisisNudoRequest(BaseModel):
    guid_viga:    str = Field(..., description="GlobalId IFC de la viga en el nudo")
    guid_columna: str = Field(..., description="GlobalId IFC de la columna en el nudo")
    concreto:     PropiedadesConcreto = Field(default_factory=PropiedadesConcreto)
    cargas:       CargasGravedad      = Field(default_factory=CargasGravedad)


class ChequeoNSR10(BaseModel):
    Vc_kN:             float
    Vs_kN:             float
    Vn_max_kN:         float
    phi_Vn_kN:         float
    Vu_diseno_kN:      float
    margen_pct:        float
    cumple:            bool
    combinacion_governa: str


class EspectroDiseno(BaseModel):
    SDS: float
    SD1: float
    T0:  float
    Ts:  float
    TL:  float
    xi_pct: float = Field(5.0, description="Amortiguamiento viscoso usado [%] -- 5.0 es el estándar NSR-10")
    metodo_amortiguamiento: str = Field("eurocodigo", description="'eurocodigo' (issue #75, extensión no normativa) o 'asce_fema' (issue #77, trazable a NSR-10 A.3.8.1)")
    eta_amortiguamiento: float = Field(1.0, description="Factor de Eurocódigo 8 -- 1.0 con xi_pct=5.0, sin efecto (issue #75)")
    factor_B_amortiguamiento: float = Field(1.0, description="Factor B de ASCE 7-05/FEMA 450 (Tabla N°5, vía NTE E.031 Perú) -- 1.0 con xi_pct=5.0, sin efecto (issue #77)")
    nota_no_normativa: Optional[str] = Field(
        None,
        description="Presente solo si xi_pct != 5.0: aclara el estatus normativo del ajuste por amortiguamiento aplicado",
    )


class AnalisisNudoResponse(BaseModel):
    posicion_nudo_mm:    list[float]
    matriz_T12_shape:    list[int]
    matriz_T12_columna_shape: list[int]
    periodo_T_seg:       float
    Sa_g:                float
    espectro:            EspectroDiseno
    Vs_basal_kN:         float
    Vu_sismo_kN:         float
    Vu_gravedad_kN:      float
    chequeo_nsr10:       ChequeoNSR10
    veredicto:           str            # "PASA" | "FALLA"
    norma_referencia:    str
    resultados:          Optional[Dict[str, ResultadoMotor]] = Field(
        None, description="Contrato uniforme (#357): valores con ecuación, norma, supuestos y advertencias. "
                          "Explica por qué el chequeo del nudo es indicativo y no la verificación de NSR-10 C.21.7.")


class ResultadoEstriboItem(BaseModel):
    par:            str    # "E0–E1"
    separacion_mm:  float
    cumple_nsr10:   bool
    s_max_mm:       float


class InspeccionEstribosResponse(BaseModel):
    estribos_detectados: int
    s_max_diseno_mm:     float
    resultados:          list[ResultadoEstriboItem]
    fallos:              int
    veredicto:           str   # "CUMPLE" | "INCUMPLE"
    accion_requerida:    Optional[str]
    norma_referencia:    str
    resultados_contrato: Optional[Dict[str, ResultadoMotor]] = Field(
        None, description="Contrato uniforme (#357); se llama así porque `resultados` ya es la lista por par.")
