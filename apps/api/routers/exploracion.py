"""
EXPLORACIÓN ROUTER: pre-diseño del estudio geotécnico (NSR-10 H.3): categoría de la unidad de construcción, número y
profundidad mínima de sondeos, nivel freático esperado y alertas. Usa el contrato uniforme de salida (`ResultadoMotor`).
Si un dato falta o está fuera de dominio, responde 422 citando la norma (regla 1 de docs/REGLAS_MOTORES_DE_CALCULO.md).
El motor nunca recibe coordenadas: las métricas del lote llegan ya calculadas por /sitio.
"""
# Sin "from __future__ import annotations" a propósito: ver la nota de routers/vias.py (slowapi + FastAPI).

import sys
from pathlib import Path
from typing import Dict, List

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from auth import AuthenticatedUser, get_current_user
from rate_limit import limiter

ROOT = Path(__file__).resolve().parents[3]

import importlib.util as _ilu  # noqa: E402
_init = ROOT / "packages" / "motor-exploracion" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location("motor_exploracion", _init, submodule_search_locations=[str(_init.parent)])
motor_exploracion = _ilu.module_from_spec(_spec)
sys.modules["motor_exploracion"] = motor_exploracion
_spec.loader.exec_module(motor_exploracion)

from motor_exploracion.contrato_api import SolicitudExploracion, pre_disenar_exploracion  # noqa: E402

sys.path.insert(0, str(ROOT / "packages" / "contrato-motor"))
from contrato_motor import ResultadoMotor  # noqa: E402

router = APIRouter(prefix="/exploracion", tags=["Exploración geotécnica"])


class SaludMotor(BaseModel):
    estado: str
    motor: str
    metodos: List[str]


@router.get("/salud", response_model=SaludMotor)
def salud():
    return {"estado": "ok", "motor": "Exploración geotécnica",
            "metodos": ["categoría de la unidad de construcción (NSR-10 Tabla H.3.1-1)",
                        "número y profundidad mínima de sondeos (NSR-10 H.3.2)",
                        "nivel freático esperado y alertas de sitio"]}


@router.post("/pre-diseno", response_model=Dict[str, ResultadoMotor],
             summary="Pre-diseño del estudio geotécnico: categoría, sondeos y profundidad (NSR-10 H.3)")
@limiter.limit("20/minute")
def endpoint_pre_diseno(request: Request, req: SolicitudExploracion,
                        user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return pre_disenar_exploracion(req)
    except (ValueError, IndexError) as e:
        raise HTTPException(status_code=422, detail=str(e))
