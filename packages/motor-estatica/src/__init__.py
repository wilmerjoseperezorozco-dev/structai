"""Motor Estática — equilibrio de cuerpos rígidos 2D, determinación y estabilidad, diagramas, armaduras planas y espaciales, cables, secciones, 3D y fricción (#1238).

Capa pública consumida por apps/api/routers/estatica.py.
"""
from __future__ import annotations

from .contrato_api import (armadura3d_contrato, armadura_contrato, cable_contrato, cuerpo3d_contrato, cuerpos_contrato, friccion_contrato,
                           seccion_contrato)
from .schemas import ResultadoArmadura, ResultadoCuerpos, SolicitudArmadura, SolicitudCuerpos
from .schemas_f3 import (ResultadoCable, ResultadoCuerpo3D, ResultadoFriccion, ResultadoSeccion, SolicitudCable,
                         SolicitudCuerpo3D, SolicitudFriccion, SolicitudSeccion)

from .schemas_f4 import ResultadoArmadura3D, SolicitudArmadura3D

__all__ = ["ResultadoArmadura3D", "SolicitudArmadura3D", "armadura3d_contrato", "ResultadoArmadura", "ResultadoCable", "ResultadoCuerpo3D", "ResultadoCuerpos", "ResultadoFriccion",
           "ResultadoSeccion", "SolicitudArmadura", "SolicitudCable", "SolicitudCuerpo3D", "SolicitudCuerpos",
           "SolicitudFriccion", "SolicitudSeccion", "armadura_contrato", "cable_contrato", "cuerpo3d_contrato",
           "cuerpos_contrato", "friccion_contrato", "seccion_contrato"]
