"""
Civil DS Symbiont — modelos de dominio (Project/Snapshot).

El ZIP fuente (CivilDS_Symbiont) generaba estos datos con data/projects.py,
que no se pudo recuperar íntegro del origen. Las fórmulas de cada KPI
derivado sí están completas en evm.py (KPI_META) y se reimplementan aquí
como propiedades calculadas sobre los valores crudos (pv, ev, ac, ...)
que aporta el cliente — mismo resultado, sin datos de ejemplo simulados.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from .evm import forecast_eac


@dataclass
class Snapshot:
    period: str
    pv: float
    ev: float
    ac: float
    quality_pct: float
    resources_planned: float
    resources_actual: float
    incidents: int
    bac: float
    eac_method: str = "cpi"

    @property
    def cpi(self) -> Optional[float]:
        """None si AC = 0: sin costo no hay índice, y un 0 se leía como desempeño crítico (#773)."""
        return self.ev / self.ac if self.ac else None

    @property
    def spi(self) -> Optional[float]:
        """None si PV = 0: sin valor planeado no hay con qué comparar el avance (#773)."""
        return self.ev / self.pv if self.pv else None

    @property
    def qpi(self) -> float:
        return self.quality_pct / 100

    @property
    def ppi(self) -> Optional[float]:
        """PPI = CPI · (recursos planeados / recursos reales). #705: None si no está definido; nunca se sustituye un
        denominador nulo por 1 (eso reportaba desempeño "normal" sin base):
          - AC = 0: el CPI no está definido;
          - recursos reales = 0: la razón de productividad no está definida (con trabajo ganado es una inconsistencia
            del reporte; sin ejecución, aún no hay índice);
          - recursos planeados = 0: no hay línea base de recursos con qué comparar."""
        return None if self.ppi_motivo else (self.ev / self.ac) * (self.resources_planned / self.resources_actual)

    @property
    def ppi_motivo(self) -> Optional[str]:
        if not self.ac:
            return "PPI no definido: costo real AC = 0 (CPI indefinido)."
        if not self.resources_actual:
            return ("PPI no definido: recursos reales = 0 con valor ganado reportado; revise el reporte de recursos."
                    if self.ev else "PPI no definido: recursos reales = 0 (sin ejecución todavía).")
        if not self.resources_planned:
            return "PPI no definido: recursos planeados = 0 (sin línea base de recursos)."
        return None

    @property
    def sv(self) -> float:
        return self.ev - self.pv

    @property
    def cv(self) -> float:
        return self.ev - self.ac

    @property
    def tcpi(self) -> Optional[float]:
        """None si ya no queda presupuesto (BAC ≤ AC): el índice no existe y un 0 salía en verde (#773)."""
        denom = self.bac - self.ac
        return (self.bac - self.ev) / denom if denom > 0 else None

    @property
    def eac(self) -> float:
        return forecast_eac(self.bac, self.ev, self.ac, self.cpi, method=self.eac_method, spi=self.spi)

    @property
    def eac_o_none(self) -> Optional[float]:
        """EAC, o None si no está definido (p. ej. CPI = 0 al inicio de la obra)."""
        try:
            return self.eac
        except ValueError:
            return None

    @property
    def percent_complete(self) -> float:
        return round(self.ev / self.bac * 100, 2) if self.bac else 0.0

    def to_dict(self) -> dict:
        return {
            "period": self.period,
            "pv": self.pv, "ev": self.ev, "ac": self.ac,
            "cpi": (round(self.cpi, 4) if self.cpi is not None else None),
            "spi": (round(self.spi, 4) if self.spi is not None else None),
            "qpi": round(self.qpi, 4), "ppi": (round(self.ppi, 4) if self.ppi is not None else None),
            "sv": round(self.sv, 2), "cv": round(self.cv, 2), "tcpi": (round(self.tcpi, 4) if self.tcpi is not None else None),
            "eac": (round(self.eac_o_none, 2) if self.eac_o_none is not None else None), "percent_complete": self.percent_complete,
            "quality_pct": self.quality_pct, "incidents": self.incidents,
        }


@dataclass
class Project:
    id: str
    name: str
    project_type: str = ""
    icon: str = "🏗️"
    location: str = ""
    contractor: str = ""
    bac: float = 0.0
    scope_quantity: float = 0.0
    unit: str = ""
    duration_months: int = 12
    snapshots: List[Snapshot] = field(default_factory=list)

    @property
    def latest(self) -> Optional[Snapshot]:
        return self.snapshots[-1] if self.snapshots else None

    @property
    def overall_status(self) -> str:
        s = self.latest
        if not s:
            return "Sin datos"
        indices = [x for x in (s.cpi, s.spi) if x is not None]
        if any(x < 0.9 for x in indices):
            return "🔴 Crítico"
        if any(x < 1.0 for x in indices):
            return "🟡 Alerta"
        if len(indices) < 2:                                  # #773: «en control» exige haber medido costo y cronograma
            return "⚪ Sin índices definidos" if not indices else "⚪ Falta medir " + ("el costo" if s.cpi is None else "el cronograma")
        return "🟢 En control"
