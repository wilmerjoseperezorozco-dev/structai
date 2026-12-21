"""
══════════════════════════════════════════════════════════════
DINÁMICA ROUTER — dinámica estructural F1–F3 (#1241, épica #1237): sistema de 1 GDL en
vibración libre, carga armónica, cargas generales (impulso, escalón, rampa, pulso
rectangular y carga tabulada), integración Newmark / diferencia central y espectro de
respuesta desde un acelerograma comparado con NSR-10 A.2.6, edificio de cortante de varios
GDL y 1 GDL elastoplástico. Cada respuesta trae su verificación independiente
(integración Runge–Kutta 4 o sustitución en la ecuación de movimiento, #1245) y los
pasos para el modo paso a paso. Montado bajo /dinamica. Mismo patrón que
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
_motor_init = ROOT / "packages" / "motor-dinamica" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location(
    "motor_dinamica", _motor_init, submodule_search_locations=[str(_motor_init.parent)]
)
motor_dinamica = _ilu.module_from_spec(_spec)
sys.modules["motor_dinamica"] = motor_dinamica
_spec.loader.exec_module(motor_dinamica)

router = APIRouter(prefix="/dinamica", tags=["Dinámica"])


@router.post("/vibracion-libre", response_model=motor_dinamica.ResultadoVibracionLibre,
             summary="Vibración libre de 1 GDL (sin, sub, crítico y sobreamortiguado), decremento logarítmico")
@limiter.limit("30/minute")
def endpoint_vibracion_libre(
    request: Request,
    req: motor_dinamica.SolicitudVibracionLibre,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_dinamica.vibracion_libre_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/armonica", response_model=motor_dinamica.ResultadoArmonica,
             summary="Respuesta estacionaria a carga armónica o desbalance rotatorio: Rd, fase y transmisibilidad")
@limiter.limit("30/minute")
def endpoint_armonica(
    request: Request,
    req: motor_dinamica.SolicitudArmonica,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_dinamica.armonica_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/carga-general", response_model=motor_dinamica.ResultadoCargaGeneral,
             summary="Respuesta a impulso, escalón, rampa, pulso rectangular o carga tabulada (Duhamel exacta)")
@limiter.limit("30/minute")
def endpoint_carga_general(
    request: Request,
    req: motor_dinamica.SolicitudCargaGeneral,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_dinamica.carga_general_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/integracion", response_model=motor_dinamica.ResultadoIntegracion,
             summary="Integración paso a paso de 1 GDL: Newmark (aceleración promedio o lineal) o diferencia central, "
                     "con criterio de estabilidad")
@limiter.limit("30/minute")
def endpoint_integracion(
    request: Request,
    req: motor_dinamica.SolicitudIntegracion,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_dinamica.integracion_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/espectro", response_model=motor_dinamica.ResultadoEspectro,
             summary="Espectro de respuesta (Sd, PSv, PSa) desde un acelerograma declarado, comparado con NSR-10 A.2.6")
@limiter.limit("10/minute")
def endpoint_espectro(
    request: Request,
    req: motor_dinamica.SolicitudEspectro,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_dinamica.espectro_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/edificio-cortante", response_model=motor_dinamica.ResultadoEdificioCortante,
             summary="Edificio de cortante de varios GDL: modos, masas efectivas, respuesta espectral NSR-10 (SRSS y "
                     "CQC) y superposición modal en el tiempo")
@limiter.limit("10/minute")
def endpoint_edificio_cortante(
    request: Request,
    req: motor_dinamica.SolicitudEdificioCortante,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_dinamica.edificio_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/elastoplastico", response_model=motor_dinamica.ResultadoElastoplastico,
             summary="1 GDL elastoplástico bilineal ante un acelerograma: ductilidad demandada, R–μ–T y balance de energía")
@limiter.limit("10/minute")
def endpoint_elastoplastico(
    request: Request,
    req: motor_dinamica.SolicitudElastoplastico,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_dinamica.elastoplastico_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
