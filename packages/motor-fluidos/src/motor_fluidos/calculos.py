"""Balances básicos de F1 (#1242), con presión absoluta y unidades SI explícitas.

La presión hidrostática y la ecuación de energía siguen conservación de masa y energía para líquido incompresible.
Las pérdidas se reciben explícitamente como carga positiva; no se infieren ni se ocultan.

Verificación independiente (#1245): cada resultado se recalcula por otro camino y el residuo entre los dos se devuelve.
- Presión y placa: la fórmula cerrada contra la integral de la presión por cuadratura de Gauss–Legendre.
- Energía: la carga total en 1 contra la de 2 más la pérdida, con p₂ despejada y las cargas sumadas término a término;
  además, la continuidad A₁v₁ = A₂v₂.
- Cantidad de movimiento: la fuerza de pared despejada contra el balance de flujos de cantidad de movimiento
  (ṁV₂ que sale menos ṁV₁ que entra, calculados por separado).
Si el residuo supera la tolerancia, el motor se abstiene (ValueError).
"""
from __future__ import annotations

from math import isfinite, sqrt

from pydantic import BaseModel, ConfigDict, Field

G_ESTANDAR = 9.80665  # m/s², gravedad estándar convencional

# Cotas del dominio de F1 (declaradas, no físicas universales): líquidos de laboratorio y obra.
DENSIDAD_MAX = 20_000.0          # kg/m³ (mercurio ≈ 13 546)
VISCOSIDAD_MAX = 1_000.0         # Pa·s (melazas y bitúmenes calientes; F1 supone fluido newtoniano)
PROFUNDIDAD_MAX = 11_000.0       # m (fosa más profunda del océano)
AREA_MAX = 10_000.0              # m²
CAUDAL_MAX = 100_000.0           # m³/s
PRESION_MAX = 1.0e9              # Pa
ELEVACION_MAX = 10_000.0         # m, en valor absoluto
VELOCIDAD_MAX = 1_000.0          # m/s, en valor absoluto
FUERZA_MAX = 1.0e12              # N, en valor absoluto
TOL_REL = 1e-9

# Gauss–Legendre de 3 puntos en [−1, 1]: exacta hasta polinomios de grado 5
_GL_X = (-sqrt(3 / 5), 0.0, sqrt(3 / 5))
_GL_W = (5 / 9, 8 / 9, 5 / 9)


def _gauss(f, a: float, b: float) -> float:
    m, r = (a + b) / 2, (b - a) / 2
    return r * sum(w * f(m + r * x) for x, w in zip(_GL_X, _GL_W))


def _tol(*valores: float) -> float:
    return TOL_REL * max(max(abs(v) for v in valores), 1.0)


class Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


class PropiedadesFluido(Entrada):
    densidad_kg_m3: float = Field(gt=0, le=DENSIDAD_MAX)
    viscosidad_dinamica_pa_s: float = Field(gt=0, le=VISCOSIDAD_MAX,
                                            description="Se declara con su fuente; F1 no la usa en los balances")
    fuente_propiedades: str = Field(min_length=3, max_length=240,
                                    description="De dónde salen ρ y μ (tabla, temperatura, ensayo)")
    gravedad_m_s2: float = Field(default=G_ESTANDAR, ge=9.7, le=9.9, description="Gravedad terrestre")


class EstadoHidrostatico(Entrada):
    propiedades: PropiedadesFluido
    profundidad_m: float = Field(ge=0, le=PROFUNDIDAD_MAX)
    presion_superficie_pa_abs: float = Field(ge=0, le=PRESION_MAX)


class ResultadoHidrostatico(Entrada):
    presion_pa_abs: float
    presion_manometrica_pa: float
    carga_m: float
    presion_integrada_pa_abs: float = Field(description="p₀ + ∫₀ʰ ρg dz por Gauss–Legendre (camino independiente)")
    residuo_equilibrio_pa: float
    tolerancia_residuo_pa: float
    ecuacion: str
    verificacion: str
    supuestos: tuple[str, ...]


def presion_a_profundidad(s: EstadoHidrostatico) -> ResultadoHidrostatico:
    rho, g = s.propiedades.densidad_kg_m3, s.propiedades.gravedad_m_s2
    p = s.presion_superficie_pa_abs + rho * g * s.profundidad_m
    p_int = s.presion_superficie_pa_abs + _gauss(lambda _z: rho * g, 0.0, s.profundidad_m)
    residuo = p - p_int
    tol = _tol(p, p_int)
    if abs(residuo) > tol:
        raise ValueError(f"Abstención: residuo de equilibrio hidrostático {residuo:g} Pa supera tolerancia {tol:g} Pa")
    return ResultadoHidrostatico(
        presion_pa_abs=p, presion_manometrica_pa=p - s.presion_superficie_pa_abs, carga_m=s.profundidad_m,
        presion_integrada_pa_abs=p_int, residuo_equilibrio_pa=residuo, tolerancia_residuo_pa=tol,
        ecuacion="p_abs = p_superficie,abs + ρ g h",
        verificacion="Integral de dp/dz = ρg de la superficie a la profundidad por Gauss–Legendre de 3 puntos.",
        supuestos=("Líquido en reposo, densidad uniforme, g uniforme; sin gradiente capilar ni aceleración del recipiente.",),
    )


class FuerzaHidrostatica(Entrada):
    """Compuerta rectangular plana y vertical con su borde superior horizontal."""
    propiedades: PropiedadesFluido
    ancho_m: float = Field(gt=0, le=1_000.0)
    alto_m: float = Field(gt=0, le=1_000.0)
    profundidad_borde_superior_m: float = Field(ge=0, le=PROFUNDIDAD_MAX)
    presion_superficie_diferencial_pa: float = Field(
        0.0, ge=0, le=PRESION_MAX, description="Presión sobre la superficie libre menos la de la cara posterior")


class ResultadoFuerzaHidrostatica(Entrada):
    area_m2: float
    profundidad_centroide_m: float
    segundo_momento_area_centroidal_m4: float
    fuerza_normal_n: float
    profundidad_centro_presion_m: float
    fuerza_integrada_n: float = Field(description="∫ p b dy por Gauss–Legendre (camino independiente)")
    profundidad_centro_presion_integrada_m: float = Field(description="∫ p y b dy / ∫ p b dy por Gauss–Legendre")
    residuo_fuerza_n: float
    residuo_momento_nm: float
    tolerancia_residuo_n: float
    tolerancia_residuo_nm: float
    ecuacion: str
    verificacion: str
    supuestos: tuple[str, ...]


def fuerza_sobre_plano_vertical(s: FuerzaHidrostatica) -> ResultadoFuerzaHidrostatica:
    rho, g = s.propiedades.densidad_kg_m3, s.propiedades.gravedad_m_s2
    b, a, d, p0 = s.ancho_m, s.alto_m, s.profundidad_borde_superior_m, s.presion_superficie_diferencial_pa
    A, h, i_g = b * a, d + a / 2, b * a ** 3 / 12
    F = (p0 + rho * g * h) * A
    y_cp = h + rho * g * i_g / F
    # Camino independiente: integrar la distribución de presión sobre la placa.
    F_int = _gauss(lambda y: (p0 + rho * g * y) * b, d, d + a)
    M_int = _gauss(lambda y: (p0 + rho * g * y) * b * y, d, d + a)
    y_int = M_int / F_int
    r_f, r_m = F - F_int, F * y_cp - M_int
    tol_f, tol_m = _tol(F, F_int), _tol(F * y_cp, M_int)
    if abs(r_f) > tol_f or abs(r_m) > tol_m:
        raise ValueError(f"Abstención: la integral de la presión no cierra con la fórmula (ΔF = {r_f:g} N, "
                         f"ΔM = {r_m:g} N·m)")
    return ResultadoFuerzaHidrostatica(
        area_m2=A, profundidad_centroide_m=h, segundo_momento_area_centroidal_m4=i_g, fuerza_normal_n=F,
        profundidad_centro_presion_m=y_cp, fuerza_integrada_n=F_int, profundidad_centro_presion_integrada_m=y_int,
        residuo_fuerza_n=r_f, residuo_momento_nm=r_m, tolerancia_residuo_n=tol_f, tolerancia_residuo_nm=tol_m,
        ecuacion="F = (Δp₀ + ρ g h̄)A; y_CP = h̄ + ρg I_G/F, I_G = b a³/12",
        verificacion="Fuerza y momento respecto de la superficie libre integrando p(y)·b por Gauss–Legendre de 3 "
                     "puntos (exacta para p lineal).",
        supuestos=("Placa plana vertical rectangular, presión superficial uniforme, líquido estático de densidad "
                   "uniforme.",),
    )


class Continuidad(Entrada):
    caudal_m3_s: float = Field(gt=0, le=CAUDAL_MAX)
    area_1_m2: float = Field(gt=0, le=AREA_MAX)
    area_2_m2: float = Field(gt=0, le=AREA_MAX)


class ResultadoEnergia(Entrada):
    velocidad_1_m_s: float
    velocidad_2_m_s: float
    presion_2_pa_abs: float
    carga_1_m: float
    carga_2_m: float
    perdida_carga_m: float
    residuo_energia_m: float
    tolerancia_residuo_m: float
    residuo_continuidad_m3_s: float
    ecuacion: str
    verificacion: str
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
    if not isfinite(presion_1_pa_abs) or not 0 < presion_1_pa_abs <= PRESION_MAX:
        raise ValueError("presion_1_pa_abs debe ser finita, positiva (presión absoluta) y ≤ 1e9 Pa")
    if not all(isfinite(z) and abs(z) <= ELEVACION_MAX for z in (elevacion_1_m, elevacion_2_m)):
        raise ValueError("Las elevaciones deben ser finitas y de valor absoluto ≤ 10 000 m")
    if not isfinite(perdida_carga_m) or not 0 <= perdida_carga_m <= ELEVACION_MAX:
        raise ValueError("perdida_carga_m debe ser finita, no negativa y ≤ 10 000 m")
    q = continuidad.caudal_m3_s
    v1, v2 = q / continuidad.area_1_m2, q / continuidad.area_2_m2
    rho, g = propiedades.densidad_kg_m3, propiedades.gravedad_m_s2
    p2 = presion_1_pa_abs + 0.5 * rho * (v1 ** 2 - v2 ** 2) + rho * g * (elevacion_1_m - elevacion_2_m - perdida_carga_m)
    if p2 <= 0:
        raise ValueError("La solución implica presión absoluta no positiva; revise datos o modelo (cavitación/columna "
                         "separada)")
    # Camino independiente: cargas totales sumadas término a término en cada sección.
    H1 = presion_1_pa_abs / (rho * g) + v1 ** 2 / (2 * g) + elevacion_1_m
    H2 = p2 / (rho * g) + v2 ** 2 / (2 * g) + elevacion_2_m
    resid = H1 - (H2 + perdida_carga_m)
    tol = _tol(H1, H2, perdida_carga_m)
    r_q = continuidad.area_1_m2 * v1 - continuidad.area_2_m2 * v2
    if abs(resid) > tol or abs(r_q) > _tol(q):
        raise ValueError(f"Abstención: residuo de energía {resid:g} m o de continuidad {r_q:g} m³/s fuera de tolerancia")
    return ResultadoEnergia(
        velocidad_1_m_s=v1, velocidad_2_m_s=v2, presion_2_pa_abs=p2, carga_1_m=H1, carga_2_m=H2,
        perdida_carga_m=perdida_carga_m, residuo_energia_m=resid, tolerancia_residuo_m=tol,
        residuo_continuidad_m3_s=r_q,
        ecuacion="p₁/(ρg)+v₁²/(2g)+z₁ = p₂/(ρg)+v₂²/(2g)+z₂+h_L",
        verificacion="p₂ se despeja de la ecuación en presiones; luego H₁ y H₂ se suman término a término en cargas y "
                     "se exige H₁ = H₂ + h_L; continuidad A₁v₁ = A₂v₂.",
        supuestos=("Flujo estacionario, incompresible, una línea de corriente; bomba/turbina omitidas y pérdida h_L "
                   "declarada.",),
    )


class ResultadoMomento(Entrada):
    gasto_masico_kg_s: float
    cambio_cantidad_movimiento_n: float
    fuerza_pared_sobre_fluido_n: float
    flujo_salida_n: float = Field(description="ṁ·V₂, cantidad de movimiento que sale por unidad de tiempo")
    flujo_entrada_n: float = Field(description="ṁ·V₁, cantidad de movimiento que entra por unidad de tiempo")
    residuo_balance_n: float
    tolerancia_residuo_n: float
    ecuacion: str
    verificacion: str
    supuestos: tuple[str, ...]


def momento_lineal_1d(densidad_kg_m3: float, caudal_m3_s: float, velocidad_1_m_s: float,
                      velocidad_2_m_s: float, fuerzas_no_pared_x_n: float) -> ResultadoMomento:
    """Balance 1D. Salida positiva hacia +x; declara todas las fuerzas externas salvo pared."""
    if not isfinite(densidad_kg_m3) or not 0 < densidad_kg_m3 <= DENSIDAD_MAX:
        raise ValueError("densidad_kg_m3 debe ser finita, positiva y ≤ 20 000 kg/m³")
    if not isfinite(caudal_m3_s) or not 0 < caudal_m3_s <= CAUDAL_MAX:
        raise ValueError("caudal_m3_s debe ser finito, positivo y ≤ 100 000 m³/s")
    if not all(isfinite(v) and abs(v) <= VELOCIDAD_MAX for v in (velocidad_1_m_s, velocidad_2_m_s)):
        raise ValueError("Las velocidades deben ser finitas y de valor absoluto ≤ 1000 m/s")
    if not isfinite(fuerzas_no_pared_x_n) or abs(fuerzas_no_pared_x_n) > FUERZA_MAX:
        raise ValueError("fuerzas_no_pared_x_n debe ser finita y de valor absoluto ≤ 1e12 N")
    mdot = densidad_kg_m3 * caudal_m3_s
    delta = mdot * (velocidad_2_m_s - velocidad_1_m_s)
    f_pared = delta - fuerzas_no_pared_x_n
    # Camino independiente: flujos de salida y de entrada por separado, ρQ·V.
    sale, entra = densidad_kg_m3 * caudal_m3_s * velocidad_2_m_s, densidad_kg_m3 * caudal_m3_s * velocidad_1_m_s
    residuo = (f_pared + fuerzas_no_pared_x_n) - (sale - entra)
    tol = _tol(sale, entra, f_pared, fuerzas_no_pared_x_n)
    if abs(residuo) > tol:
        raise ValueError(f"Abstención: residuo de cantidad de movimiento {residuo:g} N supera tolerancia {tol:g} N")
    return ResultadoMomento(
        gasto_masico_kg_s=mdot, cambio_cantidad_movimiento_n=delta, fuerza_pared_sobre_fluido_n=f_pared,
        flujo_salida_n=sale, flujo_entrada_n=entra, residuo_balance_n=residuo, tolerancia_residuo_n=tol,
        ecuacion="ΣFₓ = ṁ(V₂ − V₁), ṁ = ρQ",
        verificacion="La fuerza de pared despejada, sumada a las demás fuerzas, se compara con los flujos de cantidad "
                     "de movimiento de salida y entrada calculados por separado.",
        supuestos=("Flujo estacionario, una entrada y una salida, velocidades medias uniformes y eje 1D.",),
    )
