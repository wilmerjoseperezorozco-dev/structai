"""
══════════════════════════════════════════════════════════════
RESISTENCIA ROUTER — segundo eslabón de la secuencia de mecánica (#1239, épica #1237):
carga axial con temperatura e hiperestáticos, torsión, flexión biaxial y cortante con sección
transformada, estados de esfuerzo y criterios de falla, recipientes de pared delgada y curva σ–ε.
Cada respuesta trae su chequeo independiente y los pasos para el modo paso a paso.
Montado bajo /resistencia. Mismo patrón que routers/existentes.py.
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
_motor_init = ROOT / "packages" / "motor-resistencia" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location(
    "motor_resistencia", _motor_init, submodule_search_locations=[str(_motor_init.parent)]
)
motor_resistencia = _ilu.module_from_spec(_spec)
sys.modules["motor_resistencia"] = motor_resistencia
_spec.loader.exec_module(motor_resistencia)

router = APIRouter(prefix="/resistencia", tags=["Resistencia de materiales"])


@router.post("/axial", response_model=motor_resistencia.ResultadoAxial,
             summary="Barras escalonadas con carga axial y temperatura, empotradas en uno o dos extremos (compatibilidad y holgura)")
@limiter.limit("30/minute")
def endpoint_axial(
    request: Request,
    req: motor_resistencia.SolicitudAxial,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_resistencia.axial_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/torsion", response_model=motor_resistencia.ResultadoTorsion,
             summary="Torsión de ejes circulares macizos o huecos y de secciones de pared delgada cerradas (Bredt) o abiertas")
@limiter.limit("30/minute")
def endpoint_torsion(
    request: Request,
    req: motor_resistencia.SolicitudTorsion,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_resistencia.torsion_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/flexion", response_model=motor_resistencia.ResultadoFlexionSeccion,
             summary="Esfuerzos por flexión biaxial y axial, cortante VQ/Ib y flujo de cortante en secciones de rectángulos, con sección transformada")
@limiter.limit("30/minute")
def endpoint_flexion(
    request: Request,
    req: motor_resistencia.SolicitudFlexionSeccion,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_resistencia.flexion_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/esfuerzos", response_model=motor_resistencia.ResultadoEsfuerzos,
             summary="Transformación de esfuerzos, círculo de Mohr, principales 3D y criterios de falla según el tipo de material")
@limiter.limit("30/minute")
def endpoint_esfuerzos(
    request: Request,
    req: motor_resistencia.SolicitudEsfuerzos,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_resistencia.esfuerzos_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/recipiente", response_model=motor_resistencia.ResultadoRecipiente,
             summary="Esfuerzos en recipientes cilíndricos y esféricos de pared delgada a presión interna")
@limiter.limit("30/minute")
def endpoint_recipiente(
    request: Request,
    req: motor_resistencia.SolicitudRecipiente,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_resistencia.recipiente_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/material", response_model=motor_resistencia.ResultadoMaterial,
             summary="Propiedades de una curva σ–ε de ensayo: E, fluencia al 0,2 %, fu, ductilidad, resiliencia y tenacidad")
@limiter.limit("30/minute")
def endpoint_material(
    request: Request,
    req: motor_resistencia.SolicitudMaterial,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_resistencia.material_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/combinada", response_model=motor_resistencia.ResultadoCombinada,
             summary="Carga combinada en un punto (axial, flexión biaxial, torsión y cortante): estado de esfuerzo y criterio de falla")
@limiter.limit("30/minute")
def endpoint_combinada(
    request: Request,
    req: motor_resistencia.SolicitudCombinada,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_resistencia.combinada_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/pandeo", response_model=motor_resistencia.ResultadoPandeo,
             summary="Pandeo de columnas: K por apoyos, esbeltez, Euler o Johnson, factor de seguridad y viga-columna")
@limiter.limit("30/minute")
def endpoint_pandeo(
    request: Request,
    req: motor_resistencia.SolicitudPandeo,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_resistencia.pandeo_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/eje", response_model=motor_resistencia.ResultadoEje,
             summary="Ejes circulares en torsión por tramos, empotrados en uno o dos extremos (hiperestáticos por compatibilidad)")
@limiter.limit("30/minute")
def endpoint_eje(
    request: Request,
    req: motor_resistencia.SolicitudEje,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_resistencia.eje_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
