"""F3 de motor-resistencia (#1239): carga combinada en un punto, pandeo y ejes torsionales hiperestáticos."""
from __future__ import annotations

from typing import Annotated, List, Literal, Optional, Union

from pydantic import Field, model_validator

from .schemas import (AbstencionResistencia, CircularHueca, CircularMaciza, Coordenada, Fuerza, MagnitudFinita,
                      MaterialDuctil, MaterialFragil, Momento, NoNegativo, Positivo, RectangularMaciza, ResultadoMotor,
                      ValorEsfuerzos, _Entrada, _Salida)


# ───────────────────────────── carga combinada ─────────────────────────────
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
    tau_torsion_mpa: float = Field(description="Magnitud del cortante por torsión en el punto")
    tau_cortante_x_mpa: float
    tau_cortante_y_mpa: float
    estado: ValorEsfuerzos = Field(description="Estado de esfuerzo en el punto con la convención x↦z, y↦x, z↦y")
    pasos: List[str]


class ResultadoCombinada(ResultadoMotor):
    valor: ValorCombinada


# ───────────────────────────── pandeo ─────────────────────────────
CasoApoyo = Literal["empotrado_empotrado", "empotrado_articulado", "empotrado_guiado", "articulado_articulado",
                    "empotrado_libre", "articulado_guiado"]
GNudo = Annotated[MagnitudFinita, Field(ge=0, le=1e4)]


class SolicitudPandeo(_Entrada):
    e_mpa: Positivo
    fy_mpa: Positivo
    area_mm2: Positivo
    inercia_mm4: Positivo = Field(..., description="Inercia del eje de pandeo (la menor si no hay arriostramiento)")
    longitud_m: Positivo = Field(..., description="Longitud no arriostrada")
    apoyos: Optional[CasoApoyo] = Field(None, description="Caso ideal de bordes; 'guiado' = sin giro con traslación libre")
    criterio_k: Literal["teorico", "recomendado", "nomograma", "nsr10_arriostrado"] = Field(
        "teorico", description="teorico: bordes ideales; recomendado: Comentario AISC 360 Tabla C-A-7.1; nomograma: "
                               "G_A y G_B (Jackson-Moreland exacto); nsr10_arriostrado: K = 1,0 (F.2.3.2, C.10.10.6.3)")
    g_a: Optional[GNudo] = Field(None, description="G = Σ(EI/L)columnas / Σ(EI/L)vigas en el extremo A")
    g_b: Optional[GNudo] = None
    desplazable: Optional[bool] = Field(None, description="Pórtico con desplazamiento lateral (no arriostrado)")
    material_columna: Literal["generico", "acero", "concreto"] = Field(
        "generico", description="acero: añade Fcr, Pn y φPn de NSR-10 F.2.5.3; concreto: límites de esbeltez C.10.10.1")
    m1_m2: Optional[Annotated[MagnitudFinita, Field(ge=-1, le=1)]] = Field(
        None, description="Concreto arriostrado: M1/M2 (+ curvatura simple, − doble) para kℓu/r ≤ 34 − 12·M1/M2")
    p_kn: Optional[NoNegativo] = Field(None, description="Compresión aplicada")
    momento_knm: Optional[NoNegativo] = Field(None, description="Momento de primer orden (viga-columna)")
    modulo_s_mm3: Optional[Positivo] = None

    @model_validator(mode="after")
    def _vc(self):
        if (self.momento_knm is None) != (self.modulo_s_mm3 is None):
            raise ValueError("momento_knm y modulo_s_mm3 van juntos")
        if self.momento_knm is not None and self.p_kn is None:
            raise ValueError("La viga-columna necesita p_kn")
        if self.criterio_k == "nomograma":
            if self.g_a is None or self.g_b is None or self.desplazable is None:
                raise ValueError("El nomograma necesita g_a, g_b y desplazable")
        elif self.criterio_k in ("teorico", "recomendado") and self.apoyos is None:
            raise ValueError(f"criterio_k = {self.criterio_k} necesita apoyos")
        if self.criterio_k == "nsr10_arriostrado" and self.desplazable:
            raise ValueError("K = 1,0 de la NSR-10 solo aplica a pórticos arriostrados (desplazable = false)")
        return self


class ResistenciaAceroF253(_Salida):
    fe_mpa: float = Field(description="Esfuerzo de pandeo elástico π²E/(KL/r)² (F.2.5.3-4)")
    limite_esbeltez: float = Field(description="4,71·√(E/Fy)")
    ecuacion: Literal["F.2.5.3-2", "F.2.5.3-3"]
    fcr_mpa: float
    pn_kn: float = Field(description="Resistencia nominal Pn = Fcr·Ag (F.2.5.3-1)")
    phi_c: float = Field(description="φc = 0,90 (F.2.5.1)")
    phi_pn_kn: float = Field(description="Resistencia de diseño φc·Pn")
    cumple: Optional[bool] = Field(None, description="Pu ≤ φPn, si se declaró p_kn como carga mayorada")


class EsbeltezConcretoC1010(_Salida):
    limite: float = Field(description="22 desplazable (C.10-6); 34 − 12·M1/M2 ≤ 40 arriostrado (C.10-7)")
    m1_m2_usado: Optional[float] = None
    puede_ignorar_esbeltez: bool
    k_llevado_a_1: bool = Field(description="C.10.10.7.2: en pórtico desplazable K no puede ser menor de 1,0")


class PuntoCurvaColumna(_Salida):
    esbeltez: float
    fcr_mpa: float
    phi_fcr_mpa: float


class ValorPandeo(_Salida):
    abstencion: Optional[AbstencionResistencia] = None
    k: float = Field(description="Factor de longitud efectiva usado en el cálculo")
    criterio_k: str
    desplazable: Optional[bool] = None
    k_teorico: Optional[float] = Field(None, description="Bordes ideales (solo con apoyos)")
    k_recomendado: Optional[float] = Field(None, description="Comentario AISC 360 Tabla C-A-7.1 (solo con apoyos)")
    k_aproximado_dumonteil: Optional[float] = Field(None, description="Fórmula aproximada del nomograma, como control")
    resistencia_acero: Optional[ResistenciaAceroF253] = None
    esbeltez_concreto: Optional[EsbeltezConcretoC1010] = None
    curva_columna: Optional[List[PuntoCurvaColumna]] = Field(None, description="Acero: Fcr y φFcr contra KL/r (0–200)")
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
    seccion: Annotated[Union[CircularMaciza, CircularHueca, RectangularMaciza], Field(discriminator="tipo")]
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
