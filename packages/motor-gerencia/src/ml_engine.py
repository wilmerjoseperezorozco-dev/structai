"""
Civil DS Symbiont — ML Predictive Engine
Modelos de predicción: EAC, fecha de término, riesgo, anomalías.
No requiere scikit-learn — usa regresión lineal y estadística pura.
"""
from __future__ import annotations
from typing import List, Dict, Tuple, Optional
import math
import statistics


# ── Regresión lineal simple ────────────────────────────────────────────────────

def linear_regression(x: List[float], y: List[float]) -> Tuple[float, float, float]:
    """
    Retorna (slope, intercept, r_squared).
    """
    n = len(x)
    if n < 2:
        return 0.0, y[0] if y else 0.0, 0.0
    sx  = sum(x)
    sy  = sum(y)
    sxx = sum(xi**2 for xi in x)
    sxy = sum(xi*yi for xi, yi in zip(x, y))
    denom = n*sxx - sx**2
    if denom == 0:
        return 0.0, sy/n, 0.0
    slope     = (n*sxy - sx*sy) / denom
    intercept = (sy - slope*sx) / n
    # R²
    y_mean = sy / n
    ss_tot = sum((yi - y_mean)**2 for yi in y)
    ss_res = sum((yi - (slope*xi + intercept))**2 for yi, xi in zip(y, x))
    r2 = 1 - ss_res/ss_tot if ss_tot else 1.0
    return slope, intercept, max(0.0, min(1.0, r2))


def predict_values(slope: float, intercept: float,
                   future_x: List[float]) -> List[float]:
    return [slope*x + intercept for x in future_x]


# ── Detección de anomalías (z-score) ──────────────────────────────────────────

def detect_anomalies(series: List[float], threshold: float = 2.0) -> List[int]:
    """Retorna índices donde el valor es anómalo (|z| > threshold)."""
    if len(series) < 3:
        return []
    mean = statistics.mean(series)
    std  = statistics.stdev(series)
    if std == 0:
        return []
    return [i for i, v in enumerate(series) if abs((v - mean) / std) > threshold]


NOTA_INDICE_SPI = ("indice_spi_pct = min(100, SPI·100): heurística del desempeño de cronograma, NO una probabilidad "
                   "de terminar a tiempo. No está calibrada contra obras terminadas ni considera la duración restante "
                   "ni la variabilidad del SPI.")

def z_maximo_posible(n: int) -> float:
    """Cota de |z| con media y desviación de la misma serie de n datos: (n − 1)/√n (#889)."""
    return (n - 1) / math.sqrt(n) if n >= 2 else 0.0


# ── Predicción de fecha de término ────────────────────────────────────────────

def predict_completion_date(
    snapshots,
    total_months: int,
) -> Dict:
    """
    Usa el SPI actual para estimar la duración total revisada y la fecha de término.

    #706: el antiguo `on_time_probability` (SPI × 100) NO es una probabilidad: no estima una distribución, el
    horizonte restante ni la incertidumbre, y no está calibrado contra obras terminadas. Se expone como
    `indice_spi_pct`, una heurística, con la nota que lo dice.
    """
    if not snapshots:
        return {}
    latest = snapshots[-1]
    n_done = len(snapshots)
    if not latest.spi > 0:
        # #706: con avance ganado 0 se suponía SPI = 1 y salía «índice 100 %, 0 meses de retraso». Sin avance no hay ritmo que
        # extrapolar; y sin valor planeado el SPI ni siquiera existe.
        planeado = latest.pv > 0
        return {
            "planned_duration": total_months, "revised_duration": None, "months_elapsed": n_done,
            "months_remaining_revised": None, "delay_months": None,
            "indice_spi_pct": 0.0 if planeado else None,
            "nota_indice_spi": ("Valor ganado 0 con valor planeado mayor que 0: no hay ritmo de avance con que estimar la fecha de término."
                                if planeado else "Valor planeado 0: el SPI no está definido y no se puede estimar la fecha de término."),
            "spi_definido": planeado,
        }
    spi = latest.spi

    # Duración revisada
    revised_duration = total_months / spi
    months_remaining = revised_duration - n_done
    delay_months = max(0.0, months_remaining - (total_months - n_done))

    return {
        "planned_duration": total_months,
        "revised_duration": round(revised_duration, 1),
        "months_elapsed": n_done,
        "months_remaining_revised": round(max(0.0, months_remaining), 1),
        "delay_months": round(delay_months, 1),
        "indice_spi_pct": round(min(100, max(0, spi * 100)), 1),
        "nota_indice_spi": NOTA_INDICE_SPI if months_remaining >= 0 else NOTA_INDICE_SPI + (
            f" Con este SPI la obra debió terminar en el mes {revised_duration:.1f} y ya van {n_done}: revise el valor planeado o la duración."),
        "spi_definido": True,
    }


# ── Modelo de riesgo compuesto ─────────────────────────────────────────────────

def risk_score(snapshots) -> Dict:
    """
    Score de riesgo 0-100 basado en tendencias de CPI, SPI, QPI y PPI.
    0 = sin riesgo, 100 = riesgo máximo.
    """
    if len(snapshots) < 3:
        return {"score": 50, "level": "🟡 Insuficientes datos", "factors": []}

    cpi_series = [s.cpi for s in snapshots]
    spi_series = [s.spi for s in snapshots]
    qpi_series = [s.qpi for s in snapshots]
    ppi_series = [s.ppi for s in snapshots]
    ppi_definido = all(v is not None for v in ppi_series)

    def penalty(series: List[float], threshold: float) -> float:
        """Penalización 0-25 basada en valores bajo umbral y tendencia."""
        current = series[-1]
        below_thresh = max(0, threshold - current) / threshold * 25
        # tendencia negativa
        slope, _, _ = linear_regression(list(range(len(series))), series)
        trend_pen = max(0, -slope * 50)
        return min(25, below_thresh + trend_pen)

    p_cpi = penalty(cpi_series, 1.0)
    p_spi = penalty(spi_series, 1.0)
    p_qpi = penalty(qpi_series, 0.95)
    # #705: con algún PPI no definido su componente se excluye y el resto se reescala a 0–100 (se informa abajo).
    if ppi_definido:
        p_ppi = penalty(ppi_series, 0.90)
        score = round(p_cpi + p_spi + p_qpi + p_ppi, 1)
    else:
        p_ppi = 0.0
        score = round((p_cpi + p_spi + p_qpi) * 100 / 75, 1)

    if score < 20:
        level = "🟢 Bajo riesgo"
    elif score < 45:
        level = "🟡 Riesgo moderado"
    else:
        level = "🔴 Alto riesgo"

    factors = []
    if p_cpi > 10:
        factors.append(f"Eficiencia de costo crítica (CPI={cpi_series[-1]:.2f})")
    if p_spi > 10:
        factors.append(f"Retraso de cronograma (SPI={spi_series[-1]:.2f})")
    if p_qpi > 8:
        factors.append(f"Calidad deficiente (QPI={qpi_series[-1]:.2f})")
    if p_ppi > 8:
        factors.append(f"Baja productividad (PPI={ppi_series[-1]:.2f})")
    if not ppi_definido:
        n = sum(1 for v in ppi_series if v is None)
        factors.append(f"PPI no definido en {n} de {len(ppi_series)} períodos: excluido del score "
                       "(CPI, SPI y QPI reescalados a 0–100)")

    return {"score": score, "level": level, "factors": factors}


# ── Forecast de KPIs (próximos 3 períodos) ────────────────────────────────────

def forecast_kpis(snapshots, n_ahead: int = 3) -> Dict[str, List[float]]:
    """
    Proyecta CPI, SPI, QPI, PPI para los próximos n_ahead períodos.
    """
    if len(snapshots) < 3:
        return {}

    forecasts = {}
    x = list(range(len(snapshots)))
    x_future = [len(snapshots) + i for i in range(n_ahead)]

    for kpi in ["cpi", "spi", "qpi", "ppi"]:
        series = [getattr(s, kpi) for s in snapshots]
        if any(v is None for v in series):                     # #705: no se proyecta una serie con huecos
            forecasts[kpi], forecasts[f"{kpi}_r2"] = None, None
            continue
        slope, intercept, r2 = linear_regression(x, series)
        preds = predict_values(slope, intercept, x_future)
        # Clamp to reasonable bounds
        # #886: el QPI es calidad / 100 y no pasa de 1; un piso de 0,5 mostraba mejor de lo previsto un deterioro fuerte
        preds = [round(max(0.0, min(1.0 if kpi == "qpi" else 1.5, p)), 3) for p in preds]
        forecasts[kpi] = preds
        forecasts[f"{kpi}_r2"] = round(r2, 3)

    return forecasts


# ── Análisis de correlación entre KPIs ────────────────────────────────────────

def pearson_correlation(x: List[float], y: List[float]) -> Optional[float]:
    """Coeficiente de correlación de Pearson; None si no es estimable (n < 2 o una serie constante), que no es «sin
    correlación» (#887)."""
    n = len(x)
    if n < 2:
        return None
    mx, my = statistics.mean(x), statistics.mean(y)
    num = sum((xi - mx)*(yi - my) for xi, yi in zip(x, y))
    dx  = math.sqrt(sum((xi - mx)**2 for xi in x))
    dy  = math.sqrt(sum((yi - my)**2 for yi in y))
    if dx <= 1e-12 * max(1.0, abs(mx)) or dy <= 1e-12 * max(1.0, abs(my)):       # constante salvo redondeo
        return None
    return round(num / (dx * dy), 3)


def kpi_correlation_matrix(snapshots) -> Dict[str, Dict[str, float]]:
    """Matriz de correlación entre CPI, SPI, QPI, PPI."""
    kpis = ["cpi", "spi", "qpi", "ppi"]
    series = {k: [getattr(s, k) for s in snapshots] for k in kpis}
    matrix = {}
    for k1 in kpis:
        matrix[k1] = {}
        for k2 in kpis:
            # #705: solo los períodos con ambos KPI definidos; con menos de 3, la correlación no se informa.
            pares = [(a, b) for a, b in zip(series[k1], series[k2]) if a is not None and b is not None]
            matrix[k1][k2] = (pearson_correlation([a for a, _ in pares], [b for _, b in pares])
                              if len(pares) >= 3 else None)
    return matrix
