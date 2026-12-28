"""Motor Numérico — siete familias de modelos numéricos, comparadas y medidas contra soluciones independientes."""
from __future__ import annotations

from .contrato_api import modelo_numerico
from .familias import CATALOGO
from .schemas import CatalogoNumerico, ResultadoModeloNumerico, SolicitudModeloNumerico

__all__ = ["CATALOGO", "CatalogoNumerico", "ResultadoModeloNumerico", "SolicitudModeloNumerico", "modelo_numerico"]
