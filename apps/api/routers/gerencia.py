"""
══════════════════════════════════════════════════════════════
GERENCIA ROUTER — Earned Value Management (EVM) + ML predictivo
Capa gerencial/ciencia de datos, complementaria de StructAI, montada bajo
el prefijo /gerencia. Mismo patrón que motor-apu/motor-aquai/motor-geopot/
motor-vias: paquete propio en packages/, cargado vía importlib para evitar
colisión con el nombre genérico "src".
══════════════════════════════════════════════════════════════
"""
# NOTA: sin "from __future__ import annotations" a proposito (igual que
# main.py) -- con PEP 563 activo, @limiter.limit() de slowapi rompe la
# resolucion de forward-refs de FastAPI para tipos no builtin (UploadFile,
# los *Request de motor_*). Reproducido en vivo el 2026-08-02 al agregar
# rate limiting a este router: analizar_nudo() (UploadFile) fallaba con
# FastAPIError en el import; los endpoints con tipos custom (motor_X.Y)
# "funcionaban" solo por coincidencia de que Python 3.10+ ya resuelve
# list/dict/X|None nativamente sin necesitar el future import de todos modos.

import sys
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Path as PathParam, Request

# apps/api ya está en sys.path para cuando este módulo se importa (main.py lo
# agrega antes de hacer `from routers.gerencia import router`).
from auth import AuthenticatedUser, get_current_user
from rate_limit import limiter

ROOT = Path(__file__).resolve().parents[3]  # monorepo/

import importlib.util as _ilu
_gerencia_init = ROOT / "packages" / "motor-gerencia" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location("motor_gerencia", _gerencia_init, submodule_search_locations=[str(_gerencia_init.parent)])
motor_gerencia = _ilu.module_from_spec(_spec)
sys.modules["motor_gerencia"] = motor_gerencia
_spec.loader.exec_module(motor_gerencia)

import importlib as _imp
sal = _imp.import_module("motor_gerencia.schemas_salida")  # esquemas de salida (#356)
from typing import Dict  # noqa: E402

router = APIRouter(prefix="/gerencia", tags=["Gerencia"])


@router.get("/salud", response_model=sal.SaludGerencia)
def salud():
    return {"estado": "ok", "motor": "Gerencia", "base": "EVM (PMBOK) + ML predictivo sobre series de avance"}


@router.get("/glosario", response_model=Dict[str, sal.MetaKPI], summary="Metadatos de los KPIs EVM (fórmula, unidad, rangos)")
@limiter.limit("60/minute")
def endpoint_glosario(request: Request):
    return motor_gerencia.KPI_META


# ── EVM ────────────────────────────────────────────────────────────────────

@router.post("/evm/snapshot", response_model=sal.SnapshotKPIResponse, summary="KPIs EVM (CPI/SPI/QPI/PPI/SV/CV/TCPI/EAC) de un único período")
@limiter.limit("30/minute")
def endpoint_snapshot(request: Request, req: motor_gerencia.SnapshotKPIRequest, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_gerencia.calcular_snapshot(req)


@router.post("/evm/portafolio", response_model=sal.PortafolioResponse, response_model_exclude_unset=True, summary="Trazabilidad cruzada multi-obra: rankings, agregados y alertas")
@limiter.limit("30/minute")
def endpoint_portafolio(request: Request, req: motor_gerencia.PortfolioRequest, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_gerencia.analizar_portafolio(req)


# ── ML predictivo ────────────────────────────────────────────────────────────

@router.post("/ml/riesgo", response_model=sal.RiesgoResponse, summary="Score de riesgo compuesto 0-100 basado en tendencias de CPI/SPI/QPI/PPI")
@limiter.limit("30/minute")
def endpoint_riesgo(request: Request, req: motor_gerencia.ProjectSeriesRequest, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_gerencia.calcular_riesgo(req)


@router.post("/ml/forecast", response_model=sal.ForecastResponse, summary="Proyección de KPIs para los próximos N períodos (regresión lineal)")
@limiter.limit("30/minute")
def endpoint_forecast(request: Request, req: motor_gerencia.ProjectSeriesRequest, user: AuthenticatedUser = Depends(get_current_user)):
    resultado = motor_gerencia.calcular_forecast_kpis(req)
    if not resultado:
        raise HTTPException(status_code=422, detail="Se requieren al menos 3 snapshots para proyectar")
    return resultado


@router.post("/ml/fecha-termino", response_model=sal.FechaTerminoResponse, summary="Estimación de fecha de término revisada según SPI actual")
@limiter.limit("30/minute")
def endpoint_fecha_termino(request: Request, req: motor_gerencia.ProjectSeriesRequest, user: AuthenticatedUser = Depends(get_current_user)):
    resultado = motor_gerencia.calcular_fecha_termino(req)
    if "error" in resultado:
        raise HTTPException(status_code=422, detail=resultado["error"])
    return resultado


@router.post("/ml/anomalias", response_model=sal.AnomaliasResponse, summary="Detección de anomalías (z-score) en la serie de un KPI")
@limiter.limit("30/minute")
def endpoint_anomalias(request: Request, req: motor_gerencia.ProjectSeriesRequest, user: AuthenticatedUser = Depends(get_current_user)):
    resultado = motor_gerencia.detectar_anomalias(req)
    if "error" in resultado:
        raise HTTPException(status_code=422, detail=resultado["error"])
    return resultado


@router.post("/ml/correlacion", response_model=sal.CorrelacionResponse, summary="Matriz de correlación de Pearson entre CPI/SPI/QPI/PPI")
@limiter.limit("30/minute")
def endpoint_correlacion(request: Request, req: motor_gerencia.ProjectSeriesRequest, user: AuthenticatedUser = Depends(get_current_user)):
    resultado = motor_gerencia.calcular_correlacion(req)
    if "error" in resultado:
        raise HTTPException(status_code=422, detail=resultado["error"])
    return resultado


# ── Programación de obra CPM/PDM y calendario (#446) ────────────────────────

@router.post("/programacion/cpm", response_model=sal.ResultadoProgramacion, summary="Programación de obra: ruta crítica CPM/PDM (FC, CC, FF, CF con desfases), holguras y fechas con festivos de Colombia")
@limiter.limit("30/minute")
def endpoint_programacion_cpm(request: Request, req: motor_gerencia.SolicitudProgramacion, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_gerencia.programar(req)
    except ValueError as e:  # ciclo en la red: 422 nombrando las actividades
        raise HTTPException(status_code=422, detail=str(e))


@router.get("/programacion/festivos/{anio}", response_model=sal.FestivosColombia, summary="Festivos de Colombia de un año (Ley 51 de 1983)")
@limiter.limit("60/minute")
def endpoint_festivos(request: Request, anio: int = PathParam(..., ge=1984, le=2100)):
    return motor_gerencia.festivos_respuesta(anio)


# ── Ingeniería económica (#1244) ───────────────────────────────────────────

@router.post("/economia/tasas", response_model=motor_gerencia.ResultadoTasasMotor,
             summary="Conversión de tasas (nominal, efectiva, anticipada) y factores de interés compuesto")
@limiter.limit("30/minute")
def endpoint_economia_tasas(request: Request, req: motor_gerencia.SolicitudTasas,
                          user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_gerencia.tasas_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/economia/alternativas", response_model=motor_gerencia.ResultadoAlternativasMotor,
             summary="VPN, CAUE, TIR, TIR modificada, beneficio/costo y recuperación, con vidas distintas")
@limiter.limit("30/minute")
def endpoint_economia_alternativas(request: Request, req: motor_gerencia.SolicitudAlternativas,
                          user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_gerencia.alternativas_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/economia/sensibilidad", response_model=motor_gerencia.ResultadoSensibilidadMotor,
             summary="Sensibilidad del VPN y punto de equilibrio por variable")
@limiter.limit("30/minute")
def endpoint_economia_sensibilidad(request: Request, req: motor_gerencia.SolicitudSensibilidad,
                          user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_gerencia.sensibilidad_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/economia/depreciacion", response_model=motor_gerencia.ResultadoDepreciacionMotor,
             summary="Depreciación en línea recta, saldo decreciente o unidades de producción")
@limiter.limit("30/minute")
def endpoint_economia_depreciacion(request: Request, req: motor_gerencia.SolicitudDepreciacion,
                          user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_gerencia.depreciacion_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


# ── Flujo de caja y recursos de obra (#1244 F2) ────────────────────────────

@router.post("/obra/flujo-caja", response_model=motor_gerencia.ResultadoFlujoObraMotor,
             summary="Flujo de caja de obra con anticipo, actas y retención, capital de trabajo, curva S y avance real")
@limiter.limit("20/minute")
def endpoint_obra_flujo_obra(request: Request, req: motor_gerencia.SolicitudFlujoObra,
                       user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_gerencia.flujo_obra_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/obra/recursos", response_model=motor_gerencia.ResultadoRecursosMotor,
             summary="Nivelación de recursos en las holguras o asignación con capacidad limitada")
@limiter.limit("20/minute")
def endpoint_obra_recursos(request: Request, req: motor_gerencia.SolicitudRecursos,
                       user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_gerencia.recursos_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
