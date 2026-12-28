"""
AquaAI — Schemas Pydantic: Módulo Tarifario / SUI
Referencia normativa:
  - Resolución CRA 688 de 2014 (prestadores > 5.000 suscriptores)
  - Resolución CRA 825 de 2017 (prestadores ≤ 5.000 suscriptores)
  - Resolución CRA 844 de 2018 (tarifas de los esquemas diferenciales rurales; modifica la 825)
  - Resolución CRA 750 de 2016 (rangos de consumo por altitud)
  - Ley 142 de 1994 y Ley 1450 de 2011, art. 125 (subsidios y aportes solidarios)
"""

from __future__ import annotations
from enum import Enum
from typing import Annotated, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .schemas import EntradaSinBooleanos


# ─── Enumeraciones ────────────────────────────────────────────────────────────

class TipoPrestador(str, Enum):
    GRANDE     = "grande"       # > 5.000 suscriptores — aplica CRA 688/2014
    PEQUENO    = "pequeno"      # ≤ 5.000 suscriptores — aplica CRA 825/2017
    RURAL      = "rural"        # Esquema diferencial — aplica CRA 844/2018


class Estrato(str, Enum):
    E1          = "1"
    E2          = "2"
    E3          = "3"
    E4          = "4"
    E5          = "5"
    E6          = "6"
    COMERCIAL   = "comercial"
    INDUSTRIAL  = "industrial"
    OFICIAL     = "oficial"


class ServicioTarifario(str, Enum):
    ACUEDUCTO     = "acueducto"
    ALCANTARILLADO = "alcantarillado"
    AMBOS         = "ambos"


# ─── Request: cálculo de tarifa ───────────────────────────────────────────────

class FactoresMunicipales(EntradaSinBooleanos):
    """Subsidios y aportes que fijó el concejo municipal, dentro de los límites de la Ley 1450/2011, art. 125."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    acuerdo: str = Field(..., min_length=3, max_length=160, description="Acuerdo municipal que los fija, con número y año")
    vigencia: str = Field(..., min_length=4, max_length=60, description="Período en que rige el acuerdo")
    subsidio_estrato_1: float = Field(..., ge=0, le=0.70, description="Fracción; tope legal 0,70")
    subsidio_estrato_2: float = Field(..., ge=0, le=0.40, description="Fracción; tope legal 0,40")
    subsidio_estrato_3: float = Field(..., ge=0, le=0.15, description="Fracción; tope legal 0,15")
    aporte_estrato_5: float = Field(..., ge=0.50, le=2, description="Fracción; mínimo legal 0,50")
    aporte_estrato_6: float = Field(..., ge=0.60, le=2, description="Fracción; mínimo legal 0,60")
    aporte_comercial: float = Field(..., ge=0.50, le=2, description="Fracción; mínimo legal 0,50")
    aporte_industrial: float = Field(..., ge=0.30, le=2, description="Fracción; mínimo legal 0,30")


class TarifaRequest(EntradaSinBooleanos):
    model_config = ConfigDict(allow_inf_nan=False)
    tipo_prestador: TipoPrestador
    clima: str = Field(
        ...,
        description="Rango de altitud de la Res. CRA 750/2016: frio (más de 2.000 m s. n. m.), templado (1.000 a 2.000) o calido (menos de "
                    "1.000). Lo define la altitud promedio del municipio, no la temperatura"
    )
    altitud_msnm: Optional[float] = Field(
        default=None, ge=0, le=5000,
        description="Altitud promedio del municipio. Si se da, tiene que coincidir con el rango de `clima`"
    )
    servicio: ServicioTarifario = ServicioTarifario.ACUEDUCTO

    # Costos medios (en $/m³ o $/suscriptor/mes según componente)
    # El prestador los calcula con su contabilidad regulatoria
    costo_medio_inversion_cmi: float = Field(
        ..., ge=0,
        description="CMI en $/m³. Ver `base_costos`."
    )
    costo_medio_operacion_cmo: float = Field(
        ..., ge=0,
        description="CMO en $/m³. Incluye energía, químicos, personal operativo. Ver `base_costos`."
    )
    costo_medio_tasas_cmt: float = Field(
        default=0.0, ge=0,
        description="CMT en $/m³ facturado: tasas ambientales. No se ajusta por pérdidas"
    )
    base_costos: Literal["m3_producido", "m3_facturado"] = Field(
        default="m3_producido",
        description="A qué volumen están referidos CMI y CMO. Con m3_facturado no se aplican las pérdidas: ya están adentro"
    )
    costo_medio_administracion_cma: float = Field(
        ..., ge=0,
        description="CMA en $/suscriptor/mes. Se cobra solo en el cargo fijo."
    )
    consumo_medio_facturado_m3: float = Field(
        default=15.0, gt=0,
        description="Consumo promedio facturado por suscriptor (m³/mes). Usado en la factura de ejemplo y en el costo medio total por m³."
    )
    factor_perdidas: float = Field(
        default=0.25, ge=0, le=0.60,
        description="Fracción de agua no contabilizada (IANC). Solo encarece CMI y CMO si `base_costos` es m3_producido"
    )
    factores_municipales: Optional[FactoresMunicipales] = Field(
        default=None, description="Subsidios y aportes del acuerdo municipal. Sin ellos se usan los límites legales y las tarifas por estrato son "
                                  "ilustrativas")
    anio_calculo: int = Field(default=2025, ge=2021, le=2030, description=(
        "Año de los pesos en que se declaran los costos. No indexa por inflación ni elige la resolución"))


# ─── Response: tarifa calculada ───────────────────────────────────────────────

class ComponenteTarifa(BaseModel):
    cargo_fijo_mes: float           = Field(description="Cargo fijo mensual por suscriptor ($/mes)")
    cargo_consumo_basico_m3: float  = Field(description="Cargo por consumo básico ($/m³)")
    cargo_consumo_compl_m3: float   = Field(description="Cargo por consumo complementario ($/m³): el mismo costo, sin subsidio")
    cargo_consumo_suntuario_m3: float = Field(description="Cargo por consumo suntuario ($/m³): el mismo costo, sin subsidio")
    consumo_basico_limite_m3: float = Field(description="Límite de consumo básico (m³/suscriptor/mes) por altitud (Res. CRA 750/2016)")
    consumo_complementario_limite_m3: float


class TarifaEstrato(BaseModel):
    estrato: str
    cargo_fijo_aplicado: float
    cargo_consumo_basico_aplicado: float
    cargo_consumo_no_basico_aplicado: float = Field(description="$/m³ por encima del consumo básico: sin subsidio y con aporte si lo hay")
    factor_subsidio_contribucion: float
    tipo: str                   # "subsidio" | "equilibrio" | "contribucion"
    norma_ref: str


class TarifaResponse(BaseModel):
    tarifa_base: ComponenteTarifa
    tarifas_por_estrato: list[TarifaEstrato]
    cmlp_m3: float              = Field(description="CMI + CMO + CMT por m³ facturado ($/m³): es el cargo por consumo, sin administración")
    costo_medio_total_m3: float = Field(description="Cargo por consumo más CMA repartido en el consumo medio ($/m³). Informativo: no se cobra así")
    estado_factores: Literal["ILUSTRATIVO", "ACUERDO_DECLARADO"] = Field(
        description="ILUSTRATIVO: subsidios y aportes en el límite legal, no los del municipio. ACUERDO_DECLARADO: los dio el usuario")
    metodologia_aplicada: str
    norma_ref: str
    altitud_msnm: Optional[float] = Field(description="La declarada, ya comprobada contra el rango de consumo. null: el rango no se comprobó")
    advertencias: list[str]
    ejemplo_factura: dict       = Field(description="Factura ejemplo para un suscriptor de estrato 4 (sin subsidio ni aporte) con el consumo medio")


# ─── Request: reporte SUI ─────────────────────────────────────────────────────

ClaveEstrato = Literal["1", "2", "3", "4", "5", "6", "comercial", "industrial", "oficial"]
_Conteo = Annotated[int, Field(ge=0, le=20_000_000)]


class ReporteSUIRequest(EntradaSinBooleanos):
    model_config = ConfigDict(allow_inf_nan=False)
    municipio: str
    departamento: str
    nit_prestador: str          = Field(..., description="NIT del prestador registrado en SUI")
    periodo: str                = Field(..., pattern=r"^20[0-9]{2}-(0[1-9]|1[0-2])$", description="Período de reporte: 'YYYY-MM' (ej. '2025-03')")
    servicio: ServicioTarifario

    # Datos operativos del período
    suscriptores_totales: int   = Field(..., gt=0)
    suscriptores_por_estrato: dict[ClaveEstrato, _Conteo] = Field(
        min_length=1, description="{'1': 120, '2': 80, 'comercial': 5, ...}. Tiene que sumar `suscriptores_totales`"
    )
    volumen_producido_m3: float = Field(..., gt=0, description="m³ producidos en el período")
    volumen_facturado_m3: float = Field(..., gt=0, description="m³ facturados a suscriptores")
    recaudo_total_cop: float    = Field(..., ge=0, description="Recaudo total en pesos colombianos")

    # Calidad del agua
    irca_promedio: Optional[float] = Field(
        None, ge=0, le=100,
        description="IRCA promedio del período (0=sin riesgo, 100=inviable). Res 2115/2007."
    )
    muestras_tomadas: Optional[_Conteo] = Field(None, description="0 es que no se tomaron; sin el dato, no se reporta")
    muestras_no_conformes: Optional[_Conteo] = Field(None, description="No puede pasar de `muestras_tomadas`")

    # Tarifas vigentes del período
    tarifa_cargo_fijo_estrato3: float
    tarifa_cargo_consumo_basico_estrato3: float

    @model_validator(mode="after")
    def _coherente(self):
        suma = sum(self.suscriptores_por_estrato.values())
        if suma != self.suscriptores_totales:
            raise ValueError(f"Los suscriptores por estrato suman {suma} y suscriptores_totales es {self.suscriptores_totales}: tienen que coincidir "
                             "(incluya comercial, industrial y oficial si los hay)")
        if self.muestras_no_conformes is not None:
            if self.muestras_tomadas is None:
                raise ValueError("Dio muestras_no_conformes sin muestras_tomadas")
            if self.muestras_no_conformes > self.muestras_tomadas:
                raise ValueError(f"muestras_no_conformes ({self.muestras_no_conformes}) no puede pasar de muestras_tomadas ({self.muestras_tomadas})")
        return self


# ─── Response: reporte SUI ───────────────────────────────────────────────────

class IndicadorSUI(BaseModel):
    nombre: str
    valor: float
    unidad: str
    rango_aceptable: str
    cumple: Optional[bool]


class ReporteSUIResponse(BaseModel):
    periodo: str
    prestador_nit: str
    municipio: str
    ianc_pct: float             = Field(description="Índice de agua no contabilizada (%)")
    irca_categoria: str         = Field(description="Sin riesgo / Bajo / Medio / Alto / Inviable")
    indicadores: list[IndicadorSUI]
    campos_sui: dict            = Field(description="Estructura lista para copiar/pegar en el portal SUI")
    alertas_regulatorias: list[str]
    normas_aplicadas: list[str]
