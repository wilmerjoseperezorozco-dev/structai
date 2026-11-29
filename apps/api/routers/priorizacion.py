"""
══════════════════════════════════════════════════════════════
PRIORIZACIÓN ROUTER — qué viviendas intervenir primero con un
presupuesto limitado (#378, épica #376). Montado bajo /priorizacion.
Mismo patrón que routers/vulnerabilidad_vivienda.py: paquete propio en
packages/, cargado vía importlib para evitar el nombre genérico "src".
══════════════════════════════════════════════════════════════
"""
# Sin "from __future__ import annotations" a propósito: rompe la resolución de
# tipos de @limiter.limit() de slowapi (ver routers/geopot.py).

import sys
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request

from auth import AuthenticatedUser, get_current_user
from rate_limit import limiter
from rag_multi_norma import AVISO_RESPONSABILIDAD_PROFESIONAL

ROOT = Path(__file__).resolve().parents[3]  # monorepo/

import importlib.util as _ilu
_motor_init = ROOT / "packages" / "motor-priorizacion" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location(
    "motor_priorizacion", _motor_init, submodule_search_locations=[str(_motor_init.parent)]
)
motor_priorizacion = _ilu.module_from_spec(_spec)
sys.modules["motor_priorizacion"] = motor_priorizacion
_spec.loader.exec_module(motor_priorizacion)

router = APIRouter(prefix="/priorizacion", tags=["Priorización de vivienda"])


@router.get("/salud", response_model=motor_priorizacion.SaludPriorizacion)
def salud():
    return {
        "estado": "ok",
        "motor": "Priorización de vivienda",
        "metodo": "Programación lineal entera (mochila con opciones excluyentes, presupuesto y equidad por zona)",
        "fase": "V1 (#378): el índice de riesgo lo declara el usuario; contraste con un caso publicado en V2 (#379)",
    }


@router.post("/vivienda", response_model=motor_priorizacion.PriorizacionResponse, summary="Qué viviendas intervenir primero y con qué intervención, dado un presupuesto")
@limiter.limit("20/minute")
def endpoint_priorizar(
    request: Request,
    req: motor_priorizacion.PriorizacionRequest,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        resultado = motor_priorizacion.priorizar(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    if "error" in resultado:
        raise HTTPException(status_code=422, detail=resultado["error"])
    resultado["aviso_responsabilidad"] = AVISO_RESPONSABILIDAD_PROFESIONAL
    return resultado
