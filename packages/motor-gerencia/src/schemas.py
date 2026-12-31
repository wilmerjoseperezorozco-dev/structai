"""
motor-gerencia — Schemas Pydantic de entrada.
Ciencia de datos gerencial: Earned Value Management (EVM) + ML predictivo
sobre series de avance de obra. Puerto de core/evm.py y core/ml_engine.py
de CivilDS_Symbiont (verificado byte a byte por CRC contra el ZIP fuente).
"""
from __future__ import annotations

import calendar
import re
from collections import Counter
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


def _ev_en_presupuesto(bac: float, *snapshots: "SnapshotInput") -> None:
    """El valor ganado y el planeado son fracciones del presupuesto: no lo superan (#773). Con EV = 3·BAC salía un costo final
    negativo."""
    for s in snapshots:
        if s.pv > bac * (1 + 1e-9):
            raise ValueError(f"Periodo {s.period}: PV = {s.pv:g} supera el BAC = {bac:g}. El valor planeado es acumulado y termina en el BAC.")
        if s.ev > bac * (1 + 1e-9):
            raise ValueError(f"Periodo {s.period}: EV = {s.ev:g} supera el BAC = {bac:g}. Si el alcance creció, actualice el BAC.")


_ISO = re.compile(r"\d{4}-(0[1-9]|1[0-2])(-(0[1-9]|[12]\d|3[01]))?")


def _en_orden(snapshots: list["SnapshotInput"]) -> None:
    """El último período de la lista es el que se reporta (#559): con fechas ISO se exige el orden; con otras etiquetas, que no se
    repitan."""
    etiquetas = [s.period.strip() for s in snapshots]
    repetidas = sorted({e for e, n in Counter(etiquetas).items() if n > 1})
    if repetidas:
        raise ValueError(f"Hay períodos repetidos: {', '.join(repetidas[:5])}. Cada período va una sola vez.")
    iso = [e for e in etiquetas if _ISO.fullmatch(e)]
    for e in iso:                                                  # 2026-02-31 no existe (#773)
        if len(e) == 10 and int(e[8:]) > calendar.monthrange(int(e[:4]) or 4, int(e[5:7]))[1]:
            raise ValueError(f"El período {e} no es una fecha del calendario.")
    if len(iso) == len(etiquetas) and len({len(e) for e in iso}) > 1:
        raise ValueError("Los períodos mezclan meses (2026-12) y días (2026-12-31): use el mismo formato en todos para poder ordenarlos.")
    if len(iso) == len(etiquetas) and etiquetas != sorted(etiquetas):
        raise ValueError("Los períodos no están en orden de fecha: póngalos del más antiguo al más reciente, porque el último es el que se reporta.")


def _acumulados(snapshots: list["SnapshotInput"]) -> None:
    """PV, EV y AC son acumulados: no bajan de un corte al siguiente (#773)."""
    for a, b in zip(snapshots, snapshots[1:]):
        for campo in ("pv", "ev", "ac"):
            antes, ahora = getattr(a, campo), getattr(b, campo)
            if ahora < antes * (1 - 1e-9):
                raise ValueError(f"Período {b.period}: {campo.upper()} baja de {antes:g} a {ahora:g} y es un valor acumulado. Si es una "
                                 "rectificación, corrija también los cortes anteriores; si escribió el valor del mes, súmelo al acumulado.")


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
    duration_months: int = Field(default=12, ge=1, le=1200, description="Duración planeada (meses)")
    snapshots: list[SnapshotInput] = Field(default_factory=list, max_length=1200)

    @model_validator(mode="after")
    def _ev(self):
        _ev_en_presupuesto(self.bac, *self.snapshots)
        _en_orden(self.snapshots)
        _acumulados(self.snapshots)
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

    @model_validator(mode="after")
    def _sin_repetidos(self):
        """Un proyecto dos veces suma dos veces su presupuesto y corre el orden de la cartera (#773)."""
        ids = [p.id for p in self.projects]
        rep = sorted({i for i in ids if ids.count(i) > 1})
        if rep:
            raise ValueError(f"Proyectos repetidos en la cartera: {', '.join(map(str, rep[:5]))}. Cada id va una sola vez")
        return self


class ProjectSeriesRequest(BaseModel):
    """Serie histórica de una sola obra — usada por los endpoints de ML."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    project: ProjectInput
    n_ahead: int = Field(default=3, ge=0, le=120, description="Períodos a proyectar (forecast)")
    kpi: str = Field(default="cpi", description="cpi | spi | qpi | ppi — para anomalías")
    anomaly_threshold: float = Field(default=2.0, gt=0, le=10, description="Umbral de z-score. Con n períodos |z| no puede pasar de (n − 1)/√n: para 2,0 hacen falta 6")
