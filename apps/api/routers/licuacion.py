"""
LICUACION ROUTER: evaluación simplificada por SPT con LPI de Iwasaki, con contrato uniforme de salida (`ResultadoMotor`)
y memoria de cálculo en valor["memoria_calculo"]. Método por defecto v2 (Boulanger e Idriss 2014 sobre CRR de NCEER, #330);
v1 (NCEER, Youd et al. 2001) con metodo="v1_nceer". Un dato ausente o fuera de dominio responde 422 con la norma
(regla 1 de docs/REGLAS_MOTORES_DE_CALCULO.md); sin nivel freático o sin perfil bajo él, 422 con "ABSTENCIÓN".
"""
# Sin "from __future__ import annotations" a propósito: ver la nota de routers/vias.py (slowapi + FastAPI).

import sys
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request

from auth import AuthenticatedUser, get_current_user
from rate_limit import limiter

ROOT = Path(__file__).resolve().parents[3]

import importlib.util as _ilu
_init = ROOT / "packages" / "motor-licuacion" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location("motor_licuacion", _init, submodule_search_locations=[str(_init.parent)])
motor_licuacion = _ilu.module_from_spec(_spec)
sys.modules["motor_licuacion"] = motor_licuacion
_spec.loader.exec_module(motor_licuacion)

from pydantic import ConfigDict, Field  # noqa: E402

from motor_licuacion.contrato_api import EstratoSPT as _EstratoSPT  # noqa: E402
from motor_licuacion.contrato_api import SolicitudLicuacionSPT as _SolicitudLicuacionSPT  # noqa: E402
from motor_licuacion.contrato_api import licuacion_spt_contrato  # noqa: E402


# El contrato del motor está fijado por su paquete de evidencia (docs/evidencia/motor-licuacion): los campos desconocidos se
# rechazan aquí (#1506), sin cambiar ese archivo.
class EstratoSPT(_EstratoSPT):
    model_config = ConfigDict(extra="forbid")


class SolicitudLicuacionSPT(_SolicitudLicuacionSPT):
    model_config = ConfigDict(extra="forbid")

    estratos: list[EstratoSPT] = Field(..., min_length=1, max_length=40)


router = APIRouter(prefix="/licuacion", tags=["Licuación"])


@router.get("/salud")
def salud():
    return {"estado": "ok", "motor": "Licuación", "metodos": ["SPT v2 Boulanger e Idriss (2014), por defecto", "SPT v1 NCEER (Youd et al. 2001)", "LPI de Iwasaki"]}


@router.post("/spt", summary="Licuación por SPT: CSR, CRR, FS por estrato y LPI")
@limiter.limit("20/minute")
def endpoint_spt(request: Request, req: SolicitudLicuacionSPT, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return licuacion_spt_contrato(req)
    except (ValueError, IndexError) as e:
        raise HTTPException(status_code=422, detail=str(e))
