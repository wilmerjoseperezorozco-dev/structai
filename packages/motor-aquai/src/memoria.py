"""Contrato de la memoria de cálculo (#1199): entran las solicitudes de cada módulo y el servidor calcula.

Antes se recibían resultados sueltos: el PDF buscaba otros nombres de campo y salía casi vacío, y podía imprimir números que
ningún motor había calculado. Ahora los resultados de la memoria son siempre los del motor con esas entradas."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .ariete import calcular_ariete
from .bombeo import calcular_bombeo
from .caudales import calcular_caudales
from .hidraulica import calcular_hazen_williams
from .hidrologia import calcular_hidrologia
from .contrato_saneamiento import ptap_contrato, ptar_contrato
from .manning import calcular_manning
from .poblacion import proyectar_poblacion
from .schemas import CaudalesRequest, HazenWilliamsRequest, HidrologiaRequest, PoblacionRequest
from .schemas_hidraulica_avanzada import ArieteRequest, BombeoRequest, ManningRequest
from .schemas_saneamiento import PTAPRequest, PTAPResponse, PTARRequest, PTARResponse
from .schemas_tarifario import ReporteSUIRequest, TarifaRequest
from .sui_reporte import generar_reporte_sui
from .tarifario import calcular_tarifa


class _Cerrado(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DatosProyecto(_Cerrado):
    nombre_proyecto: Optional[str] = Field(None, max_length=160)
    nombre_prestador: Optional[str] = Field(None, max_length=160)
    municipio: Optional[str] = Field(None, max_length=120)
    departamento: Optional[str] = Field(None, max_length=120)
    codigo_dane: Optional[str] = Field(None, max_length=20)
    ingeniero_nombre: Optional[str] = Field(None, max_length=160)
    version: Optional[str] = Field(None, max_length=20)


class Ingeniero(_Cerrado):
    nombre: Optional[str] = Field(None, max_length=160)
    empresa: Optional[str] = Field(None, max_length=160)
    matricula: Optional[str] = Field(None, max_length=60)
    nit: Optional[str] = Field(None, max_length=40)
    fecha: Optional[str] = Field(None, max_length=40)


class ModulosMemoria(_Cerrado):
    poblacion: Optional[PoblacionRequest] = None
    caudales: Optional[CaudalesRequest] = None
    hidraulica: Optional[HazenWilliamsRequest] = None
    hidrologia: Optional[HidrologiaRequest] = None
    ptap: Optional[PTAPRequest] = None
    ptar: Optional[PTARRequest] = None
    manning: Optional[ManningRequest] = None
    ariete: Optional[ArieteRequest] = None
    bombeo: Optional[BombeoRequest] = None
    tarifas: Optional[TarifaRequest] = None
    sui: Optional[ReporteSUIRequest] = None

    @model_validator(mode="after")
    def _alguno(self):
        if not any(getattr(self, k) is not None for k in type(self).model_fields):
            raise ValueError("La memoria necesita al menos un módulo con sus datos de entrada")
        return self


class SolicitudMemoria(_Cerrado):
    meta: DatosProyecto = Field(default_factory=DatosProyecto)
    modulos: ModulosMemoria = Field(description="Datos de entrada de cada módulo, los mismos de su endpoint")
    ingeniero: Ingeniero = Field(default_factory=Ingeniero)


class _Traza(BaseModel):
    """Lo que el contrato de la API trae además de la respuesta: sin esto el PDF no decía qué supuso el motor (#1614)."""
    referencia_normativa: str
    ecuacion: str
    borde_dominio: list[str]
    supuestos: list[str]


class _PTAPMemoria(PTAPResponse, _Traza):
    pass


class _PTARMemoria(PTARResponse, _Traza):
    pass


def _desde_contrato(contrato, modelo):
    def motor(req):
        c = contrato(req)
        return modelo(**c.valor, referencia_normativa=c.referencia_normativa, ecuacion=c.ecuacion, supuestos=c.supuestos)
    return motor


# clave → (título, motor)
MODULOS = {
    "poblacion": ("Proyección de población", proyectar_poblacion),
    "caudales": ("Dotación y caudales de diseño", calcular_caudales),
    "hidraulica": ("Tubería a presión (Hazen-Williams)", calcular_hazen_williams),
    "hidrologia": ("Hidrología: caudal por el método racional", calcular_hidrologia),
    "ptap": ("Planta de tratamiento de agua potable (PTAP)", _desde_contrato(ptap_contrato, _PTAPMemoria)),
    "ptar": ("Planta de tratamiento de aguas residuales (PTAR)", _desde_contrato(ptar_contrato, _PTARMemoria)),
    "manning": ("Alcantarillado a gravedad (Manning)", calcular_manning),
    "ariete": ("Golpe de ariete", calcular_ariete),
    "bombeo": ("Estación de bombeo", calcular_bombeo),
    "tarifas": ("Tarifas", calcular_tarifa),
    "sui": ("Indicadores para el SUI", generar_reporte_sui),
}


def calcular_modulos(m: ModulosMemoria) -> list[tuple[str, BaseModel, BaseModel]]:
    """[(título, solicitud, respuesta)] en el orden de la memoria. Si un módulo se abstiene, no hay memoria."""
    salida = []
    for clave, (titulo, motor) in MODULOS.items():
        req = getattr(m, clave)
        if req is None:
            continue
        try:
            salida.append((titulo, req, motor(req)))
        except ValueError as e:
            raise ValueError(f"{titulo}: {e}") from e
    return salida
