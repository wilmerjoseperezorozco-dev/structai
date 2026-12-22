"""Cimentación del edificio 3D por la API (#1202, oleada 1), expuesta como HERRAMIENTA DE MEDICIÓN, no de diseño.

Decisión de Wilmer (2026-12-16): se expone «como herramienta de medición, no de diseño, y que no sustituye el diseño
geotécnico ni estructural». Por eso la respuesta lleva `valor.alcance` con campos literales (`es_diseno_de_cimentacion`
es siempre False, etc.): un cliente no puede leer la respuesta sin recibir el alcance, y una versión que lo quite rompe la
prueba del contrato.

Qué mide (`cimentacion_edificio_3d` y `transicion_cimentacion_3d`):
- reacciones de la base del edificio 3D por caso (D, L, sismo con su torsión accidental) y combinaciones B.2.3 y B.2.4;
- una zapata aislada cuadrada por columna dimensionada con `motor_concreto.zapata_troncopiramidal` sobre todas las
  combinaciones, y si no cabe entre columnas vecinas, la escalera declarada rectangular → losa maciza rígida;
- q_adm es un DATO del estudio de suelos (H.4): el motor no lo estima ni revisa asentamientos, capacidad portante por
  estratos, licuación ni interacción suelo-estructura.
"""
from __future__ import annotations

import math
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from .contrato_edificio_3d import SolicitudDisenoEdificio3D  # agrega contrato-motor al path
from contrato_motor import ResultadoMotor  # noqa: E402

from . import cimentacion_edificio_3d as ci  # noqa: E402
from . import transicion_cimentacion_3d as tr  # noqa: E402

TEXTO_ALCANCE = ("Herramienta de MEDICIÓN de cantidades de cimentación, no de diseño. No sustituye el diseño geotécnico "
                 "(estudio de suelos, NSR-10 Título H) ni el diseño estructural de la cimentación: un ingeniero debe "
                 "diseñarla y firmarla con los datos del estudio de suelos.")
NO_REVISA = (
    "Capacidad portante: q_adm es un dato del estudio de suelos; el motor no lo estima (H.4).",
    "Asentamientos totales y diferenciales (H.4.9) ni interacción suelo-estructura.",
    "Licuación, suelos expansivos o colapsables, ni nivel freático.",
    "E = Fs/R de la FHE del edificio, sin Ω0 ni las fuerzas propias de la cimentación (A.3.3.5 no se aplica aquí).",
    "Vigas de amarre (C.15.13), pedestales, ni el cortante por la altura del pedestal.",
    "Zapatas combinadas, losa aligerada, pilotes ni caissons.",
)


class SolicitudCimentacionEdificio3D(SolicitudDisenoEdificio3D):
    q_adm_kpa: float = Field(gt=0, le=2000.0, allow_inf_nan=False,
                             description="Capacidad admisible BRUTA del estudio de suelos (dato; el motor no la estima)")
    desplante_m: float = Field(1.5, ge=0.5, le=5.0, allow_inf_nan=False, description="Profundidad de desplante")
    incluir_transicion: bool = Field(True, description="Si alguna zapata no cabe, medir rectangulares y losa rígida")


class _Valor(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


def _f(x) -> Optional[float]:
    x = float(x)
    return x if math.isfinite(x) else None


class AlcanceMedicion(_Valor):
    es_herramienta_de_medicion: Literal[True] = True
    es_diseno_de_cimentacion: Literal[False] = False
    sustituye_diseno_geotecnico: Literal[False] = False
    sustituye_diseno_estructural: Literal[False] = False
    texto: str = TEXTO_ALCANCE
    no_revisa: List[str] = Field(default_factory=lambda: list(NO_REVISA))


class ZapataMedida(_Valor):
    nodo: int
    x_m: float
    y_m: float
    cumple: bool
    lado_mm: Optional[float]
    altura_cara_mm: Optional[float] = Field(description="h en la cara de la columna (troncopiramidal)")
    altura_borde_mm: Optional[float]
    volumen_m3: float
    acero_kg: float
    encofrado_m2: float
    lado_minimo_portante_mm: Optional[float] = Field(description="Menor lado con q_máx ≤ q_adm en todas las combinaciones")
    lado_minimo_nucleo_mm: Optional[float] = Field(description="Menor lado sin despegue, en servicio y con cargas últimas")
    gobierna: Literal["portante", "excentricidad", "estructural", ""]
    traccion_neta: bool = Field(description="Alguna combinación de servicio deja la columna sin compresión (P ≤ 0)")
    traccion_ultima: bool = Field(description="Alguna combinación última deja la columna sin compresión (P_u ≤ 0)")
    combinacion_traccion: str = Field(description="Combinación con el menor P entre las que levantan la columna")
    p_traccion_kn: Optional[float] = Field(description="Ese P con su signo (negativo = tracción)")
    combinacion_gobierna: str
    motivo: str


class LosaMedida(_Valor):
    cumple: bool
    espesor_mm: Optional[float]
    voladizo_m: Optional[float]
    bx_m: Optional[float]
    by_m: Optional[float]
    q_max_servicio_kpa: Optional[float]
    q_min_servicio_kpa: Optional[float]
    q_min_ultima_kpa: Optional[float] = Field(description="Con cargas últimas y 0,9 del peso de losa y relleno (C.15.4)")
    combinacion_q_min_ultima: str
    columnas_con_traccion_ultima: int = Field(description="El anclaje de estas columnas en la losa no se verifica")
    as_cara_x_mm2_m: Optional[float]
    as_cara_y_mm2_m: Optional[float]
    volumen_m3: float
    acero_kg: float
    encofrado_m2: float
    costo_material_cop: float
    motivo: str


class TransicionMedida(_Valor):
    solucion: Literal["aisladas", "rectangulares", "losa", "sin_solucion"]
    costo_material_cop: Optional[float]
    costo_aisladas_cop: Optional[float] = Field(description="Todas cuadradas aunque no quepan (referencia)")
    costo_rectangulares_cop: Optional[float]
    costo_losa_cop: Optional[float]
    rectangulares: int
    losa: Optional[LosaMedida]
    motivo: str


class TotalesZapatas(_Valor):
    volumen_m3: float
    acero_kg: float
    encofrado_m2: float
    costo_material_cop: float


class ValorCimentacion3D(_Valor):
    alcance: AlcanceMedicion
    q_adm_kpa: float
    desplante_m: float
    zapatas: List[ZapataMedida]
    no_caben: int
    sin_solucion: int
    columnas_con_traccion: int = Field(description="En servicio")
    columnas_con_traccion_ultima: int
    totales_aisladas: TotalesZapatas
    transicion: Optional[TransicionMedida]


class ResultadoCimentacion3D(ResultadoMotor):
    valor: ValorCimentacion3D


def _zapata(z: ci.Zapata) -> ZapataMedida:
    return ZapataMedida(
        nodo=z.k, x_m=z.x, y_m=z.y, cumple=z.cumple, lado_mm=_f(z.L_mm), altura_cara_mm=_f(z.h_c_mm),
        altura_borde_mm=_f(z.h_e_mm), volumen_m3=z.volumen_m3, acero_kg=z.acero_kg, encofrado_m2=z.encofrado_m2,
        lado_minimo_portante_mm=_f(z.L_portante_mm), lado_minimo_nucleo_mm=_f(z.L_nucleo_mm), gobierna=z.gobierna,
        traccion_neta=z.traccion_neta, traccion_ultima=z.traccion_ultima, combinacion_traccion=z.comb_traccion,
        p_traccion_kn=_f(z.p_traccion_kn), combinacion_gobierna=z.comb_gobierna, motivo=z.motivo)


def _losa(x: tr.Losa) -> LosaMedida:
    return LosaMedida(
        cumple=x.cumple, espesor_mm=_f(x.h_mm), voladizo_m=_f(x.voladizo_m), bx_m=_f(x.Bx_m), by_m=_f(x.By_m),
        q_max_servicio_kpa=_f(x.q_max_serv_kpa), q_min_servicio_kpa=_f(x.q_min_serv_kpa),
        q_min_ultima_kpa=_f(x.q_min_ult_kpa), combinacion_q_min_ultima=x.comb_q_min_ult,
        columnas_con_traccion_ultima=x.columnas_traccion_ultima, as_cara_x_mm2_m=_f(x.As_cara_x_mm2_m), as_cara_y_mm2_m=_f(x.As_cara_y_mm2_m), volumen_m3=x.volumen_m3,
        acero_kg=x.acero_kg, encofrado_m2=x.encofrado_m2, costo_material_cop=x.costo_cop, motivo=x.motivo)


def medir_cimentacion_3d_contrato(s: SolicitudCimentacionEdificio3D) -> ResultadoCimentacion3D:
    n = len(s.alturas_piso_m)
    if len(s.columnas_mm) != n or len(s.vigas_mm) != n or (s.columnas_y_mm is not None and len(s.columnas_y_mm) != n):
        raise ValueError("Debe haber una columna y una viga por piso (alturas, columnas_mm, vigas_mm y columnas_y_mm de igual longitud)")
    base = SolicitudDisenoEdificio3D(**s.model_dump(exclude={"q_adm_kpa", "desplante_m", "incluir_transicion"}))
    p = base.proyecto()
    reac = ci.reacciones_por_caso(p)
    z = ci.disenar_zapatas(p, s.q_adm_kpa, desplante_m=s.desplante_m, reac=reac)
    trans = None
    if s.incluir_transicion and (z.no_caben or z.sin_solucion):
        t = tr.disenar_transicion(p, s.q_adm_kpa, desplante_m=s.desplante_m, reac=reac)
        trans = TransicionMedida(
            solucion=t.solucion, costo_material_cop=_f(t.costo_cop), costo_aisladas_cop=_f(t.costo_aisladas_cop),
            costo_rectangulares_cop=_f(t.costo_rectangulares_cop), costo_losa_cop=_f(t.costo_losa_cop),
            rectangulares=t.rectangulares, losa=_losa(t.losa) if t.losa is not None else None, motivo=t.motivo)
    zs = [_zapata(x) for x in z.zapatas]
    valor = ValorCimentacion3D(
        alcance=AlcanceMedicion(), q_adm_kpa=s.q_adm_kpa, desplante_m=s.desplante_m, zapatas=zs, no_caben=z.no_caben,
        sin_solucion=z.sin_solucion, columnas_con_traccion=sum(x.traccion_neta for x in zs),
        columnas_con_traccion_ultima=sum(x.traccion_ultima for x in zs),
        totales_aisladas=TotalesZapatas(volumen_m3=sum(x.volumen_m3 for x in zs), acero_kg=sum(x.acero_kg for x in zs),
                                        encofrado_m2=sum(x.encofrado_m2 for x in zs), costo_material_cop=z.costo_cop),
        transicion=trans)
    adv = [TEXTO_ALCANCE]
    if z.no_caben:
        adv.append(f"{z.no_caben} zapata(s) aislada(s) no caben entre columnas vecinas: hace falta otra solución "
                   "(la transición medida es una referencia, no un diseño).")
    if z.sin_solucion:
        adv.append(f"{z.sin_solucion} zapata(s) sin solución en la rejilla de medición.")
    n_lev = sum(x.traccion_neta or x.traccion_ultima for x in zs)
    if n_lev:
        adv.append(f"{n_lev} columna(s) sin compresión en alguna combinación de servicio o última: su zapata aislada no se "
                   "evalúa ni entra en los totales; hace falta un análisis de levantamiento (contacto parcial o anclaje).")
    if trans is not None and trans.losa is not None and trans.losa.cumple and trans.losa.columnas_con_traccion_ultima:
        adv.append(f"La losa medida recibe {trans.losa.columnas_con_traccion_ultima} columna(s) en tracción última: se revisa "
                   "el punzonamiento hacia arriba, pero no el anclaje de su refuerzo en la losa.")
    return ResultadoCimentacion3D(
        valor=valor,
        unidad_si="dimensiones en mm y m, presiones en kPa, cantidades en m³, kg y m², costo de solo material en COP",
        ecuacion="q = P/A ± M/S en servicio (B.2.3) con q_máx ≤ q_adm y q_mín ≥ 0, y q_mín,u ≥ 0 con cargas últimas; zapata troncopiramidal por flexión, "
                 "cortante y punzonamiento con las combinaciones últimas (B.2.4)",
        referencia_normativa="NSR-10 B.2.3, B.2.4, C.15 (zapatas), C.11.11 (punzonamiento); q_adm del estudio de suelos (H.4)",
        supuestos=[ci.__doc__.split("Es una herramienta de MEDICIÓN, no de diseño de cimentaciones:")[1].strip(),
                   "Columna cuadrada en todos los pisos (la rectangular se rechaza con 422, #541).",
                   "El costo es de solo material; no se expone el costo por ítems de obra."],
        en_borde_dominio=bool(z.no_caben or z.sin_solucion or n_lev),
        advertencias=adv)
