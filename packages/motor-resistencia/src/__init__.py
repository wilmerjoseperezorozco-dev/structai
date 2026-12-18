"""Motor Resistencia — axial, torsión, flexión y cortante, estados de esfuerzo y falla, recipientes, curva σ–ε (#1239).

Capa pública consumida por apps/api/routers/resistencia.py.
"""
from __future__ import annotations

from .contrato_api import (axial_contrato, esfuerzos_contrato, flexion_contrato, material_contrato,
                           recipiente_contrato, torsion_contrato)
from .schemas import (ResultadoAxial, ResultadoEsfuerzos, ResultadoFlexionSeccion, ResultadoMaterial, ResultadoRecipiente,
                      ResultadoTorsion, SolicitudAxial, SolicitudEsfuerzos, SolicitudFlexionSeccion, SolicitudMaterial,
                      SolicitudRecipiente, SolicitudTorsion)

__all__ = ["ResultadoAxial", "ResultadoEsfuerzos", "ResultadoFlexionSeccion", "ResultadoMaterial", "ResultadoRecipiente",
           "ResultadoTorsion", "SolicitudAxial", "SolicitudEsfuerzos", "SolicitudFlexionSeccion", "SolicitudMaterial",
           "SolicitudRecipiente", "SolicitudTorsion", "axial_contrato", "esfuerzos_contrato", "flexion_contrato",
           "material_contrato", "recipiente_contrato", "torsion_contrato"]
