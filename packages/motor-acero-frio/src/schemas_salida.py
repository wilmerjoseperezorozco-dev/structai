"""Motor de acero formado en frío: esquemas de SALIDA totalmente tipados (#356).

Cada endpoint de /acero-frio/perfil-c devuelve el contrato uniforme `ResultadoMotor`, cuyo `valor` es `Any`. Aquí cada
resultado es una subclase con `valor` declarado campo por campo, como en motor-geotecnia.

Los modelos de `valor` prohíben campos extra y valores no finitos: si el motor agrega o renombra una clave sin
declararla aquí, la respuesta falla y la prueba lo detecta, en vez de perder el campo en silencio.

Claves que dependen del caso (el router usa `response_model_exclude_unset=True`, así que una clave ausente en el motor
sigue ausente en la respuesta, no aparece como null):
- sin pestaña (D = 0): no hay relaciones de pestaña, la aleta comprimida trae solo `b` y no hay estado distorsional;
- aleta comprimida arriostrada: no hay pandeo lateral-torsional;
- flexocompresión: F.4.3.5-6 si P̄/φcPn ≤ 0,15; si no, F.4.3.5-4 y F.4.3.5-5;
- arrugamiento: la flexión y la interacción F.4.3.3-61 solo si se declara Mu.

Los campos `gobierna`, `rango`, `modo` y `fibra_que_fluye` se dejan como texto con sus valores posibles en la
descripción: un literal mal enumerado devolvería 500 en un caso que la prueba no cubra.

apps/api/tests/test_router_acero_frio_salida.py compara la salida cruda del motor con la respuesta tipada.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402


class _Valor(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, populate_by_name=True)


class SaludAceroFrio(BaseModel):
    estado: str
    motor: str
    estados_limite: List[str]


# ── Propiedades ────────────────────────────────────────────────────────────

class RelacionesPerfil(_Valor):
    h_t_alma: float
    w_t_aleta: float
    d_t_pestana: Optional[float] = Field(None, description="Solo en C con pestaña")
    D_w: Optional[float] = Field(None, description="Solo en C con pestaña")


class ValorPropiedades(_Valor):
    A_mm2: float
    Ix_mm4: float
    Iy_mm4: float
    rx_mm: float
    ry_mm: float
    xc_mm: float
    xo_mm: float
    ro_mm: float
    J_mm4: float
    Cw_mm6: float
    relaciones: RelacionesPerfil


class ResultadoPropiedades(ResultadoMotor):
    valor: ValorPropiedades


# ── Flexión ────────────────────────────────────────────────────────────────

class AnchoAlma(_Valor):
    b1: float
    b2: float
    comprimida: float
    totalmente_efectiva: bool


class AletaConPestana(_Valor):
    b1: float
    b2: float
    R1: float
    k: float
    Is: float
    Ia: float


class AletaSinPestana(_Valor):
    b: float


class PestanaComprimida(_Valor):
    ds_prima: float
    ds: float


class AnchosEfectivos(_Valor):
    alma: AnchoAlma
    aleta_comprimida: Union[AletaConPestana, AletaSinPestana]
    pestana_comprimida: Optional[PestanaComprimida] = Field(None, description="Solo en C con pestaña")


class EstadoSeccion(_Valor):
    phi_Mn_kNm: float
    Mn_kNm: float
    phi_b: float
    Se_mm3: float
    Se_sobre_Sx: float
    y_eje_neutro_mm: float
    fibra_que_fluye: str = Field(description="compresion | tension")
    anchos_efectivos: AnchosEfectivos


class EstadoLateralTorsional(_Valor):
    phi_Mn_kNm: float
    Mn_kNm: float
    Fe_MPa: float
    Fc_MPa: float
    Sc_mm3: float
    rango: str = Field(description="sin_ltb | inelastico | elastico")
    Cb: float


class RigidecesDistorsionalFlexion(_Valor):
    kphi_fe: float
    kphi_we: float
    kphi: float
    Kphi_fg: float
    Kphi_wg: float
    xi_web: float


class EstadoDistorsionalFlexion(_Valor):
    phi_Mn_kNm: float
    Mn_kNm: float
    Fd_MPa: float
    Lcr_mm: float
    L_mm: float
    beta: float
    lambda_d: float
    rigideces: RigidecesDistorsionalFlexion


class EstadosFlexion(_Valor):
    seccion: EstadoSeccion
    lateral_torsional: Optional[EstadoLateralTorsional] = Field(
        None, description="Ausente si la aleta comprimida está arriostrada de forma continua")
    distorsional: Optional[EstadoDistorsionalFlexion] = Field(None, description="Solo en C con pestaña")


class ValorFlexion(_Valor):
    phi_Mn_kNm: float
    Mn_kNm: float
    phi_b: float
    gobierna: str = Field(description="seccion | lateral_torsional | distorsional")
    Sx_bruto_mm3: float
    estados_limite: EstadosFlexion


class ResultadoFlexion(ResultadoMotor):
    valor: ValorFlexion


# ── Viga (flexión + cortante) ──────────────────────────────────────────────

class RazonesViga(_Valor):
    flexion: float
    cortante: float
    interaccion: float


class ValorViga(_Valor):
    cumple: bool
    razones: RazonesViga
    gobierna: str = Field(description="flexion | cortante | interaccion")
    phi_Mn_kNm: float
    flexion_gobierna: str
    phi_Vn_kN: float


class ResultadoViga(ResultadoMotor):
    valor: ValorViga


# ── Compresión ─────────────────────────────────────────────────────────────

class EstadoGlobalLocal(_Valor):
    phi_Pn_kN: float
    Pn_kN: float
    phi_c: float
    Fn_MPa: float
    Fe_MPa: float
    lambda_c: float
    modo: str = Field(description="flexion_eje_debil | flexo_torsional")
    Ae_mm2: float
    sigma_ey_MPa: float
    sigma_ex_MPa: float
    sigma_t_MPa: float


class RigidecesDistorsionalCompresion(_Valor):
    kphi_fe: float
    kphi_we: float
    kphi: float
    Kphi_fg: float
    Kphi_wg: float


class EstadoDistorsionalCompresion(_Valor):
    phi_Pn_kN: float
    Pn_kN: float
    Fd_MPa: float
    Lcr_mm: float
    L_mm: float
    beta: float
    lambda_d: float
    rigideces: RigidecesDistorsionalCompresion


class EstadosCompresion(_Valor):
    global_y_local: EstadoGlobalLocal
    distorsional: Optional[EstadoDistorsionalCompresion] = Field(None, description="Solo en C con pestaña")


class ValorCompresion(_Valor):
    phi_Pn_kN: float
    Pn_kN: float
    phi_c: float
    gobierna: str = Field(description="global_y_local | distorsional")
    A_mm2: float
    estados_limite: EstadosCompresion


class ResultadoCompresion(ResultadoMotor):
    valor: ValorCompresion


# ── Tensión ────────────────────────────────────────────────────────────────

class ValorTension(_Valor):
    phi_Tn_kN: float
    Tn_fluencia_kN: float
    Tn_rotura_kN: float
    gobierna: str


class ResultadoTension(ResultadoMotor):
    valor: ValorTension


# ── Flexocompresión y flexotensión ─────────────────────────────────────────

class EcuacionesFlexocompresion(_Valor):
    ec_4: Optional[float] = Field(None, alias="F.4.3.5-4", description="Si P̄/φcPn > 0,15")
    ec_5: Optional[float] = Field(None, alias="F.4.3.5-5", description="Si P̄/φcPn > 0,15")
    ec_6: Optional[float] = Field(None, alias="F.4.3.5-6", description="Si P̄/φcPn ≤ 0,15")


class RazonesFlexocompresion(_Valor):
    axial: float
    flexion: float


class ValorFlexocompresion(_Valor):
    cumple: bool
    razon: float
    gobierna: str = Field(description="F.4.3.5-4 | F.4.3.5-5 | F.4.3.5-6 | individual_axial | individual_flexion")
    ecuaciones: EcuacionesFlexocompresion
    razones_individuales: RazonesFlexocompresion
    phi_Pn_kN: float
    phi_Pno_kN: float
    phi_Mnx_kNm: float
    PEX_kN: float
    alfa_x: float
    compresion_gobierna: str
    flexion_gobierna: str


class ResultadoFlexocompresion(ResultadoMotor):
    valor: ValorFlexocompresion


class EcuacionesFlexotension(_Valor):
    ec_1: float = Field(alias="F.4.3.5-1")
    ec_2: float = Field(alias="F.4.3.5-2")


class ValorFlexotension(_Valor):
    cumple: bool
    razon: float
    ecuaciones: EcuacionesFlexotension
    razon_tension_F_4_3_2: float
    gobierna: str = Field(description="F.4.3.5-1 | F.4.3.5-2 | tension_F.4.3.2")
    phi_Mnx_kNm: float
    phi_Mnxt_kNm: float
    flexion_gobierna: str


class ResultadoFlexotension(ResultadoMotor):
    valor: ValorFlexotension


# ── Arrugamiento del alma ──────────────────────────────────────────────────

class RelacionesArrugamiento(_Valor):
    h_t: float
    N_t: float
    N_h: float
    R_t: float


class RazonesArrugamiento(_Valor):
    arrugamiento: float
    flexion_seccion: Optional[float] = Field(None, description="Solo si se declara Mu")
    interaccion: Optional[float] = Field(None, alias="interaccion_F.4.3.3-61", description="Solo si se declara Mu")


class ValorArrugamiento(_Valor):
    phi_Pn_kN: float
    Pn_kN: float
    phi_w: float
    alfa_voladizo: float = Field(description="Pnc/Pn: F.4.3.3-58 limitado por la resistencia a carga interior (F.4.3.3.4.1); 1 si no aplica el voladizo")
    relaciones: RelacionesArrugamiento
    fila_tabla: str = Field(description="Fila citada de la Tabla F.4.3.3-2")
    razones: RazonesArrugamiento
    gobierna: str
    cumple: bool


class ResultadoArrugamiento(ResultadoMotor):
    valor: ValorArrugamiento
