"""Pórtico con secciones distintas por piso (MILP + verificación exacta) por la API (#1202, oleada 1).

Decisión de Wilmer (2026-12-16): se expone «incorporando en la respuesta una advertencia explícita y tipada de que el
optimizador entrega una solución factible acotada». Por eso `valor.optimalidad` tiene campos literales
(`optimo_global_demostrado` es siempre False) además del texto: la asignación que sale es la mejor VERIFICADA entre las
exploradas dentro del tiempo y la biblioteca dados, no un óptimo global demostrado (la deriva del MILP es una
linealización; ver `diseno_por_pisos.__doc__`).

Límites para que quepa en la función (Lambda, 120 s): biblioteca de hasta 4 columnas × 3 bases × 4 alturas de viga,
hasta MAX_PISOS pisos y 4 vanos, y la búsqueda MILP acotada a LIMITE_BUSQUEDA_S.
"""
from __future__ import annotations

import math
from typing import Annotated, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from .contrato_api import _Positiva, avisos_microzonificacion  # agrega contrato-motor al path
from contrato_motor import ResultadoMotor  # noqa: E402

from . import constructibilidad as _obra  # noqa: E402
from . import diseno_por_pisos as pp  # noqa: E402
from .diseno_portico import ProyectoPortico  # noqa: E402

MAX_PISOS, MAX_VANOS = 10, 4               # #1300: 10 pisos (estrés: 10–12 s con 4 vanos)
LIMITE_BUSQUEDA_S = 90.0      # freno de emergencia por reloj (Lambda corta a los 120 s); el corte normal es por trabajo
PRESUPUESTO_BUSQUEDA = 2000   # unidades de trabajo (pp.PESO_EVALUACION): el caso de #1264 completa su búsqueda con ~1770 (#1268)

TEXTO_OPTIMALIDAD = ("El optimizador entrega una SOLUCIÓN FACTIBLE ACOTADA: la mejor asignación verificada entre las "
                     "exploradas con la biblioteca y el presupuesto de trabajo dados. No es un óptimo global demostrado; otra biblioteca o "
                     "más tiempo pueden dar una asignación más barata.")

_Col = Annotated[float, Field(ge=250.0, le=1200.0, allow_inf_nan=False)]
_Base = Annotated[float, Field(ge=200.0, le=800.0, allow_inf_nan=False)]
_Alt = Annotated[float, Field(ge=300.0, le=1200.0, allow_inf_nan=False)]


class SolicitudPorPisos(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")
    luces_m: List[Annotated[float, Field(gt=0, le=12.0, allow_inf_nan=False)]] = Field(min_length=1, max_length=MAX_VANOS)
    alturas_piso_m: List[Annotated[float, Field(gt=0, le=6.0, allow_inf_nan=False)]] = Field(
        min_length=2, max_length=MAX_PISOS, description="De abajo hacia arriba (al menos 2 pisos)")
    carga_muerta_kn_m: float = Field(ge=0, le=150.0, allow_inf_nan=False)
    carga_viva_kn_m: float = Field(ge=0, le=100.0, allow_inf_nan=False)
    calidad_concreto: str = "3000"
    fy_mpa: float = Field(420.0, ge=240.0, le=550.0)
    recubrimiento_mm: float = Field(40.0, ge=20.0, le=100.0)
    municipio: Optional[str] = Field(None, max_length=80)
    departamento: Optional[str] = Field(None, max_length=80)
    codigo_dane: Optional[str] = Field(None, pattern=r"^\d{5}$")
    capacidad: Optional[Literal["DES", "DMO", "DMI"]] = Field(None, description="Sin municipio es obligatoria")
    perfil_suelo: Literal["A", "B", "C", "D", "E"]
    grupo_uso: Literal["I", "II", "III", "IV"] = "I"
    deposito_o_bodega: Optional[bool] = None
    columnas_mm: List[_Col] = Field(list(pp.COLUMNAS_MM), min_length=1, max_length=4)
    bases_mm: List[_Base] = Field(list(pp.BASES_MM), min_length=1, max_length=3)
    alturas_viga_mm: List[_Alt] = Field(list(pp.ALTURAS_MM), min_length=1, max_length=4)
    empalmes_mecanicos: bool = Field(
        False, description="En DES, usar empalmes mecánicos tipo 2 (C.21.1.6) en las columnas cuyo traslapo no cabe en la "
                           "mitad central del piso (C.21.6.3.2). Su costo no entra en el diseño (sin precio verificado)")
    max_columnas_distintas: Optional[int] = Field(None, ge=1, le=MAX_PISOS, description=(
        "Secciones de columna distintas en la altura. Sin declararlo rige la práctica de obra: una sola hasta 5 pisos y, con más, un cambio "
        "cada 3 pisos (la formaleta cuesta más que el concreto ahorrado). Para no limitarlo, use el número de pisos"))
    max_vigas_distintas: Optional[int] = Field(None, ge=1, le=MAX_PISOS)
    columna_no_crece: bool = Field(True, description="La columna no crece hacia arriba (regla constructiva)")


class _Valor(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


def _f(x) -> Optional[float]:
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


class Optimalidad(_Valor):
    tipo: Literal["solucion_factible_acotada"] = "solucion_factible_acotada"
    optimo_global_demostrado: Literal[False] = False
    busqueda_completa: bool = Field(description="True si la cota de costo cerró sin apoyarse en la deriva linealizada, antes del "
                                                "presupuesto, del tiempo y de las iteraciones; "
                                                "aun así NO demuestra el óptimo global")
    tiempo_agotado: bool
    iteraciones: int
    busqueda_por_pisos_ejecutada: bool = Field(description="False si el tiempo se agotó antes de la primera iteración del "
                                               "MILP: la asignación es entonces el mejor pórtico UNIFORME verificado (#1264)")
    tiempo_biblioteca_s: float = Field(description="Tiempo de la fase de biblioteca (evaluación de pórticos uniformes)")
    presupuesto_agotado: bool = Field(description="True si la búsqueda se cortó por el presupuesto de trabajo (corte "
                                      "determinista: la misma solicitud da la misma respuesta, #1268)")
    trabajo_usado: int = Field(ge=0, description="Trabajo consumido, en análisis laterales equivalentes del pórtico")
    presupuesto_trabajo: int = Field(ge=1, description="Presupuesto de trabajo de la búsqueda, en las mismas unidades")
    texto: str = TEXTO_OPTIMALIDAD


class PisoAsignado(_Valor):
    piso: int
    columna_mm: float
    viga_b_mm: float
    viga_h_mm: float
    costo_viga_cop: float
    costo_columna_cop: float
    deriva: Optional[float]
    cortante_diseno_kn: float
    q_estabilidad: Optional[float]
    razon_columna_fuerte: Optional[float] = Field(description="ΣMnc/(1,2·ΣMnb) del nudo de la cabeza del piso")
    juegos_estribo_nudo: int


class Asignacion(_Valor):
    factible: bool
    costo_cop: float
    pisos: List[PisoAsignado]


class ZonaSismica(_Valor):
    codigo: Optional[str] = None
    municipio: Optional[str] = None
    departamento: Optional[str] = None
    aa: Optional[float] = None
    av: Optional[float] = None
    zona_calculada: Optional[str] = None
    capacidad_minima: Optional[str] = None
    modificado_por: Optional[str] = None
    fuente: Optional[str] = None
    vigencia: Optional[str] = None
    capacidad_aplicada: Optional[str] = None


class ValorPorPisos(_Valor):
    optimalidad: Optimalidad
    capacidad: str
    zona: Optional[ZonaSismica]
    asignacion: Optional[Asignacion]
    uniforme: Optional[Asignacion] = Field(description="Mejor pórtico con la misma sección en todos los pisos (referencia)")
    ahorro_frente_uniforme_pct: Optional[float]
    biblioteca: int
    uniformes_factibles: int
    tiempo_s: float


class ResultadoPorPisos(ResultadoMotor):
    valor: ValorPorPisos


def _asig(e: Optional[pp.Evaluacion]) -> Optional[Asignacion]:
    if e is None:
        return None
    return Asignacion(factible=e.factible, costo_cop=float(e.costo), pisos=[
        PisoAsignado(piso=x.piso, columna_mm=x.seccion.c, viga_b_mm=x.seccion.b, viga_h_mm=x.seccion.h,
                     costo_viga_cop=float(x.costo_viga), costo_columna_cop=float(x.costo_columna), deriva=_f(x.deriva),
                     cortante_diseno_kn=float(x.cortante_diseno_kn), q_estabilidad=_f(x.q),
                     razon_columna_fuerte=_f(x.razon_scwb), juegos_estribo_nudo=int(x.juegos_nudo))
        for x in e.pisos])


def _texto(x) -> Optional[str]:
    return None if x is None else str(x)


def proyecto_por_pisos(s: SolicitudPorPisos) -> ProyectoPortico:
    return ProyectoPortico(
        luces_m=tuple(s.luces_m), alturas_piso_m=tuple(s.alturas_piso_m), carga_muerta_kn_m=s.carga_muerta_kn_m,
        carga_viva_kn_m=s.carga_viva_kn_m, calidad_concreto=s.calidad_concreto, fy_mpa=s.fy_mpa,
        recubrimiento_mm=s.recubrimiento_mm, municipio=s.municipio, departamento=s.departamento, codigo_dane=s.codigo_dane,
        capacidad=s.capacidad, perfil_suelo=s.perfil_suelo, grupo_uso=s.grupo_uso, deposito_o_bodega=s.deposito_o_bodega,
        empalme_mecanico_columnas=s.empalmes_mecanicos)


def disenar_por_pisos_contrato(s: SolicitudPorPisos) -> ResultadoPorPisos:
    return ejecutar_por_pisos(s)[2]


def ejecutar_por_pisos(s: SolicitudPorPisos):
    """(proyecto, informe interno con los diseños de cada piso, resultado del contrato). Lo usa el flujo de punta a punta (#1269)."""
    p = proyecto_por_pisos(s)
    max_col = _obra.columnas_distintas_por_obra(len(s.alturas_piso_m)) if s.max_columnas_distintas is None else s.max_columnas_distintas
    inf = pp.diseno_por_pisos(p, columnas_mm=tuple(s.columnas_mm), bases_mm=tuple(s.bases_mm),
                              alturas_mm=tuple(s.alturas_viga_mm), max_columnas_distintas=max_col,
                              max_vigas_distintas=s.max_vigas_distintas, columna_no_crece=s.columna_no_crece,
                              limite_tiempo_s=LIMITE_BUSQUEDA_S, presupuesto_trabajo=PRESUPUESTO_BUSQUEDA)
    d = inf.diagnostico
    agotado = any(x.get("estado") == "tiempo agotado" for x in inf.iteraciones)
    zona = None
    if inf.sismo is not None:
        z = inf.sismo
        zona = ZonaSismica(codigo=_texto(z.get("codigo")), municipio=_texto(z.get("municipio")),
                           departamento=_texto(z.get("departamento")), aa=_f(z.get("aa")), av=_f(z.get("av")),
                           zona_calculada=_texto(z.get("zona_calculada")), capacidad_minima=_texto(z.get("capacidad_minima")),
                           modificado_por=_texto(z.get("modificado_por")), fuente=_texto(z.get("fuente")),
                           vigencia=_texto(z.get("vigencia")), capacidad_aplicada=_texto(z.get("capacidad_aplicada")))
    valor = ValorPorPisos(
        optimalidad=Optimalidad(busqueda_completa=bool(d["busqueda_completa"]), tiempo_agotado=agotado,
                                iteraciones=int(d["iteraciones"]),
                                busqueda_por_pisos_ejecutada=int(d["milp_iteraciones"]) > 0,
                                presupuesto_agotado=bool(d["presupuesto_agotado"]),
                                trabajo_usado=int(d["trabajo_usado"]), presupuesto_trabajo=PRESUPUESTO_BUSQUEDA,
                                tiempo_biblioteca_s=float(d["t_biblioteca_s"])),
        capacidad=inf.capacidad, zona=zona, asignacion=_asig(inf.optimo), uniforme=_asig(inf.uniforme),
        ahorro_frente_uniforme_pct=_f(inf.ahorro_pct), biblioteca=int(d["biblioteca"]),
        uniformes_factibles=int(d["uniformes_factibles"]), tiempo_s=float(d["t_total_s"]))
    adv = [TEXTO_OPTIMALIDAD]
    if agotado:
        adv.append(f"La búsqueda se cortó por el freno de emergencia de {LIMITE_BUSQUEDA_S:.0f} s: se devuelve la mejor "
                   "asignación verificada hasta ahí. Este resultado depende de la velocidad del servidor y puede no repetirse "
                   "igual en otra llamada.")
    if bool(d["presupuesto_agotado"]):
        adv.append(f"La búsqueda se cortó al agotar el presupuesto de trabajo ({PRESUPUESTO_BUSQUEDA} unidades): se devuelve "
                   "la mejor asignación verificada hasta ahí. El corte es determinista: la misma solicitud da la misma "
                   "respuesta. Reduzca la biblioteca para explorar más a fondo.")
    if int(d["milp_iteraciones"]) == 0 and inf.optimo is not None:
        adv.append("La preparación (biblioteca de pórticos uniformes y linealización de la deriva) agotó el tiempo antes de la "
                   "búsqueda por pisos (por tiempo o por presupuesto de trabajo): "
                   "la asignación es el mejor pórtico con la MISMA sección en todos los pisos, verificado, no una "
                   "asignación optimizada por piso. Reduzca la biblioteca (columnas_mm, bases_mm, alturas_viga_mm).")
    if inf.optimo is None:
        adv.append("Ninguna asignación de la biblioteca cumple: ampliar la biblioteca de secciones o reducir las cargas.")
    if inf.optimo is not None:
        e = inf.optimo.pisos
        adv += _obra.avisos([x.seccion.c for x in e], [x.seccion.h for x in e], s.luces_m,
                            [(x.piso + 1, x.columna.separacion_libre(p.recubrimiento_mm), x.columna.n_barras) for x in e])
    adv += avisos_microzonificacion(s)
    supuestos = list(inf.supuestos)
    origen = "por práctica de obra (#528); max_columnas_distintas lo cambia" if s.max_columnas_distintas is None else "declarado en la solicitud"
    supuestos.append(f"Máximo {max_col} sección(es) de columna distinta(s) en {len(s.alturas_piso_m)} piso(s), {origen}.")
    return p, inf, ResultadoPorPisos(
        valor=valor,
        unidad_si="secciones en mm, cortante en kN, costos en COP (APU), deriva y estabilidad adimensionales",
        ecuacion="mín Σ costo(piso, sección) por MILP (HiGHS) sujeto a deriva A.6.4 linealizada, columna no creciente y tope "
                 "de secciones distintas; cada asignación se verifica con el análisis matricial del pórtico real",
        referencia_normativa="NSR-10 A.4 (FHE), A.6.4 (deriva), C.10.10.5.2 (estabilidad), C.21.6.2 (columna fuerte–viga "
                             "débil), C.21.7 y C.11.10 (nudos)",
        supuestos=supuestos,
        en_borde_dominio=bool(agotado or not d["busqueda_completa"] or inf.optimo is None),
        advertencias=adv)
