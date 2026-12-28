"""Motor Geometría — ángulos, triángulos, semejanza y componentes, cada resultado por dos caminos (#1282, G0 y G1).

Capa pública consumida por apps/api/routers/geometria.py.
"""
from __future__ import annotations

from .contrato_api import angulo_contrato, componentes_contrato, semejanza_contrato, triangulo_contrato
from .schemas import (ResultadoAngulo, ResultadoComponentes, ResultadoSemejanza, ResultadoTriangulo, SolicitudAngulo,
                      SolicitudComponentes, SolicitudSemejanza, SolicitudTriangulo)

__all__ = ["ResultadoAngulo", "ResultadoComponentes", "ResultadoSemejanza", "ResultadoTriangulo", "SolicitudAngulo",
           "SolicitudComponentes", "SolicitudSemejanza", "SolicitudTriangulo", "angulo_contrato", "componentes_contrato",
           "semejanza_contrato", "triangulo_contrato"]
