"""
══════════════════════════════════════════════════════════════
VIAS ROUTER — Diseño geométrico, pavimentos, mantenimiento y topografía vial
(Manuales INVIAS 2008/2016/2025) + verificación de materiales NTC.
Mismo patrón que motor-apu/motor-deformacion/motor-aquai/motor-geopot:
paquete propio en packages/, cargado vía importlib para evitar colisión
con el nombre genérico "src".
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

from fastapi import APIRouter, Depends, Request

# apps/api ya está en sys.path para cuando este módulo se importa (main.py lo
# agrega antes de hacer `from routers.vias import router`).
from auth import AuthenticatedUser, get_current_user
from rate_limit import limiter

ROOT = Path(__file__).resolve().parents[3]  # monorepo/

import importlib.util as _ilu
_vias_init = ROOT / "packages" / "motor-vias" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location("motor_vias", _vias_init, submodule_search_locations=[str(_vias_init.parent)])
motor_vias = _ilu.module_from_spec(_spec)
sys.modules["motor_vias"] = motor_vias
_spec.loader.exec_module(motor_vias)

router = APIRouter(prefix="/vias", tags=["Vías"])


@router.get("/salud", response_model=motor_vias.SaludVias)
def salud():
    return {"estado": "ok", "motor": "Vías", "norma_base": "INVIAS 2008/2016/2025 · NTC 121/1299/1362/2017/3459/3493/3502/3760/4018/4024/4342/4924/5147/6008"}


# ── Diseño geométrico ───────────────────────────────────────────────────────

@router.post("/geometrico", response_model=motor_vias.DisenoGeometricoResponse, summary="Validación de diseño geométrico (Manual INVIAS 2008/2025)")
@limiter.limit("30/minute")
def endpoint_geometrico(request: Request, req: motor_vias.DisenoGeometricoRequest, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.validar_diseno_geometrico(req)


# ── Pavimentos ───────────────────────────────────────────────────────────────

@router.post("/pavimentos", response_model=motor_vias.PavimentoResponse, summary="Diseño estructural de pavimentos (AASHTO 93 adaptado)")
@limiter.limit("30/minute")
def endpoint_pavimentos(request: Request, req: motor_vias.PavimentosRequest, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.disenar_pavimento(req)


# ── Mantenimiento ────────────────────────────────────────────────────────────

@router.post("/mantenimiento", response_model=motor_vias.MantenimientoResponse, summary="Diagnóstico y planificación de mantenimiento (Manual INVIAS 2016)")
@limiter.limit("30/minute")
def endpoint_mantenimiento(request: Request, req: motor_vias.MantenimientoRequest, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.diagnosticar_mantenimiento(req)


# ── Topografía ───────────────────────────────────────────────────────────────

@router.post("/topografia/cierre", response_model=motor_vias.CierreNivelacionResponse, summary="Tolerancia de cierre en nivelación geométrica (INVIAS/IDU/IGAC)")
@limiter.limit("30/minute")
def endpoint_topografia_cierre(request: Request, req: motor_vias.CierreNivelacionRequest, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.verificar_cierre_nivelacion(req)


# ── NTC materiales ───────────────────────────────────────────────────────────

@router.post("/ntc/2017", response_model=motor_vias.NTC2017Response, summary="Adoquines de concreto para pavimentos (NTC 2017)")
@limiter.limit("30/minute")
def endpoint_ntc2017(request: Request, req: motor_vias.NTC2017Request, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.verificar_ntc2017(req)


@router.post("/ntc/4342", response_model=motor_vias.NTC4342Response, summary="Geotextiles — retención asfáltica (NTC 4342)")
@limiter.limit("30/minute")
def endpoint_ntc4342(request: Request, req: motor_vias.NTC4342Request, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.verificar_ntc4342(req)


@router.post("/ntc/121", response_model=motor_vias.NTC121Response, summary="Cemento hidráulico — especificación de desempeño (NTC 121)")
@limiter.limit("30/minute")
def endpoint_ntc121(request: Request, req: motor_vias.NTC121Request, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.verificar_ntc121(req)


@router.post("/ntc/1299", response_model=motor_vias.NTC1299Response, summary="Aditivos químicos para concreto (NTC 1299 / ASTM C494)")
@limiter.limit("30/minute")
def endpoint_ntc1299(request: Request, req: motor_vias.NTC1299Request, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.verificar_ntc1299(req)


@router.post("/ntc/1362", response_model=motor_vias.NTC1362Response, summary="Cemento hidráulico blanco (NTC 1362)")
@limiter.limit("30/minute")
def endpoint_ntc1362(request: Request, req: motor_vias.NTC1362Request, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.verificar_ntc1362(req)


@router.post("/ntc/3459", response_model=motor_vias.NTC3459Response, summary="Agua para elaboración de concreto (NTC 3459)")
@limiter.limit("30/minute")
def endpoint_ntc3459(request: Request, req: motor_vias.NTC3459Request, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.verificar_ntc3459(req)


@router.post("/ntc/3493", response_model=motor_vias.NTC3493Response, summary="Cenizas volantes y puzolanas naturales — aditivo mineral (NTC 3493 / ASTM C618)")
@limiter.limit("30/minute")
def endpoint_ntc3493(request: Request, req: motor_vias.NTC3493Request, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.verificar_ntc3493(req)


@router.post("/ntc/3502", response_model=motor_vias.NTC3502Response, summary="Aditivos incorporadores de aire (NTC 3502 / ASTM C260)")
@limiter.limit("30/minute")
def endpoint_ntc3502(request: Request, req: motor_vias.NTC3502Request, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.verificar_ntc3502(req)


@router.post("/ntc/3760", response_model=motor_vias.NTC3760Response, summary="Pigmentos para concreto coloreado (NTC 3760 / ASTM C979)")
@limiter.limit("30/minute")
def endpoint_ntc3760(request: Request, req: motor_vias.NTC3760Request, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.verificar_ntc3760(req)


@router.post("/ntc/4018", response_model=motor_vias.NTC4018Response, summary="Escoria de alto horno granulada y molida (NTC 4018 / ASTM C989)")
@limiter.limit("30/minute")
def endpoint_ntc4018(request: Request, req: motor_vias.NTC4018Request, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.verificar_ntc4018(req)


@router.post("/ntc/4024", response_model=motor_vias.NTC4024Response, summary="Prefabricados de concreto — muestreo y ensayo (NTC 4024)")
@limiter.limit("30/minute")
def endpoint_ntc4024(request: Request, req: motor_vias.NTC4024Request, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.verificar_ntc4024(req)


@router.post("/ntc/4924/agregado", response_model=motor_vias.NTC4924Response, summary="Agregados livianos para mampostería (NTC 4924 / ASTM C331)")
@limiter.limit("30/minute")
def endpoint_ntc4924_agregado(request: Request, req: motor_vias.NTC4924AgregadoRequest, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.verificar_ntc4924_agregado(req)


@router.post("/ntc/4924/mamposteria", response_model=motor_vias.NTC4924Response, summary="Unidad de mampostería con agregado liviano (NTC 4924)")
@limiter.limit("30/minute")
def endpoint_ntc4924_mamposteria(request: Request, req: motor_vias.NTC4924MamposteriaRequest, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.verificar_ntc4924_mamposteria(req)


@router.post("/ntc/5147", response_model=motor_vias.NTC5147Response, summary="Resistencia a la abrasión — arena y disco metálico (NTC 5147)")
@limiter.limit("30/minute")
def endpoint_ntc5147(request: Request, req: motor_vias.NTC5147Request, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.verificar_ntc5147(req)


@router.post("/ntc/6008", response_model=motor_vias.NTC6008Response, summary="Terminología y clasificación de adoquines y losetas (NTC 6008)")
@limiter.limit("30/minute")
def endpoint_ntc6008(request: Request, req: motor_vias.NTC6008Request, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_vias.buscar_termino_ntc6008(req)
