"""Relaciones de fase de suelo con comprobación algebraica de saturación y unidades SI."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

G_ESTANDAR = 9.80665  # m/s², gravedad estándar convencional


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


class EntradaFases(_Modelo):
    gravedad_especifica_solidos: float = Field(gt=0, description="Gs adimensional")
    indice_vacios: float = Field(ge=0, description="e = Vv/Vs, adimensional")
    contenido_agua: float = Field(ge=0, description="w = Mw/Ms, adimensional (0.10 = 10 %) ")
    peso_especifico_agua_kn_m3: float = Field(gt=0)
    fuente_datos: str = Field(min_length=3, max_length=240, description="Ensayo o fuente trazable de Gs, e, w y γw")
    @model_validator(mode="after")
    def valida_estado(self):
        if self.indice_vacios == 0 and self.contenido_agua > 0:
            raise ValueError("e=0 implica volumen de vacíos nulo y no admite w>0")
        if self.indice_vacios > 0 and self.contenido_agua * self.gravedad_especifica_solidos > self.indice_vacios + 1e-12:
            raise ValueError("El estado requiere S>1: w·Gs no puede superar e")
        return self


class ResultadoFases(_Modelo):
    porosidad: float
    saturacion: float
    peso_especifico_seco_kn_m3: float
    peso_especifico_natural_kn_m3: float
    peso_especifico_saturado_kn_m3: float
    peso_especifico_sumergido_kn_m3: float
    residuo_saturacion: float
    tolerancia_residuo_saturacion: float
    ecuaciones: tuple[str, ...]
    supuestos: tuple[str, ...]


def resolver_fases(s: EntradaFases) -> ResultadoFases:
    Gs, e, w, gamma_w = s.gravedad_especifica_solidos, s.indice_vacios, s.contenido_agua, s.peso_especifico_agua_kn_m3
    n = e / (1.0 + e)
    S = w * Gs / e if e > 0 else 0.0
    gamma_d = Gs * gamma_w / (1.0 + e)
    gamma = gamma_d * (1.0 + w)
    gamma_sat = (Gs + e) * gamma_w / (1.0 + e)
    gamma_sub = gamma_sat - gamma_w
    resid = S * e - w * Gs
    tolerancia = 1e-10 * max(abs(S * e), abs(w * Gs), 1.0)
    if abs(resid) > tolerancia:
        raise ValueError(f"Abstención: residuo de saturación {resid:g} supera tolerancia {tolerancia:g}")
    return ResultadoFases(
        porosidad=n, saturacion=S, peso_especifico_seco_kn_m3=gamma_d,
        peso_especifico_natural_kn_m3=gamma, peso_especifico_saturado_kn_m3=gamma_sat,
        peso_especifico_sumergido_kn_m3=gamma_sub, residuo_saturacion=resid,
        tolerancia_residuo_saturacion=tolerancia,
        ecuaciones=("n=e/(1+e)", "S=w·Gs/e", "γd=Gs·γw/(1+e)", "γ=γd(1+w)", "γsat=(Gs+e)γw/(1+e)", "γ′=γsat−γw"),
        supuestos=("Tres fases, sin aire ocluido adicional; w y e adimensionales; γw provisto explícitamente.",),
    )

