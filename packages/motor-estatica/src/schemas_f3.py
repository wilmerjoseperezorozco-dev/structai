"""Entradas y salidas tipadas de la F3 de motor-estatica (#1238): cables, secciones compuestas, cuerpo rígido 3D y
fricción seca. Unidades: kN, m, kN·m; ángulos en grados."""
from __future__ import annotations

from typing import Annotated, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .schemas import Abstencion, Determinacion, MagnitudFinita, Punto, ResultadoMotor  # noqa: F401

Positivo = Annotated[MagnitudFinita, Field(gt=0)]


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class _Salida(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Equilibrio3D(_Salida):
    suma_f_kn: List[float] = Field(description="ΣFx, ΣFy, ΣFz de cargas + reacciones")
    suma_m_knm: List[float] = Field(description="ΣMx, ΣMy, ΣMz respecto al origen")
    residuo_relativo: float
    tolerancia_relativa: float
    cierra: bool


# ───────────────────────────── cables ─────────────────────────────
class CargaCable(_Entrada):
    x_m: MagnitudFinita
    p_kn: Positivo = Field(..., description="Carga vertical hacia abajo")


class CableConcentradas(_Entrada):
    modo: Literal["concentradas"]
    apoyo_a: Punto
    apoyo_b: Punto
    cargas: List[CargaCable] = Field(..., min_length=1, max_length=100)
    punto_conocido: Punto = Field(..., description="Un punto del cable con su altura conocida, en la abscisa de una "
                                                   "carga (fija la tensión horizontal)")


class CableParabolico(_Entrada):
    modo: Literal["parabolico"]
    apoyo_a: Punto
    apoyo_b: Punto
    w_kn_m: Positivo = Field(..., description="Carga uniforme por metro HORIZONTAL (tablero de puente colgante)")
    flecha_m: Positivo = Field(..., description="Flecha a mitad de luz, medida en vertical desde la cuerda")


class CableCatenaria(_Entrada):
    modo: Literal["catenaria"]
    apoyo_a: Punto
    apoyo_b: Punto
    w0_kn_m: Positivo = Field(..., description="Peso propio por metro de LONGITUD del cable")
    flecha_m: Optional[Positivo] = Field(None, description="Flecha a mitad de luz; solo con apoyos a la misma altura")
    longitud_m: Optional[Positivo] = Field(None, description="Longitud del cable; obligatoria con apoyos desnivelados")

    @model_validator(mode="after")
    def _uno(self):
        if (self.flecha_m is None) == (self.longitud_m is None):
            raise ValueError("Catenaria: declare flecha_m o longitud_m, uno solo")
        return self


SolicitudCable = Annotated[Union[CableConcentradas, CableParabolico, CableCatenaria], Field(discriminator="modo")]


class TramoCable(_Salida):
    x_inicio_m: float
    x_fin_m: float
    pendiente: float
    tension_kn: float


class ReaccionCable(_Salida):
    rx_kn: float
    ry_kn: float
    tension_kn: float


class ValorCable(_Salida):
    modo: Literal["concentradas", "parabolico", "catenaria"]
    tension_horizontal_kn: float = Field(description="H, constante en todo el cable (solo cargas verticales)")
    tension_max_kn: float
    reaccion_a: ReaccionCable
    reaccion_b: ReaccionCable
    longitud_m: float
    flecha_max_bajo_cuerda_m: float
    geometria: List[Punto]
    tramos: Optional[List[TramoCable]] = None
    parabola_equivalente_h_kn: Optional[float] = Field(None, description="Catenaria: H de la parábola con la misma "
                                                                         "carga total repartida en la luz, para comparar")
    equilibrio: Equilibrio3D
    pasos: List[str]


class ResultadoCable(ResultadoMotor):
    valor: ValorCable


# ───────────────────────────── secciones ─────────────────────────────
class Rectangulo(_Entrada):
    forma: Literal["rectangulo"]
    centro: Punto
    b_m: Positivo
    h_m: Positivo
    hueco: bool = Field(..., description="true resta el área (perforación); false la suma")


class Circulo(_Entrada):
    forma: Literal["circulo"]
    centro: Punto
    radio_m: Positivo
    hueco: bool


class Poligono(_Entrada):
    forma: Literal["poligono"]
    vertices: List[Punto] = Field(..., min_length=3, max_length=200, description="En orden, horario o antihorario")
    hueco: bool


class SolicitudSeccion(_Entrada):
    partes: List[Annotated[Union[Rectangulo, Circulo, Poligono], Field(discriminator="forma")]] = Field(
        ..., min_length=1, max_length=100)


class ParteSalida(_Salida):
    indice: int
    forma: str
    hueco: bool
    area_m2: float = Field(description="Con signo: negativa si es hueco")
    xc_m: float
    yc_m: float
    ix_propio_m4: float
    iy_propio_m4: float
    ixy_propio_m4: float


class ValorSeccion(_Salida):
    area_m2: float
    xc_m: float
    yc_m: float
    ix_m4: float = Field(description="Respecto al eje x centroidal")
    iy_m4: float
    ixy_m4: float
    i1_m4: float = Field(description="Momento principal máximo")
    i2_m4: float
    angulo_principal_grados: float = Field(description="Del eje x al eje principal de I1, antihorario")
    rx_m: float
    ry_m: float
    sx_superior_m3: float
    sx_inferior_m3: float
    sy_izquierdo_m3: float
    sy_derecho_m3: float
    partes: List[ParteSalida]
    pasos: List[str]


class ResultadoSeccion(ResultadoMotor):
    valor: ValorSeccion


# ───────────────────────────── cuerpo rígido 3D ─────────────────────────────
class Vector(_Entrada):
    x: MagnitudFinita
    y: MagnitudFinita
    z: MagnitudFinita


class Apoyo3D(_Entrada):
    id: str = Field(..., min_length=1, max_length=40)
    tipo: Literal["rotula", "empotramiento", "bisagra", "cojinete", "biela", "cable", "rodillo"] = Field(
        ..., description="rotula: Fx, Fy, Fz; empotramiento: 3 fuerzas y 3 momentos; bisagra: 3 fuerzas y 2 momentos "
                         "perpendiculares al eje; cojinete: 2 fuerzas perpendiculares al eje; biela, cable y rodillo: "
                         "1 fuerza en la dirección dada (el cable solo tracción)")
    punto: Vector
    direccion: Optional[Vector] = Field(None, description="Eje de la bisagra o del cojinete; dirección de la fuerza "
                                                          "de biela, cable (hacia el anclaje) o rodillo (normal)")

    @model_validator(mode="after")
    def _dir(self):
        necesita = self.tipo in ("bisagra", "cojinete", "biela", "cable", "rodillo")
        if necesita and self.direccion is None:
            raise ValueError(f"Apoyo {self.id}: el tipo {self.tipo} exige direccion")
        if not necesita and self.direccion is not None:
            raise ValueError(f"Apoyo {self.id}: el tipo {self.tipo} no lleva direccion")
        return self


class Fuerza3D(_Entrada):
    punto: Vector
    fuerza_kn: Vector


class Par3D(_Entrada):
    momento_knm: Vector


class SolicitudCuerpo3D(_Entrada):
    apoyos: List[Apoyo3D] = Field(..., min_length=1, max_length=30)
    fuerzas: List[Fuerza3D] = Field(default_factory=list, max_length=200)
    pares: List[Par3D] = Field(default_factory=list, max_length=50)


class Reaccion3D(_Salida):
    apoyo: str
    tipo: str
    fuerza_kn: List[float]
    momento_knm: List[float]
    axial_kn: Optional[float] = None


class ValorCuerpo3D(_Salida):
    determinacion: Determinacion
    abstencion: Optional[Abstencion] = None
    reacciones: Optional[List[Reaccion3D]] = None
    equilibrio: Optional[Equilibrio3D] = None
    pasos: List[str]


class ResultadoCuerpo3D(ResultadoMotor):
    valor: ValorCuerpo3D


# ───────────────────────────── fricción ─────────────────────────────
class FriccionBloque(_Entrada):
    modo: Literal["bloque"]
    peso_kn: Positivo
    base_m: Positivo = Field(..., description="Dimensión del bloque paralela al plano")
    altura_m: Positivo
    altura_fuerza_m: Positivo = Field(..., description="Altura, sobre el plano, de la fuerza P paralela al plano que "
                                                       "empuja el bloque hacia arriba de la pendiente")
    mu_estatico: Annotated[MagnitudFinita, Field(ge=0, le=2)]
    angulo_plano_grados: Annotated[MagnitudFinita, Field(ge=0, lt=90)]

    @model_validator(mode="after")
    def _altura(self):
        if self.altura_fuerza_m > self.altura_m:
            raise ValueError("La fuerza se aplica por encima del bloque")
        return self


class FriccionBanda(_Entrada):
    modo: Literal["banda"]
    tension_floja_kn: Positivo
    mu_estatico: Annotated[MagnitudFinita, Field(ge=0, le=2)]
    angulo_contacto_grados: Annotated[MagnitudFinita, Field(gt=0, le=36000)]


class FriccionCuna(_Entrada):
    """Bloque guiado por una pared vertical, apoyado en la cara inclinada de una cuña que se empuja en horizontal
    sobre el piso. Fricción en las tres superficies: pared–bloque, cuña–bloque y piso–cuña."""
    modo: Literal["cuna"]
    peso_bloque_kn: Positivo
    peso_cuna_kn: Annotated[MagnitudFinita, Field(ge=0)]
    angulo_cuna_grados: Annotated[MagnitudFinita, Field(gt=0, lt=60)]
    mu_pared: Annotated[MagnitudFinita, Field(ge=0, le=2)]
    mu_cuna_bloque: Annotated[MagnitudFinita, Field(ge=0, le=2)]
    mu_piso: Annotated[MagnitudFinita, Field(ge=0, le=2)]


SolicitudFriccion = Annotated[Union[FriccionBloque, FriccionBanda, FriccionCuna], Field(discriminator="modo")]


class NormalesCuna(_Salida):
    pared_kn: float
    cuna_bloque_kn: float
    piso_kn: float


class ValorFriccion(_Salida):
    modo: Literal["bloque", "banda", "cuna"]
    p_deslizamiento_kn: Optional[float] = Field(None, description="P que inicia el deslizamiento hacia arriba")
    p_vuelco_kn: Optional[float] = Field(None, description="P que inicia el vuelco sobre la arista de arriba")
    p_critica_kn: Optional[float] = None
    falla: Optional[Literal["desliza", "vuelca", "simultanea"]] = None
    normal_kn: Optional[float] = None
    p_minima_para_sostener_kn: Optional[float] = Field(None, description="P mínima para que no baje (0 si se sostiene "
                                                                         "solo por fricción)")
    se_desliza_sin_fuerza: Optional[bool] = None
    se_vuelca_sin_fuerza: Optional[bool] = None
    tension_tensa_kn: Optional[float] = Field(None, description="Banda: T2 = T1·e^(μβ)")
    razon_tensiones: Optional[float] = None
    p_subir_kn: Optional[float] = Field(None, description="Cuña: empuje que inicia la subida del bloque")
    p_bajar_kn: Optional[float] = Field(None, description="Cuña: fuerza en la cuña con la bajada inminente; ≤ 0 "
                                                          "significa que hay que tirar de ella (autobloqueante)")
    autobloqueante: Optional[bool] = Field(None, description="Cuña: sin empuje, el bloque no la expulsa")
    normales_subir: Optional[NormalesCuna] = None
    residuo_equilibrio: Optional[float] = Field(None, description="Cuña: residuo del equilibrio del conjunto")
    pasos: List[str]


class ResultadoFriccion(ResultadoMotor):
    valor: ValorFriccion
