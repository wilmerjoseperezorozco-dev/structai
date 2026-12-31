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
    Retorna (slope, intercept, r_squared). Las sumas van centradas: con x grande (fechas en segundos, por ejemplo) restar nΣx² y (Σx)²
    perdía todas las cifras y la pendiente salía 0 (#446). Con x constante la pendiente no existe y se rechaza.
    """
    n = len(x)
    if n < 2:
        return 0.0, y[0] if y else 0.0, 0.0
    if min(x) == max(x):
        raise ValueError("la pendiente no se puede identificar: todos los valores de x son iguales")
    x_mean, y_mean = math.fsum(x) / n, math.fsum(y) / n
    dx, dy = [xi - x_mean for xi in x], [yi - y_mean for yi in y]
    slope     = math.fsum(a*b for a, b in zip(dx, dy)) / math.fsum(a*a for a in dx)
    intercept = y_mean - slope*x_mean
    # R²
    ss_tot = math.fsum(b*b for b in dy)
    ss_res = math.fsum((b - slope*a)**2 for a, b in zip(dx, dy))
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
    if not latest.spi:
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
    0 = sin riesgo, 100 = riesgo máximo. None si no hay base para calcularlo: antes salía 50 con pocos datos y 66,7 («alto»)
    en una obra sin iniciar, por tomar como cero los índices sin definir (#773).
    """
    if len(snapshots) < 3:
        return {"score": None, "level": "⚪ Insuficientes datos", "factors": [f"Hay {len(snapshots)} períodos y hacen falta 3."]}

    cpi_series = [s.cpi for s in snapshots]
    spi_series = [s.spi for s in snapshots]
    qpi_series = [s.qpi for s in snapshots]
    ppi_series = [s.ppi for s in snapshots]
    ppi_definido = all(v is not None for v in ppi_series)

    def penalty(series: List[Optional[float]], threshold: float) -> Optional[float]:
        """Penalización 0-25 por valor bajo umbral y tendencia. Los períodos sin definir no entran en la tendencia; si el
        último no está definido, la componente no se evalúa."""
        if series[-1] is None:
            return None
        below_thresh = max(0, threshold - series[-1]) / threshold * 25
        puntos = [(k, v) for k, v in enumerate(series) if v is not None]
        slope, _, _ = linear_regression([k for k, _ in puntos], [v for _, v in puntos])
        trend_pen = max(0, -slope * 50)
        return min(25, below_thresh + trend_pen)

    # #705 y #773: la componente sin definir se excluye y el resto se reescala a 0–100 (se informa abajo).
    partes = {"CPI": penalty(cpi_series, 1.0), "SPI": penalty(spi_series, 1.0), "QPI": penalty(qpi_series, 0.95),
              "PPI": penalty(ppi_series, 0.90) if ppi_definido else None}
    if partes["CPI"] is None and partes["SPI"] is None:
        return {"score": None, "level": "⚪ Sin base para evaluar",
                "factors": ["En el último período el costo real y el valor planeado son 0: CPI y SPI no están definidos."]}
    evaluadas = [p for p in partes.values() if p is not None]
    score = round(sum(evaluadas) * 4 / len(evaluadas), 1)
    p_cpi, p_spi, p_qpi, p_ppi = (p or 0.0 for p in partes.values())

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
    for nombre in ("CPI", "SPI"):
        if partes[nombre] is None:
            factors.append(f"{nombre} no definido en el último período: excluido del score (el resto se reescala a 0–100)")
    if not ppi_definido:
        n = sum(1 for v in ppi_series if v is None)
        factors.append(f"PPI no definido en {n} de {len(ppi_series)} períodos: excluido del score "
                       "(el resto se reescala a 0–100)")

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
        # #886: solo los límites que el índice tiene por definición: ninguno baja de 0 y el QPI (calidad / 100) no pasa de 1.
        # Antes un tope fijo de 1,5 aplanaba en silencio la proyección, con R² = 1.
        preds = [round(max(0.0, min(1.0, p) if kpi == "qpi" else p), 3) for p in preds]
        forecasts[kpi] = preds
        # una serie constante no tiene variación que explicar: su R² no está definido
        forecasts[f"{kpi}_r2"] = round(r2, 3) if max(series) - min(series) > 1e-12 * max(1.0, abs(series[0])) else None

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
