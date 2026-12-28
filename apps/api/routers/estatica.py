"""
══════════════════════════════════════════════════════════════
ESTÁTICA ROUTER — primer eslabón de la secuencia de mecánica (#1238, épica #1237):
equilibrio de cuerpos rígidos planos unidos por rótulas, determinación y estabilidad,
reacciones, diagramas N/V/M por secciones, armaduras planas (nudos y secciones) y espaciales,
cables (catenaria desnivelada incluida), secciones compuestas, cuerpo rígido 3D y fricción seca (cuñas). Cada respuesta
trae su chequeo independiente de equilibrio (#1245) y los pasos para el modo paso a paso.
Montado bajo /estatica. Mismo patrón que routers/existentes.py.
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
_motor_init = ROOT / "packages" / "motor-estatica" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location(
    "motor_estatica", _motor_init, submodule_search_locations=[str(_motor_init.parent)]
)
motor_estatica = _ilu.module_from_spec(_spec)
sys.modules["motor_estatica"] = motor_estatica
_spec.loader.exec_module(motor_estatica)

router = APIRouter(prefix="/estatica", tags=["Estática"])


@router.post("/cuerpos-rigidos", response_model=motor_estatica.ResultadoCuerpos,
             summary="Reacciones, determinación (isostática, hiperestática, inestable) y diagramas N/V/M de cuerpos "
                     "rígidos planos unidos por rótulas")
@limiter.limit("30/minute")
def endpoint_cuerpos(
    request: Request,
    req: motor_estatica.SolicitudCuerpos,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_estatica.cuerpos_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/armadura", response_model=motor_estatica.ResultadoArmadura,
             summary="Fuerzas en las barras y reacciones de una armadura plana por el método de los nudos")
@limiter.limit("30/minute")
def endpoint_armadura(
    request: Request,
    req: motor_estatica.SolicitudArmadura,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_estatica.armadura_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/armadura-espacial", response_model=motor_estatica.ResultadoArmadura3D,
             summary="Armadura espacial por el método de los nudos: determinación 3j, reacciones, fuerzas y barras nulas")
@limiter.limit("30/minute")
def endpoint_armadura_espacial(
    request: Request,
    req: motor_estatica.SolicitudArmadura3D,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_estatica.armadura3d_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/cable", response_model=motor_estatica.ResultadoCable,
             summary="Cables con cargas concentradas, carga uniforme horizontal (parábola) o peso propio (catenaria): tensión horizontal, tensiones máximas, geometría y longitud")
@limiter.limit("30/minute")
def endpoint_cable(
    request: Request,
    req: motor_estatica.SolicitudCable,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_estatica.cable_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/seccion", response_model=motor_estatica.ResultadoSeccion,
             summary="Centroide, inercias centroidales, ejes principales, radios de giro y módulos de una sección compuesta")
@limiter.limit("30/minute")
def endpoint_seccion(
    request: Request,
    req: motor_estatica.SolicitudSeccion,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_estatica.seccion_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/cuerpo-3d", response_model=motor_estatica.ResultadoCuerpo3D,
             summary="Reacciones y determinación de un cuerpo rígido en el espacio (6 ecuaciones de equilibrio)")
@limiter.limit("30/minute")
def endpoint_cuerpo_3d(
    request: Request,
    req: motor_estatica.SolicitudCuerpo3D,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_estatica.cuerpo3d_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/friccion", response_model=motor_estatica.ResultadoFriccion,
             summary="Fricción seca: bloque que desliza o vuelca sobre un plano, y banda sobre tambor")
@limiter.limit("30/minute")
def endpoint_friccion(
    request: Request,
    req: motor_estatica.SolicitudFriccion,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_estatica.friccion_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
