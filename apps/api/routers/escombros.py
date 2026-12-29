"""
══════════════════════════════════════════════════════════════
ESCOMBROS ROUTER — escombro por edificación y localización de
plantas de trituración: convencional contra mina urbana y meta de
la Res. 1257 (#391, rama escombros #388). Montado bajo /escombros.
Mismo patrón que routers/priorizacion.py: paquete propio en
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
_motor_init = ROOT / "packages" / "motor-escombros" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location(
    "motor_escombros", _motor_init, submodule_search_locations=[str(_motor_init.parent)]
)
motor_escombros = _ilu.module_from_spec(_spec)
sys.modules["motor_escombros"] = motor_escombros
_spec.loader.exec_module(motor_escombros)

router = APIRouter(prefix="/escombros", tags=["Escombros"])


@router.get("/salud", response_model=motor_escombros.SaludEscombros)
def salud():
    return {
        "estado": "ok",
        "motor": "Escombros y plantas de trituración",
        "metodo": "Programación entera mixta: localización de plantas con capacidad y flujos a planta o escombrera",
        "fase": "E2 (#391): coeficientes y costos declarados por el usuario; validación con Cali en E3 (#392)",
    }


@router.post("/estrategia", response_model=motor_escombros.EscombrosResponse,
             summary="Costo convencional contra mina urbana del escombro de un conjunto de edificaciones")
@limiter.limit("20/minute")
def endpoint_escombros(
    request: Request,
    req: motor_escombros.EscombrosRequest,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        resultado = motor_escombros.calcular_escombros(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    resultado["aviso_responsabilidad"] = AVISO_RESPONSABILIDAD_PROFESIONAL
    return resultado
