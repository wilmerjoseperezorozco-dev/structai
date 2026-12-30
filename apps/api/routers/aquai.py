"""
══════════════════════════════════════════════════════════════
AQUAI ROUTER — Motor hidrosanitario (Res. 0330 de 2017; RAS 2000 solo como método histórico)
Complementario de StructAI, montado bajo el prefijo /aquai. Diseñado para
ser separable: toda la lógica vive en packages/motor-aquai (paquete propio,
sin imports cruzados a motor-apu/motor-deformacion), cargado aquí vía
importlib con el mismo patrón usado para esos otros dos motores — evita el
error "attempted relative import" que rompía el wiring original de
motor-apu, y no contamina sys.path con el nombre genérico "src".
══════════════════════════════════════════════════════════════
"""

# #901: la Res. 1096/2000 (RAS 2000) fue derogada por la Res. 0330/2017, Art. 258 (ver marco_normativo.DEROGATORIA).
NORMA_BASE_AQUAI = "Res. 0330 de 2017 (MVCT), modificada por las Res. 0799 y 0908 de 2021"
REFERENCIA_HISTORICA_AQUAI = ("RAS 2000 (Res. 1096/2000, derogada por la Res. 0330/2017 Art. 258): solo método "
                              "de referencia histórica; no sustenta cumplimiento normativo")
# NOTA: sin "from __future__ import annotations" a proposito (igual que
# main.py) -- con PEP 563 activo, @limiter.limit() de slowapi rompe la
# resolucion de forward-refs de FastAPI para tipos no builtin (UploadFile,
# los *Request de motor_*). Reproducido en vivo el 2026-08-02 al agregar
# rate limiting a este router: analizar_nudo() (UploadFile) fallaba con
# FastAPIError en el import; los endpoints con tipos custom (motor_X.Y)
# "funcionaban" solo por coincidencia de que Python 3.10+ ya resuelve
# list/dict/X|None nativamente sin necesitar el future import de todos modos.

import logging
import os
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

log = logging.getLogger(__name__)


def _borrar_temporal(ruta: str) -> None:
    try:
        os.remove(ruta)
    except OSError:
        pass

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

# apps/api ya está en sys.path para cuando este módulo se importa (main.py lo
# agrega antes de hacer `from routers.aquai import router`).
from auth import AuthenticatedUser, get_current_user
from rate_limit import limiter

# packages/structai ya está en sys.path (main.py lo agrega antes de
# cargar este router, igual que para rag_multi_norma). ideam_client expone
# los datos abiertos hidrometeorológicos del IDEAM (datos.gov.co, API
# pública sin key) — ver packages/structai/ideam_client.py.
import ideam_client

ROOT = Path(__file__).resolve().parents[3]  # monorepo/

import importlib.util as _ilu
_aquai_init = ROOT / "packages" / "motor-aquai" / "src" / "__init__.py"
_spec = _ilu.spec_from_file_location("motor_aquai", _aquai_init, submodule_search_locations=[str(_aquai_init.parent)])
motor_aquai = _ilu.module_from_spec(_spec)
sys.modules["motor_aquai"] = motor_aquai
_spec.loader.exec_module(motor_aquai)

import importlib as _imp  # noqa: E402
sal = _imp.import_module("motor_aquai.schemas_salida")  # esquemas de salida (#356)
cr = _imp.import_module("motor_aquai.caudal_regional")  # primer motor graduado; versión 2 (#1562, #613)
cm = _imp.import_module("motor_aquai.caudal_minimo")  # CANDIDATA: falta la revisión humana (#613, #1568)

router = APIRouter(prefix="/aquai", tags=["AquAI"])


@router.get("/salud", response_model=sal.SaludAquAI)
def salud():
    return {"estado": "ok", "motor": "AquAI", "norma_base": NORMA_BASE_AQUAI, "referencia_historica": REFERENCIA_HISTORICA_AQUAI}


@router.post("/poblacion", response_model=motor_aquai.PoblacionResponse, summary="Proyección de población de diseño")
@limiter.limit("30/minute")
def endpoint_poblacion(request: Request, req: motor_aquai.PoblacionRequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_aquai.proyectar_poblacion(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/caudales", response_model=motor_aquai.CaudalesResponse, summary="Dotación y caudales de diseño (Qmd, Qmh, Qci)")
@limiter.limit("30/minute")
def endpoint_caudales(request: Request, req: motor_aquai.CaudalesRequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_aquai.calcular_caudales(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/hidraulica", response_model=motor_aquai.HazenWilliamsResponse, summary="Hidráulica de tuberías — Hazen-Williams")
@limiter.limit("30/minute")
def endpoint_hidraulica(request: Request, req: motor_aquai.HazenWilliamsRequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_aquai.calcular_hazen_williams(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/hidrologia", response_model=motor_aquai.HidrologiaResponse, summary="Hidrología — caudal de diseño (Método Racional)")
@limiter.limit("30/minute")
def endpoint_hidrologia(request: Request, req: motor_aquai.HidrologiaRequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_aquai.calcular_hidrologia(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/hidrologia/caudal-regional", response_model=cr.CaudalRegional,
             summary="Caudal máximo de TAMIZAJE en sitios sin aforo (área y lluvia de la cuenca, #1562)",
             description="Orden de magnitud para cuencas de 7 a 16 997 km² sin aforo, a partir del área y la lluvia media anual, con su "
                         "IC90 de validación ciega en 470 estaciones del IDEAM. No es un caudal de diseño. Se abstiene (422) en la "
                         "Amazonía, donde las curvas de dos periodos se cruzan y en ríos a los que les falta agua. Para áreas < 80 ha use /aquai/hidrologia (método racional, "
                         "Res. 0330 Art. 135).")
@limiter.limit("30/minute")
def endpoint_caudal_regional(request: Request, req: cr.SolicitudCaudalRegional,
                             user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return cr.caudal_regional(req)
    except cr.AbstencionCaudal as e:
        raise HTTPException(status_code=422, detail=f"ABSTENCIÓN: {e}")


@router.post("/hidrologia/caudal-minimo", response_model=cm.CaudalMinimo,
             summary="Caudal mínimo Q95 de TAMIZAJE en ríos permanentes sin aforo (CANDIDATA, #1568)",
             description="Caudal que el río supera el 95 % de los días, con área, lluvia anual y lluvia de los tres meses más secos. Su intervalo del 90 % cubrió "
                         "el 90 % en 161 estaciones no usadas. No es el caudal ambiental y no reemplaza el aforo ni lo que exija la autoridad ambiental. "
                         "Se abstiene (422) si el río se seca o la cuenca se sale del rango calibrado.")
@limiter.limit("30/minute")
def endpoint_caudal_minimo(request: Request, req: cm.SolicitudCaudalMinimo, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return cm.caudal_minimo(req)
    except cr.AbstencionCaudal as e:
        raise HTTPException(status_code=422, detail=f"ABSTENCIÓN: {e}")


@router.post("/verificar/res0330", response_model=motor_aquai.VerificacionRes0330Response,
             summary="Verificar requisitos de la Res. 0330/2017 (cámaras de caída, SUDS) con vigencia")
@limiter.limit("30/minute")
def endpoint_verificar_res0330(request: Request, req: motor_aquai.VerificacionRes0330Request, user: AuthenticatedUser = Depends(get_current_user)):
    return motor_aquai.verificar_res0330(req.desnivel_caida_m, req.diametro_entrada_mm, req.reduccion_pico_suds_pct, req.suds_viable)


@router.get(
    "/hidrologia/estaciones-ideam",
    response_model=sal.EstacionesIdeamResponse,
    summary="Estaciones IDEAM cercanas al proyecto (dato real de referencia)",
)
@limiter.limit("30/minute")
def endpoint_estaciones_ideam(
    request: Request,
    municipio: str,
    departamento: str | None = None,
    user: AuthenticatedUser = Depends(get_current_user),
):
    """Consulta el catálogo nacional de estaciones del IDEAM (datos abiertos,
    datos.gov.co) para el municipio/departamento del proyecto. Es información
    de REFERENCIA para que el ingeniero verifique qué estaciones reales
    existen cerca y qué miden (pluviométrica, climatológica, limnigráfica) —
    NO reemplaza las curvas IDF regionales oficiales que usa /aquai/hidrologia
    para el caudal de diseño (esas son series estadísticas de eventos
    extremos ya validadas, no observaciones crudas puntuales)."""
    try:
        estaciones = ideam_client.buscar_estaciones(
            departamento=departamento, municipio=municipio, limit=15
        )
    except Exception as e:
        log.warning("IDEAM (datos.gov.co) no disponible: %s", e)
        raise HTTPException(status_code=502, detail="IDEAM (datos.gov.co) no disponible en este momento; intenta más tarde.")
    return {
        "municipio": municipio,
        "departamento": departamento,
        "total_estaciones": len(estaciones),
        "estaciones": estaciones,
        "nota": (
            "Fuente: Catálogo Nacional de Estaciones del IDEAM, datos abiertos "
            "(datos.gov.co). Uso de referencia para el ingeniero — no reemplaza "
            "las curvas IDF regionales oficiales usadas en el cálculo de "
            "caudal de diseño."
        ),
    }


@router.get(
    "/hidrologia/precipitacion-ideam",
    response_model=sal.PrecipitacionIdeamResponse,
    summary="Observaciones recientes de precipitación IDEAM (dato real, sin validar)",
)
@limiter.limit("30/minute")
def endpoint_precipitacion_ideam(
    request: Request,
    municipio: str,
    limit: int = 50,
    user: AuthenticatedUser = Depends(get_current_user),
):
    """Observaciones crudas de precipitación (mm) del IDEAM para el
    municipio dado — dato en tiempo casi real, SIN validar oficialmente por
    IDEAM (aclaración obligatoria de la propia fuente). Útil para dar
    contexto de campo, no para sustituir la intensidad de diseño I (mm/h)
    de la curva IDF regional que calcula /aquai/hidrologia."""
    limit = max(1, min(limit, 500))
    try:
        obs = ideam_client.precipitacion_por_municipio(municipio, limit=limit)
    except Exception as e:
        log.warning("IDEAM (datos.gov.co) no disponible: %s", e)
        raise HTTPException(status_code=502, detail="IDEAM (datos.gov.co) no disponible en este momento; intenta más tarde.")
    return {
        "municipio": municipio,
        "total_observaciones": len(obs),
        "observaciones": obs,
        "nota": (
            "Fuente: IDEAM, datos abiertos (datos.gov.co), NO validados "
            "oficialmente. Dato de referencia/contexto — el caudal de diseño "
            "de /aquai/hidrologia usa las curvas IDF regionales embebidas "
            "(método histórico del RAS 2000, sin cita verificable a un estudio "
            "IDEAM), no esta observación cruda."
        ),
    }


@router.get(
    "/hidrologia/caudal-ideam",
    response_model=sal.CaudalIdeamResponse,
    summary="Caudal medio mensual reciente de ríos IDEAM (contexto de riesgo de inundación)",
)
@limiter.limit("30/minute")
def endpoint_caudal_ideam(
    request: Request,
    municipio: str,
    departamento: str | None = None,
    user: AuthenticatedUser = Depends(get_current_user),
):
    """Caudal medio mensual (m³/s) reciente de estaciones hidrológicas
    (Limnimétrica/Limnigráfica) del IDEAM cercanas al municipio dado —
    series históricas reales descargadas en vivo del bucket público del
    IDEAM (ver packages/structai/ideam_client.py, verificado en vivo
    2026-08-22). Útil como contexto de riesgo de inundación (un caudal muy
    por encima de lo típico para ese mes/río es indicio de crecida) — NO es
    una alerta oficial ni reemplaza el monitoreo del IDEAM/UNGRD. La red
    hidrológica es más rala que la de precipitación: es normal que un
    municipio sin río monitoreado directamente devuelva lista vacía."""
    try:
        registros = ideam_client.caudal_por_municipio(municipio, departamento)
    except Exception as e:
        log.warning("IDEAM (bucket S3 público) no disponible: %s", e)
        raise HTTPException(status_code=502, detail="IDEAM (bucket S3 público) no disponible en este momento; intenta más tarde.")
    return {
        "municipio": municipio,
        "departamento": departamento,
        "total_registros": len(registros),
        "registros": registros,
        "nota": (
            "Fuente: IDEAM, bucket público de datos abiertos hidrológicos. "
            "Contexto de riesgo de inundación, NO una alerta oficial — para "
            "eso consulta directamente al IDEAM/UNGRD."
        ),
    }


@router.post("/hidraulica/manning", response_model=motor_aquai.ManningResponse, summary="Manning — alcantarillado a gravedad")
@limiter.limit("30/minute")
def endpoint_manning(request: Request, req: motor_aquai.ManningRequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_aquai.calcular_manning(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/hidraulica/ariete", response_model=motor_aquai.ArieteResponse, summary="Golpe de ariete (Joukowski)")
@limiter.limit("30/minute")
def endpoint_ariete(request: Request, req: motor_aquai.ArieteRequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_aquai.calcular_ariete(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/hidraulica/bombeo", response_model=motor_aquai.BombeoResponse, summary="Estación de bombeo — TDH, potencia y NPSH")
@limiter.limit("30/minute")
def endpoint_bombeo(request: Request, req: motor_aquai.BombeoRequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_aquai.calcular_bombeo(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/saneamiento/ptap", response_model=sal.ResultadoPTAP, response_model_exclude_unset=True,
             summary="Dimensionar PTAP (contrato ResultadoMotor; detalle en `valor`)")
@limiter.limit("30/minute")
def endpoint_ptap(request: Request, req: motor_aquai.PTAPRequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_aquai.ptap_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/saneamiento/ptar", response_model=sal.ResultadoPTAR, response_model_exclude_unset=True,
             summary="Dimensionar PTAR (contrato ResultadoMotor; detalle en `valor`)")
@limiter.limit("30/minute")
def endpoint_ptar(request: Request, req: motor_aquai.PTARRequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_aquai.ptar_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/saneamiento/lagunas", response_model=sal.ResultadoLagunas, response_model_exclude_unset=True,
             summary="Sistema lagunar en serie: anaerobia, facultativa y maduración óptimas (Res. 0330)")
@limiter.limit("20/minute")
def endpoint_lagunas(request: Request, req: motor_aquai.SolicitudLagunas, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_aquai.lagunas_contrato(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/tarifas/calcular", response_model=motor_aquai.TarifaResponse, summary="Tarifas CRA por estrato")
@limiter.limit("30/minute")
def endpoint_tarifa(request: Request, req: motor_aquai.TarifaRequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_aquai.calcular_tarifa(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/sui/reporte", response_model=motor_aquai.ReporteSUIResponse, summary="Estructura de reporte para el portal SUI")
@limiter.limit("30/minute")
def endpoint_reporte_sui(request: Request, req: motor_aquai.ReporteSUIRequest, user: AuthenticatedUser = Depends(get_current_user)):
    try:
        return motor_aquai.generar_reporte_sui(req)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))


@router.post("/reporte/memoria", response_class=FileResponse, summary="Generar memoria de cálculo en PDF",
             responses={200: {"content": {"application/pdf": {}}, "description": "Memoria de cálculo en PDF"}})
@limiter.limit("20/minute")
def endpoint_memoria_pdf(request: Request, req: motor_aquai.SolicitudMemoria, user: AuthenticatedUser = Depends(get_current_user)):
    """
    Recibe los DATOS DE ENTRADA de cada módulo (los mismos de su endpoint), los calcula con el motor y escribe la memoria.
    No acepta resultados ya calculados: lo que imprime la memoria es siempre lo que da el motor con esas entradas (#1199).
    """
    ruta = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False, prefix="aquai_memoria_") as tmp:
            ruta = tmp.name
        motor_aquai_pdf = sys.modules.get("motor_aquai.pdf_memoria")
        if motor_aquai_pdf is None:
            import importlib
            motor_aquai_pdf = importlib.import_module("motor_aquai.pdf_memoria")
        motor_aquai_pdf.generar_memoria_pdf(req, ruta)

        # Solo letras ASCII, dígitos, _ y - en el nombre: el municipio llega del cliente y va a una cabecera HTTP.
        municipio = re.sub(r"[^A-Za-z0-9_-]+", "_", req.meta.municipio or "proyecto")[:60]
        nombre_archivo = f"AquAI_Memoria_{municipio}_{datetime.now().strftime('%Y%m%d')}.pdf"
        return FileResponse(
            path=ruta, media_type="application/pdf", filename=nombre_archivo,
            headers={"Content-Disposition": f'attachment; filename="{nombre_archivo}"'},
            background=BackgroundTask(_borrar_temporal, ruta),
        )
    except ValueError as ex:                       # un módulo se abstuvo o sus datos no son válidos
        _borrar_temporal(ruta)
        raise HTTPException(status_code=422, detail=str(ex))
    except Exception as ex:
        if ruta:
            _borrar_temporal(ruta)
        log.error("Error generando la memoria PDF: %s", ex, exc_info=True)
        raise HTTPException(status_code=500, detail="Error interno al generar la memoria PDF. Ya quedó registrado; intenta de nuevo.")
