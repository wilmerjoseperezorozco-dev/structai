"""Motor Priorización — schemas Pydantic de entrada (#378).

La cartera es AGREGADA: cada grupo es un conjunto de viviendas parecidas dentro de una zona (barrio o manzana).
Nunca lleva datos de personas ni direcciones (Ley 1581 de 2012).
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_TEXTO = dict(min_length=1, max_length=80)


class OpcionIntervencion(BaseModel):
    """Una intervención posible para las viviendas de un grupo (p. ej. «reforzamiento de muros», «reconstrucción»)."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    nombre: str = Field(..., **_TEXTO)
    costo_por_vivienda: float = Field(..., gt=0, le=1e10, description="Costo por vivienda en pesos (COP), por ejemplo desde los APU.")
    riesgo_residual: float = Field(..., ge=0, le=1, description="Índice de riesgo por vivienda después de intervenir, en la misma escala que riesgo_base.")
    tipo: Literal["intervencion", "demoler_reconstruir"] = Field(
        "intervencion", description="«demoler_reconstruir» marca la opción de demoler la vivienda y construirla de nuevo (#390).")
    costo_escombro_por_vivienda: Optional[float] = Field(
        None, ge=0, le=1e10, description="Solo para demoler_reconstruir: costo del escombro por vivienda en COP (demolición, "
        "cargue, transporte, disposición y asbesto), que se suma a costo_por_vivienda. 0 si ya está incluido en ese costo; "
        "sin declarar, el motor advierte (#390).")

    @model_validator(mode="after")
    def _escombro_solo_en_demolicion(self) -> "OpcionIntervencion":
        if self.costo_escombro_por_vivienda is not None and self.tipo != "demoler_reconstruir":
            raise ValueError(f"la opción '{self.nombre}' declara costo de escombro pero no es de tipo demoler_reconstruir")
        return self

    @property
    def costo_total_por_vivienda(self) -> float:
        return self.costo_por_vivienda + (self.costo_escombro_por_vivienda or 0.0)


class ObraGrupo(BaseModel):
    """Una obra que cubre TODAS las viviendas del grupo (p. ej. estabilización de la ladera, drenaje, muro) (#394)."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    nombre: str = Field(..., **_TEXTO)
    costo_total: float = Field(..., gt=0, le=1e13, description="Costo total de la obra en pesos (COP), no por vivienda.")
    factor_riesgo: float = Field(..., gt=0, lt=1, description="Fracción del riesgo que queda en cada vivienda del grupo después "
                                 "de la obra (se multiplica por el riesgo con o sin intervención de la vivienda).")


class GrupoVivienda(BaseModel):
    """Viviendas parecidas de una misma zona. El índice de riesgo lo define y lo declara quien usa el motor."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    id: str = Field(..., **_TEXTO)
    zona: str = Field(..., **_TEXTO, description="Barrio o manzana; se usa para la restricción de equidad.")
    viviendas: int = Field(..., ge=1, le=100_000)
    ocupantes_por_vivienda: float = Field(1.0, gt=0, le=50)
    riesgo_base: float = Field(..., gt=0, le=1, description="Índice de riesgo por vivienda sin intervenir, entre 0 y 1 "
                               "(por ejemplo, probabilidad anual de daño grave o vulnerabilidad normalizada por amenaza).")
    opciones: list[OpcionIntervencion] = Field(..., min_length=1, max_length=10)
    obras_grupo: list[ObraGrupo] = Field(default_factory=list, max_length=5, description="Obras que cubren todo el grupo; "
                                         "se elige a lo sumo una por grupo y se combina con las opciones por vivienda (#394).")

    @model_validator(mode="after")
    def _opciones_validas(self) -> "GrupoVivienda":
        nombres = [o.nombre for o in self.opciones] + [k.nombre for k in self.obras_grupo]
        if len(set(nombres)) != len(nombres):
            raise ValueError(f"el grupo '{self.id}' tiene opciones u obras con nombre repetido")
        for o in self.opciones:
            if o.riesgo_residual >= self.riesgo_base:
                raise ValueError(f"en el grupo '{self.id}', la opción '{o.nombre}' no reduce el riesgo "
                                 f"(riesgo_residual {o.riesgo_residual} ≥ riesgo_base {self.riesgo_base})")
        return self


class PriorizacionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    grupos: list[GrupoVivienda] = Field(..., min_length=1, max_length=200)
    presupuesto: float = Field(..., gt=0, le=1e14, description="Presupuesto total en pesos (COP).")
    reduccion_minima_por_zona: float = Field(0.0, ge=0, le=1, description="Fracción mínima del riesgo de CADA zona que "
                                             "debe reducirse (equidad). 0 desactiva la restricción.")
    puntos_curva: int = Field(6, ge=2, le=10, description="Puntos de la curva presupuesto contra riesgo reducido.")

    @field_validator("grupos")
    @classmethod
    def _ids_unicos(cls, v: list[GrupoVivienda]) -> list[GrupoVivienda]:
        ids = [g.id for g in v]
        if len(set(ids)) != len(ids):
            raise ValueError("hay grupos con el mismo id")
        return v


# ─── Salidas (tipadas para el contrato OpenAPI, #356) ─────────────────────

class AsignacionSalida(BaseModel):
    grupo: str
    zona: str
    opcion: str
    viviendas: int
    costo: float
    riesgo_reducido: float
    eficiencia: float = Field(..., description="Riesgo reducido por millón de pesos.")
    tipo: str = Field("vivienda", description="«vivienda»: opción por vivienda; «grupo»: obra que cubre todas las viviendas del grupo.")


# «no_determinado»: no se encontró asignación, pero tampoco se demostró que no exista (#733).
EstadoSolucion = Literal["factible", "inviable", "no_determinado"]


class PuntoCurva(BaseModel):
    presupuesto: float
    factible: bool
    estado: EstadoSolucion
    riesgo_reducido: Optional[float] = None
    costo: Optional[float] = None
    exacta: Optional[bool] = Field(None, description="True: óptimo demostrado. False: heurística o tiempo agotado; vea brecha. null: sin solución")
    brecha: Optional[float] = Field(None, description="Cuánto puede quedar por debajo del óptimo, como fracción (0 si es exacta)")


class EscenarioSensibilidad(BaseModel):
    descripcion: str
    factible: bool
    estado: EstadoSolucion
    riesgo_reducido: Optional[float] = None
    coincidencia_asignacion: Optional[float] = Field(None, description="De las viviendas intervenidas en la base o en el "
                                                      "escenario, fracción que recibe lo mismo en los dos (1 = asignación idéntica; #701).")
    exacta: Optional[bool] = Field(None, description="True: óptimo demostrado de ese escenario. null: sin solución")
    brecha: Optional[float] = Field(None, description="Cuánto puede quedar por debajo del óptimo, como fracción")


class PriorizacionResponse(BaseModel):
    asignaciones: list[AsignacionSalida]
    optimo_exacto: bool = Field(..., description="False si el tiempo límite cortó la búsqueda; ver brecha_optimalidad.")
    brecha_optimalidad: float
    costo_total: float
    presupuesto_sin_usar: float
    riesgo_base_total: float
    riesgo_reducido_total: float
    por_zona: dict[str, dict[str, float]]
    curva_presupuesto: list[PuntoCurva]
    sensibilidad: dict[str, EscenarioSensibilidad]
    aviso_priorizacion: str
    resultados: dict[str, Any] = Field(..., description="Salidas con el contrato ResultadoMotor (#357).")
    metodologia: str
    aviso_responsabilidad: str


class SaludPriorizacion(BaseModel):
    estado: str
    motor: str
    metodo: str
    fase: str
