"""Motor-AquAI: esquemas de SALIDA declarados (#356) para los endpoints que aún devolvían un dict libre.

Los cálculos (población, caudales, hidráulica, …) ya tenían su *Response en schemas*.py. Aquí quedan la salud, las
tres consultas al IDEAM y el `valor` totalmente tipado de PTAP, PTAR y lagunas (subclases de ResultadoMotor, con
`extra="forbid"`: una clave nueva del motor sin declarar hace fallar la prueba en vez de perderse en silencio). Las filas del IDEAM se dejan como
diccionarios: son registros crudos de datos abiertos (datos.gov.co y el bucket hidrológico) cuyas columnas define la
fuente, no StructAI; el esquema declara el sobre (municipio, total, nota) y que es una lista de registros.

apps/api/tests/test_router_aquai_salida.py compara la salida de antes con la respuesta tipada.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

from .schemas_saneamiento import PTAPResponse, PTARResponse  # noqa: E402


class SaludAquAI(BaseModel):
    estado: str
    motor: str
    norma_base: str
    referencia_historica: str


class EstacionesIdeamResponse(BaseModel):
    municipio: str
    departamento: Optional[str]
    total_estaciones: int
    estaciones: List[Dict[str, Any]] = Field(description="Registros del Catálogo Nacional de Estaciones del IDEAM, "
                                                          "con las columnas de la fuente")
    nota: str


class PrecipitacionIdeamResponse(BaseModel):
    municipio: str
    total_observaciones: int
    observaciones: List[Dict[str, Any]] = Field(description="Observaciones crudas del IDEAM, sin validar por la fuente")
    nota: str


class CaudalIdeamResponse(BaseModel):
    municipio: str
    departamento: Optional[str]
    total_registros: int
    registros: List[Dict[str, Any]] = Field(description="Caudal medio mensual por estación, con las columnas de la "
                                                        "fuente")
    nota: str


# ── Saneamiento: valor totalmente tipado (#356) ─────────────────────────────

class _Valor(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


# PTAP: cada unidad trae sus propias dimensiones y parámetros (ptap.py). La unión se resuelve por las claves.

class _UnidadPTAP(_Valor):
    nombre: str
    norma_ref: str
    advertencias: List[str] = []


class DimDosificacion(_Valor):
    dosis_tipica_mg_l: float
    rango_mg_l: str = Field(description="Rango de dosis, texto «mín–máx»")


class ParDosificacion(_Valor):
    coagulante: str
    consumo_kg_dia: float
    consumo_kg_mes: float
    punto_aplicacion: str


class UnidadDosificacion(_UnidadPTAP):
    dimensiones: DimDosificacion
    parametros_diseno: ParDosificacion


class DimFloculador(_Valor):
    volumen_total_m3: float
    n_camaras: int
    vol_camara_m3: float


class ParFloculador(_Valor):
    tiempo_retencion_min: float
    gradiente_G_s: float
    Camp_number_GT: float


class UnidadFloculador(_UnidadPTAP):
    dimensiones: DimFloculador
    parametros_diseno: ParFloculador


class DimSedimentador(_Valor):
    area_m2: float
    largo_m: float
    ancho_m: float
    profundidad_m: float
    volumen_m3: float


class ParSedimentador(_Valor):
    tasa_superficial_m3_m2_dia: float
    tiempo_retencion_h: float
    tipo: Literal["laminar", "convencional"]


class UnidadSedimentador(_UnidadPTAP):
    dimensiones: DimSedimentador
    parametros_diseno: ParSedimentador


class DimFiltros(_Valor):
    n_filtros: int
    area_total_m2: float
    area_filtro_m2: float
    lado_filtro_m: float


class ParFiltros(_Valor):
    tasa_filtracion_m3_m2_dia: float
    profundidad_lecho_arena_m: float
    profundidad_antracita_m: float
    ciclo_lavado_h: float
    duracion_lavado_min: float


class UnidadFiltros(_UnidadPTAP):
    dimensiones: DimFiltros
    parametros_diseno: ParFiltros


class DimDesinfeccion(_Valor):
    vol_tanque_contacto_m3: float
    t_contacto_min: float


class ParDesinfeccion(_Valor):
    CT_requerido_mg_min_l: float
    dosis_cloro_mg_l: float
    cloro_residual_red_mg_l: str = Field(description="Rango, texto «mín–máx»")
    consumo_cloro_kg_dia: float
    pH_optimo_desinfeccion: str


class UnidadDesinfeccion(_UnidadPTAP):
    dimensiones: DimDesinfeccion
    parametros_diseno: ParDesinfeccion


UnidadPTAPTipada = Union[UnidadDosificacion, UnidadFloculador, UnidadSedimentador, UnidadFiltros, UnidadDesinfeccion]


class ValorPTAP(PTAPResponse):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    unidades: List[UnidadPTAPTipada]
    borde_dominio: List[str]


class ResultadoPTAP(ResultadoMotor):
    valor: ValorPTAP


# PTAR: el dimensionamiento depende de la tecnología (ptar.py).

class _DimPTAR(_Valor):
    eficiencia_dbo_pct: float
    eficiencia_sst_pct: float
    norma_ref: str


class DimUASB(_DimPTAR):
    tecnologia: Literal["UASB"]
    area_m2: float
    altura_util_m: float
    volumen_m3: float
    trh_h: float
    velocidad_ascensional_m_h: float
    nota: str


class DimLodosActivados(_DimPTAR):
    tecnologia: Literal["Lodos activados — aireación extendida"]
    volumen_reactor_m3: float
    trh_h: float
    f_m_d: float
    carga_volumetrica_kg_m3_d: float
    cumple_tabla36: bool
    volumen_minimo_tabla36_m3: float
    SRT_dias: float
    MLSS_mg_l: float
    produccion_lodos_kg_sst_dia: float
    dbo_efluente_mg_l: float


class DimFiltroPercolador(_DimPTAR):
    tecnologia: Literal["Filtro percolador de tasa intermedia"]
    volumen_medio_filtrante_m3: float
    profundidad_m: float
    area_m2: float
    relacion_recirculacion: float
    carga_hidraulica_m3_m2_dia: float
    carga_organica_kg_dbo_m3_dia: float


class DimLagunaFacultativa(_DimPTAR):
    tecnologia: Literal["Laguna facultativa de estabilización"]
    area_ha: float
    area_m2: float
    profundidad_m: float
    volumen_m3: float
    trh_dias: float
    carga_superficial_kg_dbo_ha_dia: float


class ValorPTAR(PTARResponse):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    dimensionamiento: Union[DimUASB, DimLodosActivados, DimFiltroPercolador, DimLagunaFacultativa] = Field(
        description="Dimensiones y parámetros del sistema seleccionado; la forma depende de `tecnologia`")
    borde_dominio: List[str]


class ResultadoPTAR(ResultadoMotor):
    valor: ValorPTAR


# Lagunas en serie (lagunas.py): cada tipo de laguna trae sus claves.

class _Laguna(_Valor):
    cantidad: int
    area_m2: float
    profundidad_m: float
    profundidad_total_m: float = Field(description="Profundidad útil más borde libre")
    volumen_m3: float
    trh_d: float


class LagunaAnaerobia(_Laguna):
    tipo: Literal["anaerobia"]
    carga_volumetrica_g_m3_d: float
    dbo5_entrada_mg_l: float
    dbo5_salida_mg_l: float


class LagunaFacultativa(_Laguna):
    tipo: Literal["facultativa"]
    carga_superficial_kg_ha_d: float
    dbo5_entrada_mg_l: float
    dbo5_salida_mg_l: float


class LagunaMaduracion(_Laguna):
    tipo: str = Field(pattern=r"^maduracion_\d+$", description="maduracion_1, maduracion_2, …")
    coliformes_entrada_nmp_100ml: float
    coliformes_salida_nmp_100ml: float


class LimitesRes0631(_Valor):
    DBO5: float
    SST: float
    DQO: float


class LodosLagunas(_Valor):
    laguna_receptora: str
    acumulacion_m3_ano: float
    periodo_remocion_anos: float = Field(description="Escenario: 50 % del volumen de la receptora / acumulación anual. "
                                                     "No es verificación medida (#754)")
    criterio: str
    estado: Literal["escenario_planificacion", "escenario_sin_trazabilidad"]
    origen_tasa: Literal["medida", "bibliografica"]
    periodo_min_proyecto_anos: Optional[float]
    cumple_criterio_proyecto: Optional[bool] = Field(description="None si el proyecto no fijó criterio; no es norma")


class ConstantesLagunas(_Valor):
    kT_coliformes_d: float
    k1_dbo_facultativa_d: float
    lambda_s_mara_kg_ha_d: float
    theta_carga_maduracion_d: float


class ValorLagunas(_Valor):
    lagunas: List[Union[LagunaAnaerobia, LagunaFacultativa, LagunaMaduracion]]
    n_lagunas_maduracion: int
    area_espejo_total_m2: float
    dbo5_efluente_mg_l: float
    coliformes_efluente_nmp_100ml: float
    cumple_objetivo_coliformes: bool
    limites_res0631_mg_l: LimitesRes0631
    cumple_res0631_dbo5: bool
    lodos: LodosLagunas
    constantes: ConstantesLagunas
    borde_dominio: List[str]


class ResultadoLagunas(ResultadoMotor):
    valor: ValorLagunas
