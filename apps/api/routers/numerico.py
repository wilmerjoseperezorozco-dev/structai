"""
NUMÉRICO ROUTER — siete familias de modelos numéricos (MEF, MVF, MDF, DEM, MEC, sin malla y lattice Boltzmann):
tabla comparativa y un caso resuelto por familia con su error medido. Montado bajo /numerico.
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
_motor_init = ROOT / "packages" / "motor-numerico" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location(
    "motor_numerico", _motor_init, submodule_search_locations=[str(_motor_init.parent)]
)
motor_numerico = _ilu.module_from_spec(_spec)
sys.modules["motor_numerico"] = motor_numerico
_spec.loader.exec_module(motor_numerico)

router = APIRouter(prefix="/numerico", tags=["Modelos numéricos"])


@router.get("/familias", response_model=motor_numerico.CatalogoNumerico,
            summary="Tabla de las siete familias: para qué sirve cada una, cuándo no usarla y qué tiene ya StructAI")
@limiter.limit("30/minute")
def endpoint_familias(request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_numerico.CATALOGO


@router.post("/caso", response_model=motor_numerico.ResultadoModeloNumerico,
             summary="Resuelve un caso con la familia elegida y mide su error contra una solución independiente")
@limiter.limit("10/minute")
def endpoint_caso(request: Request, req: motor_numerico.SolicitudModeloNumerico, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_numerico.modelo_numerico(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
