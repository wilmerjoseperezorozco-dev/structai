"""
══════════════════════════════════════════════════════════════
SUELOS ROUTER — mecánica de suelos F1 (#1243, épica #1237): relaciones de fase y
perfil 1D de esfuerzo total, presión de poros y esfuerzo efectivo. Cada respuesta
trae su verificación independiente (#1245). Montado bajo /suelos. Mismo patrón que
routers/estatica.py.
══════════════════════════════════════════════════════════════
"""
# Sin "from __future__ import annotations" a propósito: rompe la resolución de
# tipos de @limiter.limit() de slowapi (ver routers/geopot.py).

import sys
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request

from auth import AuthenticatedUser, get_current_user
from rate_limit import limiter

ROOT = Path(__file__).resolve().parents[3]  # monorepo/

import importlib.util as _ilu
_motor_init = ROOT / "packages" / "motor-suelos" / "src" / "motor_suelos" / "__init__.py"
_spec = _ilu.spec_from_file_location(
    "motor_suelos", _motor_init, submodule_search_locations=[str(_motor_init.parent)]
)
motor_suelos = _ilu.module_from_spec(_spec)
sys.modules["motor_suelos"] = motor_suelos
_spec.loader.exec_module(motor_suelos)

router = APIRouter(prefix="/suelos", tags=["Suelos"])


@router.post("/fases", response_model=motor_suelos.ResultadoFasesMotor,
             summary="Relaciones de fase (n, S, γd, γ, γsat, γ′) desde Gs, e y w, verificadas con el diagrama de fases")
@limiter.limit("30/minute")
def endpoint_fases(
    request: Request,
    req: motor_suelos.EntradaFases,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_suelos.fases_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/perfil", response_model=motor_suelos.ResultadoPerfilMotor,
             summary="Perfil 1D de σv, u y σ′ en estratos con nivel freático, condición hidrostática")
@limiter.limit("30/minute")
def endpoint_perfil(
    request: Request,
    req: motor_suelos.SolicitudPerfil,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_suelos.perfil_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/permeametro", response_model=motor_suelos.ResultadoPermeametroMotor,
             summary="Permeabilidad por permeámetro de carga constante o variable, verificada por Darcy o integración RK4")
@limiter.limit("30/minute")
def endpoint_permeametro(
    request: Request,
    req: motor_suelos.SolicitudPermeametro,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_suelos.permeametro_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/filtracion", response_model=motor_suelos.ResultadoFiltracionMotor,
             summary="Flujo vertical en estratos: k equivalentes, pérdidas, u y σ′ con filtración, sifonamiento")
@limiter.limit("30/minute")
def endpoint_filtracion(
    request: Request,
    req: motor_suelos.SolicitudFiltracion,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_suelos.filtracion_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/red-flujo", response_model=motor_suelos.ResultadoRedFlujoMotor,
             summary="Red de flujo 2D bajo tablestaca (Laplace): caudal, gradiente de salida, sifonamiento y levantamiento")
@limiter.limit("10/minute")
def endpoint_red_flujo(
    request: Request,
    req: motor_suelos.SolicitudRedFlujo,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_suelos.red_flujo_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/empuje-rankine", response_model=motor_suelos.ResultadoRankineMotor,
             summary="Empuje de Rankine activo, pasivo o en reposo por estratos, con agua, sobrecarga y grieta; verificado con Mohr-Coulomb")
@limiter.limit("30/minute")
def endpoint_rankine(
    request: Request,
    req: motor_suelos.SolicitudRankine,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_suelos.rankine_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/empuje-coulomb", response_model=motor_suelos.ResultadoCoulombMotor,
             summary="Empuje de Coulomb o Mononobe-Okabe con trasdós y relleno inclinados, verificado con la cuña de prueba")
@limiter.limit("30/minute")
def endpoint_coulomb(
    request: Request,
    req: motor_suelos.SolicitudCoulomb,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_suelos.coulomb_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/consolidacion", response_model=motor_suelos.ResultadoConsolidacionMotor,
             summary="Asentamiento por consolidación (e–log σ′), tiempo de Terzaghi verificado con Crank-Nicolson y secundaria")
@limiter.limit("30/minute")
def endpoint_consolidacion(
    request: Request,
    req: motor_suelos.SolicitudConsolidacion,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_suelos.consolidacion_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/trayectoria", response_model=motor_suelos.ResultadoTrayectoriaMotor,
             summary="Trayectoria de esfuerzos s′–t y p′–q de un triaxial drenado o no drenado (Skempton), con la falla en Mohr-Coulomb")
@limiter.limit("30/minute")
def endpoint_trayectoria(
    request: Request,
    req: motor_suelos.SolicitudTrayectoria,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_suelos.trayectoria_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/envolvente", response_model=motor_suelos.ResultadoEnvolventeMotor,
             summary="Envolvente de Mohr-Coulomb (c′, φ′) ajustada a varios ensayos de falla")
@limiter.limit("30/minute")
def endpoint_envolvente(
    request: Request,
    req: motor_suelos.SolicitudEnvolvente,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_suelos.envolvente_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
