"""
ACERO FORMADO EN FRÍO ROUTER (#81): perfiles C según NSR-10 F.4, con contrato uniforme de salida (`ResultadoMotor`).
Un dato ausente, fuera de dominio o incoherente con la norma responde 422 con la norma citada (regla 1 de
docs/REGLAS_MOTORES_DE_CALCULO.md).
"""
# Sin "from __future__ import annotations" a propósito: ver la nota de routers/vias.py (slowapi + FastAPI).

import sys
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request

from auth import AuthenticatedUser, get_current_user
from rate_limit import limiter

ROOT = Path(__file__).resolve().parents[3]

import importlib.util as _ilu
_init = ROOT / "packages" / "motor-acero-frio" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location("motor_acero_frio", _init, submodule_search_locations=[str(_init.parent)])
motor_acero_frio = _ilu.module_from_spec(_spec)
sys.modules["motor_acero_frio"] = motor_acero_frio
_spec.loader.exec_module(motor_acero_frio)

from motor_acero_frio.contrato_api import PerfilC, propiedades_perfil_c  # noqa: E402
from motor_acero_frio.solicitudes import (  # noqa: E402
    SolicitudArrugamiento,
    SolicitudCompresion,
    SolicitudFlexion,
    SolicitudFlexocompresion,
    SolicitudFlexotension,
    SolicitudTension,
    SolicitudViga,
)

import motor_acero_frio.schemas_salida as sal  # noqa: E402


router = APIRouter(prefix="/acero-frio", tags=["Acero formado en frío"])
LIMITE = "20/minute"


@router.get("/salud", response_model=sal.SaludAceroFrio)
def salud():
    return {"estado": "ok", "motor": "Acero formado en frío (NSR-10 F.4)",
            "estados_limite": ["propiedades", "flexion (seccion, lateral-torsional, distorsional)", "viga",
                               "compresion (global, local, distorsional)", "tension", "flexocompresion",
                               "flexotension", "arrugamiento"]}


@router.post("/perfil-c/propiedades", response_model=sal.ResultadoPropiedades, response_model_exclude_unset=True,
             summary="Propiedades brutas y sectoriales de una C")
@limiter.limit(LIMITE)
def endpoint_propiedades(request: Request, req: PerfilC, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return propiedades_perfil_c(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/perfil-c/flexion", response_model=sal.ResultadoFlexion, response_model_exclude_unset=True,
             summary="φbMn: sección, pandeo lateral-torsional y distorsional")
@limiter.limit(LIMITE)
def endpoint_flexion(request: Request, req: SolicitudFlexion, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return req.ejecutar()
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/perfil-c/viga", response_model=sal.ResultadoViga, response_model_exclude_unset=True,
             summary="Flexión, cortante e interacción (F.4.3.3-54)")
@limiter.limit(LIMITE)
def endpoint_viga(request: Request, req: SolicitudViga, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return req.ejecutar()
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/perfil-c/compresion", response_model=sal.ResultadoCompresion, response_model_exclude_unset=True,
             summary="φcPn: pandeo global, local y distorsional")
@limiter.limit(LIMITE)
def endpoint_compresion(request: Request, req: SolicitudCompresion, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return req.ejecutar()
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/perfil-c/tension", response_model=sal.ResultadoTension, response_model_exclude_unset=True,
             summary="φTn: fluencia y rotura en la sección neta")
@limiter.limit(LIMITE)
def endpoint_tension(request: Request, req: SolicitudTension, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return req.ejecutar()
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/perfil-c/flexocompresion", response_model=sal.ResultadoFlexocompresion,
             response_model_exclude_unset=True, summary="Carga axial a compresión y momento (F.4.3.5.2)")
@limiter.limit(LIMITE)
def endpoint_flexocompresion(request: Request, req: SolicitudFlexocompresion,
                             user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return req.ejecutar()
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/perfil-c/flexotension", response_model=sal.ResultadoFlexotension, response_model_exclude_unset=True,
             summary="Carga axial a tensión y momento (F.4.3.5.1)")
@limiter.limit(LIMITE)
def endpoint_flexotension(request: Request, req: SolicitudFlexotension,
                          user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return req.ejecutar()
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/perfil-c/arrugamiento", response_model=sal.ResultadoArrugamiento, response_model_exclude_unset=True,
             summary="Arrugamiento del alma (F.4.3.3-56) e interacción con flexión")
@limiter.limit(LIMITE)
def endpoint_arrugamiento(request: Request, req: SolicitudArrugamiento,
                          user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return req.ejecutar()
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
