"""
INCENDIOS ROUTER (#336): solo la hidráulica de la red de rociadores, con alcance tipado.

Decisión de Wilmer (2026-12-16): la hidráulica es física (Hazen-Williams, γ·Δz, Q = K·√P) con parámetros declarados por
el proyecto y sale por la API. La salida dice en `valor.alcance` (literales False) que NO incluye la verificación de
resistencia al fuego ni la de los Títulos J y K hasta cerrar las celdas pendientes de `tablas_j.VERIFICAR` (F0).
"""
# Sin "from __future__ import annotations" a propósito: ver la nota de routers/vias.py (slowapi + FastAPI).

import sys
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request

from auth import AuthenticatedUser, get_current_user
from rate_limit import limiter

ROOT = Path(__file__).resolve().parents[3]

import importlib.util as _ilu
_init = ROOT / "packages" / "motor-incendios" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location("motor_incendios", _init, submodule_search_locations=[str(_init.parent)])
motor_incendios = _ilu.module_from_spec(_spec)
sys.modules["motor_incendios"] = motor_incendios
_spec.loader.exec_module(motor_incendios)

from motor_incendios.contrato_api import (  # noqa: E402
    ResultadoHidraulica, SolicitudHidraulicaApi, hidraulica_contrato,
)

router = APIRouter(prefix="/incendios", tags=["Protección contra incendios"])


@router.post("/hidraulica", response_model=ResultadoHidraulica,
             summary="Hidráulica de una red de rociadores en árbol (solo hidráulica: sin resistencia al fuego ni Títulos J/K)")
@limiter.limit("10/minute")
def endpoint_hidraulica(request: Request, req: SolicitudHidraulicaApi, user: AuthenticatedUser = Depends(get_current_user)):
    """K, P_min, q_min, C, diámetros y longitudes equivalentes los declara el proyecto con su fuente: no hay valores por
    defecto. La respuesta trae `valor.alcance` con lo que no incluye."""
    try:
        return hidraulica_contrato(req)
    except (ValueError, RuntimeError) as e:
        raise HTTPException(status_code=422, detail=str(e))
