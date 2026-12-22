"""Caudal máximo de tamizaje en sitios sin aforo por caudal específico regional (graduado desde #151, DVT).

Primer motor graduado con el protocolo docs/hipotesis/PROTOCOLO_GRADUACION.md.

La regionalización de #151 probó, en validación ciega con 257 estaciones del IDEAM y 50 bloques espaciales, varios
modelos (scripts/hidro/RESULTADOS_REGIONALIZACION_CAUDALES.md). El de área, lluvia y pendiente (M2) mejora al de área
sola, pero NO a la línea base más simple: un caudal específico constante (B0), con diferencia −0,044 [−0,199; +0,069].
La regla 3 del protocolo dice que se gradúa la línea base, no el modelo complejo. Este módulo es esa línea base:

    Q_T = q_T · A        (Q en m³/s, A en km², q_T = mediana de Q_T/A en las 257 estaciones)
    IC90 = [q_T·A·e^r5 ; q_T·A·e^r95]   con r = ln(Q_T / (q_T·A)) en las mismas estaciones

Q_T es el máximo anual horario ajustado con GEV en cada estación (frecuencia_crecientes_ideam.json, registros ≥ 30
años y representatividad ≤ 0,10); A es el área de la cuenca delineada (variante r1500, cuencas_estaciones.csv).
Las constantes se reconstruyen con scripts/hidro/caudal_especifico_b0.py.

Es un TAMIZAJE: ordena y da un orden de magnitud. Una de cada diez estimaciones se equivoca por un factor de 4 a 6;
el intervalo de 90 % va de unas 0,18 a unas 25 veces el valor central. No es un caudal de diseño: para dimensionar una
obra se necesita un estudio hidrológico (Res. 0330 de 2017, Art. 135, para el método racional en áreas < 80 ha).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import List, Literal

from pydantic import BaseModel, ConfigDict, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor.abstencion import advertencias as _advertencias  # noqa: E402

PeriodoRetorno = Literal[2, 5, 10, 25, 50]
Region = Literal["Andina", "Caribe", "Pacifica", "Orinoquia", "Amazonia"]

N_ESTACIONES = 257
AREA_MIN_KM2 = 5.053477966089574
AREA_MAX_KM2 = 18623.81215539128
ESTACIONES_POR_REGION = {"Andina": 152, "Caribe": 59, "Pacifica": 35, "Orinoquia": 11, "Amazonia": 0}

# T: (q_T [m³/s/km²], r5, r95, factor típico en validación ciega, cobertura del IC90 en validación ciega)
COEFICIENTES = {
    2: (0.24866964510759645, -1.6791292590296885, 3.524709267714221, 1.806268509364236, 0.8871595330739299),
    5: (0.3609625458640412, -1.725139482303476, 3.3222612363395894, 1.7882685101494826, 0.8871595330739299),
    10: (0.42671354221296415, -1.708662875347221, 3.2315111597245623, 1.8059585116335657, 0.8988326848249028),
    25: (0.5540509888790622, -1.6427045082317007, 3.046812274065747, 1.878656782110242, 0.8910505836575876),
    50: (0.6574730729465746, -1.716250329284178, 3.229668284846949, 1.9449964853157942, 0.9027237354085603),
}
REFERENCIA = ("StructAI #151 (validación ciega, 257 estaciones IDEAM) graduado por PROTOCOLO_GRADUACION.md; "
              "no es un método de la Res. 0330 de 2017")


class SolicitudCaudalRegional(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    area_km2: float = Field(ge=AREA_MIN_KM2, le=AREA_MAX_KM2,
                            description="Área de la cuenca en km². Rango de validez de las 257 cuencas calibradas: 5,05 a 18 624 km²")
    periodo_retorno_anios: PeriodoRetorno = 10
    region: Region = Field(description="Región natural de la cuenca (Andina, Caribe, Pacífica, Orinoquía, Amazonía)")


class CaudalRegional(BaseModel):
    model_config = ConfigDict(extra="forbid")

    caudal_m3s: float = Field(description="Valor central q_T·A (mediana)")
    ic90_inferior_m3s: float
    ic90_superior_m3s: float
    caudal_especifico_m3s_km2: float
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
    """La regla de abstención del registro de hipótesis impide dar el valor."""


def caudal_regional(sol: SolicitudCaudalRegional) -> CaudalRegional:
    contexto = {"tema": "caudal_especifico_regional", "region": sol.region}
    avisos = _advertencias(contexto)
    if ESTACIONES_POR_REGION[sol.region] == 0:
        raise AbstencionCaudal(avisos[0] if avisos else
                               f"No hay estaciones calibradas en la región {sol.region}: no doy un caudal de tamizaje.")
    q, r5, r95, factor, cobertura = COEFICIENTES[sol.periodo_retorno_anios]
    central = q * sol.area_km2
    if ESTACIONES_POR_REGION[sol.region] < 30:
        avisos.append(f"En la región {sol.region} solo hay {ESTACIONES_POR_REGION[sol.region]} estaciones en la calibración: "
                      "el error en esa región no se pudo medir por separado.")
    avisos.append("Tamizaje, no caudal de diseño: en validación ciega 1 de cada 10 estimaciones se equivoca por un factor de 4 a 6. "
                  "Para dimensionar una obra se requiere un estudio hidrológico.")
    return CaudalRegional(
        caudal_m3s=central,
        ic90_inferior_m3s=central * math.exp(r5),
        ic90_superior_m3s=central * math.exp(r95),
        caudal_especifico_m3s_km2=q,
        periodo_retorno_anios=sol.periodo_retorno_anios,
        factor_error_tipico_validacion=factor,
        cobertura_ic90_validacion=cobertura,
        estaciones_calibracion=N_ESTACIONES,
        estaciones_en_region=ESTACIONES_POR_REGION[sol.region],
        ecuacion=f"Q_{sol.periodo_retorno_anios} = {q:.4f} · A",
        referencia=REFERENCIA,
        supuestos=[
            "Caudal máximo anual horario ajustado con GEV (no el pico instantáneo: en cuencas pequeñas el pico real es mayor)",
            "Estacionariedad del registro",
            "Un solo caudal específico nacional: la región no cambia el valor central porque los efectos de región no mejoraron la validación (M3 frente a M2)",
            "Área de cuenca delineada con DEM de 90 m, sin verificar contra un valor oficial",
        ],
        advertencias=avisos,
    )
