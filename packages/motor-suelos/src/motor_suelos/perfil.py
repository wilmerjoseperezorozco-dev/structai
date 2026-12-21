"""Perfil 1D de σv, presión de poros u y σ′ bajo condición hidrostática (#1243 F1).

Verificación independiente (#1245):
- σ′ se calcula también por otro camino, con pesos unitarios efectivos: γ sobre el freático y γ′ = γsat − γw bajo él
  (sin pasar por u), y se exige σv − u = σ′ en cada cota;
- σv en la base del perfil se compara con q₀ + Σ γᵢhᵢ sumado tramo a tramo (tramos cortados en el freático).
Si algún residuo supera la tolerancia, el motor se abstiene.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


TOL_REL = 1e-9


class Estrato(_Modelo):
    espesor_m: float = Field(gt=0, le=200.0)
    peso_especifico_natural_kn_m3: float = Field(ge=5.0, le=30.0, description="Turbas ≈ 10; rocas ≈ 27")
    peso_especifico_saturado_kn_m3: float = Field(ge=9.7, le=30.0)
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
    esfuerzo_efectivo_independiente_kn_m2: float = Field(description="q₀ + Σ γ·h sobre el freático + Σ γ′·h bajo él")
    residuo_tension_kn_m2: float = Field(description="σv − u − σ′ independiente")
    tolerancia_residuo_kn_m2: float


class SolicitudPerfil(_Modelo):
    estratos: tuple[Estrato, ...] = Field(min_length=1, max_length=100)
    puntos_profundidad_m: tuple[float, ...] = Field(min_length=1, max_length=500)
    profundidad_freatico_m: float = Field(ge=0)
    peso_especifico_agua_kn_m3: float = Field(ge=9.7, le=10.2)
    sobrecarga_superficie_kn_m2: float = Field(ge=0, le=10_000.0)
    @model_validator(mode="after")
    def valida_cobertura(self):
        if any(d < 0 for d in self.puntos_profundidad_m):
            raise ValueError("Las profundidades de evaluación deben ser no negativas")
        H = sum(x.espesor_m for x in self.estratos)
        if any(d > H for d in self.puntos_profundidad_m):
            raise ValueError("Hay una profundidad de evaluación fuera del perfil de estratos")
        if self.profundidad_freatico_m > H:
            raise ValueError("El nivel freático debe quedar dentro del perfil especificado")
        if any(x.peso_especifico_saturado_kn_m3 <= self.peso_especifico_agua_kn_m3 for x in self.estratos):
            raise ValueError("γsat debe superar a γw (γ′ > 0)")
        return self


class ResultadoPerfil(_Modelo):
    puntos: tuple[PuntoEsfuerzo, ...]
    profundidad_base_m: float
    esfuerzo_total_base_kn_m2: float
    suma_gamma_h_base_kn_m2: float = Field(description="q₀ + Σ γᵢhᵢ tramo a tramo (camino independiente)")
    residuo_base_kn_m2: float
    convencion: str
    verificacion: str
    supuestos: tuple[str, ...]


def _efectivo_independiente(s: "SolicitudPerfil", z: float) -> float:
    """σ′ por pesos unitarios efectivos, sin calcular u."""
    total, z0, zw, gw = s.sobrecarga_superficie_kn_m2, 0.0, s.profundidad_freatico_m, s.peso_especifico_agua_kn_m3
    for e in s.estratos:
        z1 = min(z0 + e.espesor_m, z)
        if z1 > z0:
            seco = max(0.0, min(z1, zw) - z0)
            total += e.peso_especifico_natural_kn_m3 * seco + (e.peso_especifico_saturado_kn_m3 - gw) * (z1 - z0 - seco)
        z0 += e.espesor_m
        if z0 >= z:
            break
    return total


def _suma_tramos(s: "SolicitudPerfil") -> float:
    """q₀ + Σ γᵢhᵢ en todo el perfil, con los tramos cortados en el freático."""
    total, z0 = s.sobrecarga_superficie_kn_m2, 0.0
    for e in s.estratos:
        z1 = z0 + e.espesor_m
        cortes = sorted({z0, z1, min(max(s.profundidad_freatico_m, z0), z1)})
        for a, b in zip(cortes, cortes[1:]):
            g = e.peso_especifico_natural_kn_m3 if b <= s.profundidad_freatico_m else e.peso_especifico_saturado_kn_m3
            total += g * (b - a)
        z0 = z1
    return total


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
        indep = _efectivo_independiente(s, z)
        residual = sigma - u - indep
        tol = TOL_REL * max(abs(sigma), abs(u), abs(indep), 1.0)
        if abs(residual) > tol:
            raise ValueError(f"Abstención: σv − u no cierra con σ′ por pesos efectivos en z = {z:g} m "
                             f"(residuo {residual:g} kPa, tolerancia {tol:g} kPa)")
        puntos.append(PuntoEsfuerzo(profundidad_m=z, esfuerzo_total_kn_m2=sigma, presion_poros_kn_m2=u,
                                    esfuerzo_efectivo_kn_m2=sigma_eff, esfuerzo_efectivo_independiente_kn_m2=indep,
                                    residuo_tension_kn_m2=residual, tolerancia_residuo_kn_m2=tol))
    H = sum(x.espesor_m for x in s.estratos)
    base = s.sobrecarga_superficie_kn_m2 + _integral_gamma(s.estratos, H, s.profundidad_freatico_m)
    suma = _suma_tramos(s)
    r_base = base - suma
    if abs(r_base) > TOL_REL * max(abs(base), 1.0):
        raise ValueError(f"Abstención: σv en la base ({base:g} kPa) no cierra con q₀ + Σγᵢhᵢ ({suma:g} kPa)")
    return ResultadoPerfil(
        puntos=tuple(puntos), profundidad_base_m=H, esfuerzo_total_base_kn_m2=base, suma_gamma_h_base_kn_m2=suma,
        residuo_base_kn_m2=r_base,
        convencion="Compresión positiva; profundidad z positiva hacia abajo; presión manométrica.",
        verificacion="σ′ por pesos unitarios efectivos (γ sobre el freático, γsat − γw bajo él) contra σv − u en cada "
                     "cota; σv en la base contra q₀ + Σ γᵢhᵢ tramo a tramo.",
        supuestos=("Flujo nulo y distribución hidrostática; sin succión/capilaridad sobre el freático. Los γ se declaran por estrato.",),
    )

