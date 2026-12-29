"""Motor de concreto: esquemas de SALIDA totalmente tipados para viga y columna (#445, #356).

Los modelos prohíben claves extra y valores no finitos: si el motor agrega o renombra una clave sin declararla aquí, la
respuesta falla y la prueba lo detecta.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402


class _Valor(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class VerificacionSalida(_Valor):
    nombre: str
    demanda: float
    capacidad: float
    unidad: str
    cumple: bool
    norma: str
    nota: str


class ArmadoViga(_Valor):
    barra: str = Field(description="Número de la barra longitudinal (#)")
    n_superior: int
    n_inferior: int
    as_superior_mm2: float
    as_inferior_mm2: float
    estribo: str
    s_confinamiento_mm: float = Field(description="En 2h desde cada cara (DMO/DES); igual al central en DMI")
    s_centro_mm: float
    n_estribos: int
    ganchos_por_estribo: int = Field(description="Ganchos suplementarios por estribo de confinamiento (DES C.21.5.3.3 y "
                                                 "DMO C.21.3.4.7, ambos con C.7.10.5.3); 0 en DMI")
    n_ganchos: int = Field(description="Total de ganchos suplementarios en las dos zonas de confinamiento")
    verificaciones: List[VerificacionSalida]


class ValorVigaConcreto(_Valor):
    b_mm: float
    h_mm: float
    nivel: str
    factible: bool = Field(description="Hay al menos un armado que cumple las verificaciones IMPLEMENTADAS (flexión, cortante "
                                       "ordinario y requisitos de DMO/DES del método de viga esbelta). No es por sí solo un "
                                       "diseño aplicable: ver alcance y diseno_aplicable (#1051)")
    alcance: Literal["metodo_ordinario", "fuera_de_alcance_viga_gran_altura"] = Field(
        description="Si el método de viga ordinaria aplica (ℓn > 4h) o es una viga de gran altura (ℓn ≤ 4h, NSR-10 "
                    "C.10.7.1), que exige C.11.7 / Apéndice C-A y este motor no cubre")
    diseno_aplicable: Optional[bool] = Field(
        description="True/False solo cuando el método ordinario aplica; None en viga de gran altura: los armados listados "
                    "no validan el diseño (#1051)")
    armados: List[ArmadoViga] = Field(description="Todos los armados que cumplen, de menor a mayor acero longitudinal")


class PuntoInteraccion(_Valor):
    phi_pn_kn: float
    phi_mn_kn_m: float


class ArmadoColumna(_Valor):
    barra: str
    n_por_cara: int
    n_barras: int
    ast_mm2: float
    cuantia: float
    estribo: str
    s_confinamiento_mm: float
    s_fuera_mm: float
    lo_mm: float = Field(description="Longitud de la zona confinada; 0 en DMI")
    n_estribos: int
    ganchos_por_estribo: int = Field(description="Ganchos suplementarios por estribo: n_por_cara − 2 en cada dirección, uno por "
                                                 "barra intermedia (C.7.10.5.3); el cortante y hx los suponen")
    n_ganchos: int = Field(description="Total de ganchos suplementarios en la altura (todos los estribos)")
    verificaciones: List[VerificacionSalida]


class ValorColumnaConcreto(_Valor):
    h_mm: float
    b_mm: float
    nivel: str
    esbeltez_klu_r: float
    factible: bool
    armados: List[ArmadoColumna] = Field(description="Todos los armados que cumplen, de menor a mayor área de acero")
    diagrama_primer_armado: Optional[List[PuntoInteraccion]] = Field(
        None, description="Frontera φPn–φMn del armado más liviano (ausente si ninguno cumple)")


class ResultadoVigaConcreto(ResultadoMotor):
    valor: ValorVigaConcreto


class ResultadoColumnaConcreto(ResultadoMotor):
    valor: ValorColumnaConcreto


# ── Losa maciza en una dirección (#445 F3a) ─────────────────────────────────

class SeccionLosa(_Valor):
    ubicacion: str
    denominador: float = Field(description="Mu = wu·ℓ²/denominador")
    luz_m: float = Field(description="ℓn del vano, promedio de los adyacentes en apoyos interiores, o ℓn + h en vano simple")
    mu_kn_m_por_m: float
    barra: str
    d_mm: float
    as_requerida_mm2_m: Optional[float] = None
    as_minima_mm2_m: float
    separacion_mm: Optional[float] = None
    as_provista_mm2_m: Optional[float] = None
    phi_mn_kn_m_por_m: Optional[float] = None


class CortanteLosa(_Valor):
    ubicacion: str
    factor: float = Field(description="Vu = factor·wu·ℓn/2 (1,15 en el extremo junto al primer apoyo interior)")
    vu_kn_por_m: float
    phi_vc_kn_por_m: float
    cumple: bool


class RefuerzoRetraccion(_Valor):
    cuantia: float
    as_mm2_m: float
    barra: str
    separacion_mm: float
    as_provista_mm2_m: float


class Comprobacion(_Valor):
    nombre: str
    valor: float
    limite: float
    unidad: str
    sentido: str = Field(description="«min»: el valor debe ser al menos el límite; «max»: a lo sumo el límite")
    cumple: bool
    norma: str


class FlechaVano(_Valor):
    vano: int
    luz_m: float
    ma_centro_kn_m: float = Field(description="Momento de servicio D + L en el centro, por franja")
    mcr_kn_m: float
    inercia_bruta_mm4: float
    inercia_fisurada_mm4: float
    inercia_efectiva_mm4: float = Field(description="Con D + L; promedio de centro y apoyos interiores (C.9.5.2.4)")
    inmediata_muerta_mm: float
    inmediata_viva_mm: float
    diferida_mm: float = Field(description="Flujo plástico y retracción, a 5 años o más")
    total_mm: float = Field(description="Muerta + viva + diferida")
    comprobaciones: List[Comprobacion]


class ValorFlechaLosa(_Valor):
    cumple: bool
    franja: Literal["un_metro", "un_nervio"]
    vanos: List[FlechaVano]
    vano_critico: int


class ResultadoFlechaLosa(ResultadoMotor):
    valor: ValorFlechaLosa


class ValorLosaUnaDireccion(_Valor):
    espesor_mm: float
    espesor_minimo_tabla_mm: float
    carga_muerta_kn_m2: float = Field(description="Peso propio + carga muerta adicional")
    carga_viva_kn_m2: float
    wu_kn_m2: float
    metodo: str
    factible: bool = Field(description="Cumple TODO lo que se verifica: resistencia y, si la tabla de espesor mínimo no "
                                       "basta, deflexiones. False si la deflexión queda pendiente (#713)")
    factible_resistencia: Optional[bool] = Field(None, description="Flexión, cortante y punzonamiento implementados; "
                                                                   "None si no se calculó")
    estado_deflexion: Literal["cumple_por_espesor_minimo", "pendiente", "no_evaluado", "cumple_calculada", "no_cumple_calculada"] = Field(
        "no_evaluado", description="cumple_por_espesor_minimo = espesor ≥ tabla C.9.5 sin particiones frágiles; "
                                   "pendiente = falta la fracción de viva permanente; *_calculada = con C.9.5.2")
    flecha: Optional[ValorFlechaLosa] = Field(None, description="Solo si hizo falta calcularla")
    motivo_no_factible: Optional[str] = None
    secciones: List[SeccionLosa]
    cortantes: List[CortanteLosa]
    refuerzo_retraccion: Optional[RefuerzoRetraccion] = None


class ResultadoLosaUnaDireccion(ResultadoMotor):
    valor: ValorLosaUnaDireccion


class SeccionFranjaDDM(_Valor):
    ubicacion: str
    franja: Literal["columna", "central"]
    coeficiente: float = Field(description="Fracción de Mo en la sección (C.13.6.3)")
    fraccion_franja: float = Field(description="Fracción del momento de la sección que toma esta franja (C.13.6.4)")
    ancho_franja_m: float = Field(description="Ancho de la franja en este pórtico; la central es la suma de sus mitades")
    mu_total_kn_m: float = Field(description="Momento del pórtico completo en la sección")
    mu_kn_m_por_m: float
    barra: str
    d_mm: float
    as_requerida_mm2_m: Optional[float] = None
    as_minima_mm2_m: float
    separacion_mm: Optional[float] = None
    as_provista_mm2_m: Optional[float] = None
    phi_mn_kn_m_por_m: Optional[float] = None


class VanoDDM(_Valor):
    vano: int
    l1_m: float = Field(description="Luz centro a centro")
    ln_m: float = Field(description="Luz libre, no menor que 0,65·ℓ1 (C.13.6.2.5)")
    mo_kn_m: float = Field(description="Momento estático total qu·ℓ2·ℓn²/8 (C.13-4)")
    tipo: Literal["final", "interior"]


class PorticoDDM(_Valor):
    direccion: Literal["X", "Y"]
    eje: int = Field(description="Eje de columnas, contado desde 1")
    tipo: Literal["interior", "borde"]
    l2_m: float = Field(description="Ancho transversal del pórtico (C.13.6.2.3 y C.13.6.2.4)")
    capa: Literal["exterior", "interior"]
    vanos: List[VanoDDM]
    secciones: List[SeccionFranjaDDM]


class RefuerzoPunzonamiento(_Valor):
    """#574 F1: estribos de una o varias ramas como refuerzo para cortante en losas (C.11.11.3, C.11.11.7.2 (b))."""
    barra: str
    d_mm: float
    vc_mpa: float = Field(description="Vc/(bo·d) limitado a 0,17·λ·√f'c (C.11.11.3.1)")
    vs_mpa: float = Field(description="Vs/(bo·d) con Av de una línea periférica (C.11-15)")
    phi_vn_mpa: float = Field(description="φ(Vc + Vs)/(bo·d), C.11-39")
    phi_vn_max_mpa: float = Field(description="φ·0,5·√f'c, tope de C.11.11.3.2")
    s0_mm: float = Field(description="Cara de la columna a la primera línea (≤ d/2, C.11.11.3.3)")
    s_mm: float = Field(description="Separación entre líneas (≤ d/2, C.11.11.3.3)")
    ramas_por_linea: int
    av_mm2: float = Field(description="Área de todas las ramas de una línea periférica")
    separacion_ramas_max_mm: float = Field(description="2d a lo largo de la primera línea (C.11.11.3.3)")
    n_lineas: int
    extension_mm: float = Field(description="Cara de la columna a la última línea")
    bo_exterior_mm: float = Field(description="Sección crítica a d/2 de la última línea (C.11.11.7.2 (b))")
    vu_exterior_mpa: float
    phi_v_exterior_mpa: float = Field(description="φ·0,17·λ·√f'c en la sección exterior")
    cumple: bool
    motivo: Optional[str] = None


class IntegridadC13385(_Valor):
    """#574 F4: barras inferiores de integridad que pasan por el núcleo de la columna (C.13.3.8.5)."""
    direccion: Literal["X", "Y"]
    barra: Optional[str] = None
    separacion_mm: Optional[float] = Field(None, description="La mayor de las franjas de columna positivas adyacentes")
    ancho_nucleo_mm: float = Field(description="Ancho entre las barras longitudinales de la columna, perpendicular a las barras")
    barras_garantizadas: Optional[int] = Field(None, description="piso(ancho del núcleo / separación)")
    barras_adicionales: Optional[int] = Field(None, description="Para llegar a 2 barras dentro del núcleo")
    cumple_con_separacion: Optional[bool] = None


class PunzonamientoColumna(_Valor):
    eje_x: int
    eje_y: int
    tipo: Literal["interior", "borde", "esquina"]
    d_mm: float
    bo_mm: float
    b1_mm: float = Field(description="Lado de la sección crítica en X")
    b2_mm: float = Field(description="Lado de la sección crítica en Y")
    vu_kn: float
    caso_momento: str
    mu_x_kn_m: float
    mu_y_kn_m: float
    gamma_v_x: float
    gamma_v_y: float
    gamma_f_aumentado: bool = Field(description="True si se usó γf = 1,0 de C.13.5.3.3 (a) en el momento de borde")
    jc_x_mm4: float
    jc_y_mm4: float
    vu_max_mpa: float
    phi_vc_mpa: float
    ecuacion_vc: str
    relacion_capacidad: float = Field(description="φvc / vu máx, solo concreto (C.11-38); < 1 no cumple sin refuerzo")
    cumple: bool = Field(description="Con el refuerzo para cortante si se pidió y resolvió la columna")
    refuerzo: Optional[RefuerzoPunzonamiento] = Field(None, description="#574 F1, solo si se pidió y el concreto no basta")
    integridad: Optional[List[IntegridadC13385]] = Field(None, description="#574 F4, solo si se pidió")


class DeflexionPanel(_Valor):
    panel_x: int
    panel_y: int
    luz_comparada_m: float = Field(description="La luz menor del panel, entre ejes: criterio propio, del lado seguro")
    inmediata_muerta_mm: float = Field(description="En el centro del panel")
    inmediata_viva_mm: float
    diferida_mm: float = Field(description="Flujo plástico y retracción, a 5 años o más")
    total_mm: float = Field(description="Muerta + viva + diferida")
    razon_inercia_minima: float = Field(description="Menor Ie/Ig de los pórticos del panel con D + L; 1 = sin fisurar")
    comprobaciones: List[Comprobacion]


class DeflexionPlacaPlana(_Valor):
    cumple: bool
    cumple_con_fisuracion_temprana: bool = Field(description="El mismo cálculo con 2/3 del momento de fisuración (ACI 318-19): no es de la NSR-10, "
                                                             "solo advierte")
    panel_critico_x: int
    panel_critico_y: int
    paneles: List[DeflexionPanel]


class ValorLosaDosDirecciones(_Valor):
    espesor_mm: float
    espesor_minimo_tabla_mm: float
    carga_muerta_kn_m2: float = Field(description="Peso propio + carga muerta adicional")
    carga_viva_kn_m2: float
    wu_kn_m2: float
    metodo: str
    factible: bool = Field(description="Cumple TODO lo que se verifica: resistencia y, si la tabla de espesor mínimo no "
                                       "basta, deflexiones. False si la deflexión queda pendiente (#713)")
    factible_resistencia: Optional[bool] = Field(None, description="Flexión, cortante y punzonamiento implementados; "
                                                                   "None si no se calculó")
    estado_deflexion: Literal["cumple_por_espesor_minimo", "pendiente", "no_evaluado", "cumple_calculada", "no_cumple_calculada"] = Field(
        "no_evaluado", description="cumple_por_espesor_minimo = espesor ≥ tabla C.9.5(c); cumple/no_cumple_calculada = espesor menor y "
                                   "flecha calculada (C.9.5.3.4); pendiente = hay que calcularla y faltan los datos de `deflexiones` (#713)")
    deflexiones: Optional[DeflexionPlacaPlana] = Field(None, description="Presente si se dieron los datos de `deflexiones` y hay armado")
    motivo_no_factible: Optional[str] = None
    direccion_capa_exterior: Literal["X", "Y"]
    porticos: List[PorticoDDM]
    punzonamiento: List[PunzonamientoColumna]


class ResultadoLosaDosDirecciones(ResultadoMotor):
    valor: ValorLosaDosDirecciones


class CombinacionBiaxialSalida(_Valor):
    indice: int
    pu_kn: float
    mux_kn_m: float
    muy_kn_m: float
    mu_resultante_kn_m: float
    phi_mnx_kn_m: Optional[float] = Field(None, description="φMnx del punto del contorno con φPn = Pu en la dirección de la demanda")
    phi_mny_kn_m: Optional[float] = None
    phi_mn_direccion_kn_m: Optional[float] = None
    relacion: Optional[float] = Field(None, description="|Mu| / φMn en la dirección de la demanda; None si Pu está fuera de rango")
    angulo_eje_neutro_grados: Optional[float] = Field(None, description="Dirección hacia la fibra comprimida, desde +x")
    c_mm: Optional[float] = None
    phi: Optional[float] = None
    eps_t: Optional[float] = None
    cumple: bool
    motivo: Optional[str] = None
    bresler_phi_pn_kn: Optional[float] = Field(None, description="Carga recíproca (comentario ACI, no NSR-10); solo comparación")
    exacto_phi_pn_kn: Optional[float] = Field(None, description="φPn exacto sobre la misma excentricidad, para comparar con Bresler")


class ValorColumnaBiaxial(_Valor):
    b_mm: float
    h_mm: float
    n_barras: int
    ast_mm2: float
    cuantia: float
    cuantia_cumple: bool
    separacion_libre_mm: Optional[float] = None    # mínima entre barras de una cara (#718)
    separacion_cumple: bool = True                 # ≥ máx(1,5·db, 40 mm), C.7.6.3
    po_kn: float
    phi_pn_max_kn: float
    phi_pn_traccion_kn: float
    relacion_maxima: Optional[float] = None
    cumple: bool
    combinaciones: List[CombinacionBiaxialSalida]


class ResultadoColumnaBiaxial(ResultadoMotor):
    valor: ValorColumnaBiaxial
