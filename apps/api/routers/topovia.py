"""
TOPOVÍA ROUTER: topografía vial con contrato uniforme de salida (`ResultadoMotor`): poligonal cerrada (cierre y
compensación), volúmenes por áreas medias con diagrama de masas, y curva circular simple con su replanteo. Si un dato
falta o está fuera de dominio, responde 422 (regla 1 de docs/REGLAS_MOTORES_DE_CALCULO.md).

No expone el radio mínimo INVIAS ni el número estructural SN: ya los dan /vias/geometrico y /vias/pavimentos. Ver
packages/motor-topovia/src/contrato_api.py.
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
_init = ROOT / "packages" / "motor-topovia" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location("motor_topovia", _init, submodule_search_locations=[str(_init.parent)])
motor_topovia = _ilu.module_from_spec(_spec)
sys.modules["motor_topovia"] = motor_topovia
_spec.loader.exec_module(motor_topovia)

from motor_topovia.contrato_api import (  # noqa: E402
    SolicitudCurva, SolicitudPoligonal, SolicitudVolumenes, curva_circular, poligonal_cerrada, volumenes_masas,
)

sys.path.insert(0, str(ROOT / "packages" / "contrato-motor"))
from contrato_motor import ResultadoMotor  # noqa: E402

router = APIRouter(prefix="/topovia", tags=["TopoVía"])


class SaludTopovia(BaseModel):
    estado: str
    motor: str
    metodos: List[str]
    no_expuesto: List[str]


@router.get("/salud", response_model=SaludTopovia)
def salud():
    return {"estado": "ok", "motor": "TopoVía (topografía vial)",
            "metodos": ["poligonal cerrada: cierre angular y lineal, compensación Bowditch o Tránsito",
                        "volúmenes por áreas medias y diagrama de masas (Brückner)",
                        "curva circular simple: elementos y replanteo por deflexiones"],
            "no_expuesto": ["radio mínimo INVIAS (usar /vias/geometrico)",
                            "número estructural SN (usar /vias/pavimentos)"]}


def _llamar(funcion, req):
    try:
        return funcion(req)
    except (ValueError, IndexError) as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/poligonal-cerrada", response_model=Dict[str, ResultadoMotor],
             summary="Cierre y compensación de una poligonal cerrada (Bowditch o Tránsito)")
@limiter.limit("20/minute")
def endpoint_poligonal(request: Request, req: SolicitudPoligonal, user: AuthenticatedUser = Depends(get_current_user)):
    return _llamar(poligonal_cerrada, req)


@router.post("/volumenes", response_model=Dict[str, ResultadoMotor],
             summary="Volúmenes de corte y relleno por áreas medias y diagrama de masas")
@limiter.limit("20/minute")
def endpoint_volumenes(request: Request, req: SolicitudVolumenes, user: AuthenticatedUser = Depends(get_current_user)):
    return _llamar(volumenes_masas, req)


@router.post("/curva-circular", response_model=Dict[str, ResultadoMotor],
             summary="Elementos y replanteo por deflexiones de una curva circular simple")
@limiter.limit("20/minute")
def endpoint_curva(request: Request, req: SolicitudCurva, user: AuthenticatedUser = Depends(get_current_user)):
    return _llamar(curva_circular, req)
