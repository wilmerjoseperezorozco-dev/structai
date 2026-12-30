"""Relaciones de fase de suelo (#1243 F1) con verificación por un modelo de fases explícito y unidades SI.

Verificación independiente (#1245): además de las fórmulas cerradas, se arma el diagrama de fases con Vs = 1 m³
(Vv = e, Ws = Gs·γw, Ww = w·Ws, Vw = Ww/γw) y de sus volúmenes y pesos se recalculan w, e, S, n y los pesos unitarios.
Si algún residuo supera la tolerancia, el motor se abstiene.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

G_ESTANDAR = 9.80665  # m/s², gravedad estándar convencional
TOL_REL = 1e-9


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


class EntradaFases(_Modelo):
    gravedad_especifica_solidos: float = Field(ge=1.0, le=4.0, description="Gs adimensional (minerales: 2,6–2,8)")
    indice_vacios: float = Field(ge=0, le=15.0, description="e = Vv/Vs, adimensional (turbas hasta ≈ 15)")
    contenido_agua: float = Field(ge=0, le=15.0, description="w = Mw/Ms, adimensional (0,10 = 10 %)")
    peso_especifico_agua_kn_m3: float = Field(ge=9.7, le=10.2)
    fuente_datos: str = Field(min_length=3, max_length=240, description="Ensayo o fuente trazable de Gs, e, w y γw")

    @model_validator(mode="after")
    def valida_estado(self):
        if self.indice_vacios == 0 and self.contenido_agua > 0:
            raise ValueError("e=0 implica volumen de vacíos nulo y no admite w>0")
        if self.indice_vacios > 0 and self.contenido_agua * self.gravedad_especifica_solidos > self.indice_vacios * (1 + 1e-9):
            raise ValueError("El estado requiere S>1: w·Gs no puede superar e")
        return self


class DiagramaFases(_Modelo):
    """Modelo de fases explícito con Vs = 1 m³ (camino independiente)."""
    volumen_solidos_m3: float
    volumen_vacios_m3: float
    volumen_agua_m3: float
    peso_solidos_kn: float
    peso_agua_kn: float


class ResultadoFases(_Modelo):
    porosidad: float
    saturacion: float
    peso_especifico_seco_kn_m3: float
    peso_especifico_natural_kn_m3: float
    peso_especifico_saturado_kn_m3: float
    peso_especifico_sumergido_kn_m3: float
    diagrama: DiagramaFases
    residuo_maximo: float = Field(description="Mayor diferencia entre fórmulas cerradas y el diagrama de fases")
    tolerancia_residuo: float
    ecuaciones: tuple[str, ...]
    verificacion: str
    supuestos: tuple[str, ...]


def resolver_fases(s: EntradaFases) -> ResultadoFases:
    Gs, e, w, gw = s.gravedad_especifica_solidos, s.indice_vacios, s.contenido_agua, s.peso_especifico_agua_kn_m3
    if e == 0:
        raise ValueError("Abstención: con e = 0 no hay vacíos y la saturación no está definida (0/0)")
    n = e / (1.0 + e)
    S = w * Gs / e
    gamma_d = Gs * gw / (1.0 + e)
    gamma = gamma_d * (1.0 + w)
    gamma_sat = (Gs + e) * gw / (1.0 + e)
    gamma_sub = gamma_sat - gw
    # Camino independiente: diagrama de fases con Vs = 1.
    Vs, Vv = 1.0, e
    Ws = Gs * gw * Vs
    Ww = w * Ws
    Vw = Ww / gw
    V = Vs + Vv
    otro = {
        "w": (w, Ww / Ws),
        "e": (e, Vv / Vs),
        "n": (n, Vv / V),
        "S": (S, Vw / Vv),
        "γd": (gamma_d, Ws / V),
        "γ": (gamma, (Ws + Ww) / V),
        "γsat": (gamma_sat, (Ws + Vv * gw) / V),
        "γ′": (gamma_sub, (Ws + Vv * gw) / V - gw),
    }
    residuo = max(abs(a - b) for a, b in otro.values())
    tol = TOL_REL * max(max(abs(a) for a, _ in otro.values()), 1.0)
    if residuo > tol:
        malos = [k for k, (a, b) in otro.items() if abs(a - b) > tol]
        raise ValueError(f"Abstención: las fórmulas no cierran con el diagrama de fases en {malos} (residuo {residuo:g})")
    return ResultadoFases(
        porosidad=n, saturacion=S, peso_especifico_seco_kn_m3=gamma_d, peso_especifico_natural_kn_m3=gamma,
        peso_especifico_saturado_kn_m3=gamma_sat, peso_especifico_sumergido_kn_m3=gamma_sub,
        diagrama=DiagramaFases(volumen_solidos_m3=Vs, volumen_vacios_m3=Vv, volumen_agua_m3=Vw, peso_solidos_kn=Ws,
                               peso_agua_kn=Ww),
        residuo_maximo=residuo, tolerancia_residuo=tol,
        ecuaciones=("n=e/(1+e)", "S=w·Gs/e", "γd=Gs·γw/(1+e)", "γ=γd(1+w)", "γsat=(Gs+e)γw/(1+e)", "γ′=γsat−γw"),
        verificacion="Diagrama de fases con Vs = 1 m³: w = Ww/Ws, e = Vv/Vs, n = Vv/V, S = Vw/Vv y pesos unitarios "
                     "como peso sobre volumen total, comparados con las fórmulas cerradas.",
        supuestos=("Tres fases, sin aire ocluido adicional; w y e adimensionales; γw provisto explícitamente.",),
    )
