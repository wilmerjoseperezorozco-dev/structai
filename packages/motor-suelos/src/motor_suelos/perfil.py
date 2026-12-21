"""Perfil 1D de σv, presión de poros u y σ′ bajo condición hidrostática (#1243 F1)."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


class Estrato(_Modelo):
    espesor_m: float = Field(gt=0)
    peso_especifico_natural_kn_m3: float = Field(gt=0)
    peso_especifico_saturado_kn_m3: float = Field(gt=0)
    fuente_datos: str = Field(min_length=3, max_length=240, description="Identificador del sondeo/ensayo o fuente del peso unitario")
    @model_validator(mode="after")
    def valida_pesos(self):
        if self.peso_especifico_saturado_kn_m3 < self.peso_especifico_natural_kn_m3:
            raise ValueError("En el mismo estrato y estructura de vacíos, γsat no puede ser menor que γ natural")
        return self


class PuntoEsfuerzo(_Modelo):
    profundidad_m: float = Field(ge=0)
    esfuerzo_total_kn_m2: float
    presion_poros_kn_m2: float
    esfuerzo_efectivo_kn_m2: float
    residuo_tension_kn_m2: float
    tolerancia_residuo_kn_m2: float


class SolicitudPerfil(_Modelo):
    estratos: tuple[Estrato, ...] = Field(min_length=1, max_length=100)
    puntos_profundidad_m: tuple[float, ...] = Field(min_length=1, max_length=500)
    profundidad_freatico_m: float = Field(ge=0)
    peso_especifico_agua_kn_m3: float = Field(gt=0)
    sobrecarga_superficie_kn_m2: float = Field(ge=0)
    @model_validator(mode="after")
    def valida_cobertura(self):
        if any(d < 0 for d in self.puntos_profundidad_m):
            raise ValueError("Las profundidades de evaluación deben ser no negativas")
        H = sum(x.espesor_m for x in self.estratos)
        if any(d > H for d in self.puntos_profundidad_m):
            raise ValueError("Hay una profundidad de evaluación fuera del perfil de estratos")
        if self.profundidad_freatico_m > H:
            raise ValueError("El nivel freático debe quedar dentro del perfil especificado")
        return self


class ResultadoPerfil(_Modelo):
    puntos: tuple[PuntoEsfuerzo, ...]
    convencion: str
    supuestos: tuple[str, ...]


def _integral_gamma(estratos: tuple[Estrato, ...], z: float, z_w: float) -> float:
    """Integra γ natural por encima y γsat por debajo de z_w, estrato a estrato."""
    total, z0 = 0.0, 0.0
    for e in estratos:
        z1 = z0 + e.espesor_m
        a, b = max(0.0, z0), min(z, z1)
        if b > a:
            sat_a = max(a, z_w)
            if sat_a > a:
                total += e.peso_especifico_natural_kn_m3 * (min(b, sat_a) - a)
            if b > sat_a:
                total += e.peso_especifico_saturado_kn_m3 * (b - sat_a)
        z0 = z1
        if z0 >= z:
            break
    return total


def resolver_perfil(s: SolicitudPerfil) -> ResultadoPerfil:
    puntos = []
    for z in s.puntos_profundidad_m:
        sigma = s.sobrecarga_superficie_kn_m2 + _integral_gamma(s.estratos, z, s.profundidad_freatico_m)
        u = s.peso_especifico_agua_kn_m3 * max(z - s.profundidad_freatico_m, 0.0)
        sigma_eff = sigma - u
        residual = sigma - u - sigma_eff
        tol = 1e-10 * max(abs(sigma), abs(u), abs(sigma_eff), 1.0)
        if abs(residual) > tol:
            raise ValueError(f"Abstención: residuo de σ′ {residual:g} kPa supera tolerancia {tol:g} kPa")
        puntos.append(PuntoEsfuerzo(profundidad_m=z, esfuerzo_total_kn_m2=sigma,
                                    presion_poros_kn_m2=u, esfuerzo_efectivo_kn_m2=sigma_eff,
                                    residuo_tension_kn_m2=residual, tolerancia_residuo_kn_m2=tol))
    return ResultadoPerfil(
        puntos=tuple(puntos), convencion="Compresión positiva; profundidad z positiva hacia abajo; presión manométrica.",
        supuestos=("Flujo nulo y distribución hidrostática; sin succión/capilaridad sobre el freático. Los γ se declaran por estrato.",),
    )

