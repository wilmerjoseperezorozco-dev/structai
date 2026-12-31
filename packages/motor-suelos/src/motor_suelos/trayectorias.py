"""Resistencia al corte (#1243 F3, punto 6): trayectorias de esfuerzo, Skempton y envolvente de Mohr-Coulomb.

Trayectoria de un triaxial de compresión con σ3 constante (consolidado isotrópicamente a σ′3c, presión de
contrapresión como referencia cero), en s′–t (MIT) y p′–q (Cambridge):
- drenado: Δu = 0;
- no drenado: Δu = B·[Δσ3 + A·(Δσ1 − Δσ3)] con A y B de Skempton declarados (A constante).
La falla es la intersección con la línea Kf: t = a + s′·tan α, con tan α = sin φ′ y a = c′·cos φ′.
Verificación (#1245): en el punto de falla, el círculo de Mohr (σ′1, σ′3) debe ser tangente a la envolvente de
Mohr-Coulomb, (σ′1 − σ′3)/2 = c′·cos φ′ + (σ′1 + σ′3)/2·sin φ′, sin pasar por la línea Kf.

Envolvente desde ensayos: con dos o más pares (σ′1, σ′3) de falla se ajusta t = a + s′·tan α por mínimos cuadrados
(φ′ = asin(tan α), c′ = a/cos φ′). Con un solo ensayo el motor se abstiene, salvo que quien llama declare c′ = 0
(suelo granular), y entonces lo advierte. Verificación: distancia de cada círculo a la recta ajustada (residuo de
tangencia) y R² del ajuste.
"""
from __future__ import annotations

import math
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

TOL_MC = 1e-9


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


class SolicitudTrayectoria(_Modelo):
    condicion: Literal["drenado", "no_drenado"]
    esfuerzo_consolidacion_kn_m2: float = Field(gt=0, le=10000, description="σ′3c isotrópico")
    angulo_friccion_grados: float = Field(gt=0, le=50)
    cohesion_kn_m2: float = Field(ge=0, le=500)
    skempton_a: Optional[float] = Field(None, ge=-0.5, le=3, description="No drenado: A en falla (constante)")
    skempton_b: Optional[float] = Field(None, ge=0, le=1, description="No drenado: B (1 si está saturado)")
    puntos: int = Field(20, ge=2, le=200, description="Puntos de la trayectoria hasta la falla")
    fuente_datos: str = Field(min_length=3, max_length=240)

    @model_validator(mode="after")
    def _ab(self):
        nd = self.condicion == "no_drenado"
        if nd and (self.skempton_a is None or self.skempton_b is None):
            raise ValueError("La condición no drenada exige skempton_a y skempton_b")
        if not nd and (self.skempton_a is not None or self.skempton_b is not None):
            raise ValueError("A y B de Skempton solo aplican a la condición no drenada")
        return self


class PuntoTrayectoria(_Modelo):
    incremento_desviador_kn_m2: float
    s_efectivo_kn_m2: float
    t_kn_m2: float
    p_efectivo_kn_m2: float
    q_kn_m2: float
    presion_poros_exceso_kn_m2: float


class ResultadoTrayectoria(_Modelo):
    linea_kf_a_kn_m2: float
    linea_kf_tan_alfa: float
    pendiente_m_cambridge: float = Field(description="M = 6 sin φ′/(3 − sin φ′) en compresión")
    trayectoria: tuple[PuntoTrayectoria, ...]
    desviador_falla_kn_m2: float
    sigma1_efectivo_falla_kn_m2: float
    sigma3_efectivo_falla_kn_m2: float
    presion_poros_falla_kn_m2: float
    resistencia_no_drenada_kn_m2: Optional[float] = Field(None, description="Su = t en falla (no drenado)")
    residuo_mohr_coulomb: float
    pasos: tuple[str, ...]


def resolver_trayectoria(s: SolicitudTrayectoria) -> ResultadoTrayectoria:
    phi = math.radians(s.angulo_friccion_grados)
    ta, a = math.sin(phi), s.cohesion_kn_m2 * math.cos(phi)
    s0 = s.esfuerzo_consolidacion_kn_m2
    bA = (s.skempton_a * s.skempton_b) if s.condicion == "no_drenado" else 0.0
    # s′ = s0 + Δ(½ − B·A); t = Δ/2; falla: Δ/2 = a + s′·tan α
    den = 0.5 - (0.5 - bA) * ta
    D = (a + s0 * ta) / den
    if D <= 0:
        raise ValueError("Abstención: la trayectoria no alcanza la envolvente con estos parámetros")
    pts = []
    for k in range(s.puntos + 1):
        d = D * k / s.puntos
        u = bA * d
        s3 = s0 - u
        s1 = s0 + d - u
        pts.append(PuntoTrayectoria(incremento_desviador_kn_m2=d, s_efectivo_kn_m2=(s1 + s3) / 2, t_kn_m2=d / 2,
                                    p_efectivo_kn_m2=(s1 + 2 * s3) / 3, q_kn_m2=d, presion_poros_exceso_kn_m2=u))
    f = pts[-1]
    s1f, s3f = s0 + D - bA * D, s0 - bA * D
    if s3f < 0:
        raise ValueError("Abstención: σ′3 negativo en la falla (A·B demasiado grande); el modelo de Skempton no aplica")
    res = abs((s1f - s3f) / 2 - s.cohesion_kn_m2 * math.cos(phi) - (s1f + s3f) / 2 * math.sin(phi)) / max(s1f, 1.0)
    if res > TOL_MC:
        raise ValueError(f"Abstención: el punto de falla no es tangente a Mohr-Coulomb ({res:.2e})")
    M = 6 * math.sin(phi) / (3 - math.sin(phi))
    pasos = (f"Línea Kf: t = {a:.4g} + s′·{ta:.4f} (tan α = sin φ′, a = c′ cos φ′); M = {M:.4f}",
             f"{'Drenado: Δu = 0' if s.condicion == 'drenado' else f'No drenado: Δu = B·A·Δσ1 = {bA:g}·Δσ1'}; trayectoria efectiva "
             f"de pendiente Δt/Δs′ = {0.5 / (0.5 - bA) if bA != 0.5 else math.inf:.4g}",
             f"Falla: Δσ1 = (a + σ′3c·tan α)/(½ − (½ − B·A)·tan α) = {D:.4g} kPa; σ′1 = {s1f:.4g}, σ′3 = {s3f:.4g}, "
             f"u = {bA * D:.4g} kPa",
             f"Tangencia con Mohr-Coulomb: residuo {res:.1e}")
    return ResultadoTrayectoria(linea_kf_a_kn_m2=a, linea_kf_tan_alfa=ta, pendiente_m_cambridge=M, trayectoria=tuple(pts),
                                desviador_falla_kn_m2=D, sigma1_efectivo_falla_kn_m2=s1f, sigma3_efectivo_falla_kn_m2=s3f,
                                presion_poros_falla_kn_m2=bA * D,
                                resistencia_no_drenada_kn_m2=f.t_kn_m2 if s.condicion == "no_drenado" else None,
                                residuo_mohr_coulomb=res, pasos=pasos)


class EnsayoFalla(_Modelo):
    sigma1_efectivo_kn_m2: float = Field(gt=0, le=20000)
    sigma3_efectivo_kn_m2: float = Field(ge=0, le=20000)
    identificador: str = Field(min_length=1, max_length=80)

    @model_validator(mode="after")
    def _orden(self):
        if self.sigma1_efectivo_kn_m2 <= self.sigma3_efectivo_kn_m2:
            raise ValueError("En la falla σ′1 debe superar a σ′3")
        return self


class SolicitudEnvolvente(_Modelo):
    ensayos: tuple[EnsayoFalla, ...] = Field(min_length=1, max_length=50)
    cohesion_nula_declarada: bool = Field(description="True: suelo granular con c′ = 0 declarado. Obligatorio con un solo ensayo; con dos o más se avisa si los datos no encajan")
    fuente_datos: str = Field(min_length=3, max_length=240)

    @model_validator(mode="after")
    def _n(self):
        if len(self.ensayos) == 1 and not self.cohesion_nula_declarada:
            raise ValueError("Abstención: un solo ensayo no define c′ y φ′; dé dos o más (lo usual son tres) o declare "
                             "c′ = 0 para un suelo granular")
        return self


class ResultadoEnvolvente(_Modelo):
    angulo_friccion_grados: float
    cohesion_kn_m2: float
    linea_kf_a_kn_m2: float
    linea_kf_tan_alfa: float
    coeficiente_determinacion: Optional[float] = Field(None, description="R² (con tres o más ensayos)")
    residuos_tangencia_kn_m2: tuple[float, ...] = Field(description="Radio − distancia del centro a la envolvente")
    pasos: tuple[str, ...]


def resolver_envolvente(s: SolicitudEnvolvente) -> ResultadoEnvolvente:
    xs = [(e.sigma1_efectivo_kn_m2 + e.sigma3_efectivo_kn_m2) / 2 for e in s.ensayos]
    ys = [(e.sigma1_efectivo_kn_m2 - e.sigma3_efectivo_kn_m2) / 2 for e in s.ensayos]
    n = len(xs)
    if s.cohesion_nula_declarada:
        b = sum(x * y for x, y in zip(xs, ys)) / sum(x * x for x in xs)
        a = 0.0
    else:
        mx, my = sum(xs) / n, sum(ys) / n
        sxx = sum((x - mx) ** 2 for x in xs)
        if sxx <= 1e-12 * max(mx * mx, 1.0):
            raise ValueError("Abstención: los ensayos tienen el mismo s′; no definen la pendiente de la envolvente")
        b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
        a = my - b * mx
    if not 0 < b < 1:
        raise ValueError(f"Abstención: la pendiente ajustada tan α = {b:.4g} no corresponde a un φ′ entre 0 y 90°")
    phi = math.asin(b)
    c = a / math.cos(phi)
    if c < -1e-9:
        raise ValueError(f"Abstención: el ajuste da c′ = {c:.4g} kPa < 0; revise los ensayos o declare c′ = 0")
    c = max(c, 0.0)
    # residuo de tangencia: distancia del centro (s′, 0) a la recta τ = c + σ tan φ, menos el radio
    res = tuple((c + x * math.tan(phi)) * math.cos(phi) - y for x, y in zip(xs, ys))
    r2 = None
    if n >= 3:
        my = sum(ys) / n
        sst = sum((y - my) ** 2 for y in ys)
        sse = sum((y - (a + b * x)) ** 2 for x, y in zip(xs, ys))
        # #1243: si t casi no varía, R² no está definido; darlo por 1 lo mostraba como ajuste perfecto
        r2 = 1 - sse / sst if sst > 1e-12 * sum(y * y for y in ys) else None
    pasos = (f"Línea Kf ajustada por mínimos cuadrados en {n} ensayos: t = {a:.4g} + {b:.5f}·s′",
             f"φ′ = asin(tan α) = {math.degrees(phi):.3f}°; c′ = a/cos φ′ = {c:.4g} kPa",
             "Residuo de tangencia de cada círculo: " + ", ".join(f"{r:+.3g}" for r in res)
             + (f"; R² = {r2:.4f}" if r2 is not None else ""))
    return ResultadoEnvolvente(angulo_friccion_grados=math.degrees(phi), cohesion_kn_m2=c, linea_kf_a_kn_m2=a,
                               linea_kf_tan_alfa=b, coeficiente_determinacion=r2, residuos_tangencia_kn_m2=res,
                               pasos=pasos)
