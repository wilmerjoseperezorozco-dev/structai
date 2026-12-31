"""Salida tipada del edificio 3D por fuerza horizontal equivalente (#1202, oleada 1; regla de salida tipada).

`edificio_3d_fhe_contrato` devuelve `ResultadoMotor` con `valor` en dict. Aquí `valor` se declara campo por campo con
`extra="forbid"`: si el motor agrega o renombra una clave sin declararla, la respuesta falla y la prueba del router lo
detecta, en vez de perder el campo en silencio.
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


class FilaDeriva3D(_Valor):
    caso: str = Field(description="Ex+e, Ex-e, Ey+e o Ey-e: dirección de la fuerza y lado al que se corre la masa (±5 %)")
    piso: str
    deriva_m: float = Field(description="Deriva de piso evaluada con la regla de `regla`, incluida δpd")
    deriva_cm_m: float = Field(description="Deriva del centro de masa, sin P-Δ")
    deriva_relativa: float = Field(description="factor de fisuración × deriva / hpi")
    uso_limite: float = Field(description="deriva_relativa / límite de la Tabla A.6.4-1")
    regla: str
    Qi: float = Field(description="Índice de estabilidad A.6.2-2")
    deriva_p_delta_m: float
    factor_fuerzas_p_delta: Optional[float] = Field(description="1/(1−Qi) de A.6.2.3.2; null si Qi > 0,30")
    p_delta: Literal["no", "incluido", "inestable"]


class AmplificacionTorsional(_Valor):
    x: List[float] = Field(description="Ax por piso para la fuerza en X (A.3.6-2)")
    y: List[float]


class ValorFHE3D(_Valor):
    derivas: List[FilaDeriva3D]
    uso_max_limite: float
    cumple_deriva: Optional[bool] = Field(
        description="null si algún Qi > 0,30: la deriva queda NO VERIFICADA, también en un piso exento por A.6.4.1.5")
    estado_p_delta: Literal["no_requerido", "incluido", "inestable_no_verificado"]
    sin_limite_un_piso: bool
    un_piso: bool
    limite_deriva: float
    factor_fisuradas: float
    irregularidad_torsional: Literal["ninguna", "1aP", "1bP"]
    razon_torsional_max: float = Field(description="δmax/δprom con la torsión accidental sin amplificar (Ax = 1, Tabla A.3-6)")
    Ax: AmplificacionTorsional
    iteraciones_Ax: int
    Qi_max: float


class ResultadoFHE3D(ResultadoMotor):
    valor: ValorFHE3D


# ── Espectral (A.5.4) ──────────────────────────────────────────────────────────────────────────────────────────────

class XY(_Valor):
    x: float
    y: float


class PeriodoDireccion(_Valor):
    T_modelo_s: float = Field(description="Periodo del modo con mayor masa efectiva en la dirección")
    Ta_s: float = Field(description="Periodo aproximado A.4.2-3")
    CuTa_s: float
    T_usado_s: float = Field(description="mín(T del modelo, Cu·Ta), A.4.2.1")


class MasaPiso(_Valor):
    piso: str
    peso_sismico_kn: float
    carga_vertical_kn: float = Field(description="Muerta + viva: define Pi en P-Delta, no la masa")
    masa_mg: float
    inercia_rotacional_mg_m2: float = Field(description="Planta rectangular uniforme: m·(a² + b²)/12")


class ValorModal3D(_Valor):
    periodos_s: List[float]
    masa_participante: XY = Field(description="Fracción acumulada de la masa en cada dirección (A.5.4.2: ≥ 0,90)")
    periodo_por_direccion: List[PeriodoDireccion]
    peso_base_kn: float
    peso_total_kn: float
    masa_por_piso: List[MasaPiso]


class ResultadoModal3D(ResultadoMotor):
    valor: ValorModal3D


class FilaPisoEspectral(_Valor):
    piso: str
    deriva_cm_m: float
    deriva_punto_m: float
    cortante_kn: float
    Qi: float
    deriva_p_delta_m: float
    caso_Qi: str = Field(description="Variante torsional que gobierna Qi: centro, cm+x, cm-x, cm+y o cm-y")
    deriva_cm_caso_Qi_m: float
    cortante_caso_Qi_kn: float
    carga_vertical_acumulada_kn: float
    altura_entrepiso_m: float
    factor_fuerzas_p_delta: Optional[float]
    p_delta: Literal["no", "incluido", "inestable"]
    uso_limite_cm: float
    uso_limite_punto: float


class DireccionEspectral(_Valor):
    Vt_sin_ajuste_kn: float
    Vs_kn: float
    razon_Vt_Vs: float
    factor_ajuste: float = Field(description="máx(1; 0,80 o 0,90·Vs/Vt), A.5.4.5")
    pisos: List[FilaPisoEspectral]


class DireccionesEspectral(_Valor):
    x: DireccionEspectral
    y: DireccionEspectral


class ValorEspectral3D(_Valor):
    direcciones: DireccionesEspectral
    torsion_accidental: bool
    limite_deriva: float
    factor_fisuradas: float
    Qi_max: float
    regularidad: Literal["regular", "irregular"]
    uso_max_limite: float
    cumple_deriva: Optional[bool] = Field(description="null si algún Qi > 0,30: la deriva queda NO VERIFICADA")
    estado_p_delta: Literal["no_requerido", "incluido", "inestable_no_verificado"]
    sin_limite_un_piso: bool = Field(description="A.6.4.1.5: un piso con particiones que acomodan la deriva")
    coef_importancia_usado: float = Field(description="I del espectro de esta respuesta: 1,0 si se pidió solo para deriva (A.6.2.1.2)")
    regla_deriva: str


class ResultadoEspectral3D(ResultadoMotor):
    valor: ValorEspectral3D


class RespuestaEspectral3D(_Valor):
    modal: ResultadoModal3D
    espectral: ResultadoEspectral3D
    fhe_referencia: ResultadoFHE3D = Field(description="FHE con las Fs del periodo usado, para comparar (A.5.4.5)")
