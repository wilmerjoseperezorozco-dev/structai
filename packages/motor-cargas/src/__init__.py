"""Motor de cargas: avalúo de cargas muertas y vivas por m² (NSR-10 B.3 y B.4) — capa pública (#444).

Consumido por apps/api/routers/cargas.py. Recibe la solicitud Pydantic y devuelve modelos tipados.
"""
from __future__ import annotations

from . import schemas_salida  # noqa: F401  (agrega contrato-motor al path antes de avaluo)
from .avaluo import GAMMA_CONCRETO_KN_M3, avaluo, carga_viva_cubierta, catalogo, coeficientes_por_pisos, reduccion_por_area
from .solicitudes import SolicitudAvaluo

__all__ = ["GAMMA_CONCRETO_KN_M3", "SolicitudAvaluo", "avaluo", "carga_viva_cubierta", "catalogo",
           "coeficientes_por_pisos", "reduccion_por_area", "schemas_salida"]
