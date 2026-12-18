"""Motor Estática — equilibrio de cuerpos rígidos 2D, determinación y estabilidad, diagramas y armaduras (#1238).

Capa pública consumida por apps/api/routers/estatica.py.
"""
from __future__ import annotations

from .contrato_api import (armadura_contrato, cable_contrato, cuerpo3d_contrato, cuerpos_contrato, friccion_contrato,
                           seccion_contrato)
from .schemas import ResultadoArmadura, ResultadoCuerpos, SolicitudArmadura, SolicitudCuerpos
from .schemas_f3 import (ResultadoCable, ResultadoCuerpo3D, ResultadoFriccion, ResultadoSeccion, SolicitudCable,
                         SolicitudCuerpo3D, SolicitudFriccion, SolicitudSeccion)

__all__ = ["ResultadoArmadura", "ResultadoCable", "ResultadoCuerpo3D", "ResultadoCuerpos", "ResultadoFriccion",
           "ResultadoSeccion", "SolicitudArmadura", "SolicitudCable", "SolicitudCuerpo3D", "SolicitudCuerpos",
           "SolicitudFriccion", "SolicitudSeccion", "armadura_contrato", "cable_contrato", "cuerpo3d_contrato",
           "cuerpos_contrato", "friccion_contrato", "seccion_contrato"]
