"""
══════════════════════════════════════════════════════════════
MOTOR APU — MODELOS DE DATOS
Análisis de Precios Unitarios Jerarquico — Colombia
══════════════════════════════════════════════════════════════
"""
import math
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum


class UnidadMedida(str, Enum):
    LB   = "lb"
    M3   = "m³"
    M2   = "m²"
    ML   = "ml"
    KG   = "kg"
    UN   = "un"
    GL   = "gl"
    TON  = "ton"
    HR   = "hr"
    DIA  = "día"
    MES  = "mes"
    BTO  = "bulto"
    LT   = "lt"
    VJE  = "viaje"


class CategoriaObrero(str, Enum):
    OFICIAL       = "Oficial"
    AYUDANTE      = "Ayudante"
    MAESTRO       = "Maestro de obra"
    RESIDENTE     = "Residente de obra"
    OPERARIO      = "Operario maquinaria"
    SOLDADOR      = "Soldador"
    ELECTRICISTA  = "Electricista"
    TECNICO       = "Técnico especializado"
    ACERO_DESTAJO = "Cuadrilla de acero a destajo"   # #528: precio por kg colocado, sin prestaciones
    FORMALETA_M2  = "Formaleta por m² (madera, clavos y mano de obra)"   # #528 F2: precio de obra todo incluido
    CONCRETO_M3   = "Vaciado y vibrado de concreto por m³"   # #528 F2: mano de obra por m³


def _dominio(item: str, positivos: dict, no_negativos: dict) -> None:
    """#688: un rendimiento 0 daba subtotal 0 (trabajo gratis) y un negativo restaba costo; ahora se rechazan."""
    for k, v in {**positivos, **no_negativos}.items():
        if isinstance(v, bool) or not math.isfinite(v) or v < 0 or (k in positivos and v == 0):
            raise ValueError(f"{item}: {k} = {v!r} debe ser un número finito {'positivo' if k in positivos else 'no negativo'}")


@dataclass
class MaterialItem:
    """Componente de material en APU"""
    codigo:       str
    descripcion:  str
    unidad:       UnidadMedida
    cantidad:     float          # cantidad por unidad de la actividad
    precio_unit:  float          # COP/unidad — Catálogo de precios StructAI 2026 Barranquilla
    desperdicio:  float = 0.05   # factor desperdicio (5% defecto)
    # Incertidumbre
    variacion_precio: float = 0.08  # ±8% variación mercado (σ/μ)
    variacion_cant:   float = 0.03  # ±3% variación en medición

    def __post_init__(self) -> None:
        _dominio(f"material {self.codigo}", {}, {"cantidad": self.cantidad, "precio_unit": self.precio_unit, "desperdicio": self.desperdicio,
                                                    "variacion_precio": self.variacion_precio, "variacion_cant": self.variacion_cant})

    @property
    def subtotal(self) -> float:
        return self.cantidad * (1 + self.desperdicio) * self.precio_unit

    @property
    def cantidad_total(self) -> float:
        return self.cantidad * (1 + self.desperdicio)


@dataclass
class ManoObraItem:
    """Componente de mano de obra en APU"""
    categoria:          CategoriaObrero
    cantidad_cuadrilla: float           # número de trabajadores
    rendimiento:        float           # unidades producidas por día-cuadrilla
    jornal_dia:         float           # COP/día (SMMLV + factor)
    # Factor prestaciones sociales Colombia: ~1.6084 sobre salario básico
    # Incluye: prima, cesantías, intereses, vacaciones, dotación, ARL, EPS, pensión
    factor_prestaciones: float = 1.6084
    # Incertidumbre en rendimiento
    variacion_rend:      float = 0.12   # ±12% variación de rendimiento

    def __post_init__(self) -> None:
        _dominio("mano de obra", {"rendimiento": self.rendimiento},
                 {"cantidad_cuadrilla": self.cantidad_cuadrilla, "jornal_dia": self.jornal_dia, "factor_prestaciones": self.factor_prestaciones,
                  "variacion_rend": self.variacion_rend})

    @property
    def costo_cuadrilla_dia(self) -> float:
        return self.cantidad_cuadrilla * self.jornal_dia * self.factor_prestaciones

    @property
    def subtotal(self) -> float:
        """Costo MO por unidad de la actividad"""
        return self.costo_cuadrilla_dia / self.rendimiento


@dataclass
class EquipoItem:
    """Componente de equipo/maquinaria en APU"""
    codigo:         str
    descripcion:    str
    unidad:         UnidadMedida      # hr o día
    cantidad:       float             # unidades de equipo
    rendimiento:    float             # unidades actividad por unidad tiempo
    valor_hora:     float             # COP/hora (depreciación + mantenimiento + combustible)
    horas_dia:      float = 8.0
    # Incertidumbre
    variacion_rend: float = 0.10      # ±10% variación rendimiento equipo

    def __post_init__(self) -> None:
        _dominio(f"equipo {self.codigo}", {"rendimiento": self.rendimiento, "horas_dia": self.horas_dia},
                 {"cantidad": self.cantidad, "valor_hora": self.valor_hora, "variacion_rend": self.variacion_rend})

    @property
    def subtotal(self) -> float:
        costo_por_dia = self.cantidad * self.valor_hora * self.horas_dia
        return costo_por_dia / (self.rendimiento * self.horas_dia)


@dataclass
class AIU:
    """Administración, Imprevistos y Utilidad"""
    administracion: float = 0.10   # 10% sobre costos directos
    imprevistos:    float = 0.05   # 5%
    utilidad:       float = 0.08   # 8%

    def __post_init__(self) -> None:      # #688: un AIU de −200 % daba un precio negativo
        _dominio("AIU", {}, {"administracion": self.administracion, "imprevistos": self.imprevistos, "utilidad": self.utilidad})

    @property
    def total_pct(self) -> float:
        return self.administracion + self.imprevistos + self.utilidad

    @property
    def factor(self) -> float:
        return 1 + self.total_pct


@dataclass
class APUResult:
    """Resultado completo del APU"""
    actividad_id:   str
    descripcion:    str
    unidad:         UnidadMedida
    # Costos directos
    costo_materiales: float
    costo_mano_obra:  float
    costo_equipo:     float
    costo_directo:    float
    # AIU
    aiu:             AIU
    costo_aiu:       float
    precio_unitario: float
    # Incertidumbre (Monte Carlo)
    # None = no se simuló (#973). Un 0,0 es un valor calculado: costo directo nulo.
    pu_mean:         Optional[float] = None
    pu_std:          Optional[float] = None
    pu_p05:          Optional[float] = None    # percentil 5%
    pu_p95:          Optional[float] = None    # percentil 95%
    # Metadata
    capitulo:        str = ""
    norma_ref:       str = ""       # referencia NSR-10 / NTC
    fecha:           str = ""
    ciudad:          str = "Barranquilla"
    fuente_precios:  str = "Catálogo de precios StructAI 2026"
    uuid_trazabilidad: str = ""     # identifica este cálculo específico, generado en MotorAPU.calcular_apu

    @property
    def aiu_total(self) -> float:
        """Alias de costo_aiu — nombre que espera apps/api/main.py."""
        return self.costo_aiu
