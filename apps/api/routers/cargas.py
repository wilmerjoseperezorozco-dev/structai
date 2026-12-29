"""
CARGAS ROUTER (#444): avalúo de cargas muertas y vivas por m² según NSR-10 B.3 y B.4, con salida totalmente tipada.
Un dato ausente, fuera de tabla o incoherente con la norma responde 422 con la norma citada (regla 1 de
docs/REGLAS_MOTORES_DE_CALCULO.md).
"""
# Sin "from __future__ import annotations" a propósito: ver la nota de routers/vias.py (slowapi + FastAPI).

import sys
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request

from auth import AuthenticatedUser, get_current_user
from rate_limit import limiter

ROOT = Path(__file__).resolve().parents[3]

import importlib.util as _ilu
_init = ROOT / "packages" / "motor-cargas" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location("motor_cargas", _init, submodule_search_locations=[str(_init.parent)])
motor_cargas = _ilu.module_from_spec(_spec)
sys.modules["motor_cargas"] = motor_cargas
_spec.loader.exec_module(motor_cargas)

import motor_cargas.schemas_salida as sal  # noqa: E402
from motor_cargas.solicitudes import SolicitudAvaluo  # noqa: E402

router = APIRouter(prefix="/cargas", tags=["Cargas"])
LIMITE = "20/minute"


@router.get("/salud", response_model=sal.SaludCargas)
def salud():
    return {"estado": "ok", "motor": "Avalúo de cargas (NSR-10 B.3 y B.4)",
            "capitulos": ["B.3 cargas muertas (tablas B.3.2-1, B.3.4.1, B.3.4.2, B.3.4.3-1)",
                          "B.4 cargas vivas (tablas B.4.2.1-1 y -2, reducción B.4.5)", "B.2.4 combinaciones por m²"],
            "no_expuesto": ["impacto (B.4.4)", "carga parcial (B.4.3)", "barandas (B.4.2.2)", "puentes grúa (B.4.6)",
                            "granizo, empozamiento, viento y sismo (otros capítulos)"]}


@router.get("/tablas", response_model=sal.CatalogoCargas, summary="Claves y valores de las tablas de cargas")
def tablas():
    return motor_cargas.catalogo()


@router.post("/avaluo", response_model=sal.ResultadoAvaluo, response_model_exclude_unset=True,
             summary="Avalúo de carga muerta y viva por m² de entrepiso o cubierta")
@limiter.limit(LIMITE)
def endpoint_avaluo(request: Request, req: SolicitudAvaluo, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_cargas.avaluo(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
