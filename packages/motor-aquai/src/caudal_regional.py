"""Caudal máximo de tamizaje en sitios sin aforo por área y lluvia media de la cuenca (versión 2, #1562).

    ln Q_T = a_T + b_T · ln A + c_T · ln P      (Q en m³/s, A en km², P = lluvia media anual de la cuenca en mm)
    IC90   = [Q_T · f_inf ; Q_T · f_sup]

Sustituye al caudal específico constante Q = q · A de la versión 1 (#151), calibrado con cuencas mal delineadas (#1566). Se ajustó con 470
estaciones del IDEAM de área revisada y pasó un preregistro en validación ciega por zonas (docs/investigacion/RESULTADOS_REAJUSTE_470.md): ni el
valor central ni el intervalo de cada estación ven datos suyos, de su mismo río ni de menos de 50 km. Son datos reutilizados: no es una
confirmación independiente. Las constantes salen de scripts/hidro/reajuste_470.py.

Q_T es el máximo anual horario ajustado con GEV en cada estación, y P la media 1991-2020 de CHIRPS sobre la cuenca.

Se abstiene cuando el modelo no vale:
  - Amazonía: solo 20 estaciones, el error no se pudo medir;
  - cuencas grandes y muy lluviosas donde las curvas de dos periodos de retorno se cruzan (7 de las 470 estaciones);
  - si se da el caudal medio: ríos donde sale menos del 20 % de la lluvia (el intervalo acertó 6 de 20) o más de 1,2 veces la lluvia.

Es un TAMIZAJE: da un orden de magnitud. El intervalo de 90 % va de 0,3 a 3 veces el valor central a 10 años. No es un caudal de diseño: para
dimensionar una obra se necesita un estudio hidrológico (Res. 0330 de 2017, Art. 135, para el método racional en áreas < 80 ha).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor.abstencion import advertencias as _advertencias  # noqa: E402
from contrato_motor.balance_hidrico import area_incompatible, escorrentia_mm, falta_agua  # noqa: E402

PeriodoRetorno = Literal[2, 5, 10, 25, 50]
Region = Literal["Andina", "Caribe", "Pacifica", "Orinoquia", "Amazonia"]

N_ESTACIONES = 470
AREA_MIN_KM2, AREA_MAX_KM2 = 7.02, 16997.02
LLUVIA_MIN_MM, LLUVIA_MAX_MM = 768.0, 8813.0
ESTACIONES_POR_REGION = {"Andina": 265, "Caribe": 62, "Pacifica": 91, "Orinoquia": 32, "Amazonia": 20}
MIN_ESTACIONES_REGION = 30
FRACCION_MINIMA_LLUVIA = 0.20

# T: (a, b, c, f_inf, f_sup, factor típico en validación ciega, cobertura del IC90 en validación ciega)
COEFICIENTES = {
    2: (-9.030316925576459, 0.7726650958329853, 1.1974741297823677, 0.3367702618532953, 2.6577929935979445, 1.5082567154717137, 0.9),
    5: (-7.259014054804277, 0.6963512341524407, 1.080703868541076, 0.32454989664737005, 2.6562710389461053, 1.5682999510261766, 0.9),
    10: (-6.244730406166884, 0.6481102721464753, 1.016201699148691, 0.32281343847998417, 2.880102549172706, 1.5537043589073203, 0.902127659574468),
    25: (-5.0636241322384885, 0.5881631851676281, 0.9430390603815623, 0.28477128649258415, 3.469441428413517, 1.6140955542517277, 0.8978723404255319),
    50: (-4.235995711761927, 0.5440810760957957, 0.8928184995732573, 0.2536792958954534, 3.8437466862081804, 1.6537853094868555, 0.902127659574468),
}
REFERENCIA = ("StructAI #1568 (validación ciega por zonas, 470 estaciones IDEAM de área revisada) graduado por PROTOCOLO_GRADUACION.md; "
              "no es un método de la Res. 0330 de 2017")


class SolicitudCaudalRegional(BaseModel):
    model_config = ConfigDict(extra="forbid")

    area_km2: float = Field(ge=AREA_MIN_KM2, le=AREA_MAX_KM2,
                            description="Área de la cuenca en km². Rango de las 470 cuencas calibradas: 7 a 16 997 km²")
    lluvia_media_anual_mm: float = Field(ge=LLUVIA_MIN_MM, le=LLUVIA_MAX_MM,
                                         description="Lluvia media anual sobre la cuenca (no solo en el punto), en mm. Se calibró con CHIRPS 1991-2020")
    periodo_retorno_anios: PeriodoRetorno = 10
    region: Region = Field(description="Región natural de la cuenca (Andina, Caribe, Pacífica, Orinoquía, Amazonía)")
    caudal_medio_m3s: Optional[float] = Field(default=None, gt=0, le=100_000,
                                              description="Caudal medio del río en el sitio, en m³/s, si se conoce. Permite detectar ríos captados o áreas equivocadas")


class CaudalRegional(BaseModel):
    model_config = ConfigDict(extra="forbid")

    caudal_m3s: float = Field(description="Valor central del modelo de área y lluvia")
    ic90_inferior_m3s: float
    ic90_superior_m3s: float
    caudal_especifico_m3s_km2: float = Field(description="Valor central dividido por el área")
    fraccion_lluvia_que_sale: Optional[float] = Field(default=None, description="Escorrentía media / lluvia media, si se dio el caudal medio. Lo normal ronda 0,6")
    periodo_retorno_anios: int
    factor_error_tipico_validacion: float = Field(description="exp(mediana |ln Q̂ − ln Q|) en validación ciega")
    cobertura_ic90_validacion: float
    estaciones_calibracion: int
    estaciones_en_region: int
    ecuacion: str
    unidad_si: Literal["m³/s"] = "m³/s"
    referencia: str
    uso: Literal["tamizaje"] = "tamizaje"
    supuestos: List[str]
    advertencias: List[str]


class AbstencionCaudal(ValueError):
    """El modelo no vale para esta cuenca y no se da ningún valor."""


def _ln_q(area_km2: float, lluvia_mm: float, T: int) -> float:
    a, b, c = COEFICIENTES[T][:3]
    return a + b * math.log(area_km2) + c * math.log(lluvia_mm)


def _curvas_se_cruzan(area_km2: float, lluvia_mm: float) -> bool:
    """¿Algún caudal deja de crecer con el periodo de retorno? Cada periodo se ajustó por separado y nada lo impide en el extremo del rango."""
    q = [_ln_q(area_km2, lluvia_mm, T) for T in sorted(COEFICIENTES)]
    return any(y <= x for x, y in zip(q, q[1:]))


def _fraccion_lluvia(sol: SolicitudCaudalRegional) -> Optional[float]:
    if sol.caudal_medio_m3s is None:
        return None
    return escorrentia_mm(sol.caudal_medio_m3s, sol.area_km2) / sol.lluvia_media_anual_mm


def _abstenerse(sol: SolicitudCaudalRegional, avisos: List[str]) -> Optional[str]:
    n = ESTACIONES_POR_REGION[sol.region]
    if n < MIN_ESTACIONES_REGION:
        return avisos[0] if avisos else f"En la región {sol.region} solo hay {n} estaciones: no doy un caudal de tamizaje."
    if _curvas_se_cruzan(sol.area_km2, sol.lluvia_media_anual_mm):
        return ("En cuencas tan grandes y lluviosas el modelo daría una creciente menor para un periodo de retorno mayor, y eso no es posible. "
                "Use el registro de una estación del mismo río o un estudio hidrológico.")
    fraccion = _fraccion_lluvia(sol)
    if fraccion is None:
        return None
    pct = 100 * fraccion
    if falta_agua(sol.caudal_medio_m3s, sol.area_km2, sol.lluvia_media_anual_mm, FRACCION_MINIMA_LLUVIA):
        return (f"Con ese caudal medio sale por el río solo el {pct:.0f} % de la lluvia. En ríos así, por debajo del 20 %, el intervalo acertó 6 de 20 "
                "veces. Revise el área y si hay captaciones, embalses o desvíos aguas arriba.")
    if area_incompatible(sol.caudal_medio_m3s, sol.area_km2, sol.lluvia_media_anual_mm):
        return (f"Con ese caudal medio saldría por el río el {pct:.0f} % de la lluvia, más de la que cae. Revise el área, la lluvia o si llega agua de "
                "otra cuenca.")
    return None


def caudal_regional(sol: SolicitudCaudalRegional) -> CaudalRegional:
    avisos = _advertencias({"tema": "caudal_area_lluvia", "region": sol.region})
    motivo = _abstenerse(sol, avisos)
    if motivo:
        raise AbstencionCaudal(motivo)
    T = sol.periodo_retorno_anios
    a, b, c, f_inf, f_sup, factor, cobertura = COEFICIENTES[T]
    central = math.exp(_ln_q(sol.area_km2, sol.lluvia_media_anual_mm, T))
    if sol.region == "Orinoquia":
        avisos.append("En la Orinoquía el intervalo acertó 27 de 32 veces a 10 años: con tan pocas estaciones ese acierto es incierto.")
    if sol.caudal_medio_m3s is None:
        avisos.append("No vale en ríos captados, regulados o muy secos: donde sale menos del 20 % de la lluvia el intervalo acertó 6 de 20 veces. "
                      "Si conoce el caudal medio, indíquelo para comprobarlo.")
    avisos.append("Tamizaje, no caudal de diseño: en validación ciega 1 de cada 10 crecientes queda por fuera del intervalo. "
                  "Para dimensionar una obra se requiere un estudio hidrológico.")
    return CaudalRegional(
        caudal_m3s=central,
        ic90_inferior_m3s=central * f_inf,
        ic90_superior_m3s=central * f_sup,
        caudal_especifico_m3s_km2=central / sol.area_km2,
        fraccion_lluvia_que_sale=_fraccion_lluvia(sol),
        periodo_retorno_anios=T,
        factor_error_tipico_validacion=factor,
        cobertura_ic90_validacion=cobertura,
        estaciones_calibracion=N_ESTACIONES,
        estaciones_en_region=ESTACIONES_POR_REGION[sol.region],
        ecuacion=f"ln Q_{T} = {a:.4f} + {b:.4f} · ln A + {c:.4f} · ln P",
        referencia=REFERENCIA,
        supuestos=[
            "Caudal máximo anual horario ajustado con GEV (no el pico instantáneo: en cuencas pequeñas el pico real es mayor)",
            "Estacionariedad del registro",
            "La lluvia es la media anual de la cuenca, no la de la tormenta",
            "Un solo modelo nacional: la región no cambia el valor",
            "El modelo se validó con las mismas estaciones de las que salió, por zonas; no hay confirmación con datos nuevos",
        ],
        advertencias=avisos,
    )
