"""Relaciones de fase, perfil de esfuerzos (#1243 F1) flujo de agua y empujes de tierra (#1243 F2), consolidación y resistencia (#1243 F3). Lo consume apps/api/routers/suelos.py."""

from .contrato_api import (ResultadoFasesMotor, ResultadoFiltracionMotor, ResultadoPerfilMotor, ResultadoPermeametroMotor,
                           ResultadoRedFlujoMotor, fases_contrato, filtracion_contrato, perfil_contrato,
                           permeametro_contrato, red_flujo_contrato)
from .contrato_api import ResultadoCoulombMotor, ResultadoRankineMotor, coulomb_contrato, rankine_contrato
from .contrato_api import (ResultadoConsolidacionMotor, ResultadoEnvolventeMotor, ResultadoTrayectoriaMotor,
                           consolidacion_contrato, envolvente_contrato, trayectoria_contrato)
from .consolidacion import SolicitudConsolidacion
from .empujes import SolicitudCoulomb, SolicitudRankine
from .trayectorias import SolicitudEnvolvente, SolicitudTrayectoria
from .flujo import SolicitudFiltracion, SolicitudPermeametro
from .red_flujo import SolicitudRedFlujo
from .fases import DiagramaFases, EntradaFases, ResultadoFases, resolver_fases
from .perfil import Estrato, PuntoEsfuerzo, ResultadoPerfil, SolicitudPerfil, resolver_perfil

__all__ = ["DiagramaFases", "EntradaFases", "Estrato", "PuntoEsfuerzo", "ResultadoFases", "ResultadoFasesMotor",
           "ResultadoPerfil", "ResultadoPerfilMotor", "SolicitudPerfil", "fases_contrato", "perfil_contrato",
           "resolver_fases", "resolver_perfil", "ResultadoFiltracionMotor", "ResultadoPermeametroMotor",
           "ResultadoRedFlujoMotor", "SolicitudFiltracion", "SolicitudPermeametro", "SolicitudRedFlujo",
           "filtracion_contrato", "permeametro_contrato", "red_flujo_contrato", "ResultadoCoulombMotor",
           "ResultadoRankineMotor", "SolicitudCoulomb", "SolicitudRankine", "coulomb_contrato", "rankine_contrato",
           "ResultadoConsolidacionMotor", "ResultadoEnvolventeMotor", "ResultadoTrayectoriaMotor", "SolicitudConsolidacion",
           "SolicitudEnvolvente", "SolicitudTrayectoria", "consolidacion_contrato", "envolvente_contrato",
           "trayectoria_contrato"]
