"""
══════════════════════════════════════════════════════════════
FLUIDOS ROUTER — mecánica de fluidos F1 (#1242, épica #1237): presión hidrostática,
fuerza y centro de presión sobre una compuerta rectangular vertical, ecuación de energía
entre dos secciones y cantidad de movimiento 1D. Cada respuesta trae su verificación
independiente (#1245). Montado bajo /fluidos. Mismo patrón que routers/estatica.py.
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
_motor_init = ROOT / "packages" / "motor-fluidos" / "src" / "motor_fluidos" / "__init__.py"
_spec = _ilu.spec_from_file_location(
    "motor_fluidos", _motor_init, submodule_search_locations=[str(_motor_init.parent)]
)
motor_fluidos = _ilu.module_from_spec(_spec)
sys.modules["motor_fluidos"] = motor_fluidos
_spec.loader.exec_module(motor_fluidos)

router = APIRouter(prefix="/fluidos", tags=["Fluidos"])


@router.post("/presion", response_model=motor_fluidos.ResultadoPresionMotor,
             summary="Presión absoluta y manométrica a una profundidad en un líquido en reposo")
@limiter.limit("30/minute")
def endpoint_presion(
    request: Request,
    req: motor_fluidos.EstadoHidrostatico,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.presion_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/compuerta", response_model=motor_fluidos.ResultadoCompuertaMotor,
             summary="Fuerza hidrostática y centro de presión sobre una compuerta rectangular vertical")
@limiter.limit("30/minute")
def endpoint_compuerta(
    request: Request,
    req: motor_fluidos.FuerzaHidrostatica,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.compuerta_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/energia", response_model=motor_fluidos.ResultadoEnergiaMotor,
             summary="Presión aguas abajo por la ecuación de energía con pérdida declarada y continuidad")
@limiter.limit("30/minute")
def endpoint_energia(
    request: Request,
    req: motor_fluidos.SolicitudEnergia,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.energia_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/momento", response_model=motor_fluidos.ResultadoMomentoMotor,
             summary="Fuerza de la pared sobre el fluido por cantidad de movimiento 1D")
@limiter.limit("30/minute")
def endpoint_momento(
    request: Request,
    req: motor_fluidos.SolicitudMomento,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.momento_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/manometro", response_model=motor_fluidos.ResultadoManometroMotor,
             summary="Presión al final de un manómetro de varios fluidos, verificada por el recorrido inverso")
@limiter.limit("30/minute")
def endpoint_manometro(
    request: Request,
    req: motor_fluidos.SolicitudManometro,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.manometro_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/plano-inclinado", response_model=motor_fluidos.ResultadoPlanoInclinadoMotor,
             summary="Fuerza y centro de presión sobre una placa inclinada (rectángulo, círculo o triángulo), verificados por integración")
@limiter.limit("30/minute")
def endpoint_plano_inclinado(
    request: Request,
    req: motor_fluidos.SolicitudPlanoInclinado,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.plano_inclinado_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/superficie-curva", response_model=motor_fluidos.ResultadoSuperficieCurvaMotor,
             summary="Fuerza sobre una compuerta de arco circular, con proyecciones verificadas por integración de la presión")
@limiter.limit("30/minute")
def endpoint_superficie_curva(
    request: Request,
    req: motor_fluidos.SolicitudSuperficieCurva,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.superficie_curva_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/flotacion", response_model=motor_fluidos.ResultadoFlotacionMotor,
             summary="Calado, metacentro y estabilidad inicial de un cajón flotante, verificados con el brazo adrizante exacto")
@limiter.limit("30/minute")
def endpoint_flotacion(
    request: Request,
    req: motor_fluidos.SolicitudFlotacion,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.flotacion_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/aceleracion", response_model=motor_fluidos.ResultadoAceleracionMotor,
             summary="Superficie libre y presión en un tanque con aceleración lineal o rotación, conservando el volumen")
@limiter.limit("30/minute")
def endpoint_aceleracion(
    request: Request,
    req: motor_fluidos.SolicitudAceleracion,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.aceleracion_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/codo", response_model=motor_fluidos.ResultadoCodoMotor,
             summary="Fuerza de anclaje de un codo o reducción por cantidad de movimiento 2D, verificada en ejes girados")
@limiter.limit("30/minute")
def endpoint_codo(
    request: Request,
    req: motor_fluidos.SolicitudCodo,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.codo_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/tuberia", response_model=motor_fluidos.ResultadoTuberiaMotor,
             summary="Pérdida, caudal o diámetro de una tubería por Darcy-Weisbach (laminar o Colebrook) con pérdidas menores, comparado con Hazen-Williams")
@limiter.limit("30/minute")
def endpoint_tuberia(
    request: Request,
    req: motor_fluidos.SolicitudTuberia,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.tuberia_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/medidor-presion", response_model=motor_fluidos.ResultadoMedidorPresionMotor,
             summary="Caudal de un Venturi, boquilla o placa de orificio con el coeficiente declarado, verificado por energía")
@limiter.limit("30/minute")
def endpoint_medidor_presion(
    request: Request,
    req: motor_fluidos.SolicitudMedidorPresion,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.medidor_presion_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/orificio", response_model=motor_fluidos.ResultadoOrificioMotor,
             summary="Caudal por un orificio de pared libre o sumergido, comparado con la integral de la velocidad")
@limiter.limit("30/minute")
def endpoint_orificio(
    request: Request,
    req: motor_fluidos.SolicitudOrificio,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.orificio_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/vertedero", response_model=motor_fluidos.ResultadoVertederoMotor,
             summary="Caudal de un vertedero rectangular, triangular o Cipolletti, verificado por integración")
@limiter.limit("30/minute")
def endpoint_vertedero(
    request: Request,
    req: motor_fluidos.SolicitudVertedero,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.vertedero_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/compuerta-fondo", response_model=motor_fluidos.ResultadoCompuertaFondoMotor,
             summary="Caudal y fuerza en una compuerta de fondo con descarga libre, con chequeo de ahogamiento")
@limiter.limit("30/minute")
def endpoint_compuerta_fondo(
    request: Request,
    req: motor_fluidos.SolicitudCompuertaFondo,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.compuerta_fondo_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/agua", response_model=motor_fluidos.ResultadoAguaMotor,
             summary="Densidad, viscosidad, tensión superficial y presión de vapor del agua por temperatura (IAPWS)")
@limiter.limit("30/minute")
def endpoint_agua(
    request: Request,
    req: motor_fluidos.SolicitudAgua,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.agua_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/buckingham", response_model=motor_fluidos.ResultadoBuckinghamMotor,
             summary="Grupos adimensionales por el teorema π, verificados con un cambio de unidades")
@limiter.limit("30/minute")
def endpoint_buckingham(
    request: Request,
    req: motor_fluidos.SolicitudBuckingham,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.buckingham_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/similitud", response_model=motor_fluidos.ResultadoSimilitudMotor,
             summary="Escalas modelo–prototipo por Froude o Reynolds, con los dos números en ambos")
@limiter.limit("30/minute")
def endpoint_similitud(
    request: Request,
    req: motor_fluidos.SolicitudSimilitud,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.similitud_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/chorro", response_model=motor_fluidos.ResultadoChorroMotor,
             summary="Fuerza y potencia de un chorro libre sobre una placa o un álabe, fijos o móviles, verificadas por energía")
@limiter.limit("30/minute")
def endpoint_chorro(
    request: Request,
    req: motor_fluidos.SolicitudChorro,
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        return motor_fluidos.chorro_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
