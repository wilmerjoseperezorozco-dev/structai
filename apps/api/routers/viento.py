"""
VIENTO ROUTER: presiones de componentes y revestimientos (muros, cubiertas a dos aguas y aleros) de edificios bajos según
NSR-10 B.6.5, Método 2, con contrato uniforme de salida (`ResultadoMotor`). Si un dato falta o está fuera de dominio,
responde 422 citando la norma (regla 1 de docs/REGLAS_MOTORES_DE_CALCULO.md).

Solo expone lo validado contra FEMA P-55 (packages/motor-viento/validacion/RESULTADOS_FEMA_P55.md, #292). No expone la
velocidad básica por municipio (sin validar, #320), ni el levantamiento de cubierta y los anclajes, ni las fuerzas por
nivel del sistema principal: ver packages/motor-viento/src/contrato_api.py.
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
_init = ROOT / "packages" / "motor-viento" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location("motor_viento", _init, submodule_search_locations=[str(_init.parent)])
motor_viento = _ilu.module_from_spec(_spec)
sys.modules["motor_viento"] = motor_viento
_spec.loader.exec_module(motor_viento)

from motor_viento.contrato_api import SolicitudPresiones, presiones_componentes  # noqa: E402

sys.path.insert(0, str(ROOT / "packages" / "contrato-motor"))
from contrato_motor import ResultadoMotor  # noqa: E402

router = APIRouter(prefix="/viento", tags=["Viento"])


class SaludViento(BaseModel):
    estado: str
    motor: str
    metodos: List[str]
    no_expuesto: List[str]


@router.get("/salud", response_model=SaludViento)
def salud():
    return {"estado": "ok", "motor": "Viento (NSR-10 B.6)",
            "metodos": ["qh por la ec. B.6.5-13 (Kz caso 1, Kd de edificios, I por grupo de uso)",
                        "GCp de muros y cubiertas a dos aguas de edificios bajos (Figs. B.6.5-8A a 8D)",
                        "presión neta p = qh·(GCp − (±GCpi)), validada contra FEMA P-55 Ej. 8.7"],
            "no_expuesto": ["velocidad básica por municipio (sin validar, #320)",
                            "levantamiento de cubierta y anclajes (un solo punto validado, #292)",
                            "fuerzas por nivel del sistema principal y factor de ráfaga"]}


@router.post("/presiones-componentes", response_model=Dict[str, ResultadoMotor],
             summary="Presiones de viento en componentes y revestimientos de edificios bajos (NSR-10 B.6.5)")
@limiter.limit("20/minute")
def endpoint_presiones(request: Request, req: SolicitudPresiones, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return presiones_componentes(req)
    except (ValueError, IndexError) as e:
        raise HTTPException(status_code=422, detail=str(e))
