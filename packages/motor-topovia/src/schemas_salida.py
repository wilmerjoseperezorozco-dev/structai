"""Motor TopoVía: esquemas de SALIDA totalmente tipados (#356).

Cada endpoint devuelve varios resultados con nombre (`dict[str, ResultadoMotor]`). Aquí se tipa el sobre (qué
resultados trae cada endpoint) y el `valor` de cada uno, campo por campo. Los modelos prohíben claves extra y valores
no finitos: si el motor agrega o renombra una clave sin declararla aquí, la respuesta falla y la prueba lo detecta.

apps/api/tests/test_router_topovia_salida.py compara la salida cruda del motor con la respuesta tipada.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402


class _Valor(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class SaludTopovia(BaseModel):
    estado: str
    motor: str
    metodos: List[str]
    no_expuesto: List[str]


# ── Poligonal cerrada ──────────────────────────────────────────────────────

class ValorCierreAngular(_Valor):
    suma_observada_deg: float
    suma_teorica_deg: float
    error_seg: float
    tolerancia_seg: float
    cumple: bool


class ValorCierreLineal(_Valor):
    error_norte_m: float
    error_este_m: float
    error_lineal_m: float
    perimetro_m: float
    precision_1_en: Optional[float] = Field(description="null si el error lineal es menor que 0,1 mm: precisión "
                                                        "no significativa (#441)")
    precision_requerida_1_en: float
    cumple: bool


class PuntoCompensado(_Valor):
    id: str
    norte_m: float
    este_m: float


class ResultadoCierreAngular(ResultadoMotor):
    valor: ValorCierreAngular


class ResultadoCierreLineal(ResultadoMotor):
    valor: ValorCierreLineal


class ResultadoCoordenadas(ResultadoMotor):
    valor: List[PuntoCompensado]


class SalidaPoligonal(_Valor):
    cierre_angular: ResultadoCierreAngular
    cierre_lineal: ResultadoCierreLineal
    coordenadas_compensadas: Optional[ResultadoCoordenadas] = Field(None, description="Solo si el cierre angular y el lineal cumplen (#704)")
    coordenadas_preliminares: Optional[ResultadoCoordenadas] = Field(
        None, description="Si algún cierre no cumple: sirven para buscar el error, no para replantear")


# ── Volúmenes y diagrama de masas ──────────────────────────────────────────

class TramoVolumen(_Valor):
    abscisa_inicio_m: float
    abscisa_fin_m: float
    area_corte_1_m2: float
    area_corte_2_m2: float
    area_relleno_1_m2: float
    area_relleno_2_m2: float
    corte_m3: float
    relleno_m3: float


class ValorVolumenes(_Valor):
    corte_m3: float
    relleno_m3: float
    tramos: List[TramoVolumen]


class PuntoMasas(_Valor):
    abscisa_m: float
    ordenada_m3: float


class ResultadoVolumenes(ResultadoMotor):
    valor: ValorVolumenes


class ResultadoDiagramaMasas(ResultadoMotor):
    valor: List[PuntoMasas]


class SalidaVolumenes(_Valor):
    volumenes: ResultadoVolumenes
    diagrama_masas: ResultadoDiagramaMasas


# ── Curva circular simple ──────────────────────────────────────────────────

class ValorElementosCurva(_Valor):
    tangente_m: float
    longitud_curva_m: float
    externa_m: float
    ordenada_media_m: float
    cuerda_larga_m: float
    pc_abscisa_m: float
    pt_abscisa_m: float


class PuntoReplanteo(_Valor):
    abscisa_m: float
    deflexion_acumulada_deg: float
    cuerda_desde_pc_m: float


class ResultadoElementosCurva(ResultadoMotor):
    valor: ValorElementosCurva


class ResultadoReplanteo(ResultadoMotor):
    valor: List[PuntoReplanteo]


class SalidaCurva(_Valor):
    elementos: ResultadoElementosCurva
    replanteo: ResultadoReplanteo
