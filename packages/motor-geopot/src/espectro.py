"""Espectro elástico de diseño NSR-10 (A.2.6) por municipio, perfil de suelo y grupo de uso (#135).

Cadena: Aa, Av (Apéndice A-4, a4.py) + perfil A–E → Fa, Fv (Tablas A.2.4-3/-4, interpolación lineal) + I (Tabla A.2.5-1)
→ T0 (A.2.6-6), TC (A.2.6-2), TL (A.2.6-4), meseta 2,5·Aa·Fa·I (A.2.6-3), rama 1,2·Av·Fv·I/T (A.2.6-1).

Para T > TL la norma dice que Sa "no puede ser menor" que A.2.6-5 (1,2·Av·Fv·TL·I/T²): se devuelve Sa por A.2.6-1
(lo que usan los motores, conservador) y aparte el mínimo permitido de A.2.6-5.

Microzonificación (A.2.9): donde existe una microzonificación sísmica adoptada por decreto, REEMPLAZA a A.2.4 y A.2.6.
Este espectro no es el exigido allí y se advierte (#76). La lista es corta: solo lo verificado o reportado en #76.

NO incluido: perfil F (A.2.10, estudio particular), espectros de velocidades y desplazamientos (A.2.6.2/.3), rama
A.2.6-7 de modos superiores en análisis dinámico, efectos topográficos, ley de atenuación.
"""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

import sys as _sys
from pathlib import Path as _Path

_RUTA = str(_Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in _sys.path:
    _sys.path.insert(0, _RUTA)

from contrato_motor.entradas import MagnitudFinita, exigir_magnitud  # noqa: E402

from . import a4
from .cortante_basal import COEF_IMPORTANCIA, coef_fa, coef_fv, periodos_espectro, sa_espectro
from .sismica import _ALIAS_CODIGO

_PENDIENTE = "Reportada por fuente secundaria (#76); falta verificar el decreto"
# Código DANE → (ciudad, estado, referencia). Fuente: verificación del issue #76 (2026-09-30).
MICROZONIFICACION = {
    "11001": ("Bogotá D. C.", "verificada", "Decreto Distrital 523 de 2010 (16 zonas de respuesta sísmica)"),
    "05001": ("Medellín", "verificada", "Decreto municipal que reglamenta A.2.4 y A.2.6 (sustituye el Decreto 33 de 1998)"),
    "76001": ("Cali", "reportada_sin_verificar", _PENDIENTE),
    "17001": ("Manizales", "reportada_sin_verificar", _PENDIENTE),
    "66001": ("Pereira", "reportada_sin_verificar", _PENDIENTE),
    "63001": ("Armenia", "reportada_sin_verificar", _PENDIENTE),
    "19001": ("Popayán", "reportada_sin_verificar", _PENDIENTE),
    "68001": ("Bucaramanga", "reportada_sin_verificar", _PENDIENTE),
}

NORMA_REF = ("NSR-10 A.2.4 (Tablas A.2.4-3 y A.2.4-4), A.2.5 (Tabla A.2.5-1), A.2.6.1 (ecuaciones A.2.6-1 a A.2.6-6), "
             "Apéndice A-4")


class EspectroRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")
    municipio: Optional[str] = Field(None, description="Municipio tal como aparece en el Apéndice A-4 (tildes opcionales)")
    departamento: Optional[str] = Field(None, description="Departamento, para desambiguar el municipio")
    codigo_dane: Optional[str] = Field(None, pattern=r"^\d{5}$", description="Código DANE de 5 dígitos")
    aa: Optional[float] = Field(None, gt=0, le=0.6, description="Aa manual (solo si no se da municipio ni código)")
    av: Optional[float] = Field(None, gt=0, le=0.6, description="Av manual (solo si no se da municipio ni código)")
    perfil_suelo: Literal["A", "B", "C", "D", "E"] = Field(
        description="Perfil de suelo A.2.4 (obligatorio, no se asume). El perfil F exige estudio particular (A.2.10)")
    # #869: obligatorio. Con un valor por defecto, omitirlo daba I = 1,00 en un hospital (grupo IV, I = 1,50): Sa 33 % abajo
    grupo_uso: Literal["I", "II", "III", "IV"] = Field(
        ..., description="Grupo de uso A.2.5 (Tabla A.2.5-1): I ocupación normal (I = 1,00), II ocupación especial "
                         "(1,10), III atención a la comunidad (1,25), IV indispensables (1,50). Obligatorio.")
    periodos_s: List[MagnitudFinita] = Field(  # #838: rechaza NaN, ±inf y booleanos
       default_factory=list, max_length=50,
                                    description="Períodos (s) en los que se quiere Sa, además de la curva")

    @model_validator(mode="after")
    def _origen(self):
        por_lugar = bool(self.municipio or self.codigo_dane)
        manual = self.aa is not None or self.av is not None
        if por_lugar and manual:
            raise ValueError("Dé municipio/código DANE o Aa y Av manuales, no ambos")
        if manual and (self.aa is None or self.av is None):
            raise ValueError("Con coeficientes manuales se requieren Aa y Av")
        if not por_lugar and not manual:
            raise ValueError("Indique municipio, código DANE o Aa y Av (la NSR-10 asigna Aa y Av por municipio)")
        if any(t < 0 or t > 10 for t in self.periodos_s):
            raise ValueError("Los períodos deben estar entre 0 y 10 s")
        return self


class PuntoEspectro(BaseModel):
    model_config = ConfigDict(extra="forbid")
    T_s: float
    sa_g: float = Field(description="Sa/g por A.2.6-1 con la meseta de A.2.6-3")
    sa_minimo_permitido_g: Optional[float] = Field(
        None, description="Solo para T > TL: mínimo permitido por A.2.6-5 (1,2·Av·Fv·TL·I/T²)")


class Microzonificacion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    estado: Literal["verificada", "reportada_sin_verificar", "no_registrada"]
    ciudad: Optional[str] = None
    referencia: Optional[str] = None


class EspectroResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    origen_coeficientes: Literal["apendice_a4", "dato_del_usuario"]
    codigo_dane: Optional[str] = None
    municipio: Optional[str] = None
    departamento: Optional[str] = None
    aa: float
    av: float
    perfil_suelo: str
    grupo_uso: str
    fa: float
    fv: float
    coef_importancia: float
    t0_s: float
    tc_s: float
    tl_s: float
    sa_meseta_g: float
    curva: List[PuntoEspectro]
    periodos_consultados: List[PuntoEspectro]
    microzonificacion: Microzonificacion
    advertencias: List[str]
    norma_ref: str


def _punto(T: float, aa: float, av: float, fa: float, fv: float, I: float, tl: float) -> PuntoEspectro:
    T = exigir_magnitud(T, "T (período)", minimo=0.0, minimo_incluido=True, maximo=10.0)   # #838
    sa = sa_espectro(T, aa, av, fa, fv, I)
    minimo = 1.2 * av * fv * tl * I / T ** 2 if T > tl else None
    return PuntoEspectro(T_s=round(T, 4), sa_g=round(sa, 5),
                         sa_minimo_permitido_g=None if minimo is None else round(minimo, 5))


def espectro_diseno(req: EspectroRequest) -> EspectroResponse:
    """Espectro A.2.6. Lanza a4.MunicipioNoEncontrado o ValueError si el lugar no se puede resolver."""
    codigo = municipio = departamento = None
    if req.municipio or req.codigo_dane:
        cod = req.codigo_dane or _ALIAS_CODIGO.get(a4._norm(req.municipio or ""))
        fila = a4.buscar(codigo=cod) if cod else a4.buscar(municipio=req.municipio, departamento=req.departamento)
        codigo, municipio, departamento = fila["codigo"], fila["municipio"], fila["departamento"]
        aa, av, origen = float(fila["aa"]), float(fila["av"]), "apendice_a4"
    else:
        aa, av, origen = float(req.aa), float(req.av), "dato_del_usuario"

    fa, fv = coef_fa(aa, req.perfil_suelo), coef_fv(av, req.perfil_suelo)
    I = COEF_IMPORTANCIA[req.grupo_uso]
    tc, tl = periodos_espectro(aa, av, fa, fv)
    t0 = 0.1 * av * fv / (aa * fa)
    t_max = min(max(4.0, 1.25 * tl), 10.0)      # #1629: el mismo tope de los periodos que se pueden consultar
    malla = {0.0, t0, tc, tl} | {round(0.1 * k, 1) for k in range(1, int(t_max * 10) + 1)}
    curva = [_punto(T, aa, av, fa, fv, I, tl) for T in sorted(malla)]
    consultados = [_punto(T, aa, av, fa, fv, I, tl) for T in req.periodos_s]

    advertencias = []
    mz = MICROZONIFICACION.get(codigo or "")
    if mz and mz[1] == "verificada":
        advertencias.append(
            f"{mz[0]} tiene microzonificación sísmica adoptada ({mz[2]}). Por A.2.9 REEMPLAZA a A.2.4 y A.2.6: este "
            "espectro nacional NO es el exigido allí; use el de la zona de respuesta del predio.")
    elif mz:
        advertencias.append(
            f"Para {mz[0]} se reporta una microzonificación sísmica que aún no está verificada en StructAI. Si está "
            "adoptada por decreto, por A.2.9 reemplaza a este espectro: confírmela con la alcaldía antes de diseñar.")
    if origen == "dato_del_usuario":
        advertencias.append("Aa y Av los ingresó el usuario: no se verificaron contra el Apéndice A-4.")
    if any(p.sa_minimo_permitido_g is not None for p in curva + consultados):
        advertencias.append(
            f"Para T > TL = {tl:.2f} s se reporta Sa por A.2.6-1 (conservador) y aparte el mínimo de A.2.6-5.")

    return EspectroResponse(
        origen_coeficientes=origen, codigo_dane=codigo, municipio=municipio, departamento=departamento,
        aa=aa, av=av, perfil_suelo=req.perfil_suelo, grupo_uso=req.grupo_uso,
        fa=round(fa, 4), fv=round(fv, 4), coef_importancia=I,
        t0_s=round(t0, 4), tc_s=round(tc, 4), tl_s=round(tl, 4), sa_meseta_g=round(2.5 * aa * fa * I, 5),
        curva=curva, periodos_consultados=consultados,
        microzonificacion=Microzonificacion(estado=mz[1], ciudad=mz[0], referencia=mz[2]) if mz
        else Microzonificacion(estado="no_registrada"),
        advertencias=advertencias, norma_ref=NORMA_REF)
