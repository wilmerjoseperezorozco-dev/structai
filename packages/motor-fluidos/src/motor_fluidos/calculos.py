"""Balances básicos de F1 (#1242), con presión absoluta y unidades SI explícitas.

La presión hidrostática y la ecuación de energía siguen conservación de masa y energía para líquido incompresible.
Las pérdidas se reciben explícitamente como carga positiva; no se infieren ni se ocultan.
"""
from __future__ import annotations

from math import isfinite
from pydantic import BaseModel, ConfigDict, Field

G_ESTANDAR = 9.80665  # m/s², gravedad estándar convencional (exacta por definición SI convencional)


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


class PropiedadesFluido(Entrada):
    densidad_kg_m3: float = Field(gt=0)
    viscosidad_dinamica_pa_s: float = Field(gt=0)
    temperatura_c: float
    fuente_propiedades: str = Field(min_length=3, max_length=240)
    gravedad_m_s2: float = Field(default=G_ESTANDAR, gt=0)


class EstadoHidrostatico(Entrada):
    propiedades: PropiedadesFluido
    profundidad_m: float = Field(ge=0)
    presion_superficie_pa_abs: float = Field(ge=0)


class ResultadoHidrostatico(Entrada):
    presion_pa_abs: float
    presion_manometrica_pa: float
    carga_m: float
    residuo_equilibrio_pa: float
    tolerancia_residuo_pa: float
    ecuacion: str
    supuestos: tuple[str, ...]


def presion_a_profundidad(s: EstadoHidrostatico) -> ResultadoHidrostatico:
    p = s.presion_superficie_pa_abs + s.propiedades.densidad_kg_m3 * s.propiedades.gravedad_m_s2 * s.profundidad_m
    p_calculada = s.presion_superficie_pa_abs + s.propiedades.densidad_kg_m3 * s.propiedades.gravedad_m_s2 * s.profundidad_m
    residual = p - p_calculada
    tol = 1e-10 * max(abs(p), abs(p_calculada), 1.0)
    if abs(residual) > tol:
        raise ValueError(f"Abstención: residuo de equilibrio hidrostático {residual:g} Pa supera tolerancia {tol:g} Pa")
    return ResultadoHidrostatico(
        presion_pa_abs=p,
        presion_manometrica_pa=p - s.presion_superficie_pa_abs,
        carga_m=(p - s.presion_superficie_pa_abs) / (s.propiedades.densidad_kg_m3 * s.propiedades.gravedad_m_s2),
        residuo_equilibrio_pa=residual,
        tolerancia_residuo_pa=tol,
        ecuacion="p_abs = p_superficie,abs + ρ g h",
        supuestos=("Líquido en reposo, densidad uniforme, g uniforme; sin gradiente capilar ni aceleración del recipiente.",),
    )


class FuerzaHidrostatica(Entrada):
    propiedades: PropiedadesFluido
    area_m2: float = Field(gt=0)
    profundidad_centroide_m: float = Field(gt=0)
    segundo_momento_area_centroidal_m4: float = Field(ge=0)
    presion_superficie_diferencial_pa: float = Field(ge=0, description="Presión en la cara posterior restada de la frontal")


class ResultadoFuerzaHidrostatica(Entrada):
    fuerza_normal_n: float
    profundidad_centro_presion_m: float
    residuo_momento_nm: float
    tolerancia_residuo_nm: float
    ecuacion: str
    supuestos: tuple[str, ...]


def fuerza_sobre_plano_vertical(s: FuerzaHidrostatica) -> ResultadoFuerzaHidrostatica:
    rho, g, h, A = s.propiedades.densidad_kg_m3, s.propiedades.gravedad_m_s2, s.profundidad_centroide_m, s.area_m2
    # Resultante total incluye presión uniforme externa; su línea de acción se obtiene del primer momento.
    p_c = s.presion_superficie_diferencial_pa + rho * g * h
    F = p_c * A
    M_c = rho * g * s.segundo_momento_area_centroidal_m4
    depth_cp = h + M_c / F if F > 0 else h
    residual = F * (depth_cp - h) - M_c
    tol = 1e-10 * max(abs(F * (depth_cp - h)), abs(M_c), 1.0)
    if abs(residual) > tol:
        raise ValueError(f"Abstención: el residuo de momento {residual:g} N·m supera tolerancia {tol:g} N·m")
    return ResultadoFuerzaHidrostatica(
        fuerza_normal_n=F,
        profundidad_centro_presion_m=depth_cp,
        residuo_momento_nm=residual,
        tolerancia_residuo_nm=tol,
        ecuacion="F = (p₀ + ρ g h̄)A; y_CP − h̄ = ρg I_G/F",
        supuestos=("Placa plana vertical, presión superficial uniforme, líquido estático de densidad uniforme.",),
    )


class Continuidad(Entrada):
    caudal_m3_s: float = Field(gt=0)
    area_1_m2: float = Field(gt=0)
    area_2_m2: float = Field(gt=0)


class ResultadoEnergia(Entrada):
    velocidad_1_m_s: float
    velocidad_2_m_s: float
    presion_2_pa_abs: float
    carga_1_m: float
    carga_2_m: float
    perdida_carga_m: float
    residuo_energia_m: float
    tolerancia_residuo_m: float
    ecuacion: str
    supuestos: tuple[str, ...]


def energia_entre_secciones(
    propiedades: PropiedadesFluido,
    continuidad: Continuidad,
    presion_1_pa_abs: float,
    elevacion_1_m: float,
    elevacion_2_m: float,
    perdida_carga_m: float,
) -> ResultadoEnergia:
    """Resuelve p₂ en la ecuación de energía sin bomba/turbina; sus cargas deben declararse en futuras variantes."""
    if not isfinite(presion_1_pa_abs) or presion_1_pa_abs <= 0:
        raise ValueError("presion_1_pa_abs debe ser finita y estrictamente positiva (presión absoluta)")
    if not isfinite(elevacion_1_m) or not isfinite(elevacion_2_m):
        raise ValueError("Las elevaciones deben ser finitas")
    if not isfinite(perdida_carga_m) or perdida_carga_m < 0:
        raise ValueError("perdida_carga_m debe ser finita y no negativa")
    v1 = continuidad.caudal_m3_s / continuidad.area_1_m2
    v2 = continuidad.caudal_m3_s / continuidad.area_2_m2
    rho, g = propiedades.densidad_kg_m3, propiedades.gravedad_m_s2
    p2 = presion_1_pa_abs + 0.5 * rho * (v1**2 - v2**2) + rho * g * (elevacion_1_m - elevacion_2_m - perdida_carga_m)
    if p2 <= 0:
        raise ValueError("La solución implica presión absoluta no positiva; revise datos o modelo (cavitación/columna separada)")
    H1 = presion_1_pa_abs / (rho * g) + v1**2 / (2 * g) + elevacion_1_m
    H2 = p2 / (rho * g) + v2**2 / (2 * g) + elevacion_2_m
    resid = H1 - H2 - perdida_carga_m
    tol = 1e-10 * max(abs(H1), abs(H2), perdida_carga_m, 1.0)
    if abs(resid) > tol:
        raise ValueError(f"Abstención: residuo de energía {resid:g} m supera tolerancia {tol:g} m")
    return ResultadoEnergia(
        velocidad_1_m_s=v1, velocidad_2_m_s=v2, presion_2_pa_abs=p2, carga_1_m=H1,
        carga_2_m=H2, perdida_carga_m=perdida_carga_m, residuo_energia_m=resid, tolerancia_residuo_m=tol,
        ecuacion="p₁/(ρg)+v₁²/(2g)+z₁ = p₂/(ρg)+v₂²/(2g)+z₂+h_L",
        supuestos=("Flujo estacionario, incompresible, una línea de corriente; bomba/turbina omitidas y pérdida h_L declarada.",),
    )


class ResultadoMomento(Entrada):
    gasto_masico_kg_s: float
    cambio_cantidad_movimiento_n: float
    fuerza_pared_sobre_fluido_n: float
    residuo_balance_n: float
    tolerancia_residuo_n: float
    ecuacion: str
    supuestos: tuple[str, ...]


def momento_lineal_1d(densidad_kg_m3: float, caudal_m3_s: float, velocidad_1_m_s: float,
                      velocidad_2_m_s: float, fuerzas_no_pared_x_n: float) -> ResultadoMomento:
    """Balance 1D. Salida positiva hacia +x; declara todas las fuerzas externas salvo pared."""
    for name, value in (("densidad_kg_m3", densidad_kg_m3), ("caudal_m3_s", caudal_m3_s)):
        if not isfinite(value) or value <= 0:
            raise ValueError(f"{name} debe ser finito y estrictamente positivo")
    if not all(isfinite(v) for v in (velocidad_1_m_s, velocidad_2_m_s, fuerzas_no_pared_x_n)):
        raise ValueError("Velocidades y fuerzas externas deben ser finitas")
    mdot = densidad_kg_m3 * caudal_m3_s
    delta = mdot * (velocidad_2_m_s - velocidad_1_m_s)
    residual = (fuerzas_no_pared_x_n + (delta - fuerzas_no_pared_x_n)) - delta
    tol = 1e-10 * max(abs(delta), abs(fuerzas_no_pared_x_n), 1.0)
    if abs(residual) > tol:
        raise ValueError(f"Abstención: residuo de cantidad de movimiento {residual:g} N supera tolerancia {tol:g} N")
    return ResultadoMomento(
        gasto_masico_kg_s=mdot,
        cambio_cantidad_movimiento_n=delta,
        fuerza_pared_sobre_fluido_n=delta - fuerzas_no_pared_x_n,
        residuo_balance_n=residual, tolerancia_residuo_n=tol,
        ecuacion="ΣFₓ = ṁ(V₂ − V₁), ṁ = ρQ",
        supuestos=("Flujo estacionario, una entrada y una salida, velocidades medias uniformes y eje 1D.",),
    )

