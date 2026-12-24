"""Entradas y salidas tipadas de motor-estatica (#1238). Unidades: kN, m, kN·m; ángulos en grados desde +x, antihorario.

Convenciones (las mismas de un curso de Estática):
- Momentos y giros positivos en sentido antihorario (eje z saliente).
- Fuerza interna normal N > 0 en tracción. Cortante V y momento M con la convención de vigas: en la cara derecha del
  tramo izquierdo, V > 0 apunta hacia −n y M > 0 es antihorario (flexión que comprime la fibra del lado +n). Para una
  barra horizontal recorrida de izquierda a derecha, n = +y y M > 0 es la flexión positiva (cóncava hacia arriba).
- En armaduras, la fuerza de barra es positiva en tracción.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402
from contrato_motor.entradas import MagnitudFinita  # noqa: E402
from contrato_motor.equilibrio import EquilibrioGlobal2D  # noqa: E402

TipoApoyo = Literal["rodillo", "articulacion", "empotramiento", "biela", "cable"]
Clasificacion = Literal["isostatica", "hiperestatica", "inestable"]


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class _Salida(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Punto(_Entrada):
    x: MagnitudFinita = Field(..., description="m")
    y: MagnitudFinita = Field(..., description="m")


# ───────────────────────────── cuerpos rígidos ─────────────────────────────
class Cuerpo(_Entrada):
    id: str = Field(..., min_length=1, max_length=40)
    puntos: List[Punto] = Field(..., min_length=2, max_length=50,
                                description="Eje del cuerpo como polilínea abierta (viga, marco en L, arco poligonal)")


class Apoyo(_Entrada):
    id: str = Field(..., min_length=1, max_length=40)
    cuerpo: str
    tipo: TipoApoyo = Field(..., description="rodillo: 1 reacción en la dirección dada; articulacion: Rx, Ry; "
                                             "empotramiento: Rx, Ry, M; biela/cable: fuerza axial hacia el anclaje "
                                             "(el cable solo admite tracción)")
    punto: Punto
    angulo_grados: Optional[MagnitudFinita] = Field(None, description="rodillo: dirección de la reacción (normal a la superficie, "
                                                             "hacia el cuerpo); biela/cable: dirección del punto hacia el "
                                                             "anclaje. Obligatorio en esos tipos y prohibido en los demás")

    @model_validator(mode="after")
    def _angulo(self):
        necesita = self.tipo in ("rodillo", "biela", "cable")
        if necesita and self.angulo_grados is None:
            raise ValueError(f"Apoyo {self.id}: el tipo {self.tipo} exige angulo_grados (dirección de la reacción)")
        if not necesita and self.angulo_grados is not None:
            raise ValueError(f"Apoyo {self.id}: el tipo {self.tipo} no lleva angulo_grados")
        return self


class ArticulacionInterna(_Entrada):
    id: str = Field(..., min_length=1, max_length=40)
    cuerpos: List[str] = Field(..., min_length=2, max_length=2, description="Los dos cuerpos que une (rótula: transmite "
                                                                            "fuerza, no momento)")
    punto: Punto


class CargaPuntual(_Entrada):
    cuerpo: str
    punto: Punto
    fx_kn: MagnitudFinita
    fy_kn: MagnitudFinita


class MomentoAplicado(_Entrada):
    cuerpo: str
    punto: Punto
    m_knm: MagnitudFinita = Field(..., description="Par aplicado, antihorario positivo")


class CargaDistribuida(_Entrada):
    cuerpo: str
    desde: Punto
    hasta: Punto
    q_inicio_kn_m: MagnitudFinita = Field(..., description="Intensidad en «desde», por metro de longitud del tramo cargado")
    q_fin_kn_m: MagnitudFinita = Field(..., description="Intensidad en «hasta»; la variación es lineal (trapecio o triángulo)")
    angulo_grados: MagnitudFinita = Field(..., description="Dirección de la carga (−90 = hacia abajo)")


class SolicitudCuerpos(_Entrada):
    cuerpos: List[Cuerpo] = Field(..., min_length=1, max_length=20)
    apoyos: List[Apoyo] = Field(..., min_length=1, max_length=40)
    articulaciones_internas: List[ArticulacionInterna] = Field(default_factory=list, max_length=40)
    cargas_puntuales: List[CargaPuntual] = Field(default_factory=list, max_length=200)
    momentos: List[MomentoAplicado] = Field(default_factory=list, max_length=200)
    distribuidas: List[CargaDistribuida] = Field(default_factory=list, max_length=200)
    puntos_por_tramo: int = Field(21, ge=3, le=201, description="Puntos de muestreo de los diagramas por tramo recto")


class Abstencion(_Salida):
    regla: Literal["mecanismo", "hiperestatica", "cable_en_compresion"]
    motivo: str
    que_hacer: str


class Determinacion(_Salida):
    clasificacion: Clasificacion
    incognitas: int = Field(description="Reacciones de apoyo + 2 por rótula interna")
    ecuaciones: int = Field(description="3 por cuerpo rígido")
    rango_matriz_equilibrio: int
    grado_hiperestaticidad: int = Field(description="incógnitas − ecuaciones; > 0 hiperestática")
    explicacion: str


class Reaccion(_Salida):
    apoyo: str
    tipo: TipoApoyo
    rx_kn: float
    ry_kn: float
    m_knm: float = Field(description="Solo en empotramientos; 0 en los demás")
    axial_kn: Optional[float] = Field(None, description="Biela o cable: fuerza hacia el anclaje (> 0 tracción)")


class FuerzaRotula(_Salida):
    articulacion: str
    sobre_cuerpo: str = Field(description="Fuerza que el otro cuerpo ejerce sobre este (el otro recibe la opuesta)")
    hx_kn: float
    hy_kn: float


class PuntoDiagrama(_Salida):
    s_m: float = Field(description="Distancia medida sobre el eje del cuerpo desde su primer punto")
    x_m: float
    y_m: float
    n_kn: float
    v_kn: float
    m_knm: float


class DiagramaCuerpo(_Salida):
    cuerpo: str
    puntos: List[PuntoDiagrama]
    n_max_abs_kn: float
    v_max_abs_kn: float
    m_max_kn_m: float
    m_min_kn_m: float
    s_m_max_m: float = Field(description="Posición de M máximo")
    s_m_min_m: float = Field(description="Posición de M mínimo")


class ValorCuerpos(_Salida):
    determinacion: Determinacion
    abstencion: Optional[Abstencion] = Field(None, description="Si existe, no hay reacciones ni diagramas")
    reacciones: Optional[List[Reaccion]] = None
    fuerzas_rotulas: Optional[List[FuerzaRotula]] = None
    diagramas: Optional[List[DiagramaCuerpo]] = None
    equilibrio: Optional[EquilibrioGlobal2D] = Field(None, description="ΣF y ΣM de cargas + reacciones, aparte del "
                                                                         "sistema resuelto (#1245)")
    residuo_por_cuerpo_max: Optional[float] = Field(None, description="Máximo residuo relativo de las 3 ecuaciones de "
                                                                      "cada cuerpo, rótulas incluidas")
    pasos: List[str] = Field(description="DCL, ecuaciones y solución, en orden, para el modo paso a paso (#1247)")


class ResultadoCuerpos(ResultadoMotor):
    valor: ValorCuerpos


# ───────────────────────────── armaduras ─────────────────────────────
class ApoyoNudo(_Entrada):
    nudo: int = Field(..., ge=0)
    tipo: Literal["rodillo", "articulacion"]
    angulo_grados: Optional[MagnitudFinita] = Field(None, description="Rodillo: dirección de la reacción; obligatorio en rodillo")

    @model_validator(mode="after")
    def _angulo(self):
        if self.tipo == "rodillo" and self.angulo_grados is None:
            raise ValueError(f"Apoyo en el nudo {self.nudo}: el rodillo exige angulo_grados")
        if self.tipo == "articulacion" and self.angulo_grados is not None:
            raise ValueError(f"Apoyo en el nudo {self.nudo}: la articulación no lleva angulo_grados")
        return self


class Barra(_Entrada):
    i: int = Field(..., ge=0)
    j: int = Field(..., ge=0)


class CargaNudo(_Entrada):
    nudo: int = Field(..., ge=0)
    fx_kn: MagnitudFinita
    fy_kn: MagnitudFinita


class CorteArmadura(_Entrada):
    barras: List[int] = Field(..., min_length=1, max_length=3, description="Barras que corta la sección (hasta 3, las "
                                                                            "incógnitas de ΣFx, ΣFy y ΣM)")
    nudos_lado: List[int] = Field(..., min_length=1, max_length=300, description="Nudos del lado que se aísla")


class SolicitudArmadura(_Entrada):
    nudos: List[Punto] = Field(..., min_length=2, max_length=300)
    barras: List[Barra] = Field(..., min_length=1, max_length=600)
    apoyos: List[ApoyoNudo] = Field(..., min_length=1, max_length=50)
    cargas: List[CargaNudo] = Field(default_factory=list, max_length=300)
    corte: Optional[CorteArmadura] = Field(None, description="Si se da, resuelve también por el método de las secciones")


class FuerzaBarra(_Salida):
    barra: int
    i: int
    j: int
    longitud_m: float
    fuerza_kn: float = Field(description="> 0 tracción, < 0 compresión")
    estado: Literal["traccion", "compresion", "fuerza_nula"]


class ReaccionNudo(_Salida):
    nudo: int
    rx_kn: float
    ry_kn: float


class BarraNulaInspeccion(_Salida):
    barra: int
    nudo: int
    regla: Literal["dos_barras_no_colineales", "tres_barras_dos_colineales"] = Field(
        description="Nudo sin carga ni apoyo con 2 barras no colineales (las dos son nulas) o con 3 barras de las que 2 "
                    "son colineales (la tercera es nula)")


class FuerzaCorte(_Salida):
    barra: int
    fuerza_kn: float = Field(description="> 0 tracción")


class SeccionArmadura(_Salida):
    barras: List[FuerzaCorte]
    diferencia_max_con_nudos_kn: float = Field(description="Diferencia con el método de los nudos (comprobación cruzada)")
    residuo_relativo: float = Field(description="Residuo de ΣFx, ΣFy, ΣM del lado aislado")
    pasos: List[str]


class ValorArmadura(_Salida):
    determinacion: Determinacion
    abstencion: Optional[Abstencion] = None
    barras: Optional[List[FuerzaBarra]] = None
    reacciones: Optional[List[ReaccionNudo]] = None
    barras_fuerza_nula: Optional[List[int]] = None
    fuerza_nula_por_inspeccion: Optional[List[BarraNulaInspeccion]] = Field(
        None, description="Las que se reconocen sin resolver, por las dos reglas de nudo (subconjunto de barras_fuerza_nula)")
    seccion: Optional[SeccionArmadura] = None
    equilibrio: Optional[EquilibrioGlobal2D] = None
    residuo_nudos_max: Optional[float] = Field(None, description="Máximo residuo relativo de ΣFx, ΣFy en los nudos")
    pasos: List[str]


class ResultadoArmadura(ResultadoMotor):
    valor: ValorArmadura
