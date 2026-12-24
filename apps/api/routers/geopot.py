"""
══════════════════════════════════════════════════════════════
GEOPOT ROUTER — Clasificación sísmica NSR-10 + Laboratorio (concreto/suelos/agregados)
Complementario de StructAI, montado bajo el prefijo /geopot. Mismo patrón
que motor-apu/motor-deformacion/motor-aquai: paquete propio en packages/,
cargado vía importlib para evitar colisión con el nombre genérico "src".
══════════════════════════════════════════════════════════════
"""
# NOTA: sin "from __future__ import annotations" a proposito (igual que
# main.py) -- con PEP 563 activo, @limiter.limit() de slowapi rompe la
# resolucion de forward-refs de FastAPI para tipos no builtin (UploadFile,
# los *Request de motor_*). Reproducido en vivo el 2026-08-02 al agregar
# rate limiting a este router: analizar_nudo() (UploadFile) fallaba con
# FastAPIError en el import; los endpoints con tipos custom (motor_X.Y)
# "funcionaban" solo por coincidencia de que Python 3.10+ ya resuelve
# list/dict/X|None nativamente sin necesitar el future import de todos modos.

import sys
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request

# apps/api ya está en sys.path para cuando este módulo se importa (main.py lo
# agrega antes de hacer `from routers.geopot import router`).
from auth import AuthenticatedUser, get_current_user
from cache import TTLCache
from rate_limit import limiter

ROOT = Path(__file__).resolve().parents[3]  # monorepo/

import importlib.util as _ilu
_geopot_init = ROOT / "packages" / "motor-geopot" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location("motor_geopot", _geopot_init, submodule_search_locations=[str(_geopot_init.parent)])
motor_geopot = _ilu.module_from_spec(_spec)
sys.modules["motor_geopot"] = motor_geopot
_spec.loader.exec_module(motor_geopot)

router = APIRouter(prefix="/geopot", tags=["GeoPot"])


@router.get("/salud", response_model=motor_geopot.SaludGeoPot)
def salud():
    return {"estado": "ok", "motor": "GeoPot", "norma_base": "NSR-10 · INV E-1xx · NTC 174/673/396"}


# ── Sísmica ────────────────────────────────────────────────────────────────

@router.post("/sismica", response_model=motor_geopot.ZonaSismicaResponse, summary="Zona sísmica NSR-10 por municipio (Apéndice A-4)")
@limiter.limit("30/minute")
def endpoint_sismica(request: Request, req: motor_geopot.ZonaSismicaRequest, user: AuthenticatedUser = Depends(get_current_user)):
    resultado = motor_geopot.consultar_zona_sismica(req)
    if "error" in resultado:
        raise HTTPException(status_code=404, detail=resultado["error"])
    return resultado


@router.post("/espectro", response_model=motor_geopot.EspectroResponse,
             summary="Espectro elástico de diseño NSR-10 A.2.6 por municipio, perfil de suelo y grupo de uso")
@limiter.limit("30/minute")
def endpoint_espectro(request: Request, req: motor_geopot.EspectroRequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_geopot.espectro_diseno(req)
    except motor_geopot.a4.MunicipioNoEncontrado as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


# resumen_zonas_sismicas() es tabla de referencia estática (32 departamentos,
# NSR-10) — no depende de ningún input ni de datos de usuario, así que
# cachearla es seguro sin ninguna clave más que "la única respuesta posible".
_cache_sismica_resumen = TTLCache(ttl_seconds=24 * 3600, max_size=1)


@router.get("/sismica/resumen", response_model=motor_geopot.ResumenZonasResponse, summary="Resumen nacional de zonas sísmicas")
@limiter.limit("60/minute")
def endpoint_sismica_resumen(request: Request):
    cacheado = _cache_sismica_resumen.get("resumen")
    if cacheado is not None:
        return cacheado
    resultado = motor_geopot.resumen_zonas_sismicas()
    _cache_sismica_resumen.set("resumen", resultado)
    return resultado


# ── Laboratorio: concreto ────────────────────────────────────────────────────

@router.post("/laboratorio/concreto", response_model=motor_geopot.ConcretoResponse, response_model_exclude_unset=True, summary="Informe completo de ensayo de concreto (NTC 673/396, conformidad ACI 318/NSR-10)")
@limiter.limit("30/minute")
def endpoint_concreto(request: Request, req: motor_geopot.ConcretoRequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_geopot.analizar_concreto(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


# ── Laboratorio: suelos ───────────────────────────────────────────────────────

@router.post("/laboratorio/suelos/uscs", response_model=motor_geopot.USCSResponse, summary="Clasificación USCS (ASTM D2487)")
@limiter.limit("30/minute")
def endpoint_uscs(request: Request, req: motor_geopot.USCSRequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_geopot.clasificar_suelo_uscs(req)
    except ValueError as e:  # dato que la norma necesita y no llegó: 422 diciendo cuál
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/laboratorio/suelos/aashto", response_model=motor_geopot.AASHTOResponse, summary="Clasificación AASHTO M145")
@limiter.limit("30/minute")
def endpoint_aashto(request: Request, req: motor_geopot.AASHTORequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_geopot.clasificar_suelo_aashto(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/laboratorio/suelos/proctor", response_model=motor_geopot.ProctorResponse, response_model_exclude_unset=True, summary="Compactación Proctor (INV E-141/142)")
@limiter.limit("30/minute")
def endpoint_proctor(request: Request, req: motor_geopot.ProctorRequest, user: AuthenticatedUser = Depends(get_current_user)):
    resultado = motor_geopot.analizar_proctor(req)
    if "error" in resultado:
        raise HTTPException(status_code=422, detail=resultado["error"])
    return resultado


@router.post("/laboratorio/suelos/cbr", response_model=motor_geopot.CBRResponse, response_model_exclude_unset=True, summary="CBR de laboratorio (INV E-148) + espesor referencial de pavimento")
@limiter.limit("30/minute")
def endpoint_cbr(request: Request, req: motor_geopot.CBRRequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_geopot.analizar_cbr(req)
    except ValueError as e:   # #791: repetición incompleta (una sola carga) u otra entrada no física
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/laboratorio/suelos/granulometria", response_model=motor_geopot.GranulometriaResponse, summary="Granulometría por tamizado (INV E-123 / NTC 77)")
@limiter.limit("30/minute")
def endpoint_granulometria(request: Request, req: motor_geopot.GranulometriaRequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_geopot.analizar_granulometria(req)
    except ValueError as e:   # #790: curva no física (abertura <= 0, % fuera de [0, 100], % que baja, tamiz repetido)
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/laboratorio/suelos/corte-directo", response_model=motor_geopot.ResultadoCorteDirecto, summary="Corte directo: envolvente de Mohr-Coulomb, c y φ de pico y residual (INV E-154)")
@limiter.limit("30/minute")
def endpoint_corte_directo(request: Request, req: motor_geopot.SolicitudCorteDirecto, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_geopot.corte_directo(req)


@router.post("/laboratorio/suelos/triaxial", response_model=motor_geopot.ResultadoTriaxial, summary="Triaxial UU/CU/CD: círculos de Mohr, su, c y φ en totales y efectivos (INV E-153)")
@limiter.limit("30/minute")
def endpoint_triaxial(request: Request, req: motor_geopot.SolicitudTriaxial, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_geopot.triaxial(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/laboratorio/suelos/consolidacion", response_model=motor_geopot.ResultadoConsolidacion, summary="Consolidación unidimensional: Cc, Cr, σ'p (Casagrande y Pacheco Silva), OCR y Cv (Taylor y Casagrande) (INV E-151)")
@limiter.limit("30/minute")
def endpoint_consolidacion(request: Request, req: motor_geopot.SolicitudConsolidacion, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_geopot.consolidacion(req)


# ── Movimiento de tierras ─────────────────────────────────────────────────────

@router.post("/tierras/estados-volumetricos", response_model=motor_geopot.ResultadoEstadosVolumetricos, summary="Volumen en banco, suelto y compactado por masa seca, sin factores típicos (#1460)")
@limiter.limit("30/minute")
def endpoint_estados_volumetricos(request: Request, req: motor_geopot.SolicitudEstadosVolumetricos, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_geopot.estados_volumetricos(req)
    except ValueError as e:   # densidad por encima de la saturación completa
        raise HTTPException(status_code=422, detail=str(e))


# ── Laboratorio: agregados y mezcla ──────────────────────────────────────────

@router.post("/laboratorio/agregados/grueso", response_model=motor_geopot.AgregadoGruesoResponse, summary="Verificación de agregado grueso (NTC 174/237/218)")
@limiter.limit("30/minute")
def endpoint_agregado_grueso(request: Request, req: motor_geopot.AgregadoGruesoRequest, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_geopot.verificar_agregado_grueso(req)


@router.post("/laboratorio/agregados/fino", response_model=motor_geopot.AgregadoFinoResponse, summary="Verificación de agregado fino / arena (NTC 174/237/77)")
@limiter.limit("30/minute")
def endpoint_agregado_fino(request: Request, req: motor_geopot.AgregadoFinoRequest, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_geopot.verificar_agregado_fino(req)


@router.post("/laboratorio/mezcla", response_model=motor_geopot.MezclaACIResponse, summary="Diseño de mezcla de concreto (ACI 211.1, referencial)")
@limiter.limit("30/minute")
def endpoint_mezcla(request: Request, req: motor_geopot.MezclaACIRequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_geopot.disenar_mezcla_aci(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
