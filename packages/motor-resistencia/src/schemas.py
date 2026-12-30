"""Entradas y salidas tipadas de motor-resistencia (#1239).

Unidades: fuerzas en kN, momentos en kN·m, longitudes de barra en m, dimensiones de sección en mm, esfuerzos y
módulos en MPa (N/mm²), desplazamientos en mm, temperatura en °C. Tracción positiva.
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
from contrato_motor.entradas import MagnitudFinita  # noqa: E402

Positivo = Annotated[MagnitudFinita, Field(gt=0)]
NoNegativo = Annotated[MagnitudFinita, Field(ge=0)]
# Cotas de dominio (no de diseño): rechazan entradas absurdas sin recortar ninguna estructura real.
Fuerza = Annotated[MagnitudFinita, Field(ge=-1e6, le=1e6)]        # kN
Momento = Annotated[MagnitudFinita, Field(ge=-1e6, le=1e6)]       # kN·m
Coordenada = Annotated[MagnitudFinita, Field(ge=-1e5, le=1e5)]    # mm
Esfuerzo = Annotated[MagnitudFinita, Field(ge=-1e5, le=1e5)]      # MPa


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class _Salida(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class AbstencionResistencia(_Salida):
    regla: Literal["fuera_rango_elastico", "no_es_pared_delgada", "pared_gruesa", "pandeo"]
    motivo: str
    que_hacer: str


# ───────────────────────────── axial ─────────────────────────────
class TramoAxial(_Entrada):
    longitud_m: Positivo
    area_mm2: Positivo
    e_mpa: Positivo = Field(..., le=1_500_000, allow_inf_nan=False)
    alfa_por_c: Optional[Positivo] = Field(None, le=1e-3, description="Coeficiente de dilatación térmica (1/°C)")
    delta_t_c: Optional[Annotated[MagnitudFinita, Field(ge=-300, le=1500)]] = Field(
        None, description="Cambio de temperatura del tramo (°C); de −300 a 1500 °C")
    fy_mpa: Optional[Positivo] = Field(None, le=10_000, description="Si se da, el motor se abstiene cuando |σ| > fy")

    @model_validator(mode="after")
    def _termico(self):
        if (self.alfa_por_c is None) != (self.delta_t_c is None):
            raise ValueError("alfa_por_c y delta_t_c van juntos")
        return self


class CargaNudoAxial(_Entrada):
    nudo: int = Field(..., ge=1, description="Nudo entre tramos (1 … n); el nudo 0 es el empotramiento izquierdo")
    p_kn: Fuerza = Field(..., description="Positiva hacia la derecha (aleja del empotramiento izquierdo)")


class SolicitudAxial(_Entrada):
    tramos: List[TramoAxial] = Field(..., min_length=1, max_length=50)
    cargas: List[CargaNudoAxial] = Field(default_factory=list, max_length=50)
    apoyos: Literal["empotrado_libre", "empotrado_empotrado"]
    holgura_mm: Optional[NoNegativo] = Field(None, description="Solo empotrado_empotrado: separación inicial entre el "
                                                                "extremo derecho y su muro")


class TramoAxialSalida(_Salida):
    tramo: int
    normal_kn: float
    esfuerzo_mpa: float
    deformacion_unitaria: float
    alargamiento_mm: float
    alargamiento_termico_mm: float


class ValorAxial(_Salida):
    hiperestatica: bool
    contacto_muro_derecho: Optional[bool]
    abstencion: Optional[AbstencionResistencia] = None
    tramos: Optional[List[TramoAxialSalida]] = None
    desplazamientos_nudos_mm: Optional[List[float]] = None
    reaccion_izquierda_kn: Optional[float] = Field(None, description="Fuerza del muro izquierdo sobre la barra (+ derecha)")
    reaccion_derecha_kn: Optional[float] = None
    residuo_equilibrio_kn: Optional[float] = None
    residuo_compatibilidad_mm: Optional[float] = None
    pasos: List[str]


class ResultadoAxial(ResultadoMotor):
    valor: ValorAxial


# ───────────────────────────── torsión ─────────────────────────────
class CircularMaciza(_Entrada):
    tipo: Literal["circular_maciza"]
    d_mm: Positivo


class CircularHueca(_Entrada):
    tipo: Literal["circular_hueca"]
    d_ext_mm: Positivo
    d_int_mm: Positivo

    @model_validator(mode="after")
    def _d(self):
        if self.d_int_mm >= self.d_ext_mm:
            raise ValueError("El diámetro interior debe ser menor que el exterior")
        return self


class TramoPared(_Entrada):
    longitud_mm: Positivo = Field(..., description="Longitud sobre la línea media")
    espesor_mm: Positivo


class CerradaPared(_Entrada):
    tipo: Literal["cerrada_pared_delgada"]
    area_encerrada_mm2: Positivo = Field(..., description="Área encerrada por la línea media de la pared (Am)")
    tramos: List[TramoPared] = Field(..., min_length=1, max_length=50)


class AbiertaPared(_Entrada):
    tipo: Literal["abierta_pared_delgada"]
    tramos: List[TramoPared] = Field(..., min_length=1, max_length=50)


class RectangularMaciza(_Entrada):
    tipo: Literal["rectangular_maciza"]
    b_mm: Positivo = Field(..., description="Ancho (dirección x)")
    h_mm: Positivo = Field(..., description="Alto (dirección y)")


class SolicitudTorsion(_Entrada):
    seccion: Annotated[Union[CircularMaciza, CircularHueca, RectangularMaciza, CerradaPared, AbiertaPared],
                       Field(discriminator="tipo")]
    t_knm: Momento
    g_mpa: Positivo = Field(..., le=600_000, allow_inf_nan=False)
    longitud_m: Positivo
    tau_fluencia_mpa: Optional[Positivo] = Field(None, description="Si se da, se abstiene cuando τmáx > τy")
    densidad_kg_m3: Optional[Annotated[MagnitudFinita, Field(gt=0, le=25000)]] = Field(
        None, description="Densidad del material, para la masa por metro (acero ≈ 7850, concreto ≈ 2400)")


class TramoTorsionSalida(_Salida):
    tramo: int
    tau_mpa: float


class ValorTorsion(_Salida):
    abstencion: Optional[AbstencionResistencia] = None
    j_mm4: Optional[float] = Field(None, description="Constante torsional (J polar en secciones circulares)")
    tau_max_mpa: Optional[float] = None
    angulo_giro_rad: Optional[float] = None
    angulo_giro_grados: Optional[float] = None
    rigidez_torsional_knm_rad: Optional[float] = Field(None, description="GJ/L")
    flujo_cortante_n_mm: Optional[float] = Field(None, description="Pared delgada cerrada: q = T/(2·Am)")
    area_mm2: Optional[float] = None
    eficiencia_relativa_circulo: Optional[float] = Field(
        None, description="(J/A²)/(J/A² del círculo macizo): rigidez torsional por cantidad de material frente a un "
                          "círculo macizo de la misma área (1 = igual)")
    masa_kg_m: Optional[float] = Field(None, description="Solo si se declara la densidad")
    alfa_st_venant: Optional[float] = Field(None, description="Rectangular: τmáx = T/(α·b·t²)")
    beta_st_venant: Optional[float] = Field(None, description="Rectangular: J = β·b·t³")
    tau_lado_corto_mpa: Optional[float] = Field(None, description="Rectangular: τ en el centro del lado corto")
    tramos: Optional[List[TramoTorsionSalida]] = None
    pasos: List[str]


class ResultadoTorsion(ResultadoMotor):
    valor: ValorTorsion


# ───────────────────────────── flexión y cortante ─────────────────────────────
class RectanguloSeccion(_Entrada):
    b_mm: Positivo
    h_mm: Positivo
    x_mm: Coordenada = Field(..., description="Centro del rectángulo")
    y_mm: Coordenada
    hueco: bool = Field(..., description="Resta. Debe quedar dentro de un sólido con el mismo e_mpa")
    e_mpa: Optional[Positivo] = Field(None, description="Módulo del material de este rectángulo (sección "
                                                         "transformada); todos o ninguno. Una pieza embebida se declara con "
                                                         "un hueco del material que reemplaza y encima su rectángulo")


class SolicitudFlexionSeccion(_Entrada):
    rectangulos: List[RectanguloSeccion] = Field(..., min_length=1, max_length=60)
    mx_knm: Momento = Field(..., description="> 0 comprime las fibras con y > ȳ (flexión positiva de viga)")
    my_knm: Momento = Field(..., description="> 0 comprime las fibras con x > x̄")
    n_kn: Fuerza = Field(..., description="Fuerza axial en el centroide, > 0 tracción")
    vy_kn: Fuerza = Field(..., description="Cortante vertical")
    cortes_y_mm: List[Coordenada] = Field(default_factory=list, max_length=20,
                                              description="Alturas donde se pide el flujo de cortante q = VQ/I "
                                                          "(conectores, soldaduras, pernos)")


class EsfuerzoPunto(_Salida):
    x_mm: float
    y_mm: float
    rectangulo: int
    sigma_mpa: float


class CortanteAltura(_Salida):
    y_mm: float
    ancho_mm: float
    q_mm3: float
    tau_mpa: float


class FlujoCorte(_Salida):
    y_mm: float
    q_mm3: float = Field(description="Primer momento del área sobre el corte")
    flujo_n_mm: float


class ValorFlexionSeccion(_Salida):
    area_mm2: float = Field(description="Transformada al material de referencia (el del primer rectángulo)")
    xc_mm: float
    yc_mm: float
    ix_mm4: float
    iy_mm4: float
    ixy_mm4: float
    esfuerzos_esquinas: List[EsfuerzoPunto]
    sigma_max_mpa: float
    sigma_min_mpa: float
    eje_neutro_angulo_grados: Optional[float] = Field(None, description="Ángulo del eje neutro respecto a x; None si "
                                                                        "no hay flexión")
    cortante: Optional[List[CortanteAltura]] = Field(None, description="τ = VQ/(I·b); None si la sección no es "
                                                                       "simétrica respecto a y (Ixy ≠ 0)")
    tau_max_mpa: Optional[float] = None
    y_tau_max_mm: Optional[float] = None
    flujos: Optional[List[FlujoCorte]] = None
    residuo_relativo: float = Field(description="Chequeo independiente: N, Mx y My recuperados al integrar σ sobre "
                                                "la sección, frente a los aplicados")
    pasos: List[str]


class ResultadoFlexionSeccion(ResultadoMotor):
    valor: ValorFlexionSeccion


# ───────────────────────────── estados de esfuerzo y falla ─────────────────────────────
class MaterialDuctil(_Entrada):
    tipo: Literal["ductil"]
    fy_mpa: Positivo = Field(..., le=10_000, allow_inf_nan=False)


class MaterialFragil(_Entrada):
    tipo: Literal["fragil"]
    ft_mpa: Positivo = Field(..., description="Resistencia a tracción")
    fc_mpa: Positivo = Field(..., description="Resistencia a compresión (valor positivo)")


class SolicitudEsfuerzos(_Entrada):
    sigma_x_mpa: Esfuerzo
    sigma_y_mpa: Esfuerzo
    tau_xy_mpa: Esfuerzo
    sigma_z_mpa: Optional[Esfuerzo] = Field(None, description="Si faltan σz, τxz y τyz: estado plano")
    tau_xz_mpa: Optional[Esfuerzo] = None
    tau_yz_mpa: Optional[Esfuerzo] = None
    angulos_grados: List[Annotated[MagnitudFinita, Field(ge=-360, le=360)]] = Field(default_factory=list, max_length=36,
                                                 description="Ángulos a los que se pide el estado rotado (en el plano xy)")
    material: Optional[Annotated[Union[MaterialDuctil, MaterialFragil], Field(discriminator="tipo")]] = Field(
        None, description="El tipo de material decide los criterios: dúctil → Tresca y von Mises; frágil → Rankine y "
                          "Coulomb-Mohr")


class EstadoRotado(_Salida):
    angulo_grados: float
    sigma_x_mpa: float
    sigma_y_mpa: float
    tau_xy_mpa: float


class CriterioFalla(_Salida):
    criterio: Literal["tresca", "von_mises", "rankine", "coulomb_mohr"]
    esfuerzo_equivalente_mpa: Optional[float] = Field(None, description="Tresca: σ1 − σ3; von Mises: σvm")
    factor_seguridad: Optional[float] = Field(None, description="None si el estado es nulo (no hay falla posible)")
    cumple: bool


class ValorEsfuerzos(_Salida):
    estado_plano: bool
    centro_mohr_mpa: float
    radio_mohr_mpa: float
    sigma_1_plano_mpa: float
    sigma_2_plano_mpa: float
    angulo_principal_grados: float = Field(description="De x a la dirección de σ1 del plano, antihorario")
    tau_max_plano_mpa: float
    principales_mpa: List[float] = Field(description="σ1 ≥ σ2 ≥ σ3 (en estado plano incluye el 0 de la dirección z)")
    tau_max_absoluto_mpa: float
    rotados: List[EstadoRotado]
    criterios: Optional[List[CriterioFalla]] = None
    pasos: List[str]


class ResultadoEsfuerzos(ResultadoMotor):
    valor: ValorEsfuerzos


# ───────────────────────────── recipientes ─────────────────────────────
class SolicitudRecipiente(_Entrada):
    forma: Literal["cilindrico", "esferico"]
    presion_mpa: Positivo = Field(..., le=1000, allow_inf_nan=False)
    radio_interior_mm: Positivo
    espesor_mm: Positivo
    fy_mpa: Optional[Positivo] = Field(None, le=10_000, allow_inf_nan=False)


class ValorRecipiente(_Salida):
    abstencion: Optional[AbstencionResistencia] = None
    relacion_t_r: float
    sigma_circunferencial_mpa: Optional[float] = None
    sigma_longitudinal_mpa: Optional[float] = None
    tau_max_absoluto_mpa: Optional[float] = Field(None, description=(
        "Máximo sobre todas las orientaciones en la cara exterior (σr = 0), con esfuerzos de membrana; el de toda la pared es tau_max_cara_interior_mpa"))
    tau_max_cara_interior_mpa: Optional[float] = Field(None, description="Cortante máximo de la pared, en la cara interior, por Lamé (#1239)")
    sigma_von_mises_mpa: Optional[float] = None
    factor_seguridad_von_mises: Optional[float] = None
    pasos: List[str]


class ResultadoRecipiente(ResultadoMotor):
    valor: ValorRecipiente


# ───────────────────────────── curva σ–ε ─────────────────────────────
class PuntoEnsayo(_Entrada):
    deformacion: NoNegativo
    esfuerzo_mpa: NoNegativo


class SolicitudMaterial(_Entrada):
    puntos: List[PuntoEnsayo] = Field(..., min_length=4, max_length=2000,
                                     description="Ensayo de tracción desde (0, 0) hasta la rotura, ε creciente")


class ValorMaterial(_Salida):
    e_mpa: float
    fy_mpa: Optional[float] = Field(None, description="Fluencia por el método del 0,2 %; None si la curva no la cruza")
    deformacion_fluencia: Optional[float] = None
    fu_mpa: float
    deformacion_fu: float
    deformacion_rotura: float
    ductilidad: Optional[float] = Field(None, description="μ = εrotura / εy")
    modulo_resiliencia_mpa: Optional[float] = Field(None, description="fy²/(2E), energía elástica por volumen (MJ/m³)")
    tenacidad_mpa: float = Field(description="Área bajo la curva hasta la rotura (MJ/m³)")
    clasificacion: Literal["ductil", "fragil"]
    pasos: List[str]


class ResultadoMaterial(ResultadoMotor):
    valor: ValorMaterial
