"""Entradas y salidas tipadas de motor-geometria (#1282, G0 y G1). Longitudes en m; ángulos en grados sexagesimales decimales.

Convención del triángulo: el lado a es opuesto al vértice A, b al B y c al C.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Annotated, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402
from contrato_motor.entradas import EnteroEstricto, MagnitudFinita  # noqa: E402


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class _Salida(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


Lado = Annotated[MagnitudFinita, Field(ge=1e-6, le=1e9, description="m")]
AnguloInterior = Annotated[MagnitudFinita, Field(gt=0, lt=180, description="grados decimales")]


class Abstencion(_Salida):
    regla: Literal["mal_condicionado", "caminos_no_coinciden"]
    motivo: str


class Verificacion(_Salida):
    """El mismo resultado por dos métodos distintos y cuánto difieren."""
    camino_1: str
    camino_2: str
    residuo_relativo: float = Field(description="Mayor diferencia entre los dos caminos: lados sobre el lado mayor, ángulos en radianes")
    tolerancia: float = Field(description="Crece con el número de condición del problema")
    coincide: bool


# ───────────────────────────── ángulos ─────────────────────────────
class AnguloDecimal(_Entrada):
    forma: Literal["decimal"]
    grados: MagnitudFinita = Field(..., ge=-36000, le=36000)


class AnguloGMS(_Entrada):
    forma: Literal["gms"]
    grados: EnteroEstricto = Field(..., ge=0, le=36000)
    minutos: EnteroEstricto = Field(..., ge=0, le=59)
    segundos: MagnitudFinita = Field(..., ge=0, lt=60)
    negativo: bool = False


class AnguloRadianes(_Entrada):
    forma: Literal["radianes"]
    radianes: MagnitudFinita = Field(..., ge=-630, le=630)


class AnguloCentesimal(_Entrada):
    forma: Literal["centesimal"]
    gon: MagnitudFinita = Field(..., ge=-40000, le=40000, description="Grados centesimales: 400 gon = una vuelta")


class AnguloRumbo(_Entrada):
    forma: Literal["rumbo"]
    desde: Literal["N", "S"]
    grados: EnteroEstricto = Field(..., ge=0, le=90)
    minutos: EnteroEstricto = Field(..., ge=0, le=59)
    segundos: MagnitudFinita = Field(..., ge=0, lt=60)
    hacia: Literal["E", "W"]

    @model_validator(mode="after")
    def _hasta_90(self) -> "AnguloRumbo":
        if self.grados == 90 and (self.minutos or self.segundos):
            raise ValueError("un rumbo no pasa de 90°")
        return self


class SolicitudAngulo(_Entrada):
    angulo: Union[AnguloDecimal, AnguloGMS, AnguloRadianes, AnguloCentesimal, AnguloRumbo] = Field(..., discriminator="forma")
    referencia: Literal["ninguna", "azimut", "x_antihorario"] = Field(
        "ninguna", description="Desde dónde se mide, para dar la dirección: azimut = desde el norte, horario; x_antihorario = desde "
                               "el eje +x (este). Un rumbo ya es una dirección y no la necesita")


class GMS(_Salida):
    negativo: bool
    grados: int
    minutos: int
    segundos: float = Field(description="Redondeado a 0,01 segundos, con acarreo: nunca 60")
    texto: str


class Direccion(_Salida):
    azimut_grados: float = Field(description="[0, 360) desde el norte, horario")
    angulo_x_grados: float = Field(description="[0, 360) desde el este, antihorario")
    rumbo: str
    proyeccion_este: float = Field(description="Componente este de un vector unitario")
    proyeccion_norte: float


class ValorAngulo(_Salida):
    grados_decimales: float
    gms: GMS
    radianes: float
    gon: float
    seno: float
    coseno: float
    tangente: Optional[float] = Field(description="null en 90° y 270°, donde no existe")
    direccion: Optional[Direccion] = Field(description="null si no se dijo desde dónde se mide el ángulo")
    verificacion: Verificacion


class ResultadoAngulo(ResultadoMotor):
    valor: ValorAngulo


# ───────────────────────────── triángulos ─────────────────────────────
class _Caso(_Entrada):
    incertidumbre_lado_m: Optional[MagnitudFinita] = Field(
        None, gt=0, le=1e6, description="± de cada lado medido; con ella se da el intervalo de cada resultado")
    incertidumbre_angulo_grados: Optional[MagnitudFinita] = Field(None, gt=0, le=10, description="± de cada ángulo medido")


class CasoLLL(_Caso):
    caso: Literal["LLL"]
    a_m: Lado
    b_m: Lado
    c_m: Lado
    incertidumbre_angulo_grados: None = Field(None, description="No aplica: en LLL no se mide ningún ángulo")


class CasoLAL(_Caso):
    caso: Literal["LAL"]
    a_m: Lado
    b_m: Lado
    C_grados: AnguloInterior = Field(..., description="Ángulo comprendido entre a y b")


class CasoALA(_Caso):
    caso: Literal["ALA"]
    A_grados: AnguloInterior
    B_grados: AnguloInterior
    c_m: Lado = Field(..., description="Lado comprendido entre A y B")


class CasoAAL(_Caso):
    caso: Literal["AAL"]
    A_grados: AnguloInterior
    B_grados: AnguloInterior
    a_m: Lado = Field(..., description="Lado opuesto a A")


class CasoLLA(_Caso):
    caso: Literal["LLA"]
    a_m: Lado = Field(..., description="Lado opuesto al ángulo dado")
    b_m: Lado
    A_grados: AnguloInterior = Field(..., description="Ángulo opuesto a a: puede haber 0, 1 o 2 triángulos")


class SolicitudTriangulo(_Entrada):
    datos: Union[CasoLLL, CasoLAL, CasoALA, CasoAAL, CasoLLA] = Field(..., discriminator="caso")


class Rango(_Salida):
    minimo: float
    maximo: float


class IntervalosTriangulo(_Salida):
    a_m: Rango
    b_m: Rango
    c_m: Rango
    A_grados: Rango
    B_grados: Rango
    C_grados: Rango
    area_m2: Rango


class Triangulo(_Salida):
    a_m: float
    b_m: float
    c_m: float
    A_grados: float
    B_grados: float
    C_grados: float
    area_m2: float
    perimetro_m: float
    tipo: Literal["acutangulo", "rectangulo", "obtusangulo"]
    verificacion: Verificacion
    intervalos: Optional[IntervalosTriangulo] = Field(description="null si no se declaró incertidumbre o si la medida no la soporta")


class ValorTriangulo(_Salida):
    n_soluciones: Optional[int] = Field(description="0, 1 o 2; null si el motor se abstuvo")
    soluciones: List[Triangulo]
    numero_condicion: Optional[float] = Field(
        description="Cuánto se amplifica un error relativo de los datos; null si no es finito (caso tangente o degenerado)")
    pasos: List[str]
    abstencion: Optional[Abstencion]


class ResultadoTriangulo(ResultadoMotor):
    valor: ValorTriangulo


# ───────────────────────────── semejanza y componentes ─────────────────────────────
class SolicitudSemejanza(_Entrada):
    a_m: Lado = Field(..., description="Lados del triángulo conocido")
    b_m: Lado
    c_m: Lado
    lado_conocido: Literal["a", "b", "c"] = Field(..., description="Lado homólogo que se conoce en el triángulo semejante")
    valor_conocido_m: Lado


class ValorSemejanza(_Salida):
    razon: Optional[float]
    a_m: Optional[float]
    b_m: Optional[float]
    c_m: Optional[float]
    razon_areas: Optional[float]
    verificacion: Optional[Verificacion]
    abstencion: Optional[Abstencion]


class ResultadoSemejanza(ResultadoMotor):
    valor: ValorSemejanza


class PlanoPorPendiente(_Entrada):
    modo: Literal["pendiente"]
    horizontal: Lado = Field(..., description="Avance horizontal, en la misma unidad que vertical (por ejemplo 12)")
    vertical: Lado = Field(..., description="Subida vertical (por ejemplo 5)")


class PlanoPorAngulo(_Entrada):
    modo: Literal["angulo"]
    grados: MagnitudFinita = Field(..., gt=0, lt=90, description="Inclinación con la horizontal")


class SolicitudComponentes(_Entrada):
    magnitud: MagnitudFinita = Field(..., gt=0, le=1e12, description="Fuerza o longitud, en la unidad que use quien llama")
    direccion: Literal["vertical", "horizontal", "normal_al_plano", "paralela_al_plano"]
    plano: Union[PlanoPorPendiente, PlanoPorAngulo] = Field(..., discriminator="modo")


class ValorComponentes(_Salida):
    inclinacion_grados: float
    horizontal: float
    vertical: float
    normal_al_plano: float
    paralela_al_plano: float
    longitud_inclinada_por_metro_horizontal: float = Field(
        description="1/cos θ: convierte una carga por metro inclinado en carga por metro de proyección horizontal")
    verificacion: Verificacion


class ResultadoComponentes(ResultadoMotor):
    valor: ValorComponentes
