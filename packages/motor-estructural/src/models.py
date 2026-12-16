"""
Modelos Pydantic — motor-estructural
Esquemas de request/response para el router FastAPI de StructAI.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, Literal, Optional

from pydantic import BaseModel, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402


class PropiedadesConcreto(BaseModel):
    """Datos del nudo para C.21.7 (#418 F3c): columna, viga(s) que llegan y su acero."""
    fc:  float = Field(28.0,  description="Resistencia cilíndrica f'c [MPa]")
    fy:  float = Field(420.0, description="Fluencia del acero longitudinal de las vigas [MPa]")
    fyt: float = Field(420.0, description="Fluencia de los estribos de la columna [MPa]")
    hc:  float = Field(500.0, description="Dimensión de la columna paralela a la viga (profundidad del nudo) [mm]")
    bc:  float = Field(500.0, description="Ancho de la columna bc, perpendicular a la viga [mm]")
    bw:  float = Field(400.0, description="Ancho de la viga [mm]")
    h_viga: float = Field(600.0, description="Altura de la viga menos alta que llega al nudo [mm]")


class CargasGravedad(BaseModel):
    peso_propio_losa:       float = Field(4.80, ge=0, allow_inf_nan=False, description="kN/m²")
    carga_muerta_adicional: float = Field(1.50, ge=0, allow_inf_nan=False, description="kN/m²")
    carga_viva_piso:        float = Field(2.00, ge=0, allow_inf_nan=False, description="kN/m²")
    tributaria_viga:        float = Field(4.00, gt=0, allow_inf_nan=False, description="m²")
    numero_pisos:           int   = Field(3, ge=1, description="Pisos que convergen al nudo")


class AnalisisNudoRequest(BaseModel):
    guid_viga:    str = Field(..., description="GlobalId IFC de la viga en el nudo")
    guid_columna: str = Field(..., description="GlobalId IFC de la columna en el nudo")
    concreto:     PropiedadesConcreto = Field(default_factory=PropiedadesConcreto)
    cargas:       CargasGravedad      = Field(default_factory=CargasGravedad)


class VerificacionNudo(BaseModel):
    nombre: str
    demanda: float
    capacidad: float
    unidad: str
    cumple: bool
    norma: str


class ChequeoNSR10(BaseModel):
    """Nudo viga-columna. DES con NSR-10 C.21.7 (#418 F3c): cortante (C.21.7.2.1, C.21.7.4.1, φ = 0,85 de C.9.3.4(c)) y
    refuerzo transversal (C.21.7.3). DMO (#516): refuerzo transversal de C.21.3.5.12 → C.11.10.2, sin chequeo de
    cortante (los campos de cortante van en null). Nudo exterior: anclaje con gancho (C.21.7.5.1 / C.12.5, #516)."""
    nivel:             str = Field(..., description="DES o DMO")
    Vu_nudo_kN:        Optional[float] = Field(None, description="1,25·fy·As de las vigas en las caras del nudo menos Vcol (C.21.7.2.1); null en DMO")
    phi_Vn_kN:         Optional[float] = Field(None, description="0,85·γ·√f'c·Aj (C.21.7.4.1, C.9.3.4(c)); null en DMO")
    gamma:             Optional[float] = None
    bj_mm:             Optional[float] = None
    Aj_mm2:            Optional[float] = None
    utilizacion:       Optional[float] = None
    cumple_cortante:   Optional[bool] = None
    s_nudo_mm:         float = Field(..., description="Separación de los juegos de estribos dentro del nudo (C.21.7.3 en DES; C.11.10.2 con s ≤ so de C.21.3.5.6 en DMO)")
    juegos_en_nudo:    int
    Ash_req_mm2:       float = Field(..., description="Ash requerido en DES; Av,min de C.11-13 en DMO")
    Ash_prov_mm2:      float
    refuerzo_reducido_c21732: bool = Field(..., description="True si aplica C.21.7.3.2 (cuatro caras confinadas)")
    cumple_refuerzo:   bool
    verificaciones_refuerzo: list[VerificacionNudo]
    ldh_gancho_mm:     Optional[float] = Field(None, description="ℓdh del gancho de 90° de la viga (C.21-9 en DES; C.12.5.2 en DMO); null en nudo interior")
    disponible_gancho_mm: Optional[float] = Field(None, description="hc − recubrimiento (gancho dentro del núcleo); null en nudo interior")
    cumple_anclaje:    Optional[bool] = None
    cumple:            bool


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
    posicion_nudo_mm:    list[float] = Field(description="Posición GLOBAL del nudo en mm, convertida desde la unidad de longitud del IFC (#770)")
    altura_entrepiso_mm: Optional[float] = Field(None, description="Altura de entrepiso usada para el período (dato de entrada, #771)")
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
                          "El nudo se verifica con NSR-10 C.21.7 (#418).")


class ResultadoEstriboItem(BaseModel):
    par:            str    # "E0–E1"
    separacion_mm:  float
    cumple_nsr10:   bool
    s_max_mm:       float


class InspeccionEstribosResponse(BaseModel):
    estribos_detectados: int = Field(..., description="Nombre histórico: número de posiciones MARCADAS por el usuario; "
                                                      "no hay detección automática (#726)")
    procedencia_posiciones: Literal["manual"] = Field(
        "manual", description="Las posiciones las marca el usuario; la imagen no se analiza (#726)")
    s_max_diseno_mm:     float
    resultados:          list[ResultadoEstriboItem]
    fallos:              int
    veredicto:           str   # "CUMPLE" | "INCUMPLE"
    accion_requerida:    Optional[str]
    norma_referencia:    str
    resultados_contrato: Optional[Dict[str, ResultadoMotor]] = Field(
        None, description="Contrato uniforme (#357); se llama así porque `resultados` ya es la lista por par.")
