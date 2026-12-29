"""Entradas y salidas tipadas de motor-dinamica F3 (#1241): edificio de cortante de varios GDL y 1 GDL elastoplástico."""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import Field, model_validator

from .schemas import MASA_MAX, RIGIDEZ_MAX, ResultadoMotor, Sistema1GDL, Verificacion, _M
from .schemas_f2 import Acelerograma, EspectroNSR10

PISOS_MAX = 30
PUNTOS_HISTORIA_MAX = 2001


# ───────── edificio de cortante ─────────
class SolicitudEdificioCortante(_M):
    masas_kg: List[float] = Field(min_length=1, max_length=PISOS_MAX, description="Masa de cada piso, de abajo hacia arriba")
    rigideces_n_m: List[float] = Field(min_length=1, max_length=PISOS_MAX,
                                       description="Rigidez lateral de cada entrepiso (el 1 es entre la base y el piso 1)")
    razon_amortiguamiento: float = Field(ge=0, lt=1, description="ξ modal, igual en todos los modos")
    alturas_entrepiso_m: Optional[List[float]] = Field(default=None, max_length=PISOS_MAX, description="Para la deriva relativa (Δ/h)")
    acelerograma: Optional[Acelerograma] = Field(default=None, description="Para la respuesta en el tiempo")
    nsr10: Optional[EspectroNSR10] = Field(default=None, description="Para la respuesta espectral con A.2.6 (ξ = 5 %)")

    @model_validator(mode="after")
    def _datos(self):
        n = len(self.masas_kg)
        if len(self.rigideces_n_m) != n:
            raise ValueError("Debe haber una rigidez de entrepiso por cada piso")
        if any(not 0 < m <= MASA_MAX for m in self.masas_kg) or any(not 0 < k <= RIGIDEZ_MAX for k in self.rigideces_n_m):
            raise ValueError(f"Masas en (0, {MASA_MAX:g}] kg y rigideces en (0, {RIGIDEZ_MAX:g}] N/m")
        if self.alturas_entrepiso_m is not None and (len(self.alturas_entrepiso_m) != n
                                                     or any(not 1.0 <= h <= 20.0 for h in self.alturas_entrepiso_m)):
            raise ValueError("Una altura de entrepiso por piso, entre 1 y 20 m")
        if self.nsr10 is not None and abs(self.razon_amortiguamiento - 0.05) > 1e-12:
            raise ValueError("El espectro de A.2.6 es para ξ = 5 %: declare razon_amortiguamiento = 0,05 o quite nsr10")
        return self


class Modo(_M):
    numero: int
    periodo_s: float
    frecuencia_rad_s: float
    forma: List[float] = Field(description="Normalizada con el piso superior = 1")
    factor_participacion: float = Field(description="Γ = φᵀM1/φᵀMφ con la forma normalizada")
    masa_efectiva_kg: float
    fraccion_masa: float


class RespuestaEspectralModo(_M):
    numero: int
    sa_g: float
    desplazamiento_techo_m: float
    cortante_basal_n: float


class RespuestaEspectral(_M):
    por_modo: List[RespuestaEspectralModo]
    desplazamientos_srss_m: List[float]
    desplazamientos_cqc_m: List[float]
    cortante_basal_srss_n: float
    cortante_basal_cqc_n: float
    modos_para_90_por_ciento: int = Field(description="Modos necesarios para M̄ ≥ 0,90·M (A.5.4-1/2)")


class PuntoHistoriaEdificio(_M):
    t_s: float
    desplazamiento_techo_m: float
    cortante_basal_n: float


class RespuestaTiempo(_M):
    historia: List[PuntoHistoriaEdificio] = Field(description=f"Submuestreada a ≤ {PUNTOS_HISTORIA_MAX} puntos")
    desplazamiento_max_m: List[float] = Field(description="Máximo |u| de cada piso relativo a la base")
    deriva_max_m: List[float]
    deriva_relativa_max: Optional[List[float]] = Field(description="Δ/h, si se dieron las alturas")
    cortante_basal_max_n: float
    error_integracion_directa: float = Field(description="Diferencia con Newmark del sistema acoplado, relativa al "
                                                         "máximo del techo")


class ValorEdificioCortante(_M):
    modos: List[Modo]
    masa_total_kg: float
    suma_fraccion_masa: float
    espectral: Optional[RespuestaEspectral]
    tiempo: Optional[RespuestaTiempo]
    verificacion: Verificacion
    pasos: List[str]


class ResultadoEdificioCortante(ResultadoMotor):
    valor: ValorEdificioCortante


# ───────── 1 GDL elastoplástico ─────────
class SolicitudElastoplastico(_M):
    sistema: Sistema1GDL
    acelerograma: Acelerograma
    resistencia: Literal["fuerza_fluencia", "factor_reduccion"]
    fuerza_fluencia_n: Optional[float] = Field(default=None, gt=0)
    factor_reduccion: Optional[float] = Field(default=None, ge=1, le=20, description="R = f0/fy, con f0 la fuerza elástica máxima")
    rigidez_post_fluencia_relativa: float = Field(ge=0, lt=1, description="α: rigidez tras la fluencia = α·k (0 = elastoplástico perfecto)")

    @model_validator(mode="after")
    def _datos(self):
        if self.resistencia == "fuerza_fluencia" and (self.fuerza_fluencia_n is None or self.factor_reduccion is not None):
            raise ValueError("resistencia = fuerza_fluencia exige fuerza_fluencia_n y no admite factor_reduccion")
        if self.resistencia == "factor_reduccion" and (self.factor_reduccion is None or self.fuerza_fluencia_n is not None):
            raise ValueError("resistencia = factor_reduccion exige factor_reduccion y no admite fuerza_fluencia_n")
        if self.sistema.razon_amortiguamiento >= 1:
            raise ValueError("Abstención (amortiguamiento ≥ 1): el modelo es para sistemas subamortiguados")
        return self


class PuntoHistoriaInelastica(_M):
    t_s: float
    u_m: float
    fuerza_resistente_n: float


class BalanceEnergia(_M):
    entrada_j: float
    cinetica_j: float
    amortiguamiento_j: float
    deformacion_j: float = Field(description="∫ fs du: recuperable + almacenada por endurecimiento + histerética")
    histeretica_j: float = Field(description="Disipada por fluencia")
    almacenada_endurecimiento_j: float = Field(description="½·α·k/(1 − α)·(u − f/k)² al final; 0 si α = 0")
    residuo_relativo: float


class ValorElastoplastico(_M):
    periodo_s: float
    desplazamiento_elastico_max_m: float = Field(description="u0 del sistema lineal con la misma k (recurrencia exacta)")
    fuerza_elastica_max_n: float
    fuerza_fluencia_n: float
    desplazamiento_fluencia_m: float
    factor_reduccion: float
    desplazamiento_max_m: float
    ductilidad: float = Field(description="μ = max|u|/uy")
    desplazamiento_residual_m: float
    incursiones_fluencia: int
    ductilidad_igual_desplazamiento: float = Field(description="Regla de igual desplazamiento: μ = R")
    ductilidad_igual_energia: float = Field(description="Regla de igual energía: μ = (R² + 1)/2")
    energia: BalanceEnergia
    historia: List[PuntoHistoriaInelastica] = Field(description=f"Submuestreada a ≤ {PUNTOS_HISTORIA_MAX} puntos")
    desplazamiento_max_referencia_m: float = Field(description="Diferencia central explícita con Δt ≤ T/400")
    verificacion: Verificacion
    pasos: List[str]


class ResultadoElastoplastico(ResultadoMotor):
    valor: ValorElastoplastico
