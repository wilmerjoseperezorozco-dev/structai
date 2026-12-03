"""Motor-GeoPot: esquemas de SALIDA declarados (#356).

Copian campo por campo lo que hoy devuelven las funciones de __init__.py. No cambian ningún valor:
apps/api/tests/test_router_geopot_salida.py compara la salida cruda del motor con la respuesta tipada del endpoint, y
deben ser idénticas (un response_model descarta en silencio los campos que no declara).

- Las claves con `%` o `.` (p. ej. `cbr_2.54mm_%`) se declaran con alias: el JSON no cambia.
- Las salidas que cambian de forma se declaran como unión (sísmica: municipio o departamento; USCS: grueso o fino).
- Las claves que solo aparecen a veces (verificación de campo del Proctor, pavimento del CBR, proyección a 28 días) se
  declaran opcionales y el endpoint usa `response_model_exclude_unset`, para no agregar `null` donde antes no había
  clave.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List, Literal, Optional, Tuple, Union

from pydantic import BaseModel, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402


class SaludGeoPot(BaseModel):
    estado: str
    motor: str
    norma_base: str


# ── Sísmica ────────────────────────────────────────────────────────────────

class SismicaMunicipio(BaseModel):
    tipo: Literal["municipio"]
    codigo_dane: str
    municipio: str
    departamento: str
    aa: float
    av: float
    ae: Optional[float]
    ad: Optional[float]
    zona: str
    capacidad_minima: str
    modificado_por: Optional[str]
    fuente: str
    vigencia: str
    resultados: Dict[str, ResultadoMotor]


class ConteoZonasDepartamento(BaseModel):
    Baja: int
    Intermedia: int
    Alta: int


class SismicaDepartamento(BaseModel):
    tipo: Literal["departamento"]
    departamento: str
    municipios: int
    municipios_por_zona: ConteoZonasDepartamento
    aa_min: float
    aa_max: float
    av_min: float
    av_max: float
    requiere_municipio: bool
    mensaje: str
    fuente: str
    vigencia: str
    resultados: Dict[str, ResultadoMotor]


ZonaSismicaResponse = Union[SismicaMunicipio, SismicaDepartamento]


class ConteoZonas(BaseModel):
    alta: int
    intermedia: int
    baja: int


class ResumenZonasResponse(BaseModel):
    totales_municipios: ConteoZonas
    por_departamento: Dict[str, ConteoZonas]
    criterio: str
    fuente: str
    vigencia: str


# ── Concreto ───────────────────────────────────────────────────────────────

class EstadisticaEdad(BaseModel):
    edad_dias: int
    n: int
    fc_promedio_MPa: float
    fc_min_MPa: float
    fc_max_MPa: float
    desv_std_MPa: float
    cv_pct: float
    calidad_control: str


class CilindroResumen(BaseModel):
    id: str
    edad_dias: int
    diametro_mm: float
    area_mm2: float
    carga_kN: float
    fc_MPa: float
    fc_kgcm2: float


class SlumpResumen(BaseModel):
    id: str
    slump_mm: float
    clasificacion: str
    temperatura_C: float
    hora: str
    alerta: str


class Proyeccion28d(BaseModel):
    """Vacía si hay cilindros de 28 días o si no hay edades tempranas para proyectar."""
    desde_edad: Optional[int] = None
    fc_proyectado_MPa: Optional[float] = None
    cumple_diseno: Optional[bool] = None
    cumple_nsr10: Optional[bool] = None


class Conformidad(BaseModel):
    fc_diseno_MPa: float
    fc_min_nsr10_MPa: float
    zona_sismica: str
    cilindros_28d: int
    criterio_1_ok: bool
    criterio_2_ok: bool
    fallas: List[str]
    proyeccion_28d: Proyeccion28d
    veredicto: str


class ConcretoResponse(BaseModel):
    proyecto: str
    elemento: str
    fc_diseno_MPa: float
    zona_sismica: str
    fecha_informe: str
    estadisticas: Dict[int, EstadisticaEdad]
    cilindros: List[CilindroResumen]
    slumps: List[SlumpResumen]
    conformidad: Conformidad


# ── Suelos ─────────────────────────────────────────────────────────────────

class USCSGrueso(BaseModel):
    tipo: Literal["SUELO GRUESO"]
    simbolo_uscs: str
    nombre: str
    finos_pct: float
    gravas_pct: float
    arenas_pct: float
    cu: Optional[float]
    cc: Optional[float]
    ll: Optional[float]
    ip: Optional[float]
    norma: str


class USCSFino(BaseModel):
    tipo: Literal["SUELO FINO"]
    simbolo_uscs: str
    nombre: str
    finos_pct: float
    ll: float
    lp: float
    ip: float
    organico: Optional[bool]
    advertencias: List[str]
    norma: str


USCSResponse = Union[USCSGrueso, USCSFino]


class AASHTOResponse(BaseModel):
    grupo: str
    indice_grupo: int
    grupo_aashto: str
    aptitud_subrasante: str
    norma: str


class OptimoProctor(BaseModel):
    """Con menos de 3 puntos el motor devuelve solo `error`."""
    wopt_pct: Optional[float] = Field(None, alias="wopt_%")
    rdmax_gcm3: Optional[float] = None
    metodo: Optional[str] = None
    error: Optional[str] = None


class VerificacionCampo(BaseModel):
    densidad_campo_gcm3: Optional[float] = None
    densidad_max_gcm3: Optional[float] = None
    compactacion_pct: Optional[float] = None
    minimo_requerido_pct: Optional[float] = None
    cumple: Optional[bool] = None
    veredicto: Optional[str] = None
    error: Optional[str] = None


class ProctorResponse(BaseModel):
    id: str
    tipo: str
    puntos_ensayo: List[Tuple[float, float]]
    optimo: OptimoProctor
    verificacion_campo: Optional[VerificacionCampo] = None


class PavimentoReferencial(BaseModel):
    cbr_diseno_pct: float
    Mr_MPa: float
    SN_estimado: float
    espesor_base_cm_ref: float
    nota: str


class CBRResponse(BaseModel):
    id: str
    cbr_254_pct: float = Field(..., alias="cbr_2.54mm_%")
    cbr_508_pct: float = Field(..., alias="cbr_5.08mm_%")
    cbr_diseno_pct: float = Field(..., alias="cbr_diseno_%")
    clasificacion: str
    densidad_seca: float
    humedad_pct: float = Field(..., alias="humedad_%")
    condicion: str
    pavimento: Optional[PavimentoReferencial] = None


class GranulometriaResponse(BaseModel):
    id: str
    d10_mm: Optional[float]
    d30_mm: Optional[float]
    d60_mm: Optional[float]
    Cu: Optional[float]
    Cc: Optional[float]
    pasa_200_pct: Optional[float] = Field(..., alias="pasa_200_%")
    modulo_finura: Optional[float]


# ── Agregados y mezcla ─────────────────────────────────────────────────────

class AgregadoGruesoResponse(BaseModel):
    id: str
    uso: str
    densidad_sss_gcm3: float
    densidad_aparente_gcm3: float
    absorcion_pct: float
    perdida_LA_pct: Optional[float]
    fallas: List[str]
    veredicto: str


class AgregadoFinoResponse(BaseModel):
    id: str
    densidad_sss_gcm3: float
    absorcion_pct: float
    modulo_finura: float
    impurezas: str
    fallas: List[str]
    veredicto: str
    clasificacion_mf: str


class ProporcionesM3(BaseModel):
    agua_kg: float
    cemento_kg: float
    agregado_fino_kg: float
    agregado_grueso_kg: float


class RelacionMasa(BaseModel):
    cemento: float
    fino: float
    grueso: float
    agua: float


class MezclaACIResponse(BaseModel):
    fc_diseno_MPa: float
    zona_sismica: str
    nota_nsr10: str
    relacion_a_c: float
    slump_mm: float
    tma_mm: float
    proporciones_por_m3: ProporcionesM3
    relacion_masa: RelacionMasa
    nota_diseno: str
