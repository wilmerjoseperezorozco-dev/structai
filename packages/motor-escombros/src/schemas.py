"""Motor Escombros — schemas Pydantic (#391, rama escombros #388).

Todo coeficiente y todo costo lo declara quien usa el motor, con su fuente: el motor no trae valores por defecto
(el E0, #389, no encontró coeficientes colombianos de demolición ni tarifas de escombrera). Las coordenadas son locales,
en km, sobre un plano; no hay direcciones ni datos de personas.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Optional

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor.entradas import EnteroEstricto, MagnitudFinita  # noqa: E402
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_TEXTO = dict(min_length=1, max_length=80)
_COORD = dict(ge=-1000, le=1000)
AÑO_PROHIBICION_ASBESTO = 2021  # Ley 1968 de 2019: prohibición desde el 1 de enero de 2021


class CoeficienteTipologia(BaseModel):
    """Generación y composición de escombro por m² construido para una tipología, sin contar el fibrocemento (va aparte)."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    tipologia: str = Field(..., **_TEXTO)
    t_por_m2: MagnitudFinita = Field(..., gt=0, le=5, description="Toneladas de escombro por m² construido demolido, sin el fibrocemento.")
    m3_por_m2: MagnitudFinita = Field(..., gt=0, le=5, description="Volumen de escombro por m² construido (solo informativo).")
    fraccion_petreo: MagnitudFinita = Field(..., ge=0, le=1, description="Concreto y mampostería: lo único que puede ir a trituración.")
    fraccion_acero: MagnitudFinita = Field(..., ge=0, le=1)
    fraccion_resto: MagnitudFinita = Field(..., ge=0, le=1, description="Madera, vidrio, plásticos y otros: van a escombrera.")
    fuente: str = Field(..., min_length=3, max_length=300, description="De dónde sale el coeficiente (obligatorio).")

    @model_validator(mode="after")
    def _suma_uno(self) -> "CoeficienteTipologia":
        s = self.fraccion_petreo + self.fraccion_acero + self.fraccion_resto
        if abs(s - 1) > 0.01:
            raise ValueError(f"las fracciones de '{self.tipologia}' suman {s:.3f}; deben sumar 1")
        return self


class Edificacion(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    id: str = Field(..., **_TEXTO)
    zona: str = Field(..., **_TEXTO)
    tipologia: str = Field(..., **_TEXTO)
    area_m2: MagnitudFinita = Field(..., gt=0, le=1e6, description="Área construida que se demuele.")
    anio_construccion: Optional[EnteroEstricto] = Field(None, ge=1800, le=2100, description="Sin dato, se trata como sospechosa de asbesto.")
    fibrocemento_m2: MagnitudFinita = Field(0.0, ge=0, le=1e6, description="Área de fibrocemento inventariada (cubiertas, tanques, ductos). "
                                        "Es adicional a los coeficientes: no la incluya también en ellos.")
    x_km: MagnitudFinita = Field(..., **_COORD)
    y_km: MagnitudFinita = Field(..., **_COORD)


class Escombrera(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    id: str = Field(..., **_TEXTO)
    x_km: MagnitudFinita = Field(..., **_COORD)
    y_km: MagnitudFinita = Field(..., **_COORD)
    costo_disposicion_t: MagnitudFinita = Field(..., ge=0, le=1e7, description="COP por tonelada recibida.")
    capacidad_t: Optional[MagnitudFinita] = Field(None, gt=0, le=1e9)


class PlantaCandidata(BaseModel):
    """Sitio posible para una planta de trituración temporal."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    id: str = Field(..., **_TEXTO)
    x_km: MagnitudFinita = Field(..., **_COORD)
    y_km: MagnitudFinita = Field(..., **_COORD)
    costo_fijo: MagnitudFinita = Field(..., ge=0, le=1e13, description="COP por instalar y operar la planta durante el periodo.")
    capacidad_t: MagnitudFinita = Field(..., gt=0, le=1e9)
    costo_proceso_t: MagnitudFinita = Field(..., ge=0, le=1e7, description="COP por tonelada triturada.")
    rendimiento: MagnitudFinita = Field(..., gt=0, le=1, description="Fracción del pétreo recibido que sale como agregado reciclado; "
                               "el rechazo va a escombrera.")
    valor_agregado_t: MagnitudFinita = Field(..., ge=0, le=1e7, description="COP por tonelada de agregado: venta o costo evitado de "
                                    "agregado natural. Solo usos permitidos por la NSR-10 y las NTC.")


class Costos(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    costo_transporte_tkm: MagnitudFinita = Field(..., gt=0, le=1e5, description="COP por tonelada-km (p. ej. INVIAS T0100037).")
    factor_ruta: MagnitudFinita = Field(..., ge=1, le=3, description="Distancia por vía / distancia en línea recta.")
    costo_demolicion_m2: MagnitudFinita = Field(..., ge=0, le=1e8, description="Demolición convencional por m² construido.")
    sobrecosto_selectiva_m2: MagnitudFinita = Field(..., ge=0, le=1e8, description="Lo que agrega la demolición selectiva por m².")
    precio_chatarra_t: MagnitudFinita = Field(..., ge=0, le=1e8, description="COP por tonelada de acero separado.")
    costo_celda_asbesto_t: MagnitudFinita = Field(..., ge=0, le=1e9, description="Retiro, transporte y celda de seguridad por tonelada.")
    kg_fibrocemento_m2: Optional[MagnitudFinita] = Field(None, gt=0, le=200, description="Obligatorio si alguna edificación declara fibrocemento.")


class EscombrosRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    edificaciones: list[Edificacion] = Field(..., min_length=1, max_length=300)
    coeficientes: list[CoeficienteTipologia] = Field(..., min_length=1, max_length=20)
    escombreras: list[Escombrera] = Field(..., min_length=1, max_length=20)
    plantas: list[PlantaCandidata] = Field(default_factory=list, max_length=15)
    costos: Costos
    meta_aprovechamiento: Optional[MagnitudFinita] = Field(None, ge=0, le=1, description="Meta de la Res. 0472/1257, art. 19, en peso "
                                                  "(p. ej. 0,5 en categoría especial desde 2026).")
    exigir_meta: bool = Field(False, description="Si es verdadero, la mina urbana debe cumplir la meta.")

    @model_validator(mode="after")
    def _consistente(self) -> "EscombrosRequest":
        for nombre, lista in (("edificaciones", self.edificaciones), ("coeficientes", [c.tipologia for c in self.coeficientes]),
                              ("escombreras", self.escombreras), ("plantas", self.plantas)):
            ids = [x if isinstance(x, str) else x.id for x in lista]
            if len(set(ids)) != len(ids):
                raise ValueError(f"hay {nombre} repetidas")
        tipos = {c.tipologia for c in self.coeficientes}
        faltan = sorted({e.tipologia for e in self.edificaciones} - tipos)
        if faltan:
            raise ValueError(f"faltan coeficientes para las tipologías: {', '.join(faltan)}")
        if any(e.fibrocemento_m2 > 0 for e in self.edificaciones) and self.costos.kg_fibrocemento_m2 is None:
            raise ValueError("hay fibrocemento inventariado: declare costos.kg_fibrocemento_m2")
        if self.exigir_meta and self.meta_aprovechamiento is None:
            raise ValueError("exigir_meta requiere meta_aprovechamiento")
        return self


# ─── Salidas ─────────────────────────────────────────────

class EdificacionSalida(BaseModel):
    id: str
    zona: str
    toneladas: float
    volumen_m3: float
    petreo_t: float
    acero_t: float
    resto_t: float
    asbesto_t: float
    sospecha_asbesto: bool


class Estrategia(BaseModel):
    nombre: str
    factible: bool
    costo_total: Optional[float] = None
    desglose: dict[str, float] = Field(default_factory=dict)
    aprovechamiento: Optional[float] = Field(None, description="Fracción en peso de RCD aprovechado (agregado + acero) sobre todo "
                                             "el RCD generado, asbesto incluido. Con ella se mide la meta.")
    aprovechamiento_sin_asbesto: Optional[float] = Field(None, description="La misma fracción sin el asbesto en el divisor; informativa.")
    cumple_meta: Optional[bool] = None
    plantas_abiertas: list[str] = Field(default_factory=list)
    flujos: list[dict[str, Any]] = Field(default_factory=list)


class EscombrosResponse(BaseModel):
    edificaciones: list[EdificacionSalida]
    toneladas_totales: float = Field(..., description="Escombro sin asbesto.")
    toneladas_asbesto: float = Field(..., description="Fibrocemento sospechoso, a celda de seguridad.")
    toneladas_rcd: float = Field(..., description="Todo el RCD generado: toneladas_totales + toneladas_asbesto.")
    convencional: Estrategia
    mina_urbana: Estrategia
    ahorro_mina_urbana: Optional[float]
    sensibilidad: dict[str, dict[str, Any]]
    aviso_escombros: str
    resultados: dict[str, Any] = Field(..., description="Salidas con el contrato ResultadoMotor (#357).")
    metodologia: str
    aviso_responsabilidad: str


class SaludEscombros(BaseModel):
    estado: str
    motor: str
    metodo: str
    fase: str
