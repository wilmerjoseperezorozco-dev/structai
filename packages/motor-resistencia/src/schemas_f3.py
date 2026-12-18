"""F3 de motor-resistencia (#1239): carga combinada en un punto, pandeo y ejes torsionales hiperestáticos."""
from __future__ import annotations

from typing import Annotated, List, Literal, Optional, Union

from pydantic import Field, model_validator

from .schemas import (AbstencionResistencia, CircularHueca, CircularMaciza, MagnitudFinita, MaterialDuctil,
                      MaterialFragil, NoNegativo, Positivo, ResultadoMotor, ValorEsfuerzos, _Entrada, _Salida)


# Cotas de dominio (no de diseño): rechazan entradas absurdas sin recortar ninguna estructura real.
Fuerza = Annotated[MagnitudFinita, Field(ge=-1e6, le=1e6)]        # kN
Momento = Annotated[MagnitudFinita, Field(ge=-1e6, le=1e6)]       # kN·m
Coordenada = Annotated[MagnitudFinita, Field(ge=-1e5, le=1e5)]    # mm


# ───────────────────────────── carga combinada ─────────────────────────────
class RectangularMaciza(_Entrada):
    tipo: Literal["rectangular_maciza"]
    b_mm: Positivo = Field(..., description="Ancho (dirección x)")
    h_mm: Positivo = Field(..., description="Alto (dirección y)")


class SolicitudCombinada(_Entrada):
    seccion: Annotated[Union[CircularMaciza, CircularHueca, RectangularMaciza], Field(discriminator="tipo")]
    x_mm: Coordenada = Field(..., description="Punto evaluado respecto al centroide")
    y_mm: Coordenada
    n_kn: Fuerza = Field(..., description="Axial, > 0 tracción")
    mx_knm: Momento = Field(..., description="> 0 comprime las fibras con y > 0")
    my_knm: Momento = Field(..., description="> 0 comprime las fibras con x > 0")
    t_knm: Momento = Field(..., description="Torsión alrededor del eje z, > 0 antihoraria vista desde +z")
    vx_kn: Fuerza
    vy_kn: Fuerza
    material: Optional[Annotated[Union[MaterialDuctil, MaterialFragil], Field(discriminator="tipo")]] = None


class ValorCombinada(_Salida):
    sigma_z_mpa: float = Field(description="Normal por axial y flexión")
    tau_zx_mpa: float = Field(description="Cortante en dirección x (torsión + Vx)")
    tau_zy_mpa: float = Field(description="Cortante en dirección y (torsión + Vy)")
    sigma_axial_mpa: float
    sigma_flexion_mpa: float
    tau_torsion_mpa: float
    tau_cortante_x_mpa: float
    tau_cortante_y_mpa: float
    estado: ValorEsfuerzos = Field(description="Estado de esfuerzo en el punto con la convención x↦z, y↦x, z↦y")
    pasos: List[str]


class ResultadoCombinada(ResultadoMotor):
    valor: ValorCombinada


# ───────────────────────────── pandeo ─────────────────────────────
class SolicitudPandeo(_Entrada):
    e_mpa: Positivo
    fy_mpa: Positivo
    area_mm2: Positivo
    inercia_mm4: Positivo = Field(..., description="Inercia del eje de pandeo (la menor si no hay arriostramiento)")
    longitud_m: Positivo = Field(..., description="Longitud no arriostrada")
    apoyos: Literal["articulado_articulado", "empotrado_libre", "empotrado_articulado", "empotrado_empotrado"]
    p_kn: Optional[NoNegativo] = Field(None, description="Compresión aplicada")
    momento_knm: Optional[NoNegativo] = Field(None, description="Momento de primer orden (viga-columna)")
    modulo_s_mm3: Optional[Positivo] = None

    @model_validator(mode="after")
    def _vc(self):
        if (self.momento_knm is None) != (self.modulo_s_mm3 is None):
            raise ValueError("momento_knm y modulo_s_mm3 van juntos")
        if self.momento_knm is not None and self.p_kn is None:
            raise ValueError("La viga-columna necesita p_kn")
        return self


class ValorPandeo(_Salida):
    abstencion: Optional[AbstencionResistencia] = None
    k: float = Field(description="Factor de longitud efectiva teórico de la ecuación diferencial")
    radio_giro_mm: float
    esbeltez: float
    esbeltez_transicion: float
    excede_esbeltez_200: bool
    regimen: Literal["euler", "johnson"]
    esfuerzo_critico_mpa: float
    carga_critica_kn: float
    factor_seguridad: Optional[float] = None
    factor_amplificacion: Optional[float] = None
    sigma_viga_columna_mpa: Optional[float] = None
    pasos: List[str]


class ResultadoPandeo(ResultadoMotor):
    valor: ValorPandeo


# ───────────────────────────── eje hiperestático ─────────────────────────────
class TramoEje(_Entrada):
    seccion: Annotated[Union[CircularMaciza, CircularHueca], Field(discriminator="tipo")]
    longitud_m: Positivo
    g_mpa: Positivo
    tau_fluencia_mpa: Optional[Positivo] = None


class ParNudo(_Entrada):
    nudo: int = Field(..., ge=1)
    t_knm: Momento


class SolicitudEje(_Entrada):
    tramos: List[TramoEje] = Field(..., min_length=1, max_length=50)
    pares: List[ParNudo] = Field(..., min_length=1, max_length=50)
    apoyos: Literal["empotrado_libre", "empotrado_empotrado"]


class TramoEjeSalida(_Salida):
    tramo: int
    torsor_knm: float
    tau_max_mpa: float
    giro_rad: float


class ValorEje(_Salida):
    hiperestatico: bool
    abstencion: Optional[AbstencionResistencia] = None
    tramos: Optional[List[TramoEjeSalida]] = None
    giros_nudos_rad: Optional[List[float]] = None
    reaccion_izquierda_knm: Optional[float] = None
    reaccion_derecha_knm: Optional[float] = None
    residuo_equilibrio_knm: Optional[float] = None
    residuo_compatibilidad_rad: Optional[float] = None
    pasos: List[str]


class ResultadoEje(ResultadoMotor):
    valor: ValorEje
