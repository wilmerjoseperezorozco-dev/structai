"""Motor-Gerencia: esquemas de SALIDA declarados (#356).

Copian campo por campo lo que hoy devuelven las funciones de __init__.py, evm.py y ml_engine.py. No cambian ningún
valor: apps/api/tests/test_router_gerencia_salida.py compara la salida cruda del motor con la respuesta tipada del
endpoint, y deben ser idénticas (un response_model descarta en silencio los campos que no declara).

Si una función del motor agrega un campo, hay que agregarlo aquí; la prueba lo detecta.
"""
from __future__ import annotations

import sys
from pathlib import Path
from datetime import date
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402


class SaludGerencia(BaseModel):
    estado: str
    motor: str
    base: str


class MetaKPI(BaseModel):
    """Una entrada de KPI_META: rangos [mín, máx] de cada clasificación."""
    name: str
    formula: str
    unit: str
    good: List[float]
    alert: List[float]
    critical: List[float]
    higher_better: bool


# ── EVM ────────────────────────────────────────────────────────────────────

class SnapshotKPIResponse(BaseModel):
    period: str
    pv: float
    ev: float
    ac: float
    cpi: Optional[float]
    spi: Optional[float]
    qpi: float
    ppi: Optional[float]
    sv: float
    cv: float
    tcpi: Optional[float]
    eac: Optional[float]
    percent_complete: float
    quality_pct: float
    incidents: int
    clasificacion: Dict[str, str]
    score_compuesto: Optional[float]
    resultados: Dict[str, ResultadoMotor]


class FilaPortafolio(BaseModel):
    id: str
    name: str
    type: str
    icon: str
    cpi: Optional[float]
    spi: Optional[float]
    qpi: float
    ppi: Optional[float]
    ppi_motivo: Optional[str] = None
    sv: float
    cv: float
    tcpi: Optional[float]
    eac: Optional[float]
    percent_complete: float
    score: Optional[float]
    status: str
    rank_cpi: Optional[int]
    rank_spi: Optional[int]
    rank_qpi: Optional[int]
    rank_ppi: Optional[int]
    rank_score: Optional[int]


class ResumenPortafolio(BaseModel):
    """Vacío ({}) cuando ninguna obra trae snapshots: por eso todos los campos son opcionales y el endpoint usa
    response_model_exclude_unset."""
    n_projects: Optional[int] = None
    avg_cpi: Optional[float] = None
    avg_spi: Optional[float] = None
    avg_qpi: Optional[float] = None
    avg_ppi: Optional[float] = None
    avg_score: Optional[float] = None
    n_sin_ppi: Optional[int] = None
    motivos_sin_ppi: Optional[Dict[str, str]] = None
    best_cpi: Optional[str] = None
    worst_cpi: Optional[str] = None
    best_spi: Optional[str] = None
    worst_spi: Optional[str] = None
    total_bac: Optional[float] = None
    total_eac: Optional[float] = None
    n_sin_eac: Optional[int] = None
    total_cv: Optional[float] = None
    total_sv: Optional[float] = None


class AlertaPortafolio(BaseModel):
    level: str
    project: str
    message: str


class PortafolioResponse(BaseModel):
    rows: List[FilaPortafolio]
    portfolio: ResumenPortafolio
    alerts: List[AlertaPortafolio]


# ── ML sobre la serie de una obra ──────────────────────────────────────────

class RiesgoResponse(BaseModel):
    score: Optional[float] = Field(description="None si no hay base para calcularlo")
    level: str
    factors: List[str]


class ForecastResponse(BaseModel):
    """KPIs proyectados por regresión lineal (nunca menores que 0; el QPI, no mayor que 1) y su R². None: el índice no está
    definido en algún período, o la serie es constante y el R² no existe."""
    cpi: Optional[List[float]] = None
    cpi_r2: Optional[float] = None
    spi: Optional[List[float]] = None
    spi_r2: Optional[float] = None
    qpi: List[float]
    qpi_r2: Optional[float] = None
    ppi: Optional[List[float]] = None
    ppi_r2: Optional[float] = None


class FechaTerminoResponse(BaseModel):
    planned_duration: int
    revised_duration: Optional[float] = Field(..., description="null si no hay ritmo de avance (SPI = 0 o sin definir)")
    months_elapsed: int
    months_remaining_revised: Optional[float]
    delay_months: Optional[float]
    indice_spi_pct: Optional[float] = Field(..., description="min(100, SPI·100): heurística, NO probabilidad calibrada (#706)")
    nota_indice_spi: str
    spi_definido: bool


class AnomaliasResponse(BaseModel):
    kpi: str
    indices_anomalos: List[int]
    periodos_anomalos: List[str]
    evaluable: bool = Field(..., description="False si con tan pocos períodos el umbral es inalcanzable (#889)")
    nota: Optional[str] = None
    valores: List[float]


class CorrelacionResponse(BaseModel):
    """Matriz de Pearson: cada KPI contra cpi, spi, qpi y ppi. null = no estimable (serie constante o menos de 3 pares)."""
    cpi: Dict[str, Optional[float]]
    spi: Dict[str, Optional[float]]
    qpi: Dict[str, Optional[float]]
    ppi: Dict[str, Optional[float]]


# ── Programación de obra CPM/PDM y calendario (#446) ────────────────────────

class _ValorProg(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class ActividadProgramada(_ValorProg):
    id: str
    nombre: str
    duracion_dias: int
    inicio_temprano: int = Field(description="Días laborables desde el inicio del proyecto (0 = primer día)")
    fin_temprano: int
    inicio_tardio: int
    fin_tardio: int
    holgura_total: int
    holgura_libre: int
    critica: bool
    fecha_inicio_temprano: Optional[date] = None
    fecha_fin_temprano: Optional[date] = Field(None, description="Último día laborable de trabajo; en un hito, el día que cierra")
    fecha_inicio_tardio: Optional[date] = None
    fecha_fin_tardio: Optional[date] = None


class ValorProgramacion(_ValorProg):
    duracion_proyecto_dias: int
    fecha_fin_proyecto: Optional[date] = Field(None, description="Último día laborable; nunca antes de un hito terminal")
    actividades: List[ActividadProgramada] = Field(description="En orden topológico")
    rutas_criticas: List[List[str]]
    rutas_truncadas: bool
    festivos_en_el_periodo: List[date]


class ResultadoProgramacion(ResultadoMotor):
    valor: ValorProgramacion


class Festivo(_ValorProg):
    fecha: date
    nombre: str


class FestivosColombia(_ValorProg):
    anio: int
    festivos: List[Festivo]
    fuente: str
