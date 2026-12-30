"""
Civil DS Symbiont — EVM Engine
Cálculos de Earned Value Management + análisis avanzado de trazabilidad.
"""
from __future__ import annotations
from typing import Dict, List, Optional, Tuple
import math
import statistics


KPI_META = {
    "cpi": {
        "name": "Cost Performance Index",
        "formula": "EV / AC",
        "unit": "ratio",
        "good": (1.0, 99),
        "alert": (0.9, 0.999),
        "critical": (0, 0.899),
        "higher_better": True,
    },
    "spi": {
        "name": "Schedule Performance Index",
        "formula": "EV / PV",
        "unit": "ratio",
        "good": (1.0, 99),
        "alert": (0.9, 0.999),
        "critical": (0, 0.899),
        "higher_better": True,
    },
    "qpi": {
        "name": "Quality Performance Index",
        "formula": "Calidad% / 100",
        "unit": "ratio",
        "good": (1.0, 99),
        "alert": (0.9, 0.999),
        "critical": (0, 0.899),
        "higher_better": True,
    },
    "ppi": {
        "name": "Productivity Performance Index",
        "formula": "(EV/AC) × (RP/RR)",
        "unit": "ratio",
        "good": (1.0, 99),
        "alert": (0.85, 0.999),
        "critical": (0, 0.849),
        "higher_better": True,
    },
    "sv": {
        "name": "Schedule Variance",
        "formula": "EV − PV",
        "unit": "USD",
        "good": (0, 999_999_999),
        "alert": (-50_000, -1),
        "critical": (-999_999_999, -50_001),
        "higher_better": True,
    },
    "cv": {
        "name": "Cost Variance",
        "formula": "EV − AC",
        "unit": "USD",
        "good": (0, 999_999_999),
        "alert": (-50_000, -1),
        "critical": (-999_999_999, -50_001),
        "higher_better": True,
    },
    "tcpi": {
        "name": "To-Complete Performance Index",
        "formula": "(BAC−EV) / (BAC−AC)",
        "unit": "ratio",
        "good": (0, 1.05),
        "alert": (1.051, 1.10),
        "critical": (1.101, 99),
        "higher_better": False,
    },
}


def classify_kpi(kpi: str, value: Optional[float]) -> str:
    """Retorna '🟢', '🟡' o '🔴' según el valor del KPI; '⚪' si no está definido."""
    meta = KPI_META.get(kpi)
    if not meta or value is None or not math.isfinite(value):
        return "⚪"
    # Un solo corte entre bandas vecinas: con intervalos cerrados, un CPI de 0,9995 caía en el hueco y salía rojo (#773).
    if meta["higher_better"]:
        bien, alerta = value >= meta["good"][0], value >= meta["alert"][0]
    else:
        bien, alerta = value <= meta["good"][1], value <= meta["alert"][1]
    return "🟢" if bien else "🟡" if alerta else "🔴"


def composite_score(cpi: Optional[float], spi: Optional[float], qpi: float, ppi: Optional[float]) -> Optional[float]:
    """Score compuesto 0-100 para semáforo global. None si algún índice no está definido (#705, #773): no se rellena con otro valor
    ni se reparten sus pesos, para no presentar un score comparable que no lo es."""
    if cpi is None or spi is None or ppi is None:
        return None
    weights = {"cpi": 0.30, "spi": 0.25, "qpi": 0.25, "ppi": 0.20}
    values  = {"cpi": cpi, "spi": spi, "qpi": qpi, "ppi": ppi}
    score = sum(weights[k] * min(v, 1.2) / 1.2 * 100 for k, v in values.items())
    return round(score, 1)


def trend_direction(series: List[float]) -> str:
    """↗ Mejorando / ↘ Deteriorando / → Estable"""
    if len(series) < 3:
        return "→"
    recent = series[-3:]
    delta = recent[-1] - recent[0]
    if abs(delta) < 0.01:
        return "→ Estable"
    return "↗ Mejorando" if delta > 0 else "↘ Deteriorando"


def forecast_eac(bac: float, ev: float, ac: float, cpi: Optional[float],
                 method: str = "cpi", spi: Optional[float] = None) -> float:
    """
    Estima el costo final del proyecto (EAC), PMI Practice Standard for Earned Value Management:
      'cpi'       EAC = BAC / CPI               (el desempeño de costo sigue igual)
      'bac'       EAC = AC + (BAC − EV)         (el resto se ejecuta al presupuesto)
      'composite' EAC = AC + (BAC − EV)/(CPI·SPI) (costo y cronograma pesan en lo que falta)
    Un método desconocido o un índice nulo lanzan ValueError: no se asume ningún EAC por defecto.
    """
    if method == "cpi":
        if not cpi:
            raise ValueError("EAC por CPI indefinido: CPI = 0 (sin valor ganado o sin costo real).")
        return bac / cpi
    if method == "bac":
        return ac + (bac - ev)
    if method == "composite":
        if not cpi or not spi:
            raise ValueError("EAC compuesto indefinido: CPI o SPI = 0.")
        return ac + (bac - ev) / (cpi * spi)
    raise ValueError(f"Método de EAC '{method}' no reconocido: use cpi, bac o composite.")


def cross_project_summary(projects) -> Dict:
    """
    Análisis de trazabilidad cruzada: compara todos los proyectos
    en el último período y retorna rankings y alertas.
    """
    rows = []
    for p in projects:
        s = p.latest
        if not s:
            continue
        rows.append({
            "id": p.id,
            "name": p.name,
            "type": p.project_type,
            "icon": p.icon,
            "cpi": s.cpi,
            "spi": s.spi,
            "qpi": s.qpi,
            "ppi": s.ppi,
            "ppi_motivo": s.ppi_motivo,
            "sv":  s.sv,
            "cv":  s.cv,
            "tcpi": s.tcpi,
            "eac":  s.eac_o_none,
            "percent_complete": s.percent_complete,
            "score": composite_score(s.cpi, s.spi, s.qpi, s.ppi),
            "status": p.overall_status,
        })

    if not rows:
        return {}

    # Rankings: solo entre las obras con el KPI definido; las demás quedan sin puesto (None), no al final (#705).
    for kpi in ["cpi", "spi", "qpi", "ppi", "score"]:
        ranked = sorted((r for r in rows if r[kpi] is not None), key=lambda r: r[kpi], reverse=True)
        for row in rows:
            row[f"rank_{kpi}"] = None
        for rank, row in enumerate(ranked, 1):
            row[f"rank_{kpi}"] = rank

    # Aggregates (sobre los valores definidos; se informa cuántas obras quedaron fuera del PPI y del score)
    def avg(key):
        vals = [r[key] for r in rows if r[key] is not None]
        return round(statistics.mean(vals), 3) if vals else None
    def extremo(key, f):
        definidas = [r for r in rows if r[key] is not None]
        return f(definidas, key=lambda r: r[key])["id"] if definidas else None

    portfolio = {
        "n_projects": len(rows),
        "avg_cpi": avg("cpi"),
        "avg_spi": avg("spi"),
        "avg_qpi": avg("qpi"),
        "avg_ppi": avg("ppi"),
        "avg_score": avg("score"),
        "n_sin_ppi": sum(1 for r in rows if r["ppi"] is None),
        "motivos_sin_ppi": {r["id"]: r["ppi_motivo"] for r in rows if r["ppi"] is None},
        "best_cpi": extremo("cpi", max),
        "worst_cpi": extremo("cpi", min),
        "best_spi": extremo("spi", max),
        "worst_spi": extremo("spi", min),
        "total_bac": sum(p.latest.bac for p in projects if p.latest),
        # Con un EAC sin definir, la suma de los demás parecería el costo final de toda la cartera (#773).
        "total_eac": None if any(r["eac"] is None for r in rows) else sum(r["eac"] for r in rows),
        "n_sin_eac": sum(1 for r in rows if r["eac"] is None),
        "total_cv":  sum(r["cv"]  for r in rows),
        "total_sv":  sum(r["sv"]  for r in rows),
    }

    # Alertas automáticas
    alerts = []
    for r in rows:
        if r["cpi"] is not None and r["cpi"] < 0.9:
            alerts.append({
                "level": "🔴 CRÍTICO",
                "project": r["name"],
                "message": f"CPI = {r['cpi']:.2f} — Sobrecoste severo. EAC estimado: " + (f"${r['eac']:,.0f}" if r['eac'] is not None else "indefinido"),
            })
        if r["spi"] is not None and r["spi"] < 0.9:
            alerts.append({
                "level": "🔴 CRÍTICO",
                "project": r["name"],
                "message": f"SPI = {r['spi']:.2f} — Retraso severo en cronograma.",
            })
        if r["tcpi"] is not None and r["tcpi"] > 1.1:
            alerts.append({
                "level": "🟡 ALERTA",
                "project": r["name"],
                "message": f"TCPI = {r['tcpi']:.2f} — Meta de eficiencia difícilmente alcanzable.",
            })
        if r["qpi"] < 0.9:
            alerts.append({
                "level": "🟡 ALERTA",
                "project": r["name"],
                "message": f"QPI = {r['qpi']:.2f} — Calidad por debajo de estándar.",
            })

    return {"rows": rows, "portfolio": portfolio, "alerts": alerts}
