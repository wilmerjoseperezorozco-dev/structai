"""
══════════════════════════════════════════════════════════════
GEOMETRÍA ROUTER — ángulos, triángulos, semejanza y componentes sobre un plano inclinado
(#1282, fases G0 y G1). Cada resultado se calcula por dos métodos distintos y la respuesta trae
la diferencia entre ellos; si el problema está mal condicionado, el motor se abstiene.
Montado bajo /geometria. Mismo patrón que routers/estatica.py.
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
_motor_init = ROOT / "packages" / "motor-geometria" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location(
    "motor_geometria", _motor_init, submodule_search_locations=[str(_motor_init.parent)]
)
motor_geometria = _ilu.module_from_spec(_spec)
sys.modules["motor_geometria"] = motor_geometria
_spec.loader.exec_module(motor_geometria)

router = APIRouter(prefix="/geometria", tags=["Geometría"])


@router.post("/angulo", response_model=motor_geometria.ResultadoAngulo,
             summary="Convierte un ángulo entre grados decimales, grados-minutos-segundos, radianes, gon, azimut y rumbo")
@limiter.limit("30/minute")
def endpoint_angulo(
    request: Request,
    req: motor_geometria.SolicitudAngulo,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_geometria.angulo_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/triangulo", response_model=motor_geometria.ResultadoTriangulo,
             summary="Resuelve un triángulo (LLL, LAL, ALA, AAL o LLA con 0, 1 o 2 soluciones) por dos métodos, con intervalo de medida")
@limiter.limit("30/minute")
def endpoint_triangulo(
    request: Request,
    req: motor_geometria.SolicitudTriangulo,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_geometria.triangulo_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/semejanza", response_model=motor_geometria.ResultadoSemejanza,
             summary="Lados de un triángulo semejante a otro conocido, con la razón de lados y de áreas")
@limiter.limit("30/minute")
def endpoint_semejanza(
    request: Request,
    req: motor_geometria.SolicitudSemejanza,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_geometria.semejanza_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/componentes", response_model=motor_geometria.ResultadoComponentes,
             summary="Componentes horizontal, vertical, normal y paralela de una fuerza o longitud sobre un plano inclinado")
@limiter.limit("30/minute")
def endpoint_componentes(
    request: Request,
    req: motor_geometria.SolicitudComponentes,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_geometria.componentes_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
