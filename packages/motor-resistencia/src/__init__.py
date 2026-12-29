"""Motor Resistencia — axial, torsión, flexión y cortante, estados de esfuerzo y falla, recipientes, curva σ–ε (#1239).

Capa pública consumida por apps/api/routers/resistencia.py.
"""
from __future__ import annotations

from .contrato_api import (axial_contrato, combinada_contrato, eje_contrato, pandeo_contrato, esfuerzos_contrato, flexion_contrato, material_contrato,
                           recipiente_contrato, torsion_contrato)
from .schemas import (ResultadoAxial, ResultadoEsfuerzos, ResultadoFlexionSeccion, ResultadoMaterial, ResultadoRecipiente,
                      ResultadoTorsion, SolicitudAxial, SolicitudEsfuerzos, SolicitudFlexionSeccion, SolicitudMaterial,
                      SolicitudRecipiente, SolicitudTorsion)
from .schemas_f3 import (ResultadoCombinada, ResultadoEje, ResultadoPandeo, SolicitudCombinada, SolicitudEje,
                         SolicitudPandeo)

__all__ = ["ResultadoCombinada", "ResultadoEje", "ResultadoPandeo", "SolicitudCombinada", "SolicitudEje",
           "SolicitudPandeo", "combinada_contrato", "eje_contrato", "pandeo_contrato", "ResultadoAxial", "ResultadoEsfuerzos", "ResultadoFlexionSeccion", "ResultadoMaterial", "ResultadoRecipiente",
           "ResultadoTorsion", "SolicitudAxial", "SolicitudEsfuerzos", "SolicitudFlexionSeccion", "SolicitudMaterial",
           "SolicitudRecipiente", "SolicitudTorsion", "axial_contrato", "esfuerzos_contrato", "flexion_contrato",
           "material_contrato", "recipiente_contrato", "torsion_contrato"]
