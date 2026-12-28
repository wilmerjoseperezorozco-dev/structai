"""
CONCRETO ROUTER — zapata aislada (NSR-10 C/H), estabilidad de taludes de excavación (NSR-10 H.2.4) y viga y columna
sueltas con salida totalmente tipada (#445),
con contrato uniforme de salida (`ResultadoMotor`). Cargado vía importlib como el resto de motores.
Un dato ausente o fuera de dominio responde 422 con la norma infringida (regla 1 de docs/REGLAS_MOTORES_DE_CALCULO.md).
"""
# Sin "from __future__ import annotations" a propósito: ver la nota de routers/vias.py (slowapi + FastAPI).

import sys
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request

from auth import AuthenticatedUser, get_current_user
from rate_limit import limiter

ROOT = Path(__file__).resolve().parents[3]

import importlib.util as _ilu
_init = ROOT / "packages" / "motor-concreto" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location("motor_concreto", _init, submodule_search_locations=[str(_init.parent)])
motor_concreto = _ilu.module_from_spec(_spec)
sys.modules["motor_concreto"] = motor_concreto
_spec.loader.exec_module(motor_concreto)

from motor_concreto.contrato_api import (  # noqa: E402
    SolicitudTalud, SolicitudZapata, disenar_zapata_contrato, evaluar_talud_contrato,
)
from motor_concreto.contrato_elementos import (  # noqa: E402
    SolicitudColumnaConcreto, SolicitudVigaConcreto, columna_contrato, viga_contrato,
)
from motor_concreto.losa_maciza import SolicitudLosaUnaDireccion, losa_una_direccion  # noqa: E402
from motor_concreto.losa_dos_direcciones import SolicitudLosaDosDirecciones, losa_dos_direcciones  # noqa: E402
from motor_concreto.columna_biaxial import SolicitudColumnaBiaxial, columna_biaxial  # noqa: E402
import motor_concreto.schemas_salida as sal  # noqa: E402
from motor_concreto.contrato_despiece import ResultadoDespiece, SolicitudDespiece, despiece_contrato  # noqa: E402
from motor_concreto.contrato_extras import (  # noqa: E402
    ResultadoFiguras, ResultadoPedestal, ResultadoTransporte, SolicitudFiguras, SolicitudPedestal, SolicitudTransporte,
    figuras_contrato, pedestal_contrato, transporte_contrato,
)
from motor_concreto.contrato_contencion import (  # noqa: E402
    ResultadoPantallaMultinivel, ResultadoTablestaca, ResultadoVecinos, SolicitudPantallaMultinivel, SolicitudTablestaca,
    SolicitudVecinos, pantalla_multinivel_contrato, tablestaca_contrato, vecinos_contrato,
)
from motor_concreto.losa_nervada import ResultadoLosaNervada, SolicitudLosaNervada, losa_nervada  # noqa: E402
from motor_concreto.losa_sobre_vigas import ResultadoLosaSobreVigas, SolicitudLosaSobreVigas, losa_sobre_vigas  # noqa: E402
from motor_concreto.clasificacion_losa import ResultadoClasificacionLosa, SolicitudClasificacionLosa, clasificar_losa  # noqa: E402
from motor_concreto.flecha_losa import ResultadoFlechaLosa, SolicitudFlechaLosa, flecha_losa  # noqa: E402
from motor_concreto.losa_placa import (  # noqa: E402
    ResultadoAberturaRapida, ResultadoLosaPlaca, SolicitudAberturaRapida, SolicitudLosaPlaca, abertura_rapida, losa_placa,
)
from motor_concreto.losa_colaborante import ResultadoLosaColaborante, SolicitudLosaColaborante, losa_colaborante  # noqa: E402
from motor_concreto.embebidos import ResultadoEmbebidos, SolicitudEmbebidos, revisar_embebidos  # noqa: E402
from motor_concreto.contrato_muro import ResultadoMuro, SolicitudMuro, muro_contrato  # noqa: E402

router = APIRouter(prefix="/concreto", tags=["Concreto y excavación"])


@router.get("/salud")
def salud():
    return {"estado": "ok", "motor": "Concreto", "norma_base": "NSR-10 Títulos C y H"}


@router.post("/zapata", summary="Diseño de zapata aislada (NSR-10 C.11, C.15, H.4)")
@limiter.limit("20/minute")
def endpoint_zapata(request: Request, req: SolicitudZapata, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return disenar_zapata_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/talud", summary="Estabilidad de talud de excavación por Bishop (NSR-10 H.2.4)")
@limiter.limit("20/minute")
def endpoint_talud(request: Request, req: SolicitudTalud, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return evaluar_talud_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/viga", response_model=sal.ResultadoVigaConcreto, response_model_exclude_unset=True,
             summary="Diseño de una viga de pórtico desde sus demandas (NSR-10 C.10, C.11, C.21)")
@limiter.limit("20/minute")
def endpoint_viga(request: Request, req: SolicitudVigaConcreto, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return viga_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/columna", response_model=sal.ResultadoColumnaConcreto, response_model_exclude_unset=True,
             summary="Diseño de una columna a flexo-compresión uniaxial (NSR-10 C.10, C.21)")
@limiter.limit("20/minute")
def endpoint_columna(request: Request, req: SolicitudColumnaConcreto, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return columna_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/losa-una-direccion", response_model=sal.ResultadoLosaUnaDireccion,
             summary="Losa maciza en una dirección: espesor, momentos por coeficientes, refuerzo y cortante (NSR-10 C.9.5, C.13.5.5.3)")
@limiter.limit("20/minute")
def endpoint_losa_una_direccion(request: Request, req: SolicitudLosaUnaDireccion,
                                user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return losa_una_direccion(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/losa-dos-direcciones", response_model=sal.ResultadoLosaDosDirecciones,
             summary="Placa plana maciza en dos direcciones: diseño directo por franjas y punzonamiento (NSR-10 C.13.6, C.11.11)")
@limiter.limit("20/minute")
def endpoint_losa_dos_direcciones(request: Request, req: SolicitudLosaDosDirecciones,
                                  user: AuthenticatedUser = Depends(get_current_user)):
    # #574: F1 (estribos) y F4 (integridad) no se activan en la API hasta reproducir un ejemplo publicado independiente
    # dentro del 2 % (criterio preregistrado). El motor los calcula para la validación.
    if req.refuerzo_punzonamiento != "ninguno" or req.verificar_integridad:
        raise HTTPException(status_code=422, detail="Refuerzo para cortante e integridad (#574 F1 y F4) en validación: "
                                                    "todavía no se habilitan en la API.")
    try:
        return losa_dos_direcciones(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/columna-biaxial", response_model=sal.ResultadoColumnaBiaxial,
             summary="Columna rectangular a flexo-compresión biaxial por compatibilidad de deformaciones (NSR-10 C.10.2, C.10.3)")
@limiter.limit("20/minute")
def endpoint_columna_biaxial(request: Request, req: SolicitudColumnaBiaxial,
                             user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return columna_biaxial(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/despiece", response_model=ResultadoDespiece,
             summary="Despiece del acero del proyecto: traslapos C.12.15 y compra de mínima longitud (ILP) por diámetro")
@limiter.limit("10/minute")
def endpoint_despiece(request: Request, req: SolicitudDespiece, user: AuthenticatedUser = Depends(get_current_user)):
    """Compara el corte a conveniencia (primer ajuste) con el corte planificado (ILP) y dice cuánto acero se ahorra."""
    try:
        return despiece_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/tablestaca", response_model=ResultadoTablestaca,
             summary="Tablestaca o pantalla en voladizo o con un apoyo, con estratos, freático, sifonamiento y falla de fondo (NSR-10 H.5)")
@limiter.limit("20/minute")
def endpoint_tablestaca(request: Request, req: SolicitudTablestaca, user: AuthenticatedUser = Depends(get_current_user)):
    """`fs_pasivo`, `factorizar` y `factor_longitud` son obligatorios: la NSR-10 no los fija. Sifonamiento si hay agua a
    los dos lados; falla de fondo (Ec. H.5.1-2) si se declara Su."""
    try:
        return tablestaca_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/muro-contencion", response_model=ResultadoMuro,
             summary="Muro de contención en voladizo: dimensiones, estabilidad, sismo y refuerzo (NSR-10 H.6 y Título C)")
@limiter.limit("20/minute")
def endpoint_muro_contencion(request: Request, req: SolicitudMuro, user: AuthenticatedUser = Depends(get_current_user)):
    """Busca un muro que cumple para la altura y los suelos dados. `a_max_g` es obligatorio: null declara que el sismo no se revisa."""
    try:
        return muro_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/pantalla-multinivel", response_model=ResultadoPantallaMultinivel,
             summary="Pantalla con varios apoyos: envolvente aparente, cargas en puntales o anclajes, etapas y anclaje (NSR-10 H.5.1.2)")
@limiter.limit("20/minute")
def endpoint_pantalla_multinivel(request: Request, req: SolicitudPantallaMultinivel,
                                 user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return pantalla_multinivel_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/excavacion-vecinos", response_model=ResultadoVecinos,
             summary="Asentamiento del vecino de una excavación: envolvente empírica, tamizado y distorsión (NSR-10 H.5.1.3.2)")
@limiter.limit("30/minute")
def endpoint_excavacion_vecinos(request: Request, req: SolicitudVecinos, user: AuthenticatedUser = Depends(get_current_user)):
    """Envolvente empírica (FHWA GEC 4), no una predicción: orienta la instrumentación y el monitoreo."""
    try:
        return vecinos_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/pedestal", response_model=ResultadoPedestal,
             summary="Pedestal cuadrado bajo columna: refuerzo mínimo que cumple compresión, aplastamiento, esbeltez y cortante por fricción")
@limiter.limit("20/minute")
def endpoint_pedestal(request: Request, req: SolicitudPedestal, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return pedestal_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/figuras-acero", response_model=ResultadoFiguras,
             summary="Longitudes normativas de una barra (ld, traslapos, ldh, ganchos, doblado) y verificación del detalle")
@limiter.limit("30/minute")
def endpoint_figuras_acero(request: Request, req: SolicitudFiguras, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return figuras_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/transporte-acero", response_model=ResultadoTransporte,
             summary="¿Cabe el despiece en el vehículo? Corte en tienda, empalmes con traslapo clase B, viajes, combustible y CO₂")
@limiter.limit("10/minute")
def endpoint_transporte_acero(request: Request, req: SolicitudTransporte, user: AuthenticatedUser = Depends(get_current_user)):
    """El vehículo (largo de carga, capacidad, rendimiento) lo declara quien llama: no hay valores por defecto."""
    try:
        return transporte_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/losa-nervada", response_model=ResultadoLosaNervada,
             summary="Losa aligerada en una dirección: geometría C.8.13, nervio, loseta, cortante y riostras")
@limiter.limit("20/minute")
def endpoint_losa_nervada(request: Request, req: SolicitudLosaNervada, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return losa_nervada(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/losa-sobre-vigas", response_model=ResultadoLosaSobreVigas,
             summary="Losa maciza o reticular (waffle) en dos direcciones sobre vigas rígidas o muros (NSR-10 C.13.9)")
@limiter.limit("20/minute")
def endpoint_losa_sobre_vigas(request: Request, req: SolicitudLosaSobreVigas, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return losa_sobre_vigas(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/losa-colaborante", response_model=ResultadoLosaColaborante,
             summary="Losa con lámina colaborante (metaldeck): vaciado, sección compuesta, pernos y flecha (NSR-10 F.4.7)")
@limiter.limit("20/minute")
def endpoint_losa_colaborante(request: Request, req: SolicitudLosaColaborante, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return losa_colaborante(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/losa-clasificacion", response_model=ResultadoClasificacionLosa,
             summary="¿La losa trabaja en una o en dos direcciones? Regla que manda, áreas aferentes y con qué cálculo seguir (NSR-10 C.13.1.6)")
@limiter.limit("20/minute")
def endpoint_losa_clasificacion(request: Request, req: SolicitudClasificacionLosa, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return clasificar_losa(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/losa-flecha", response_model=ResultadoFlechaLosa,
             summary="Flecha inmediata y a largo plazo de una losa en una dirección, maciza o nervada (NSR-10 C.9.5.2)")
@limiter.limit("20/minute")
def endpoint_losa_flecha(request: Request, req: SolicitudFlechaLosa, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return flecha_losa(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/losa-abertura", response_model=ResultadoAberturaRapida,
             summary="¿Se puede abrir este hueco en la losa sin un análisis especial? Regla rápida (NSR-10 C.13.4.2)")
@limiter.limit("20/minute")
def endpoint_losa_abertura(request: Request, req: SolicitudAberturaRapida, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return abertura_rapida(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/losa-placa", response_model=ResultadoLosaPlaca,
             summary="Losa maciza con aberturas, sobre vigas, muros o columnas, por elementos finitos (NSR-10 C.13.4.1 y C.11.11.6)")
@limiter.limit("10/minute")
def endpoint_losa_placa(request: Request, req: SolicitudLosaPlaca, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return losa_placa(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/embebidos", response_model=ResultadoEmbebidos,
             summary="¿Cabe la tubería en la losa, viga, muro o columna? Hidráulica, sanitaria y eléctrica (NSR-10 C.6.3 y C.8.13.7)")
@limiter.limit("20/minute")
def endpoint_embebidos(request: Request, req: SolicitudEmbebidos, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return revisar_embebidos(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
