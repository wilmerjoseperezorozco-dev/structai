"""APU: parejas críticas, la cantidad del plano frente a la que se paga (#528). Montado bajo /apu."""
# Sin "from __future__ import annotations" a propósito: rompe la resolución de tipos de @limiter.limit() de slowapi.

import importlib.util as _ilu
import sys
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request

from auth import AuthenticatedUser, get_current_user
from rate_limit import limiter

if "motor_apu" not in sys.modules:                       # main.py ya lo carga; suelto, en las pruebas del router
    _init = Path(__file__).resolve().parents[3] / "packages" / "motor-apu" / "src" / "__init__.py"
    _spec = _ilu.spec_from_file_location("motor_apu", _init, submodule_search_locations=[str(_init.parent)])
    _motor = _ilu.module_from_spec(_spec)
    sys.modules["motor_apu"] = _motor
    _spec.loader.exec_module(_motor)
from motor_apu import parejas_criticas as _pc  # noqa: E402

router = APIRouter(prefix="/apu", tags=["APU"])


@router.post("/parejas-criticas", response_model=_pc.ResultadoParejasCriticas,
             summary="Geometría frente a cobro: formaleta, excavación, acero, concreto, mano de obra y materiales compuestos")
@limiter.limit("30/minute")
def endpoint_parejas_criticas(request: Request, req: _pc.SolicitudParejasCriticas, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return _pc.parejas_criticas(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
