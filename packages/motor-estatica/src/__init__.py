"""Motor Estática — equilibrio de cuerpos rígidos 2D, determinación y estabilidad, diagramas y armaduras (#1238).

Capa pública consumida por apps/api/routers/estatica.py.
"""
from __future__ import annotations

from .contrato_api import armadura_contrato, cuerpos_contrato
from .schemas import ResultadoArmadura, ResultadoCuerpos, SolicitudArmadura, SolicitudCuerpos

__all__ = ["ResultadoArmadura", "ResultadoCuerpos", "SolicitudArmadura", "SolicitudCuerpos", "armadura_contrato",
           "cuerpos_contrato"]
