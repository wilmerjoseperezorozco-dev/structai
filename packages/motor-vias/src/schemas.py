"""
Motor-Vías — Schemas Pydantic de entrada.
Las salidas están declaradas en schemas_salida.py (#356), campo por campo igual a lo que devuelven las funciones de
__init__.py; apps/api/tests/test_router_vias_salida.py verifica que no se pierda ninguno.
"""
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .diseno_geometrico import TipoVia as TipoViaGeometrico, Topografia as TopografiaGeometrico, TipoSuperficie
from .pavimentos import TipoPavimento, TipoVia as TipoViaPavimento
from .mantenimiento import TipoVia as TipoViaMantenimiento, TipoMantenimiento, TipoDeterioro, GravedadDeterioro
from .topografia import EstandarNivelacion
from .ntc_materiales_1 import (
    AplicacionAdoquin, TipoAdoquin as TipoAdoquinNTC2017,
    TipoGeotextil,
    TipoCemento,
    TipoAditivo,
    TipoCementoBlanco,
    FuenteAgua,
    ClaseAditivoMineral,
)
from .ntc_materiales_2 import (
    TipoAditivoAire,
    PresentacionPigmento, TipoPigmento,
    GradoEscoria,
    TipoPrefabricado,
    TipoAgregadoLiviano, TipoUnidadMamposteria,
    TipoMaterial,
)


# ── Diseño geométrico ───────────────────────────────────────────────────────

class DisenoGeometricoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    tipo_via: TipoViaGeometrico
    velocidad_diseno: float = Field(..., description="km/h, múltiplo de 10 entre 30 y 120")
    topografia: TopografiaGeometrico
    volumen_transito: int = Field(..., ge=0, le=500_000, description="TPD; no interviene en estas verificaciones")
    radio_curva: Optional[float] = Field(None, le=50_000, gt=0, description="metros")
    pendiente_longitudinal: Optional[float] = Field(None, ge=-100, le=100, description="%")
    peralte: Optional[float] = Field(None, ge=0, description="%; máximo 8 en primarias y secundarias y 6 en terciarias")
    ancho_carril: Optional[float] = Field(None, gt=0, description="metros")
    bombeo: Optional[float] = Field(None, ge=0, description="%")
    tipo_superficie: Optional[TipoSuperficie] = None


# ── Pavimentos ───────────────────────────────────────────────────────────────

class PavimentosRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    tipo_pavimento: TipoPavimento
    tipo_via: TipoViaPavimento
    tpd: int = Field(..., gt=0, description="Tránsito Promedio Diario")
    # 0 is retained only as an explicit sentinel for deriving ESAL from TPD;
    # the model validator below requires n/r or a projection factor in that case.
    esals_millones: float = Field(..., ge=0, allow_inf_nan=False, description="Ejes equivalentes de 8.2 t (millones)")
    cbr_subrasante: float = Field(..., gt=0, allow_inf_nan=False, description="CBR de la subrasante (%)")
    periodo_diseno_anios: Optional[int] = Field(None, gt=0, description="n, años de diseño")
    tasa_crecimiento_anual: Optional[float] = Field(None, ge=0, allow_inf_nan=False, description="r, fracción anual (0.025 = 2,5 %)")
    factor_proyeccion: Optional[float] = Field(None, gt=0, allow_inf_nan=False, description="Factor acumulado (años equivalentes) alternativo a n/r; no se combina con ellos")
    modulo_subrasante: Optional[float] = Field(None, gt=0, allow_inf_nan=False, description="MPa")
    ip_subrasante: Optional[float] = None
    temperatura_media: Optional[float] = Field(None, description="°C")
    espesor_subbase: Optional[float] = Field(None, gt=0, allow_inf_nan=False, description="cm")
    espesor_base: Optional[float] = Field(None, gt=0, allow_inf_nan=False, description="cm")
    modulo_subbase: Optional[float] = Field(None, gt=0, allow_inf_nan=False, description="MPa")
    modulo_base: Optional[float] = Field(None, gt=0, allow_inf_nan=False, description="MPa")
    espesor_rodadura: Optional[float] = Field(None, gt=0, allow_inf_nan=False, description="cm; si no se da, el mínimo por tránsito")
    # Pavimento rígido (ecuación AASHTO-93): k y S'c son obligatorios para concreto; el motor no los supone (#106)
    modulo_reaccion_k: Optional[float] = Field(None, gt=0, allow_inf_nan=False, description="k efectivo sobre el soporte de la losa, MPa/m")
    modulo_rotura_concreto: Optional[float] = Field(None, le=30, gt=0, allow_inf_nan=False, description="S'c a 28 días, MPa")
    modulo_elastico_concreto: Optional[float] = Field(None, gt=0, allow_inf_nan=False, description="Ec, MPa (por defecto 27 580)")
    coeficiente_transferencia_j: float = Field(3.2, gt=0, allow_inf_nan=False, description="J de AASHTO-93 (3,2 con dovelas)")
    coeficiente_drenaje_cd: float = Field(1.0, gt=0, allow_inf_nan=False, description="Cd de AASHTO-93")
    confiabilidad: Optional[float] = Field(None, ge=50, lt=100, description="R, % (por defecto según el tipo de vía)")
    serviciabilidad_final: float = Field(2.5, gt=0, lt=4.5, allow_inf_nan=False, description="pt (p0 = 4,5)")

    @model_validator(mode="after")
    def validar_fuente_transito(self):
        if self.factor_proyeccion is not None and (self.periodo_diseno_anios is not None or self.tasa_crecimiento_anual is not None):
            raise ValueError("factor_proyeccion y periodo_diseno_anios/tasa_crecimiento_anual son dos fuentes de la misma proyección: "
                             "informe solo una (#1201)")
        if self.esals_millones == 0:
            tiene_nr = self.periodo_diseno_anios is not None and self.tasa_crecimiento_anual is not None
            if not (tiene_nr or self.factor_proyeccion is not None):
                raise ValueError(
                    "ESAL=0 solo es válido como derivación desde TPD si se informa "
                    "periodo_diseno_anios+tasa_crecimiento_anual o factor_proyeccion"
                )
        if self.periodo_diseno_anios is not None and self.tasa_crecimiento_anual is None:
            raise ValueError("periodo_diseno_anios exige tasa_crecimiento_anual")
        if self.tasa_crecimiento_anual is not None and self.periodo_diseno_anios is None:
            raise ValueError("tasa_crecimiento_anual exige periodo_diseno_anios")
        return self


# ── Mantenimiento ────────────────────────────────────────────────────────────

class MantenimientoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    tipo_via: TipoViaMantenimiento
    tipo_mantenimiento: TipoMantenimiento
    deterioro_tipo: TipoDeterioro
    deterioro_gravedad: GravedadDeterioro
    area_afectada: Optional[float] = Field(None, ge=0, description="m²")
    profundidad: Optional[float] = Field(None, ge=0, le=1000, description="cm")
    longitud: Optional[float] = Field(None, ge=0, description="m, para grietas")
    ancho: Optional[float] = Field(None, ge=0, le=5000, description="mm, para grietas")
    indice_condicion: Optional[float] = Field(None, description="PCI (%)")
    volumen_transito: Optional[int] = Field(None, description="TPD")


# ── Topografía ───────────────────────────────────────────────────────────────

class CierreNivelacionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    error_medido_mm: float = Field(..., allow_inf_nan=False, description="Error de cierre medido (mm); se usa su valor absoluto")
    distancia_km: float = Field(..., le=2000, gt=0, allow_inf_nan=False, description="Longitud K del circuito nivelado (km)")
    estandar: EstandarNivelacion = EstandarNivelacion.INVIAS


# ── NTC 2017 — Adoquines de concreto para pavimentos ─────────────────────────

class NTC2017Request(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    nombre: str
    aplicacion: AplicacionAdoquin
    tipo: TipoAdoquinNTC2017
    largo_mm: float = Field(..., gt=0, le=2000, allow_inf_nan=False)
    ancho_mm: float = Field(..., gt=0, le=2000, allow_inf_nan=False)
    espesor_mm: float = Field(..., gt=0, le=2000, allow_inf_nan=False)
    resistencia_flexion_mpa: float = Field(..., ge=0, le=50, allow_inf_nan=False)
    absorcion_porcentaje: float = Field(..., ge=0, le=100, allow_inf_nan=False)
    fabricante: Optional[str] = None


# ── NTC 4342 — Geotextiles ────────────────────────────────────────────────────

class NTC4342Request(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    nombre: str
    tipo: TipoGeotextil
    retencion_asfaltica_l_m2: float = Field(..., ge=0, le=10, allow_inf_nan=False)
    composicion: str
    porcentaje_poliolefinas: float = Field(..., ge=0, le=100, allow_inf_nan=False)
    fabricante: Optional[str] = None


# ── NTC 121 — Cemento hidráulico ──────────────────────────────────────────────

def _cemento_coherente(resistencias: dict[int, float], inicial: float, final: float) -> None:
    """Contradicciones del propio informe (#827); no son límites de la norma."""
    if final < inicial:
        raise ValueError(f"el fraguado final ({final:g} min) no puede ocurrir antes que el inicial ({inicial:g} min)")
    for edad, r in resistencias.items():
        if edad <= 0 or r < 0:
            raise ValueError(f"resistencia {r:g} MPa a {edad} días: la edad debe ser mayor que 0 y la resistencia ≥ 0")


class NTC121Request(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    nombre: str
    tipo: TipoCemento
    resistencia_compresion_mpa: dict[int, float] = Field(..., description="{edad_dias: resistencia_mpa}")
    tiempo_fraguado_inicial_min: float = Field(..., ge=0, le=10_080, allow_inf_nan=False)
    tiempo_fraguado_final_min: float = Field(..., ge=0, le=10_080, allow_inf_nan=False)
    expansion_autoclave_porcentaje: float = Field(..., ge=-100, le=100, allow_inf_nan=False)
    finura_blaine_m2_kg: float = Field(..., gt=0, le=3000, allow_inf_nan=False)
    densidad_g_cm3: float = Field(..., gt=0, le=5, allow_inf_nan=False)
    fabricante: Optional[str] = None

    @model_validator(mode="after")
    def _coherencia_del_ensayo(self):
        _cemento_coherente(self.resistencia_compresion_mpa, self.tiempo_fraguado_inicial_min, self.tiempo_fraguado_final_min)
        return self


# ── NTC 1299 — Aditivos químicos para concreto ────────────────────────────────

class NTC1299Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str
    tipo: TipoAditivo
    descripcion: str
    aplicaciones: list[str] = Field(default_factory=list, max_length=50)
    fabricante: Optional[str] = None
    dosificacion_recomendada: Optional[str] = None


# ── NTC 1362 — Cemento hidráulico blanco ──────────────────────────────────────

class NTC1362Request(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    nombre: str
    tipo: TipoCementoBlanco
    resistencia_mpa: dict[int, float] = Field(..., description="{edad_dias: resistencia_mpa}")
    tiempo_fraguado_inicial_min: float = Field(..., ge=0, le=10_080, allow_inf_nan=False)
    tiempo_fraguado_final_min: float = Field(..., ge=0, le=10_080, allow_inf_nan=False)
    expansion_autoclave_porcentaje: float = Field(..., ge=-100, le=100, allow_inf_nan=False)
    finura_blaine_m2_kg: float = Field(..., gt=0, le=3000, allow_inf_nan=False)
    blancura_porcentaje: float = Field(..., ge=0, le=100, allow_inf_nan=False)
    contenido_alcalis_porcentaje: Optional[float] = Field(None, ge=0, le=100, allow_inf_nan=False)
    fabricante: Optional[str] = None

    @model_validator(mode="after")
    def _coherencia_del_ensayo(self):
        _cemento_coherente(self.resistencia_mpa, self.tiempo_fraguado_inicial_min, self.tiempo_fraguado_final_min)
        return self


# ── NTC 3459 — Agua para elaboración de concreto ──────────────────────────────

class AnalisisAguaInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    sulfatos_mg_l: float = Field(..., le=1_000_000, ge=0, allow_inf_nan=False)            # #912
    cloruros_mg_l: float = Field(..., le=1_000_000, ge=0, allow_inf_nan=False)
    solidos_totales_mg_l: float = Field(..., le=1_000_000, ge=0, allow_inf_nan=False)
    solidos_disueltos_mg_l: float = Field(..., le=1_000_000, ge=0, allow_inf_nan=False)
    ph: float = Field(..., ge=0, le=14, allow_inf_nan=False)
    turbiedad: Optional[float] = None
    iones_comunes_mg_l: Optional[float] = None
    observaciones: Optional[str] = None

    @model_validator(mode="after")
    def _disueltos_dentro_de_totales(self):
        # los totales incluyen a los disueltos; 5 % de holgura por incertidumbre analítica (criterio de StructAI, no de la NTC) (#912)
        if self.solidos_disueltos_mg_l > 1.05 * self.solidos_totales_mg_l:
            raise ValueError(f"sólidos disueltos ({self.solidos_disueltos_mg_l:g} mg/L) mayores que los totales "
                             f"({self.solidos_totales_mg_l:g} mg/L): los totales los incluyen; revise el informe")
        return self


class NTC3459Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str
    fuente: FuenteAgua
    analisis: AnalisisAguaInput
    fecha_muestreo: Optional[str] = None
    laboratorio: Optional[str] = None
    concreto_preesforzado: bool = False


# ── NTC 3493 — Cenizas volantes y puzolanas naturales ─────────────────────────

class AnalisisAditivoMineralInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    sio2_porcentaje: float = Field(..., ge=0, le=100, allow_inf_nan=False)
    al2o3_porcentaje: float = Field(..., ge=0, le=100, allow_inf_nan=False)
    fe2o3_porcentaje: float = Field(..., ge=0, le=100, allow_inf_nan=False)
    perdida_ignicion_porcentaje: float = Field(..., ge=0, le=100, allow_inf_nan=False)
    retencion_malla_325_porcentaje: float = Field(..., ge=0, le=100, allow_inf_nan=False)
    finura_blaine_m2_kg: Optional[float] = None
    densidad_g_cm3: Optional[float] = None
    observaciones: Optional[str] = None

    @model_validator(mode="after")
    def _composicion_posible(self):
        # 2 puntos de holgura por incertidumbre analítica (criterio de StructAI, no de la NTC) (#827)
        suma = self.sio2_porcentaje + self.al2o3_porcentaje + self.fe2o3_porcentaje
        if suma > 102:
            raise ValueError(f"SiO₂ + Al₂O₃ + Fe₂O₃ = {suma:g} %: son partes de la misma muestra y no pueden pasar de 100 %")
        return self


class NTC3493Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str
    clase: ClaseAditivoMineral
    analisis: AnalisisAditivoMineralInput
    fabricante: Optional[str] = None
    origen: Optional[str] = None
    tolerancia_loi: bool = False


# ── NTC 3502 — Aditivos incorporadores de aire ────────────────────────────────

class NTC3502Request(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    nombre: str
    tipo: TipoAditivoAire
    contenido_aire_porcentaje: float = Field(..., ge=0, le=100, allow_inf_nan=False)
    dosificacion_recomendada: str
    libre_cloruros: Optional[bool] = Field(None, description="Declaración escrita del fabricante; null = no declarado (no evaluado, #827)")
    ph: Optional[float] = Field(None, ge=0, le=14, allow_inf_nan=False)
    densidad_g_cm3: Optional[float] = None
    fabricante: Optional[str] = None


# ── NTC 3760 — Pigmentos para concreto coloreado ──────────────────────────────

class NTC3760Request(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    nombre: str
    tipo: TipoPigmento
    presentacion: PresentacionPigmento
    dosificacion_maxima_porcentaje: float = Field(..., ge=0, le=100, allow_inf_nan=False)
    color: str
    resistencia_alcalina: Optional[bool] = Field(None, description="Con informe de ensayo o certificado; null = no evaluada (#911)")
    resistencia_intemperie: Optional[bool] = Field(None, description="Con informe de ensayo o certificado; null = no evaluada (#911)")
    fabricante: Optional[str] = None


# ── NTC 4018 — Escoria de alto horno ──────────────────────────────────────────

class AnalisisEscoriaInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    indice_actividad_7dias: float = Field(..., ge=0, le=300, allow_inf_nan=False)
    indice_actividad_28dias: float = Field(..., ge=0, le=300, allow_inf_nan=False)
    finura_blaine_m2_kg: float = Field(..., gt=0, le=3000, allow_inf_nan=False)
    densidad_g_cm3: float = Field(..., gt=0, le=5, allow_inf_nan=False)
    contenido_azufre_porcentaje: Optional[float] = Field(None, ge=0, le=100, allow_inf_nan=False)
    perdida_ignicion_porcentaje: Optional[float] = Field(None, ge=0, le=100, allow_inf_nan=False)
    observaciones: Optional[str] = None


class NTC4018Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str
    grado: GradoEscoria
    analisis: AnalisisEscoriaInput
    fabricante: Optional[str] = None
    origen: Optional[str] = None


# ── NTC 4024 — Prefabricados de concreto ──────────────────────────────────────

class DimensionesPrefabricadoInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    longitud_mm: float = Field(..., le=5000, gt=0, allow_inf_nan=False)              # #907
    altura_mm: float = Field(..., le=5000, gt=0, allow_inf_nan=False)
    espesor_mm: float = Field(..., le=5000, gt=0, allow_inf_nan=False)
    espesor_pared_mm: Optional[float] = Field(None, gt=0, allow_inf_nan=False)
    espesor_tabique_mm: Optional[float] = Field(None, gt=0, allow_inf_nan=False)


class ResultadosEnsayoInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    resistencia_compresion_mpa: Optional[float] = Field(None, ge=0, le=250, allow_inf_nan=False)
    absorcion_porcentaje: Optional[float] = Field(None, ge=0, le=100, allow_inf_nan=False)
    densidad_g_cm3: Optional[float] = Field(None, gt=0, le=5, allow_inf_nan=False)
    contenido_humedad_porcentaje: Optional[float] = Field(None, le=100, ge=0, allow_inf_nan=False)
    observaciones: Optional[str] = None


class NTC4024Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str
    tipo: TipoPrefabricado
    dimensiones: DimensionesPrefabricadoInput
    resultados: ResultadosEnsayoInput
    tamano_lote: int = Field(..., ge=1, strict=True)          # #907
    numero_especimenes: int = Field(..., ge=1, strict=True)
    fabricante: Optional[str] = None
    fecha_muestreo: Optional[str] = None


# ── NTC 4924 — Agregados livianos y unidades de mampostería ──────────────────

class AgregadoLivianoInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    nombre: str
    tipo: TipoAgregadoLiviano
    densidad_aparente_kg_m3: float = Field(..., gt=0, allow_inf_nan=False)   # #910
    absorcion_porcentaje: float = Field(..., ge=0, le=100, allow_inf_nan=False)
    resistencia_compresion_mpa: Optional[float] = None
    tamano_maximo_mm: Optional[float] = None
    modulo_finura: Optional[float] = None
    fabricante: Optional[str] = None


class NTC4924AgregadoRequest(AgregadoLivianoInput):
    pass


class NTC4924MamposteriaRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    nombre: str
    tipo: TipoUnidadMamposteria
    agregado: AgregadoLivianoInput
    dimensiones_mm: dict[str, float] = Field(..., description="largo, ancho, alto")
    resistencia_compresion_mpa: float = Field(..., ge=0, le=250, allow_inf_nan=False)
    densidad_aparente_kg_m3: float = Field(..., le=5000, gt=0, allow_inf_nan=False)   # #910
    absorcion_porcentaje: float = Field(..., ge=0, le=100, allow_inf_nan=False)
    fabricante: Optional[str] = None


# ── NTC 5147 — Resistencia a la abrasión ──────────────────────────────────────

class ResultadoAbrasionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    longitud_huella_1_mm: float = Field(..., ge=0, le=500, allow_inf_nan=False)
    longitud_huella_2_mm: float = Field(..., ge=0, le=500, allow_inf_nan=False)
    longitud_huella_3_mm: float = Field(..., ge=0, le=500, allow_inf_nan=False)
    longitud_huella_4_mm: float = Field(..., ge=0, le=500, allow_inf_nan=False)
    longitud_huella_5_mm: float = Field(..., ge=0, le=500, allow_inf_nan=False)
    observaciones: Optional[str] = None


class NTC5147Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nombre: str
    tipo: TipoMaterial
    resultados: ResultadoAbrasionInput
    fecha_ensayo: Optional[str] = None
    laboratorio: Optional[str] = None
    fabricante: Optional[str] = None


# ── NTC 6008 — Terminología y clasificación ───────────────────────────────────

class NTC6008Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    termino_busqueda: str

    @model_validator(mode="after")
    def _no_vacio(self):
        if not self.termino_busqueda.strip():
            raise ValueError("escriba el término que busca: una búsqueda vacía coincide con todo el glosario (#906)")
        return self
