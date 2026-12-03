"""Motor-AquAI: esquemas de SALIDA declarados (#356) para los endpoints que aún devolvían un dict libre.

Los cálculos (población, caudales, hidráulica, …) ya tenían su *Response en schemas*.py, y PTAP, PTAR y lagunas
devuelven ResultadoMotor. Aquí quedan la salud y las tres consultas al IDEAM. Las filas del IDEAM se dejan como
diccionarios: son registros crudos de datos abiertos (datos.gov.co y el bucket hidrológico) cuyas columnas define la
fuente, no StructAI; el esquema declara el sobre (municipio, total, nota) y que es una lista de registros.

apps/api/tests/test_router_aquai_salida.py compara la salida de antes con la respuesta tipada.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class SaludAquAI(BaseModel):
    estado: str
    motor: str
    norma_base: str


class EstacionesIdeamResponse(BaseModel):
    municipio: str
    departamento: Optional[str]
    total_estaciones: int
    estaciones: List[Dict[str, Any]] = Field(description="Registros del Catálogo Nacional de Estaciones del IDEAM, "
                                                          "con las columnas de la fuente")
    nota: str


class PrecipitacionIdeamResponse(BaseModel):
    municipio: str
    total_observaciones: int
    observaciones: List[Dict[str, Any]] = Field(description="Observaciones crudas del IDEAM, sin validar por la fuente")
    nota: str


class CaudalIdeamResponse(BaseModel):
    municipio: str
    departamento: Optional[str]
    total_registros: int
    registros: List[Dict[str, Any]] = Field(description="Caudal medio mensual por estación, con las columnas de la "
                                                        "fuente")
    nota: str
