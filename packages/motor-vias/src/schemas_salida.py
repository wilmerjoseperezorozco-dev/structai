"""Motor-Vías: esquemas de SALIDA declarados (#356).

Copian campo por campo lo que hoy devuelven las funciones de __init__.py (dataclasses.asdict o dicts armados a mano).
No cambian ningún valor: apps/api/tests/test_router_vias_salida.py compara la salida cruda del motor con la respuesta
tipada del endpoint, y deben ser idénticas (un response_model descarta en silencio los campos que no declara).

Si una función del motor agrega un campo, hay que agregarlo aquí; la prueba lo detecta.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from .topografia import EstandarNivelacion

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402


class SaludVias(BaseModel):
    estado: str
    motor: str
    norma_base: str


# ── Diseño, pavimentos, mantenimiento y topografía ─────────────────────────

class DisenoGeometricoResponse(BaseModel):
    cumple: bool
    mensaje: str
    restricciones_aplicadas: List[Dict[str, Any]]
    sugerencias: List[str]
    resultados: Dict[str, ResultadoMotor]


class TransitoDiseno(BaseModel):
    modo: Literal["esal_declarado", "tpd_con_n_y_r", "tpd_y_factor_proyeccion"] = Field(description="Fuente del ESAL de diseño")
    esals_millones: float = Field(description="Ejes equivalentes de 8,2 t acumulados (millones) con que se diseñó")
    factor_acumulado: Optional[float] = Field(description="Años equivalentes de tránsito; null si el ESAL se declaró")
    fraccion_camiones: Optional[float] = Field(description="Supuesta por banda de TPD; null si el ESAL se declaró")


class PavimentoResponse(BaseModel):
    tipo_pavimento: str
    espesor_total: float
    espesor_rodadura: float
    espesor_base: float
    espesor_subbase: float
    numero_estructural: float
    espesor_equivalente_concreto: float
    cumple: bool
    mensaje: str
    restricciones: List[Dict[str, Any]]
    sugerencias: List[str]
    transito: TransitoDiseno
    resultados: Dict[str, ResultadoMotor]


class MantenimientoResponse(BaseModel):
    tipo_via: str
    tipo_mantenimiento: str
    deterioro_tipo: str
    gravedad: str
    prioridad: str
    intervencion_recomendada: str
    actividades: List[str]
    urgencia: str
    cumple: bool
    mensaje: str
    restricciones: List[Dict[str, Any]]
    sugerencias: List[str]


class CierreNivelacionResponse(BaseModel):
    error_medido_mm: float
    error_permisible_mm: float
    distancia_km: float
    estandar: EstandarNivelacion
    cumple: bool
    holgura_mm: float


# ── NTC materiales, parte 1 (dicts armados a mano) ──────────────────────────

class _VeredictoNTC(BaseModel):
    datos_no_evaluados: Dict[str, Any] = Field(description="Datos recibidos que esta verificación no compara con ningún requisito: "
                                                           "el veredicto no los cubre")
    id: str
    fallas: List[str]
    veredicto: str


class ResistenciaEdad(BaseModel):
    edad_dias: int
    valor_mpa: Optional[float]
    minimo_mpa: float
    cumple: bool


class NTC2017Response(_VeredictoNTC):
    aplicacion: str
    espesor_mm: float
    espesor_minimo_mm: Optional[float]
    resistencia_flexion_mpa: float
    absorcion_pct: float
    absorcion_max_pct: float


class NTC4342Response(_VeredictoNTC):
    tipo: str
    retencion_asfaltica_l_m2: float
    composicion_pct: float


class NTC121Response(_VeredictoNTC):
    tipo: str
    resistencias_por_edad: List[ResistenciaEdad]
    fraguado_inicial_min: float
    expansion_autoclave_pct: float


class NTC1299Response(_VeredictoNTC):
    tipo: str
    clasificacion: Optional[str]
    reduccion_agua: Optional[str]
    efecto_fraguado: Optional[str]
    equivalencia_astm: str


class NTC1362Response(_VeredictoNTC):
    tipo: str
    resistencias_por_edad: List[ResistenciaEdad]
    blancura_pct: float
    fraguado_inicial_min: float
    expansion_autoclave_pct: float
    incluida_nsr10: bool


class NTC3459Response(_VeredictoNTC):
    fuente: str
    requiere_ensayo_adicional: bool
    sulfatos_mg_l: float
    cloruros_mg_l: float
    ph: float


class NTC3493Response(_VeredictoNTC):
    clase: str
    suma_oxidos_pct: float
    suma_oxidos_minima_pct: float
    perdida_ignicion_pct: float
    tolerancia_loi_aplicada: bool
    retencion_malla_325_pct: float


# ── NTC materiales, parte 2 (dataclasses ResultadoVerificacionNTC*) ─────────

class _VerificacionNTC(BaseModel):
    datos_no_evaluados: Dict[str, Any] = Field(description="Datos recibidos que esta verificación no compara con ningún requisito: "
                                                           "el veredicto no los cubre")
    cumple: bool
    requisitos: List[Dict[str, Any]]
    mensaje: str
    timestamp: str


class NTC3502Response(_VerificacionNTC):
    aditivo: str


class NTC3760Response(_VerificacionNTC):
    pigmento: str


class NTC4018Response(_VerificacionNTC):
    escoria: str


class NTC4024Response(_VerificacionNTC):
    muestra: str
    alcance: Literal["muestreo_y_registro_de_ensayos"] = Field(
        "muestreo_y_registro_de_ensayos", description="`cumple` cubre solo muestreo y registro de ensayos (#970)")
    conformidad_producto: Optional[bool] = Field(
        None, description="Siempre None: la aceptación del producto es de su norma de producto, no de NTC 4024")
    nota_conformidad: str = ""


class NTC4924Response(_VerificacionNTC):
    material: str


class NTC5147Response(_VerificacionNTC):
    muestra: str


class NTC6008Response(BaseModel):
    termino: str
    encontrado: bool
    explicacion: str
    mensaje: str
    timestamp: str
