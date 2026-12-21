"""
ANÁLISIS ROUTER — pórtico plano por rigidez directa, con contrato uniforme de salida (`ResultadoMotor`).
Modelo inestable o datos inconsistentes responden 422 (regla 1 de docs/REGLAS_MOTORES_DE_CALCULO.md).
"""
# Sin "from __future__ import annotations" a propósito: ver la nota de routers/vias.py (slowapi + FastAPI).

import sys
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request

from auth import AuthenticatedUser, get_current_user
from rate_limit import limiter

ROOT = Path(__file__).resolve().parents[3]

import importlib.util as _ilu
_init = ROOT / "packages" / "motor-analisis" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location("motor_analisis", _init, submodule_search_locations=[str(_init.parent)])
motor_analisis = _ilu.module_from_spec(_spec)
sys.modules["motor_analisis"] = motor_analisis
_spec.loader.exec_module(motor_analisis)

from motor_analisis.contrato_api import ResultadoPortico, SolicitudPortico, resolver_portico_contrato  # noqa: E402
from motor_analisis.contrato_3d import (  # noqa: E402
    SolicitudEdificio3D, SolicitudEspectral3D, edificio_3d_espectral_contrato, edificio_3d_fhe_contrato)
from motor_analisis.schemas_salida_3d import ResultadoFHE3D, RespuestaEspectral3D  # noqa: E402
from motor_analisis.diafragma_r_piso import SolicitudRPiso, VerificacionRPiso, verificar_r_piso  # noqa: E402
from motor_analisis.contrato_clasicos import (  # noqa: E402
    ResultadoCross, ResultadoInfluencia, SolicitudCross, SolicitudInfluencia, cross_contrato, influencia_contrato)
from motor_analisis.contrato_energia import (  # noqa: E402
    ResultadoMetodoFuerzas, ResultadoTrabajoVirtual, SolicitudMetodoFuerzas, SolicitudTrabajoVirtual,
    metodo_fuerzas_contrato, trabajo_virtual_contrato)

router = APIRouter(prefix="/analisis", tags=["Análisis estructural"])


@router.get("/salud")
def salud():
    return {"estado": "ok", "motor": "Análisis de pórticos", "metodo": "rigidez directa 2D",
            "edificio_3d": "FHE con diafragmas rígidos, torsión accidental con Ax, derivas A.6 y P-Δ (A.6.2.3); "
                           "y espectral (A.5.4) con ajuste A.5.4.5",
            "indicadores": {"r_piso": "CANDIDATA: tamizaje del diafragma rígido en plantas regulares (#642); "
                                      "se abstiene en plantas irregulares (#644)"}}


@router.post("/portico", response_model=ResultadoPortico,
             summary="Pórtico plano por rigidez directa, con verificación de equilibrio global (ΣF = 0, ΣM = 0)")
@limiter.limit("20/minute")
def endpoint_portico(request: Request, req: SolicitudPortico, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return resolver_portico_contrato(req)
    except (ValueError, IndexError) as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/trabajo-virtual", response_model=ResultadoTrabajoVirtual,
             summary="Desplazamiento o giro de un nudo por trabajo virtual (carga unitaria), con temperatura y errores "
                     "de fabricación; verificado contra la rigidez directa y Castigliano")
@limiter.limit("20/minute")
def endpoint_trabajo_virtual(request: Request, req: SolicitudTrabajoVirtual,
                             user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return trabajo_virtual_contrato(req)
    except (ValueError, IndexError) as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/metodo-fuerzas", response_model=ResultadoMetodoFuerzas,
             summary="Método de las fuerzas (flexibilidad) con las redundantes declaradas, verificado contra la rigidez directa")
@limiter.limit("20/minute")
def endpoint_metodo_fuerzas(request: Request, req: SolicitudMetodoFuerzas,
                            user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return metodo_fuerzas_contrato(req)
    except (ValueError, IndexError) as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/cross", response_model=ResultadoCross,
             summary="Distribución de momentos de Cross y pendiente-deflexión en pórticos sin ladeo, verificados contra "
                     "la rigidez directa")
@limiter.limit("20/minute")
def endpoint_cross(request: Request, req: SolicitudCross, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return cross_contrato(req)
    except (ValueError, IndexError) as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/lineas-influencia", response_model=ResultadoInfluencia,
             summary="Líneas de influencia de reacciones, cortante y momento en vigas continuas, con carga móvil "
                     "declarada; verificadas por Müller-Breslau o equilibrio")
@limiter.limit("10/minute")
def endpoint_lineas_influencia(request: Request, req: SolicitudInfluencia,
                               user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return influencia_contrato(req)
    except (ValueError, IndexError) as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/r-piso", response_model=VerificacionRPiso,
             summary="Indicador R_piso: ¿el diafragma rígido equivocará en 5 % o más? (CANDIDATA, tamizaje)")
@limiter.limit("20/minute")
def endpoint_r_piso(request: Request, req: SolicitudRPiso, user: AuthenticatedUser = Depends(get_current_user)):
    """Tamizaje, no verificación: no reemplaza NSR-10 A.3.6.7.2 (a) con el modelo semirrígido.

    Solo plantas regulares con al menos dos líneas de muros por dirección. Con irregularidades de la Tabla A.3-6
    declaradas, responde NO_APLICA (regla de abstención de la teoría E3, #644)."""
    try:
        return verificar_r_piso(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/edificio-3d/fhe", response_model=ResultadoFHE3D,
             summary="Edificio 3D por fuerza horizontal equivalente: torsión accidental, irregularidad torsional y derivas")
@limiter.limit("10/minute")
def endpoint_edificio_3d_fhe(request: Request, req: SolicitudEdificio3D,
                             user: AuthenticatedUser = Depends(get_current_user)):
    """Las fuerzas Fs de cada piso (A.4.3, sin dividir por R) las calcula el llamador, por ejemplo con /geopot."""
    try:
        return ResultadoFHE3D.model_validate(edificio_3d_fhe_contrato(req).model_dump())
    except (ValueError, IndexError) as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/edificio-3d/espectral", response_model=RespuestaEspectral3D,
             summary="Edificio 3D por análisis dinámico elástico espectral (A.5.4): modos, ajuste A.5.4.5 y derivas")
@limiter.limit("6/minute")
def endpoint_edificio_3d_espectral(request: Request, req: SolicitudEspectral3D,
                                   user: AuthenticatedUser = Depends(get_current_user)):
    """El espectro se arma con A.2.6 desde Aa, Av, el perfil y el grupo de uso; Vs usa T = mín(T del modelo, Cu·Ta)."""
    try:
        r = edificio_3d_espectral_contrato(req)
        return RespuestaEspectral3D.model_validate({k: v.model_dump() for k, v in r.items()})
    except (ValueError, IndexError) as e:
        raise HTTPException(status_code=422, detail=str(e))
