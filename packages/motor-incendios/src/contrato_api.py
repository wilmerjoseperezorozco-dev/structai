"""Salida con contrato uniforme de motor-incendios (#357): hidráulica de una red de rociadores en árbol.

Solo se expone la parte que es física y no depende de transcribir tablas de la NSR-10 (#336):
  - pérdida por fricción de Hazen-Williams, presión estática γ·Δz y descarga del rociador Q = K·√P (hidraulica.py);
  - la presión y el caudal en la alimentación, con el rociador gobernante, verificados aparte con `verificar`
    (requisito en cada rociador, balance de caudal en cada nodo y energía tramo a tramo).

No se expone (se declara, no se calcula aquí):
  - los requisitos de los Títulos J y K (categoría de riesgo, horas, sistemas exigidos): esperan la verificación F0
    de las tablas contra el PDF (#336);
  - la densidad, el área de diseño, K, P_min y C: son datos del proyecto con su fuente; el motor no trae valores por
    defecto. Los parámetros NFPA entran solo como números declarados por el diseñador.

Endpoint (decisión de Wilmer, 2026-12-16): solo esta hidráulica sale por la API (`POST /incendios/hidraulica`), con
salida tipada (`hidraulica_contrato`) y un alcance de literales False: no verifica resistencia al fuego ni cumplimiento
de los Títulos J y K mientras sigan abiertas las celdas de `tablas_j.VERIFICAR` (F0 de #336). Requisitos, soportes,
bombas y presupuesto siguen sin ruta.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Literal, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

from . import hidraulica as h  # noqa: E402
from .tablas_j import VERIFICAR  # noqa: E402

Punto = Tuple[float, float, float]
_ECU_HW = "h_f = 10,67·L·Q^1,852/(C^1,852·d^4,871) (Hazen-Williams, SI); ΔP = γ·Δz; Q = K·√P"
_REF = ("Física de tuberías (Hazen-Williams) con parámetros del proyecto; la demanda viene de la fuente declarada "
        "(NSR-10 J/K o parámetros NFPA como números). No es una verificación de cumplimiento normativo (#336).")


class TuberiaIn(BaseModel):
    model_config = ConfigDict(strict=True)

    dn: str = Field(..., min_length=1, description="Designación nominal, clave de las longitudes equivalentes")
    d_int_m: float = Field(..., gt=0.005, le=0.5, allow_inf_nan=False, description="Diámetro interior (m)")
    c_hw: float = Field(..., ge=60, le=160, allow_inf_nan=False, description="Coeficiente C de Hazen-Williams declarado")


class TramoIn(BaseModel):
    model_config = ConfigDict(strict=True)

    a: Punto
    b: Punto
    tuberia: TuberiaIn


class AccesorioIn(BaseModel):
    model_config = ConfigDict(strict=True)

    tipo: Literal["codo90", "te_lateral"]
    dn: str = Field(..., min_length=1)
    largo_m: float = Field(..., ge=0, le=30, allow_inf_nan=False)


class SolicitudHidraulica(BaseModel):
    model_config = ConfigDict(strict=True)

    tramos: List[TramoIn] = Field(..., min_length=1, max_length=2000)
    alimentacion: Punto
    operan: List[Punto] = Field(..., min_length=1, max_length=200,
                                description="Rociadores del área de diseño elegida por el diseñador")
    k_lpm_bar05: float = Field(..., gt=0, le=400, allow_inf_nan=False, description="Factor K, L/(min·√bar)")
    p_min_kpa: float = Field(..., gt=0, le=1200, allow_inf_nan=False)
    q_min_lpm: float = Field(..., ge=0, le=2000, allow_inf_nan=False, description="Densidad × área de cobertura; 0 si no aplica")
    q_mangueras_lpm: float = Field(..., ge=0, le=10000, allow_inf_nan=False)
    fuente_demanda: str = Field(..., min_length=3, description="Norma, edición y numeral de K, P_min y q_min")
    longitudes_equivalentes: List[AccesorioIn] = Field(default_factory=list, max_length=200)
    v_max_m_s: Optional[float] = Field(None, gt=0, le=15, allow_inf_nan=False,
                                       description="Velocidad máxima declarada; si se da, se verifica")

    @model_validator(mode="after")
    def _entradas_unicas(self):
        if len(self.operan) != len(set(self.operan)):
            raise ValueError("La lista operan contiene puntos de rociador duplicados.")
        claves = [(x.tipo, x.dn) for x in self.longitudes_equivalentes]
        if len(claves) != len(set(claves)):
            raise ValueError("Longitud equivalente repetida para el mismo (tipo, dn).")
        return self


def hidraulica_red(s: SolicitudHidraulica) -> dict[str, ResultadoMotor]:
    demanda = h.Demanda(s.k_lpm_bar05, s.p_min_kpa, s.q_min_lpm, s.q_mangueras_lpm, fuente=s.fuente_demanda)
    tramos = [(t.a, t.b) for t in s.tramos]
    tuberias = {frozenset((t.a, t.b)): h.Tuberia(t.tuberia.dn, t.tuberia.d_int_m, t.tuberia.c_hw) for t in s.tramos}
    le = {(x.tipo, x.dn): x.largo_m for x in s.longitudes_equivalentes}
    res = h.calcular(tramos, s.alimentacion, s.operan, demanda, tuberias, le)  # sin longitud equivalente: ValueError
    errores = h.verificar(res, demanda, s.v_max_m_s)
    no_cierra = [e for e in errores if not e.startswith("velocidad")]
    if no_cierra:  # balance o energía: el cálculo no es confiable y no se entrega
        raise RuntimeError("La verificación independiente no cierra: " + "; ".join(no_cierra[:3]))
    adv_v = [e for e in errores if e.startswith("velocidad")]

    supuestos = [
        f"demanda: K = {s.k_lpm_bar05:g} L/(min·√bar), P_min = {s.p_min_kpa:g} kPa, q_min = {s.q_min_lpm:g} L/min "
        f"(fuente declarada: {s.fuente_demanda})",
        f"{len(s.operan)} rociadores operan (área de diseño elegida por el diseñador; el motor no busca la más remota)",
        "red en árbol; γ = 9,81 kPa/m; accesorios: codo90 en cambios de dirección y te_lateral en ramales",
        "C y diámetros interiores declarados por el proyecto",
    ]
    gob = res.gobernante
    adv = list(adv_v)
    en_borde = bool(adv_v)
    return {
        "presion_alimentacion": ResultadoMotor(
            valor={"p_kpa": round(res.p_alimentacion_kpa, 2), "rociador_gobernante": list(gob),
                   "p_requerida_rociador_kpa": round(demanda.p_requerida_kpa, 2), "iteraciones": res.iteraciones},
            unidad_si="kPa", ecuacion=_ECU_HW, referencia_normativa=_REF, supuestos=supuestos,
            en_borde_dominio=en_borde, advertencias=adv),
        "caudal_alimentacion": ResultadoMotor(
            valor={"q_total_lpm": round(res.q_total_lpm, 2), "q_rociadores_lpm": round(res.q_rociadores_lpm, 2),
                   "q_mangueras_lpm": s.q_mangueras_lpm},
            unidad_si="L/min", ecuacion="Q_total = Σ K·√P_i + Q_mangueras", referencia_normativa=_REF,
            supuestos=supuestos, en_borde_dominio=en_borde, advertencias=adv),
        "velocidad_maxima": ResultadoMotor(
            valor=round(res.v_max_m_s, 3), unidad_si="m/s", ecuacion="v = Q/(π·d²/4)", referencia_normativa=_REF,
            supuestos=supuestos, en_borde_dominio=en_borde,
            advertencias=adv or ([] if s.v_max_m_s is not None else ["No se declaró velocidad máxima: no se verificó."])),
    }


# ── salida tipada para la API ───────────────────────────────────────────────────────────────────────────────────
TEXTO_ALCANCE = ("Solo hidráulica de la red declarada (Hazen-Williams, γ·Δz y Q = K·√P). NO incluye la verificación de "
                 "resistencia al fuego de los elementos (Título J) ni la de los requisitos de protección (Títulos J y K): "
                 "quedan fuera hasta cerrar las celdas pendientes de las tablas del Título J (F0 de #336). No aprueba el "
                 "sistema, no reemplaza la firma del responsable (Ley 400 de 1997) ni la revisión del cuerpo de bomberos "
                 "(Ley 1575 de 2012).")
NO_INCLUYE = ["resistencia al fuego de elementos estructurales (Título J)", "categoría de riesgo y sistemas exigidos (J.3, K)",
              "selección del área de diseño más remota", "redes en anillo o malla", "bomba, NPSH y tanque",
              "soportes y arriostramiento sísmico de la red", "presupuesto"]


class _Salida(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


_LAXO = ConfigDict(allow_inf_nan=False, strict=False, extra="forbid")


class TuberiaApi(TuberiaIn):
    model_config = _LAXO


class TramoApi(TramoIn):
    model_config = _LAXO
    tuberia: TuberiaApi


class AccesorioApi(AccesorioIn):
    model_config = _LAXO


class SolicitudHidraulicaApi(SolicitudHidraulica):
    """La misma solicitud por JSON: sin modo estricto (los puntos llegan como listas) y sin campos extra."""
    model_config = _LAXO
    tramos: List[TramoApi] = Field(..., min_length=1, max_length=2000)
    longitudes_equivalentes: List[AccesorioApi] = Field(default_factory=list, max_length=200)


class AlcanceHidraulica(_Salida):
    solo_hidraulica: Literal[True] = True
    incluye_verificacion_resistencia_fuego: Literal[False] = False
    verifica_cumplimiento_titulos_j_k: Literal[False] = False
    sustituye_firma_responsable: Literal[False] = False
    sustituye_revision_bomberos: Literal[False] = False
    celdas_pendientes_titulo_j: int
    pendientes: List[str]
    no_incluye: List[str]
    texto: str


class RociadorOut(_Salida):
    punto: List[float]
    p_kpa: float
    q_lpm: float


class TramoOut(_Salida):
    a: List[float]
    b: List[float]
    dn: str
    largo_m: float
    largo_equivalente_m: float
    accesorios: List[str]
    q_lpm: float
    v_m_s: float
    perdida_friccion_kpa: float


class ValorHidraulica(_Salida):
    p_alimentacion_kpa: float
    q_total_lpm: float
    q_rociadores_lpm: float
    q_mangueras_lpm: float
    rociador_gobernante: List[float]
    p_requerida_rociador_kpa: float
    v_max_m_s: float
    velocidad_verificada: bool
    iteraciones: int
    rociadores: List[RociadorOut]
    tramos: List[TramoOut]
    alcance: AlcanceHidraulica


class ResultadoHidraulica(ResultadoMotor):
    valor: ValorHidraulica


def hidraulica_contrato(s: SolicitudHidraulica) -> ResultadoHidraulica:
    """ValueError si falta un dato (p. ej. una longitud equivalente); RuntimeError si la verificación independiente no cierra."""
    demanda = h.Demanda(s.k_lpm_bar05, s.p_min_kpa, s.q_min_lpm, s.q_mangueras_lpm, fuente=s.fuente_demanda)
    tuberias = {frozenset((t.a, t.b)): h.Tuberia(t.tuberia.dn, t.tuberia.d_int_m, t.tuberia.c_hw) for t in s.tramos}
    le = {(x.tipo, x.dn): x.largo_m for x in s.longitudes_equivalentes}
    res = h.calcular([(t.a, t.b) for t in s.tramos], s.alimentacion, s.operan, demanda, tuberias, le)
    errores = h.verificar(res, demanda, s.v_max_m_s)
    no_cierra = [e for e in errores if not e.startswith("velocidad")]
    if no_cierra:
        raise RuntimeError("La verificación independiente no cierra: " + "; ".join(no_cierra[:3]))
    adv_v = [e for e in errores if e.startswith("velocidad")]
    alcance = AlcanceHidraulica(celdas_pendientes_titulo_j=len(VERIFICAR), pendientes=list(VERIFICAR),
                                no_incluye=list(NO_INCLUYE), texto=TEXTO_ALCANCE)
    v = ValorHidraulica(
        p_alimentacion_kpa=res.p_alimentacion_kpa, q_total_lpm=res.q_total_lpm, q_rociadores_lpm=res.q_rociadores_lpm,
        q_mangueras_lpm=s.q_mangueras_lpm, rociador_gobernante=list(res.gobernante),
        p_requerida_rociador_kpa=demanda.p_requerida_kpa, v_max_m_s=res.v_max_m_s,
        velocidad_verificada=s.v_max_m_s is not None, iteraciones=res.iteraciones,
        rociadores=[RociadorOut(punto=list(p), p_kpa=pk, q_lpm=q) for p, pk, q in res.rociadores],
        tramos=[TramoOut(a=list(t.a), b=list(t.b), dn=t.tuberia.dn, largo_m=t.largo_m, largo_equivalente_m=t.largo_eq_m,
                         accesorios=[str(x) for x in t.accesorios], q_lpm=t.q_lpm, v_m_s=t.v_m_s,
                         perdida_friccion_kpa=t.dp_friccion_kpa) for t in res.tramos],
        alcance=alcance)
    adv = [TEXTO_ALCANCE, *adv_v]
    if s.v_max_m_s is None:
        adv.append("No se declaró velocidad máxima: no se verificó.")
    vacio = res.p_alimentacion_kpa < 0
    nodo, p_min = res.nodo_p_min
    if p_min < 0 and nodo != tuple(s.alimentacion):          # #336: la cumbre de la red, no solo sus extremos
        adv.append(f"La presión más baja de la red es {p_min:.1f} kPa manométricos en el nodo {tuple(nodo)}, por debajo de la atmosférica: "
                   "el modelo de tubería llena a presión no representa ese punto (cerca de −100 kPa el agua se evapora). Baje la "
                   "cumbre o suba la presión de alimentación. No use este resultado para elegir la bomba.")
        vacio = True
    if res.p_alimentacion_kpa < 0:           # #336: la energía cierra, pero la red no trabaja llena y a presión
        adv.append(f"La presión de alimentación sale negativa ({res.p_alimentacion_kpa:.1f} kPa manométricos): los rociadores "
                   "quedan muy por debajo de la alimentación y el modelo de tubería llena a presión no representa ese caso. "
                   "Cerca de −100 kPa el agua se evapora. No use este resultado para elegir la bomba.")
    return ResultadoHidraulica(
        valor=v, unidad_si="kPa, L/min, m/s, m", ecuacion=_ECU_HW, referencia_normativa=_REF,
        supuestos=[f"demanda declarada: K = {s.k_lpm_bar05:g} L/(min·√bar), P_min = {s.p_min_kpa:g} kPa, "
                   f"q_min = {s.q_min_lpm:g} L/min (fuente: {s.fuente_demanda})",
                   f"{len(s.operan)} rociadores operan: el área de diseño la eligió el diseñador",
                   "red en árbol; γ = 9,81 kPa/m; codo90 en cambios de dirección y te_lateral en ramales",
                   "C y diámetros interiores declarados por el proyecto"],
        en_borde_dominio=bool(adv_v) or vacio, advertencias=adv)
