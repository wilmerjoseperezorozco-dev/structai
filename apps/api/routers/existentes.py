"""
══════════════════════════════════════════════════════════════
EXISTENTES ROUTER — evaluación de edificaciones construidas antes
de la NSR-10 (Capítulo A.10, #549 F1): calidad y estado, R′,
resistencia efectiva e índices de sobreesfuerzo y flexibilidad.
Montado bajo /existentes. Mismo patrón que routers/escombros.py.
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
_motor_init = ROOT / "packages" / "motor-existentes" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location(
    "motor_existentes", _motor_init, submodule_search_locations=[str(_motor_init.parent)]
)
motor_existentes = _ilu.module_from_spec(_spec)
sys.modules["motor_existentes"] = motor_existentes
_spec.loader.exec_module(motor_existentes)

router = APIRouter(prefix="/existentes", tags=["Edificaciones existentes"])


@router.post("/evaluacion", response_model=motor_existentes.ResultadoEvaluacionExistente,
             summary="Índices de sobreesfuerzo y flexibilidad de una edificación existente (NSR-10 A.10.4 y A.10.9.2)")
@limiter.limit("30/minute")
def endpoint_evaluacion(
    request: Request,
    req: motor_existentes.SolicitudEvaluacionExistente,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_existentes.evaluacion_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
