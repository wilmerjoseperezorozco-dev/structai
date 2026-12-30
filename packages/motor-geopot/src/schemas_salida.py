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
from typing import Any, Dict, List, Literal, Optional, Tuple, Union

from pydantic import BaseModel, ConfigDict, Field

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
    desv_std_MPa: Optional[float] = Field(description="None con un solo cilindro: no hay dispersión que medir")
    cv_pct: Optional[float]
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


class EnsayoResistencia(BaseModel):
    """Ensayo de C.5.6.2.4: promedio de ≥2 cilindros de 150×300 o ≥3 de 100×200 de la misma muestra (#524 F0)."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    muestra: str
    fecha_colada: str
    n_cilindros: int
    formato: Literal["150x300", "100x200"]
    secuencia: Optional[int] = Field(None, description="Orden de toma dentro del día; null si no se declaró")
    fc_MPa: float


class CriterioFcMin(BaseModel):
    """f'c mínimo NSR-10 con la cláusula aplicada (#1008)."""
    fc_min_MPa: float
    numeral: str
    capacidad_disipacion: Literal["DMI", "DMO", "DES"]
    capacidad_declarada: bool = Field(description="False = se usó la mínima que la zona permite (Tabla A.3-3)")
    motivo: str
    depende_de_capacidad: bool = Field(description="True = el mínimo depende de la capacidad sin declarar (zona baja: 17 o "
                                                   "21 MPa) (#1162)")
    excepcion_muros_declarada_por_usuario: bool = Field(description="La excepción de C.21.1.4.2 para muros de carga "
                                                                    "hasta 3 pisos es declaración del usuario, no "
                                                                    "verificada por el motor")


class Conformidad(BaseModel):
    fc_diseno_MPa: float
    fc_min_nsr10_MPa: float
    criterio_fc_min: CriterioFcMin
    zona_sismica: str
    cilindros_28d: int
    ensayos: List[EnsayoResistencia] = Field(default_factory=list)
    criterio_1_ok: Optional[bool] = Field(description="C.5.6.3.3(a); null si hay menos de 3 ensayos o si depende del orden de muestras del mismo día")
    criterio_2_ok: Optional[bool] = Field(description="C.5.6.3.3(b); null si no hay ensayos")
    fallas: List[str]
    notas: List[str] = Field(default_factory=list)
    proyeccion_28d: Proyeccion28d
    aceptacion_ensayos_c5633: Literal["cumple", "no_cumple", "no_evaluable"] = Field(
        description="Solo la aceptación de los ensayos (C.5.6.3.3), sin el mínimo normativo de f'c (#1162)")
    estado_minimo_nsr10: Literal["cumple", "no_cumple", "no_evaluable"] = Field(
        description="f'c de diseño frente al mínimo C.5.1.1 / C.21.1.4.2; no_evaluable sin capacidad en zona baja")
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
    maximo_definido: Optional[bool] = Field(None, description="False si los puntos no encierran un máximo (#789)")
    advertencia: Optional[str] = None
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


class CBRResponse(BaseModel):
    id: str
    cbr_254_pct: float = Field(..., alias="cbr_2.54mm_%")
    cbr_508_pct: float = Field(..., alias="cbr_5.08mm_%")
    cbr_diseno_pct: float = Field(..., alias="cbr_diseno_%")
    criterio_cbr: Literal["2.54mm", "2.54mm_requiere_repeticion", "5.08mm_confirmado_por_repeticion",
                          "2.54mm_repeticion_no_confirma"] = Field(
        description="INV E-148-13 §9.2: penetración que define el CBR de diseño (#791)")
    requiere_repeticion: bool = Field(description="CBR(5,08) > CBR(2,54) sin ensayo repetido: se usó 2,54 mm (#791)")
    clasificacion: str
    densidad_seca: float
    humedad_pct: float = Field(..., alias="humedad_%")
    condicion: str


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
    datos_no_evaluados: Dict[str, Any] = Field(description="Datos recibidos que esta verificación no compara con ningún requisito: "
                                                           "el veredicto no los cubre")
    id: str
    uso: str
    densidad_sss_gcm3: float
    densidad_aparente_gcm3: float
    absorcion_pct: float
    perdida_LA_pct: Optional[float]
    fallas: List[str]
    pendientes: List[str] = Field(description="Requisitos sin ensayo: mientras haya alguno no se declara el cumplimiento")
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
    fcr_MPa: float = Field(description="Resistencia promedio requerida sin historial, Tabla C.5.3.2.2 (#524 F0)")
    zona_sismica: str
    nota_nsr10: str
    criterio_fc_min: CriterioFcMin
    estado_minimo_nsr10: Literal["cumple", "no_cumple", "no_evaluable"] = Field(
        description="Mínimo de f'c del valor dosificado; no_evaluable = la mezcla no implica conformidad estructural")
    relacion_a_c: float
    slump_mm: float
    tma_mm: float
    proporciones_por_m3: ProporcionesM3
    relacion_masa: RelacionMasa
    volumen_grueso_varillado_m3: float = Field(description="m³ de grava seca y varillada por m³ de concreto (tabla del ACI 211.1)")
    aire_atrapado_pct: float
    supuestos: List[str] = Field(description="Datos de los agregados que no se declararon y se supusieron")
    nota_diseno: str


# ── Resistencia al corte: corte directo y triaxial (#447) ───────────────────

class _ValorCorte(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class EnvolventeMohrCoulomb(_ValorCorte):
    c_kpa: float = Field(description="Cohesión (en efectivos si la envolvente es efectiva)")
    phi_grados: float
    se_c_kpa: Optional[float] = Field(None, description="Error estándar de c; ausente con 2 puntos (ajuste exacto)")
    se_phi_grados: Optional[float] = Field(None, description="Error estándar de φ (método delta)")
    r2: Optional[float] = None
    n: int
    metodo: str
    cohesion_impuesta: bool = Field(description="True si c = 0 fue declarado o es el ajuste informativo por el origen")


class ResistenciaParaMotores(_ValorCorte):
    """F4: los nombres de campo son los mismos de los esquemas de entrada de geotecnia y pilotes."""
    condicion: Literal["drenada", "no_drenada", "total"]
    c_kpa: float
    phi_deg: float
    su_kpa: Optional[float] = None
    se_c_kpa: Optional[float] = None
    se_phi_deg: Optional[float] = None
    origen: str = Field(description="Ensayo, muestra, envolvente y método: trazabilidad al laboratorio")
    motores_que_lo_aceptan: List[str] = Field(description="Rutas cuyos rangos de entrada admiten estos valores")
    advertencias: List[str] = Field(default_factory=list, description="Reservas del ensayo que deben viajar con el dato (#447)")


class ValorCorteDirecto(_ValorCorte):
    id_muestra: str
    n_probetas: int
    pico: EnvolventeMohrCoulomb
    pico_por_origen: Optional[EnvolventeMohrCoulomb] = Field(None, description="Solo si c de pico salió negativo")
    residual: Optional[EnvolventeMohrCoulomb] = None
    residual_por_origen: Optional[EnvolventeMohrCoulomb] = None
    para_motores: Optional[ResistenciaParaMotores] = None


class CirculoMohr(_ValorCorte):
    sigma3_kpa: float
    sigma1_kpa: float
    centro_kpa: float = Field(description="p = (σ1 + σ3)/2")
    radio_kpa: float = Field(description="q = (σ1 − σ3)/2")


class ValorTriaxial(_ValorCorte):
    id_muestra: str
    tipo: Literal["UU", "CU", "CD"]
    n_ensayos: int
    circulos_totales: List[CirculoMohr]
    circulos_efectivos: Optional[List[CirculoMohr]] = None
    envolvente_total: Optional[EnvolventeMohrCoulomb] = Field(None, description="Solo CU")
    envolvente_total_por_origen: Optional[EnvolventeMohrCoulomb] = None
    envolvente_efectiva: Optional[EnvolventeMohrCoulomb] = Field(None, description="CD, o CU con presión de poros")
    envolvente_efectiva_por_origen: Optional[EnvolventeMohrCoulomb] = None
    su_kpa: Optional[float] = Field(None, description="Solo UU: resistencia no drenada promedio")
    su_desviacion_kpa: Optional[float] = None
    para_motores: Optional[ResistenciaParaMotores] = None


class ResultadoCorteDirecto(ResultadoMotor):
    valor: ValorCorteDirecto


class ResultadoTriaxial(ResultadoMotor):
    valor: ValorTriaxial


# ── Consolidación (#447 F3) ─────────────────────────────────────────────────

class CompresibilidadConsolidacion(_ValorCorte):
    cc: float
    se_cc: Optional[float] = None
    r2_tramo_virgen: Optional[float] = None
    puntos_tramo_virgen: int
    cr: Optional[float] = None
    origen_cr: Optional[str] = None
    sigma_p_casagrande_kpa: Optional[float] = None
    sigma_p_pacheco_silva_kpa: Optional[float] = None
    sigma_p_kpa: Optional[float] = Field(None, description="El menor de los dos métodos (regla conservadora)")
    ocr: Optional[float] = None


class CvEscalon(_ValorCorte):
    sigma_v_kpa: float
    altura_drenaje_mm: float
    t90_taylor_min: Optional[float] = None
    cv_taylor_m2_dia: Optional[float] = None
    t50_casagrande_min: Optional[float] = None
    cv_casagrande_m2_dia: Optional[float] = None


class ConsolidacionParaMotores(_ValorCorte):
    """F4: mismos nombres que EstratoArcilla de geotecnia y EstratoCompresible de pilotes."""
    sigma_p_kpa: float
    cc: float
    cr: Optional[float] = None
    e0: float
    cv_m2_dia: Optional[float] = None
    se_cc: Optional[float] = None
    sigma_p_rango_kpa: List[float] = Field(description="σ'p de cada método disponible")
    origen: str
    motores_que_lo_aceptan: List[str]
    advertencias: List[str] = Field(default_factory=list, description="Reservas del ensayo que deben viajar con el dato (#447)")


class ValorConsolidacion(_ValorCorte):
    id_muestra: str
    e0: float
    compresibilidad: CompresibilidadConsolidacion
    cv_por_escalon: List[CvEscalon]
    para_motores: Optional[ConsolidacionParaMotores] = None


class ResultadoConsolidacion(ResultadoMotor):
    valor: ValorConsolidacion

# ── Movimiento de tierras: estados volumétricos (#1460) ─────────────────────

class RangoVolumen(_ValorCorte):
    minimo_m3: float
    maximo_m3: float


class EstadoVolumetrico(_ValorCorte):
    estado: Literal["banco", "suelto", "compactado"]
    volumen_m3: float
    densidad_seca_gcm3: float
    humedad_pct: Optional[float] = None
    masa_humeda_t: Optional[float] = Field(None, description="Masa con agua (t); solo si se dio la humedad del estado")
    saturacion_pct: Optional[float] = Field(None, description="Vacíos ocupados por agua (%); exige Gs y la humedad del estado")
    rango_80: Optional[RangoVolumen] = Field(None, description="Intervalo central del 80 %; exige las desviaciones estándar")


class ValorEstadosVolumetricos(_ValorCorte):
    estado_medido: Literal["banco", "suelto", "compactado"]
    masa_seca_t: float
    estados: List[EstadoVolumetrico]
    estados_sin_densidad: List[Literal["banco", "suelto", "compactado"]]
    expansion_banco_a_suelto_pct: Optional[float] = Field(None, description="Esponjamiento: aumento de volumen al excavar")
    banco_por_m3_compactado: Optional[float] = Field(None, description="m³ en banco por cada m³ de relleno compactado")
    suelto_por_m3_compactado: Optional[float] = Field(None, description="m³ sueltos por cada m³ de relleno compactado")


class ResultadoEstadosVolumetricos(ResultadoMotor):
    valor: ValorEstadosVolumetricos
