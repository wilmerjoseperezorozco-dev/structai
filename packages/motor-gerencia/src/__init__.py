from .schemas import (
    SnapshotInput, ProjectInput, SnapshotKPIRequest, PortfolioRequest, ProjectSeriesRequest,
)
from .models import Snapshot, Project
from .evm import (
    KPI_META, classify_kpi, composite_score, trend_direction,
    forecast_eac, cross_project_summary,
)
from .ml_engine import (
    linear_regression, predict_values, detect_anomalies, z_maximo_posible,
    predict_completion_date, risk_score, forecast_kpis,
    pearson_correlation, kpi_correlation_matrix,
)


from .contrato_api import resultados_con_contrato  # noqa: E402
from .economia import (  # noqa: E402,F401  (#1244)
    ResultadoAlternativasMotor, ResultadoDepreciacionMotor, ResultadoSensibilidadMotor, ResultadoTasasMotor,
    SolicitudAlternativas, SolicitudDepreciacion, SolicitudSensibilidad, SolicitudTasas,
    alternativas_contrato, depreciacion_contrato, sensibilidad_contrato, tasas_contrato,
)
from .obra import (  # noqa: E402,F401  (#1244 F2)
    ResultadoFlujoObraMotor, ResultadoRecursosMotor, SolicitudFlujoObra, SolicitudRecursos,
    flujo_obra_contrato, recursos_contrato,
)
from .programacion import SolicitudProgramacion, programar, festivos_respuesta  # noqa: E402,F401  (#446)

def _snapshot_from_input(s: SnapshotInput, bac: float) -> Snapshot:
    return Snapshot(
        period=s.period, pv=s.pv, ev=s.ev, ac=s.ac,
        quality_pct=s.quality_pct, resources_planned=s.resources_planned,
        resources_actual=s.resources_actual, incidents=s.incidents,
        bac=bac, eac_method=s.eac_method,
    )


def _project_from_input(p: ProjectInput) -> Project:
    proj = Project(
        id=p.id, name=p.name, project_type=p.project_type, icon=p.icon,
        location=p.location, contractor=p.contractor, bac=p.bac,
        scope_quantity=p.scope_quantity, unit=p.unit, duration_months=p.duration_months,
    )
    proj.snapshots = [_snapshot_from_input(s, p.bac) for s in p.snapshots]
    return proj


def calcular_snapshot(req: SnapshotKPIRequest) -> dict:
    snap = _snapshot_from_input(req.snapshot, req.bac)
    data = snap.to_dict()
    data["clasificacion"] = {
        kpi: classify_kpi(kpi, getattr(snap, kpi))
        for kpi in ["cpi", "spi", "qpi", "ppi", "tcpi"]
    }
    data["score_compuesto"] = composite_score(snap.cpi, snap.spi, snap.qpi, snap.ppi)
    data["resultados"] = {k: v.model_dump() for k, v in resultados_con_contrato(snap).items()}
    return data


def analizar_portafolio(req: PortfolioRequest) -> dict:
    projects = [_project_from_input(p) for p in req.projects]
    resultado = cross_project_summary(projects)
    if not resultado:
        return {"rows": [], "portfolio": {}, "alerts": []}
    return resultado


def calcular_riesgo(req: ProjectSeriesRequest) -> dict:
    proj = _project_from_input(req.project)
    return risk_score(proj.snapshots)


def calcular_forecast_kpis(req: ProjectSeriesRequest) -> dict:
    proj = _project_from_input(req.project)
    return forecast_kpis(proj.snapshots, n_ahead=req.n_ahead)


def calcular_fecha_termino(req: ProjectSeriesRequest) -> dict:
    proj = _project_from_input(req.project)
    resultado = predict_completion_date(proj.snapshots, proj.duration_months)
    if not resultado:
        return {"error": "Se requiere al menos un snapshot"}
    return resultado


def detectar_anomalias(req: ProjectSeriesRequest) -> dict:
    proj = _project_from_input(req.project)
    if req.kpi not in ("cpi", "spi", "qpi", "ppi"):
        return {"error": f"KPI inválido: {req.kpi}"}
    series = [getattr(s, req.kpi) for s in proj.snapshots]
    faltan = [s for s, v in zip(proj.snapshots, series) if v is None]
    if faltan:                                                  # #705: no se buscan anomalías en una serie con huecos
        return {"error": f"{req.kpi.upper()} no definido en {len(faltan)} períodos: "
                         + "; ".join(f"{s.period}: " + (s.ppi_motivo if req.kpi == "ppi" else
                                                         "costo real AC = 0" if req.kpi == "cpi" else "valor planeado PV = 0") for s in faltan)}
    idx = detect_anomalies(series, threshold=req.anomaly_threshold)
    zmax = z_maximo_posible(len(series))
    evaluable = zmax > req.anomaly_threshold
    return {
        "evaluable": evaluable,
        "nota": None if evaluable else (
            f"Con {len(series)} períodos |z| no puede pasar de {zmax:.2f} y el umbral es {req.anomaly_threshold:g}: ningún valor "
            "se marcaría aunque fuera extremo. La lista vacía NO significa que no haya anomalías; agregue períodos."),
        "kpi": req.kpi,
        "indices_anomalos": idx,
        "periodos_anomalos": [proj.snapshots[i].period for i in idx],
        "valores": [round(v, 4) for v in series],
    }


def calcular_correlacion(req: ProjectSeriesRequest) -> dict:
    proj = _project_from_input(req.project)
    if len(proj.snapshots) < 3:
        return {"error": "Se requieren al menos 3 snapshots para correlación"}
    return kpi_correlation_matrix(proj.snapshots)


__all__ = [
    "SolicitudProgramacion", "programar", "festivos_respuesta",
    "SnapshotInput", "ProjectInput", "SnapshotKPIRequest", "PortfolioRequest", "ProjectSeriesRequest",
    "Snapshot", "Project", "KPI_META",
    "calcular_snapshot", "analizar_portafolio", "calcular_riesgo",
    "calcular_forecast_kpis", "calcular_fecha_termino", "detectar_anomalias", "calcular_correlacion",
]
