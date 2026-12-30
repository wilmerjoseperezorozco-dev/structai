"""Motor-Geotecnia: esquemas de SALIDA totalmente tipados (#356).

Cada endpoint devuelve el contrato uniforme `ResultadoMotor`, pero su campo `valor` es `Any`: un cliente no sabe qué
trae sin leer el código. Aquí cada resultado es una subclase de `ResultadoMotor` con `valor` declarado campo por campo.

Los modelos de `valor` prohíben campos extra (`extra="forbid"`) y valores no finitos: si el motor agrega o renombra una
clave sin declararla aquí, la respuesta falla y la prueba lo detecta, en vez de perder el campo en silencio.
apps/api/tests/test_router_geotecnia_salida.py compara la salida cruda del motor con la respuesta tipada.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402


class _Valor(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class SaludGeotecnia(BaseModel):
    estado: str
    motor: str
    metodos: List[str]


# ── Asentamiento por consolidación primaria ────────────────────────────────

class EstratoAsentamiento(_Valor):
    delta_sigma_kpa: float
    asentamiento_mm: float
    t90_dias: float


class ValorAsentamiento(_Valor):
    asentamiento_total_mm: float
    limite_total_mm: float
    utilizacion: float
    cumple_asentamiento_total: Optional[bool] = Field(
        description="false si la primaria sola ya supera el límite; si no, null: faltan el inmediato y la secundaria")
    estratos: List[EstratoAsentamiento]


class ResultadoAsentamiento(ResultadoMotor):
    valor: ValorAsentamiento


# ── Capacidad portante (Vesić) ─────────────────────────────────────────────

class _FactoresPortante(_Valor):
    q_ult_kpa: float
    Nc: float
    Nq: float
    Ng: float
    sc: float
    sq: float
    sg: float
    dc: float
    dq: float
    sobrecarga_kpa: float
    gamma_efectivo_kn_m3: float


class ValorPortante(_FactoresPortante):
    q_adm_kpa: float
    q_aplicada_kpa: float
    utilizacion: float
    cumple: bool


class ResultadoPortante(ResultadoMotor):
    valor: ValorPortante


class ValorPortanteExcentrica(_FactoresPortante):
    Q_ult_kn: float
    B_ef_m: float
    L_ef_m: Optional[float] = Field(description="null en zapata corrida: entonces Q y el área son por metro")
    area_ef_m2: float = Field(description="m² (m²/m en zapata corrida)")
    presion_ef_kpa: float
    ic: float
    iq: float
    ig: float
    m: float
    sin_traccion: bool
    ancho_influencia_freatico_m: Optional[float] = None   # ancho con que se corrige γ' por el freático (#1096)
    Q_adm_kn: float
    V_kn: float
    utilizacion: float
    cumple: bool
    fs_minimo_tabla: float


class ResultadoPortanteExcentrica(ResultadoMotor):
    valor: ValorPortanteExcentrica


# ── Asentamiento total a 20 años ───────────────────────────────────────────

class EstratoAsentamientoTotal(_Valor):
    delta_sigma_kpa: float
    primario_ultimo_mm: float
    grado_20_anios: float
    primario_20_anios_mm: float
    tp95_dias: float
    secundario_20_anios_mm: float
    estado_secundaria: Literal["medida", "no_aplicable_declarada", "no_inicia_en_20_anios", "pendiente"]


class ValorAsentamientoTotal(_Valor):
    asentamiento_total_20_anios_mm: float
    total_con_primario_ultimo_mm: float = Field(
        description="Inmediato + primario último + secundario hasta 20 años. No es un asentamiento final: el secundario sigue (#1094)")
    inmediato_mm: float
    primario_20_anios_mm: float
    primario_ultimo_mm: float
    secundario_20_anios_mm: float
    limite_total_mm: float
    utilizacion: float
    cumple_asentamiento_total: Optional[bool] = Field(
        description="null = no evaluable: dentro del límite, pero con compresión secundaria pendiente en algún estrato")
    secundaria_pendiente: bool
    estratos: List[EstratoAsentamientoTotal]


class ResultadoAsentamientoTotal(ResultadoMotor):
    valor: ValorAsentamientoTotal


# ── Diferencial y giro ─────────────────────────────────────────────────────

class TramoDiferencial(_Valor):
    x_inicio_m: float
    x_fin_m: float
    luz_m: float
    diferencial_mm: float
    limite_mm: float
    distorsion: float = Field(description="|ΔS|/ℓ del vano, sin descontar la inclinación global (pendiente local)")
    utilizacion: float = Field(description="|ΔS|/ℓ entre el límite de la Tabla H.4.9-1")
    distorsion_angular: float = Field(description="|ΔS/ℓ − inclinación global|")
    utilizacion_giro: float = Field(description="|ΔS|/ℓ entre 1/250 (H.4.9.4)")
    criterio: Literal["pendiente_local", "distorsion_angular"] = Field(description="Cuál de las dos gobierna en el vano")
    utilizacion_envolvente: float = Field(description="La peor de las dos entre el límite adoptado")
    cumple: bool = Field(description="utilizacion_envolvente ≤ 1")


class VanoCritico(_Valor):
    indice: int = Field(description="Posición en `tramos`, desde 0")
    x_inicio_m: float
    x_fin_m: float
    criterio: Literal["pendiente_local", "distorsion_angular"]
    demanda: float
    utilizacion: float


class ValorDiferencial(_Valor):
    tramos: List[TramoDiferencial]
    utilizacion_diferencial_max: float
    cumple_diferencial: bool
    giro: float = Field(description="Mayor pendiente local |ΔS|/ℓ entre todos los vanos (#686)")
    limite_giro: float
    utilizacion_giro: float
    cumple_giro: bool
    inclinacion_global: float = Field(description="Inclinación de cuerpo rígido con signo; diagnóstico, no se verifica sola")
    limite_adoptado: float = Field(description="El más estricto entre la Tabla H.4.9-1 y 1/250")
    norma_limite_adoptado: Literal["Tabla H.4.9-1", "H.4.9.4"]
    utilizacion_envolvente: float
    vano_critico: VanoCritico
    cumple: bool = Field(description="Todos los vanos cumplen el límite adoptado")
    asentamiento_maximo_mm: float


class ResultadoDiferencial(ResultadoMotor):
    valor: ValorDiferencial


# ── Consolidación multicapa ────────────────────────────────────────────────

class ValorMulticapa(_Valor):
    """Series alineadas con `tiempos_dias` (mismo largo)."""
    tiempos_dias: List[float]
    asentamiento_m: List[float]
    grado: List[float]
    asentamiento_final_m: float
    asentamiento_mm: List[float]
    asentamiento_final_mm: float
    celdas_totales: int = Field(description="Capas × celdas por capa de la malla resuelta (#757)")
    diferencia_grado_malla_mitad: Optional[float] = Field(
        description="Máx |U(n) − U(n/2)| entre la malla pedida y la de la mitad de celdas por capa: estimación medida "
                    "del error espacial; None con menos de 8 celdas por capa (#757)")


class ResultadoMulticapa(ResultadoMotor):
    valor: ValorMulticapa


# ── Monte Carlo ────────────────────────────────────────────────────────────

class ValorMonteCarlo(_Valor):
    media_mm: float
    desv_mm: float
    p5_mm: float
    p50_mm: float
    p95_mm: float
    limite_mm: float
    n: int
    semilla: int
    prob_exceder_limite: float
    limite_total_mm: float
    cumple_p95: Optional[bool] = Field(
        description="false si el primario solo ya supera el límite; null si no, porque faltan el inmediato y la secundaria (#730)")
    rho_latente: float
    correlacion_pearson_inducida: Optional[float]
    correlacion_pearson_muestral: Optional[float]
    fraccion_cr_recortado: float = Field(description="Parte de las muestras con Cc < Cr, donde Cr se recortó a Cc (#136)")


class ResultadoMonteCarlo(ResultadoMotor):
    valor: ValorMonteCarlo
