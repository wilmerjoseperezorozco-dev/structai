"""Entradas y salida tipada de motor-existentes (#549 F1). Las salidas prohíben claves extra y valores no finitos."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402
from contrato_motor.entradas import MagnitudFinita  # noqa: E402

Calidad = Literal["buena", "regular", "mala"]
Estado = Literal["bueno", "regular", "malo"]
Epoca = Literal["antes_decreto_1400", "decreto_1400", "nsr98"]
Nivel = Literal["equivalente_nueva", "limitada"]


class _Entrada(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")


class ElementoEvaluado(_Entrada):
    """Un efecto (flexión, cortante, axial…) de un elemento en la combinación que lo gobierna. Unidades coherentes
    dentro de la fila (kN, kN·m…); la fila declara su unidad."""
    id: str = Field(..., min_length=1, max_length=80)
    efecto: str = Field(..., min_length=1, max_length=40, description="flexion | cortante | axial | torsion | …")
    unidad: str = Field(..., min_length=1, max_length=20)
    demanda_no_sismica: MagnitudFinita = Field(..., ge=0, description=(
        "Parte no sísmica de la combinación B.2, ya multiplicada por sus coeficientes de carga (valor absoluto). "
        "Las cargas muertas medidas en campo, nunca menores que las del Título B (A.10.4.2.6)"))
    fuerza_sismica_fs: MagnitudFinita = Field(..., ge=0, description=(
        "Efecto del sismo de diseño Fs SIN reducir (A.10.4.2.5), multiplicado por su coeficiente de la combinación; "
        "el motor lo divide por R′ (A.10.4.2.8)"))
    resistencia_existente: MagnitudFinita = Field(..., gt=0, description=(
        "Nex (A.10.4.3.3): la determina el ingeniero con los modelos de resistencia del Reglamento"))
    critico_estabilidad: bool = Field(..., description=(
        "Puede poner en peligro la estabilidad general (A.10.4.3.2): solo estos definen el índice de la estructura"))


class PisoEvaluado(_Entrada):
    piso: str = Field(..., min_length=1, max_length=20)
    deriva_calculada: MagnitudFinita = Field(..., ge=0, description="Del análisis con las solicitaciones equivalentes")
    deriva_permitida: MagnitudFinita = Field(..., gt=0, description="La que permite el Reglamento (misma unidad)")


class DeflexionEvaluada(_Entrada):
    id: str = Field(..., min_length=1, max_length=80)
    deflexion_calculada: MagnitudFinita = Field(..., ge=0)
    deflexion_permitida: MagnitudFinita = Field(..., gt=0)


class SolicitudEvaluacionExistente(_Entrada):
    calidad_diseno_construccion: Calidad = Field(..., description="A.10.2.2.1, calificación del ingeniero")
    estado_estructura: Estado = Field(..., description="A.10.2.2.2, calificación del ingeniero")
    fecha_diseno_construccion: date = Field(..., description="Define la época de A.10.9.2")
    grupo_uso: Literal["I", "II", "III", "IV"] = Field(..., description="Grupo de uso DESPUÉS de la modificación (A.2.5)")
    patrimonio_historico: bool = False
    nivel_seguridad: Nivel = Field(..., description=(
        "equivalente_nueva (A.10.4.2.1) o limitada (A.10.4.2.2): la limitada solo donde A.10.9.2 la permite y exige "
        "memorial firmado por diseñador y propietario, protocolizado en notaría"))
    sistema_estructural: str = Field(..., min_length=1, max_length=120, description="Sistema de A.3 (A.10.4.2.3)")
    r_sistema_a3: MagnitudFinita = Field(..., gt=0, description="R = φa·φp·φr·R0 del sistema y material según A.3")
    informacion_diseno_original: Literal["buena", "incompleta", "ninguna"] = Field(
        ..., description="A.10.4.2.4 (a) planos y memorias, (b) incompleta o fragmentaria, (c) ninguna")
    mamposteria_no_reforzada: bool = Field(False, description="A.10.4.2.4 (d): R′ = 1")
    r_prima_ingeniero: Optional[MagnitudFinita] = Field(None, gt=0, description=(
        "R′ asignado por el ingeniero: obligatorio con información buena o incompleta; no puede superar r_sistema_a3"))
    elementos: List[ElementoEvaluado] = Field(..., min_length=1, max_length=2000)
    pisos: List[PisoEvaluado] = Field(default_factory=list, max_length=200)
    deflexiones: List[DeflexionEvaluada] = Field(default_factory=list, max_length=2000)

    @model_validator(mode="after")
    def _sin_repetidos(self):
        """Dos pisos con el mismo nombre suelen ser un piso que falta (#549)."""
        for que, ids in (("pisos", [p.piso for p in self.pisos]), ("deflexiones", [d.id for d in self.deflexiones])):
            rep = sorted({i for i in ids if ids.count(i) > 1}) if len(set(ids)) < len(ids) else []
            if rep:
                raise ValueError(f"{que} repetidos: {', '.join(rep[:5])}. Cada uno va una sola vez")
        return self

    @model_validator(mode="after")
    def _r_prima_coherente(self):
        if self.mamposteria_no_reforzada or self.informacion_diseno_original == "ninguna":
            if self.r_prima_ingeniero is not None:
                raise ValueError("r_prima_ingeniero no aplica: con mampostería no reforzada o sin información R′ lo "
                                 "fija A.10.4.2.4 (c)/(d)")
        elif self.r_prima_ingeniero is None:
            raise ValueError("Con información buena o incompleta del diseño original el ingeniero asigna R′ "
                             "(A.10.4.2.4 a/b): dé r_prima_ingeniero")
        elif self.r_prima_ingeniero > self.r_sistema_a3 * (1 + 1e-9):
            raise ValueError(f"R′ = {self.r_prima_ingeniero:g} supera el R de A.3 ({self.r_sistema_a3:g}) para el mismo "
                             "sistema y material (A.10.4.2.4)")
        return self


# ── Salida ─────────────────────────────────────────────────────────────────────
class _Valor(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class IndiceElemento(_Valor):
    id: str
    efecto: str
    unidad: str
    solicitacion_equivalente: float = Field(description="Su = no sísmica + Fs/R′")
    resistencia_efectiva: float = Field(description="Nef = φc·φe·Nex (Ec. A.10-1)")
    indice_sobreesfuerzo: float
    critico_estabilidad: bool


class IndicePiso(_Valor):
    piso: str
    indice_flexibilidad: float


class IndiceDeflexion(_Valor):
    id: str
    indice_flexibilidad: float


class ValorEvaluacionExistente(_Valor):
    phi_c: float
    phi_e: float
    r_prima: float
    criterio_r_prima: str
    epoca: Epoca
    nivel_seguridad: Nivel
    nivel_permitido: bool = Field(description="A.10.9.2 permite este nivel para la época y el grupo de uso")
    memorial_notarial_requerido: bool
    limite_indice_sobreesfuerzo: float
    limite_indice_flexibilidad: float
    limite_flexibilidad_inclusivo: bool = Field(description="True: ≤ (A.10.9.2.3 a, 1,5); False: < 1 («menores que la unidad»)")
    elementos: List[IndiceElemento]
    indice_sobreesfuerzo_estructura: Optional[float] = Field(description="Máximo entre elementos críticos; None si no hay")
    elemento_gobernante: Optional[str]
    pisos: List[IndicePiso]
    indice_flexibilidad_derivas: Optional[float]
    deflexiones: List[IndiceDeflexion]
    indice_flexibilidad_deflexiones: Optional[float]
    indices_dentro_del_limite: Optional[bool] = Field(description=(
        "True/False frente a A.10.9.2; None si falta un índice (sin pisos, sin deflexiones o sin elementos críticos), si el nivel no "
        "está permitido o en patrimonio histórico. NUNCA significa que la edificación sea segura o habitable"))


class ResultadoEvaluacionExistente(ResultadoMotor):
    valor: ValorEvaluacionExistente
