"""
motor-gerencia — Schemas Pydantic de entrada.
Ciencia de datos gerencial: Earned Value Management (EVM) + ML predictivo
sobre series de avance de obra. Puerto de core/evm.py y core/ml_engine.py
de CivilDS_Symbiont (verificado byte a byte por CRC contra el ZIP fuente).
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


def _ev_en_presupuesto(bac: float, *snapshots: "SnapshotInput") -> None:
    """El valor ganado es una fracción del presupuesto: no lo supera (#773). Con EV = 3·BAC salía un costo final negativo."""
    for s in snapshots:
        if s.ev > bac * (1 + 1e-9):
            raise ValueError(f"Periodo {s.period}: EV = {s.ev:g} supera el BAC = {bac:g}. Si el alcance creció, actualice el BAC.")


class SnapshotInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    period: str = Field(..., description="Etiqueta del período, ej. 'Ene', 'Feb'")
    pv: float = Field(..., ge=0, description="Planned Value — valor planificado acumulado")
    ev: float = Field(..., ge=0, description="Earned Value — valor ganado acumulado")
    ac: float = Field(..., ge=0, description="Actual Cost — costo real acumulado")
    quality_pct: float = Field(..., ge=0, le=100, allow_inf_nan=False, description="% de calidad del período (0-100)")
    resources_planned: float = Field(..., ge=0, description="Recursos planificados del período")
    resources_actual: float = Field(..., ge=0, description="Recursos realmente empleados")
    incidents: int = Field(0, ge=0)
    eac_method: Literal["cpi", "bac", "composite"] = Field(default="cpi", description="cpi | bac | composite")


class ProjectInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    id: str
    name: str
    project_type: str = ""
    icon: str = "🏗️"
    location: str = ""
    contractor: str = ""
    bac: float = Field(..., gt=0, description="Budget at Completion")
    scope_quantity: float = 0.0
    unit: str = ""
    duration_months: int = Field(default=12, le=1200)
    snapshots: list[SnapshotInput] = Field(default_factory=list, max_length=1200)

    @model_validator(mode="after")
    def _ev(self):
        _ev_en_presupuesto(self.bac, *self.snapshots)
        return self


class SnapshotKPIRequest(BaseModel):
    """Cálculo de KPIs para un único snapshot, sin necesidad de historial completo."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    bac: float = Field(..., gt=0, description="Presupuesto al término (> 0)")
    snapshot: SnapshotInput

    @model_validator(mode="after")
    def _ev(self):
        _ev_en_presupuesto(self.bac, self.snapshot)
        return self


class PortfolioRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    projects: list[ProjectInput] = Field(..., min_length=1, max_length=200)


class ProjectSeriesRequest(BaseModel):
    """Serie histórica de una sola obra — usada por los endpoints de ML."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    project: ProjectInput
    n_ahead: int = Field(default=3, ge=0, le=120, description="Períodos a proyectar (forecast)")
    kpi: str = Field(default="cpi", description="cpi | spi | qpi | ppi — para anomalías")
    anomaly_threshold: float = Field(default=2.0, gt=0, le=10, description="Umbral de z-score. Con n períodos |z| no puede pasar de (n − 1)/√n: para 2,0 hacen falta 6")
