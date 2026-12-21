"""Relaciones de fase, perfil de esfuerzos (#1243 F1) y flujo de agua (#1243 F2). Lo consume apps/api/routers/suelos.py."""

from .contrato_api import (ResultadoFasesMotor, ResultadoFiltracionMotor, ResultadoPerfilMotor, ResultadoPermeametroMotor,
                           ResultadoRedFlujoMotor, fases_contrato, filtracion_contrato, perfil_contrato,
                           permeametro_contrato, red_flujo_contrato)
from .flujo import SolicitudFiltracion, SolicitudPermeametro
from .red_flujo import SolicitudRedFlujo
from .fases import DiagramaFases, EntradaFases, ResultadoFases, resolver_fases
from .perfil import Estrato, PuntoEsfuerzo, ResultadoPerfil, SolicitudPerfil, resolver_perfil

__all__ = ["DiagramaFases", "EntradaFases", "Estrato", "PuntoEsfuerzo", "ResultadoFases", "ResultadoFasesMotor",
           "ResultadoPerfil", "ResultadoPerfilMotor", "SolicitudPerfil", "fases_contrato", "perfil_contrato",
           "resolver_fases", "resolver_perfil", "ResultadoFiltracionMotor", "ResultadoPermeametroMotor",
           "ResultadoRedFlujoMotor", "SolicitudFiltracion", "SolicitudPermeametro", "SolicitudRedFlujo",
           "filtracion_contrato", "permeametro_contrato", "red_flujo_contrato"]
