"""Contrato HTTP de motor-fluidos (#1242 F1): solicitudes tipadas y resultados ResultadoMotor con valor tipado.

Lo consume apps/api/routers/fluidos.py. Cada resultado trae su verificación independiente (#1245).
"""
from __future__ import annotations

import sys
from pathlib import Path

from pydantic import Field

from .calculos import (CAUDAL_MAX, DENSIDAD_MAX, ELEVACION_MAX, FUERZA_MAX, PRESION_MAX, VELOCIDAD_MAX, Continuidad,
                       Entrada, EstadoHidrostatico, FuerzaHidrostatica, PropiedadesFluido, ResultadoEnergia,
                       ResultadoFuerzaHidrostatica, ResultadoHidrostatico, ResultadoMomento, energia_entre_secciones,
                       fuerza_sobre_plano_vertical, momento_lineal_1d, presion_a_profundidad)

_RUTA = str(Path(__file__).resolve().parents[3] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

_REF = "Mecánica de fluidos elemental (OpenStax University Physics 1, §14.1–14.6); sin norma de diseño"


class SolicitudEnergia(Entrada):
    propiedades: PropiedadesFluido
    continuidad: Continuidad
    presion_1_pa_abs: float = Field(gt=0, le=PRESION_MAX)
    elevacion_1_m: float = Field(ge=-ELEVACION_MAX, le=ELEVACION_MAX)
    elevacion_2_m: float = Field(ge=-ELEVACION_MAX, le=ELEVACION_MAX)
    perdida_carga_m: float = Field(ge=0, le=ELEVACION_MAX, description="h_L declarada; el motor no supone pérdidas")


class SolicitudMomento(Entrada):
    densidad_kg_m3: float = Field(gt=0, le=DENSIDAD_MAX)
    caudal_m3_s: float = Field(gt=0, le=CAUDAL_MAX)
    velocidad_1_m_s: float = Field(ge=-VELOCIDAD_MAX, le=VELOCIDAD_MAX, description="Media en la entrada, +x")
    velocidad_2_m_s: float = Field(ge=-VELOCIDAD_MAX, le=VELOCIDAD_MAX, description="Media en la salida, +x")
    fuerzas_no_pared_x_n: float = Field(ge=-FUERZA_MAX, le=FUERZA_MAX,
                                        description="Suma de presiones en las secciones y peso en x (todo salvo la pared)")


class ResultadoPresionMotor(ResultadoMotor):
    valor: ResultadoHidrostatico


class ResultadoCompuertaMotor(ResultadoMotor):
    valor: ResultadoFuerzaHidrostatica


class ResultadoEnergiaMotor(ResultadoMotor):
    valor: ResultadoEnergia


class ResultadoMomentoMotor(ResultadoMotor):
    valor: ResultadoMomento


def _envolver(cls, v, unidad: str, adv: list[str] | None = None):
    return cls(valor=v, unidad_si=unidad, ecuacion=v.ecuacion, referencia_normativa=_REF, supuestos=list(v.supuestos),
               en_borde_dominio=False, advertencias=adv or [])


def presion_contrato(s: EstadoHidrostatico) -> ResultadoPresionMotor:
    return _envolver(ResultadoPresionMotor, presion_a_profundidad(s), "presiones en Pa, profundidad en m")


def compuerta_contrato(s: FuerzaHidrostatica) -> ResultadoCompuertaMotor:
    return _envolver(ResultadoCompuertaMotor, fuerza_sobre_plano_vertical(s), "fuerzas en N, longitudes en m")


def energia_contrato(s: SolicitudEnergia) -> ResultadoEnergiaMotor:
    v = energia_entre_secciones(s.propiedades, s.continuidad, s.presion_1_pa_abs, s.elevacion_1_m, s.elevacion_2_m,
                                s.perdida_carga_m)
    adv = [] if s.perdida_carga_m > 0 else ["h_L = 0: Bernoulli ideal; en tuberías reales declare la pérdida."]
    return _envolver(ResultadoEnergiaMotor, v, "presiones en Pa, cargas en m, velocidades en m/s", adv)


def momento_contrato(s: SolicitudMomento) -> ResultadoMomentoMotor:
    v = momento_lineal_1d(s.densidad_kg_m3, s.caudal_m3_s, s.velocidad_1_m_s, s.velocidad_2_m_s, s.fuerzas_no_pared_x_n)
    return _envolver(ResultadoMomentoMotor, v, "fuerzas en N, gasto másico en kg/s")
