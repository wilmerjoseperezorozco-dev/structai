"""Entradas y salidas tipadas de motor-dinamica F1 (#1241). Unidades SI: kg, N/m, N, m, s, rad/s."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

MASA_MAX = 1e9          # kg (un edificio alto ronda 1e7–1e8 kg)
RIGIDEZ_MAX = 1e13      # N/m
XI_MAX = 10.0           # razón de amortiguamiento (sobreamortiguado fuerte)
FUERZA_MAX = 1e10       # N
DESPL_MAX = 1e3         # m
VELOC_MAX = 1e4         # m/s
CICLOS_MAX = 200.0      # duración máxima en periodos naturales (limita la integración de verificación)
PUNTOS_MAX = 4001


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Sistema1GDL(_M):
    masa_kg: float = Field(gt=0, le=MASA_MAX)
    rigidez_n_m: float = Field(gt=0, le=RIGIDEZ_MAX)
    razon_amortiguamiento: float = Field(ge=0, le=XI_MAX, description="ξ = c/c_cr, declarada (sin valor por defecto)")


class PropiedadesSistema(_M):
    frecuencia_natural_rad_s: float
    frecuencia_natural_hz: float
    periodo_natural_s: float
    amortiguamiento_n_s_m: float
    amortiguamiento_critico_n_s_m: float
    regimen: Literal["sin_amortiguamiento", "subamortiguado", "critico", "sobreamortiguado"]
    frecuencia_amortiguada_rad_s: Optional[float] = Field(description="Solo si ξ < 1")
    periodo_amortiguado_s: Optional[float]


class PuntoHistoria(_M):
    t_s: float
    u_m: float


class Verificacion(_M):
    metodo: str
    residuo_max: float
    tolerancia: float
    pasos_integracion: int


# ───────── vibración libre ─────────
class SolicitudVibracionLibre(_M):
    sistema: Sistema1GDL
    desplazamiento_inicial_m: float = Field(ge=-DESPL_MAX, le=DESPL_MAX)
    velocidad_inicial_m_s: float = Field(ge=-VELOC_MAX, le=VELOC_MAX)
    duracion_s: float = Field(gt=0)
    puntos: int = Field(ge=2, le=PUNTOS_MAX)


class ValorVibracionLibre(_M):
    propiedades: PropiedadesSistema
    decremento_logaritmico: Optional[float] = Field(description="δ = 2πξ/√(1−ξ²), solo si 0 < ξ < 1")
    decremento_logaritmico_integrado: Optional[float] = Field(description="ln(u(t)/u(t+Td)) con la integración numérica")
    historia: List[PuntoHistoria]
    desplazamiento_max_abs_m: float
    verificacion: Verificacion
    pasos: List[str]


class ResultadoVibracionLibre(ResultadoMotor):
    valor: ValorVibracionLibre


# ───────── carga armónica ─────────
class SolicitudArmonica(_M):
    sistema: Sistema1GDL
    excitacion: Literal["fuerza", "desbalance"]
    frecuencia_excitacion_rad_s: float = Field(gt=0, le=1e5)
    amplitud_fuerza_n: Optional[float] = Field(default=None, gt=0, le=FUERZA_MAX, description="p0 si excitacion = fuerza")
    masa_excentrica_kg: Optional[float] = Field(default=None, gt=0, le=MASA_MAX, description="me si excitacion = desbalance")
    excentricidad_m: Optional[float] = Field(default=None, gt=0, le=100.0)

    @model_validator(mode="after")
    def _datos(self):
        if self.excitacion == "fuerza":
            if self.amplitud_fuerza_n is None or self.masa_excentrica_kg is not None or self.excentricidad_m is not None:
                raise ValueError("excitacion = fuerza exige amplitud_fuerza_n y no admite masa_excentrica_kg ni excentricidad_m")
        else:
            if self.amplitud_fuerza_n is not None or self.masa_excentrica_kg is None or self.excentricidad_m is None:
                raise ValueError("excitacion = desbalance exige masa_excentrica_kg y excentricidad_m, sin amplitud_fuerza_n")
            if self.masa_excentrica_kg >= self.sistema.masa_kg:
                raise ValueError("La masa excéntrica debe ser menor que la masa total del sistema")
        s = self.sistema
        r = self.frecuencia_excitacion_rad_s / (s.rigidez_n_m / s.masa_kg) ** 0.5
        if s.razon_amortiguamiento == 0 and abs(r - 1) < 1e-6:
            raise ValueError("Abstención (resonancia sin amortiguamiento): con ξ = 0 y ω = ωn la amplitud estacionaria "
                             "no está acotada; declare el amortiguamiento del sistema")
        return self


class ValorArmonica(_M):
    propiedades: PropiedadesSistema
    razon_frecuencias: float = Field(description="r = ω/ωn")
    amplitud_fuerza_n: float = Field(description="p0; con desbalance, me·e·ω²")
    desplazamiento_estatico_m: float = Field(description="u_st = p0/k")
    factor_amplificacion_desplazamiento: float = Field(description="Rd = 1/√((1−r²)² + (2ξr)²)")
    factor_amplificacion_velocidad: float = Field(description="Rv = r·Rd")
    factor_amplificacion_aceleracion: float = Field(description="Ra = r²·Rd")
    angulo_fase_rad: float
    angulo_fase_grados: float
    amplitud_estacionaria_m: float
    transmisibilidad: float = Field(description="TR = Rd·√(1 + (2ξr)²)")
    fuerza_transmitida_max_n: float
    frecuencia_resonancia_rad_s: Optional[float] = Field(description="ωn√(1−2ξ²), máximo de Rd; solo si ξ < 1/√2")
    verificacion: Verificacion
    pasos: List[str]


class ResultadoArmonica(ResultadoMotor):
    valor: ValorArmonica


# ───────── cargas generales ─────────
class PuntoCarga(_M):
    t_s: float = Field(ge=0)
    p_n: float = Field(ge=-FUERZA_MAX, le=FUERZA_MAX)


class SolicitudCargaGeneral(_M):
    sistema: Sistema1GDL
    tipo: Literal["impulso", "escalon", "rampa_escalon", "pulso_rectangular", "tabulada"]
    duracion_s: float = Field(gt=0)
    puntos: int = Field(ge=2, le=PUNTOS_MAX)
    impulso_n_s: Optional[float] = Field(default=None, ge=-FUERZA_MAX, le=FUERZA_MAX)
    amplitud_n: Optional[float] = Field(default=None, ge=-FUERZA_MAX, le=FUERZA_MAX,
                                        description="p0 de escalón, rampa_escalon o pulso_rectangular")
    tiempo_subida_s: Optional[float] = Field(default=None, gt=0, description="rampa_escalon")
    duracion_pulso_s: Optional[float] = Field(default=None, gt=0, description="pulso_rectangular")
    carga_tabulada: Optional[List[PuntoCarga]] = Field(default=None, min_length=2, max_length=2000,
                                                       description="Lineal entre puntos y nula fuera de ellos")

    @model_validator(mode="after")
    def _datos(self):
        if self.sistema.razon_amortiguamiento >= 1:
            raise ValueError("Abstención (amortiguamiento ≥ 1): la respuesta a cargas generales se calcula con las "
                             "fórmulas del sistema subamortiguado (ξ < 1)")
        req = {"impulso": ("impulso_n_s",), "escalon": ("amplitud_n",), "rampa_escalon": ("amplitud_n", "tiempo_subida_s"),
               "pulso_rectangular": ("amplitud_n", "duracion_pulso_s"), "tabulada": ("carga_tabulada",)}[self.tipo]
        otros = {"impulso_n_s", "amplitud_n", "tiempo_subida_s", "duracion_pulso_s", "carga_tabulada"} - set(req)
        faltan = [c for c in req if getattr(self, c) is None]
        sobran = [c for c in otros if getattr(self, c) is not None]
        if faltan or sobran:
            raise ValueError(f"tipo = {self.tipo} exige {', '.join(req)}" + (f" y no admite {', '.join(sobran)}" if sobran else ""))
        if self.carga_tabulada is not None:
            ts = [p.t_s for p in self.carga_tabulada]
            if any(b <= a for a, b in zip(ts, ts[1:])):
                raise ValueError("Los tiempos de la carga tabulada deben ser estrictamente crecientes")
        return self


class ValorCargaGeneral(_M):
    propiedades: PropiedadesSistema
    desplazamiento_estatico_ref_m: Optional[float] = Field(description="max|p|/k; no aplica al impulso")
    historia: List[PuntoHistoria]
    desplazamiento_max_abs_m: float
    tiempo_desplazamiento_max_s: float
    factor_respuesta_dinamica: Optional[float] = Field(description="Rd = max|u| / u_st,ref, con el máximo de toda la respuesta en la duración pedida")
    verificacion: Verificacion
    pasos: List[str]


class ResultadoCargaGeneral(ResultadoMotor):
    valor: ValorCargaGeneral
