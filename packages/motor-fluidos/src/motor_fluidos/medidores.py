"""Medidores de caudal (#1242 F2). El coeficiente lo declara siempre el usuario con su fuente.

Verificación independiente (#1245):
- Venturi, boquilla y placa de orificio: el caudal ideal entra a la ecuación de energía de F1 y debe devolver p₂;
- orificio en pared: fórmula de orificio pequeño contra la integral de √(2gy) sobre su área (abstención sobre 5 %);
- vertederos: fórmula cerrada contra la integral de la velocidad por franjas. En el Cipolletti se integra el trapecio
  con la base contraída b − 0,2H: el talud 1:4 debe compensar exactamente las dos contracciones de Francis;
- compuerta de fondo: caudal en forma cerrada contra la igualdad de energía específica entre y₁ y la vena contraída.
"""
from __future__ import annotations

import math
from typing import Literal, Optional

import numpy as np
from pydantic import Field, model_validator

from .calculos import PRESION_MAX, Continuidad, Entrada, PropiedadesFluido, energia_entre_secciones

TOL = 1e-9
_X, _W = np.polynomial.legendre.leggauss(60)


def _integral(f, a: float, b: float) -> float:
    return float(sum(w * f(a + (b - a) * (x + 1) / 2) for x, w in zip(_X, _W)) * (b - a) / 2)


# ───────── Venturi, boquilla y placa de orificio ─────────
class SolicitudMedidorPresion(Entrada):
    propiedades: PropiedadesFluido
    tipo: Literal["venturi", "boquilla", "placa_orificio"]
    diametro_tuberia_m: float = Field(gt=0, le=20)
    diametro_garganta_m: float = Field(gt=0, le=20)
    diferencia_presion_pa: float = Field(gt=0, le=1e8, description="Diferencia piezométrica: (p₁ + ρ·g·z₁) − (p₂ + ρ·g·z₂). "
                                         "En un equipo horizontal es p₁ − p₂")
    desnivel_garganta_m: Optional[float] = Field(None, ge=-1000, le=1000, description="z₂ − z₁: positivo si la garganta queda más "
                                                 "alta que la toma de entrada. Sin dato se supone horizontal")
    presion_entrada_pa_abs: float = Field(gt=0, le=PRESION_MAX)
    presion_vapor_pa_abs: float = Field(ge=0, le=PRESION_MAX, description="Del líquido a su temperatura")
    coeficiente_descarga: float = Field(gt=0, le=1.0, description="C sin incluir 1/√(1 − β⁴)")
    fuente_coeficiente: str = Field(min_length=3, max_length=240)

    @model_validator(mode="after")
    def _geom(self):
        if self.diametro_garganta_m >= self.diametro_tuberia_m:
            raise ValueError("La garganta debe ser menor que la tubería")
        if self.presion_garganta() <= 0:
            raise ValueError("p₁ absoluta debe ser mayor que la caída hasta la garganta: p₂ no puede ser negativa")
        return self

    def presion_garganta(self) -> float:
        """Presión física en la garganta: la que decide si el líquido cavita (#1242)."""
        peso = self.propiedades.densidad_kg_m3 * self.propiedades.gravedad_m_s2
        return self.presion_entrada_pa_abs - self.diferencia_presion_pa - peso * (self.desnivel_garganta_m or 0.0)


class ResultadoMedidorPresion(Entrada):
    beta: float
    caudal_m3_s: float
    caudal_ideal_m3_s: float
    velocidad_garganta_m_s: float
    reynolds_tuberia: float
    presion_garganta_pa_abs: float
    presion_garganta_por_energia_pa_abs: float
    residuo_relativo: float = Field(description="Sobre la diferencia de presión")
    pasos: tuple[str, ...]


def resolver_medidor_presion(s: SolicitudMedidorPresion) -> ResultadoMedidorPresion:
    rho, mu = s.propiedades.densidad_kg_m3, s.propiedades.viscosidad_dinamica_pa_s
    D, d, dp = s.diametro_tuberia_m, s.diametro_garganta_m, s.diferencia_presion_pa
    beta, a1, a2 = d / D, math.pi * D * D / 4, math.pi * d * d / 4
    p2 = s.presion_garganta()
    if p2 <= s.presion_vapor_pa_abs:
        raise ValueError(f"Abstención: la garganta queda a {p2:.4g} Pa abs, en o bajo la presión de vapor: cavita")
    qi = a2 * math.sqrt(2 * dp / (rho * (1 - beta ** 4)))
    q = s.coeficiente_descarga * qi
    e = energia_entre_secciones(s.propiedades, Continuidad(caudal_m3_s=qi, area_1_m2=a1, area_2_m2=a2),
                                s.presion_entrada_pa_abs, 0.0, s.desnivel_garganta_m or 0.0, 0.0)
    res = abs(e.presion_2_pa_abs - p2) / dp
    if res > 1e-6:
        raise ValueError(f"Abstención: la ecuación de energía no devuelve la presión medida ({res:.2e})")
    pasos = (f"β = d/D = {beta:.4g}; Q ideal = A₂√(2Δp/(ρ(1 − β⁴))) = {qi:.6g} m³/s",
             f"Q = C·Q ideal = {s.coeficiente_descarga:g}·{qi:.6g} = {q:.6g} m³/s",
             f"Energía con Q ideal: p₂ = {e.presion_2_pa_abs:.6g} Pa contra {p2:.6g} Pa (residuo {res:.1e})")
    return ResultadoMedidorPresion(beta=beta, caudal_m3_s=q, caudal_ideal_m3_s=qi, velocidad_garganta_m_s=q / a2,
                                   reynolds_tuberia=4 * rho * q / (math.pi * D * mu), presion_garganta_pa_abs=p2,
                                   presion_garganta_por_energia_pa_abs=e.presion_2_pa_abs, residuo_relativo=res,
                                   pasos=pasos)


# ───────── orificio en la pared de un tanque ─────────
class SolicitudOrificio(Entrada):
    forma: Literal["circular", "rectangular"]
    alto_m: float = Field(gt=0, le=20, description="Diámetro si es circular")
    ancho_m: Optional[float] = Field(None, gt=0, le=100, description="Solo rectangular")
    carga_centro_m: float = Field(gt=0, le=1000, description="Del centro a la superficie libre, o el desnivel si es sumergido")
    sumergido: bool = Field(description="true: descarga bajo agua y la carga es la diferencia de niveles")
    gravedad_m_s2: float = Field(ge=9.7, le=9.9)
    coeficiente_descarga: float = Field(gt=0, le=1.0)
    fuente_coeficiente: str = Field(min_length=3, max_length=240)

    @model_validator(mode="after")
    def _geom(self):
        if (self.forma == "rectangular") != (self.ancho_m is not None):
            raise ValueError("ancho_m va solo con la forma rectangular")
        if not self.sumergido and self.carga_centro_m < self.alto_m / 2:
            raise ValueError("El borde superior queda sobre la superficie libre: trabaja como vertedero")
        return self


class ResultadoOrificio(Entrada):
    area_m2: float
    velocidad_teorica_m_s: float
    caudal_m3_s: float
    caudal_integrado_m3_s: float
    diferencia_relativa: float = Field(description="Error de suponer velocidad uniforme (orificio pequeño)")
    pasos: tuple[str, ...]


def resolver_orificio(s: SolicitudOrificio) -> ResultadoOrificio:
    h, a, g, c = s.carga_centro_m, s.alto_m, s.gravedad_m_s2, s.coeficiente_descarga
    area = math.pi * a * a / 4 if s.forma == "circular" else a * s.ancho_m
    v = math.sqrt(2 * g * h)
    q = c * area * v
    r = a / 2

    # y = h − r·cos t; ancho b(t) y dy = r·sen t dt
    def franja(t):
        b = 2 * r * math.sin(t) if s.forma == "circular" else s.ancho_m
        carga = h if s.sumergido else max(h - r * math.cos(t), 0.0)
        return b * math.sqrt(2 * g * carga) * r * math.sin(t)

    qi = c * _integral(franja, 0.0, math.pi)
    dif = abs(q - qi) / qi
    if dif > 0.05:
        raise ValueError(f"Abstención: la carga es muy baja para la altura del orificio; la fórmula de orificio pequeño "
                         f"se aparta {100 * dif:.1f} % de la integral")
    pasos = (f"A = {area:.6g} m²; V = √(2gh) = {v:.5g} m/s", f"Q = C·A·V = {q:.6g} m³/s",
             f"Integral de C·√(2gy) sobre el área: {qi:.6g} m³/s (diferencia {100 * dif:.3g} %)")
    return ResultadoOrificio(area_m2=area, velocidad_teorica_m_s=v, caudal_m3_s=q, caudal_integrado_m3_s=qi,
                             diferencia_relativa=dif, pasos=pasos)


# ───────── vertederos de pared delgada ─────────
class SolicitudVertedero(Entrada):
    tipo: Literal["rectangular", "triangular", "cipolletti"]
    carga_m: float = Field(gt=0, le=10, description="H sobre la cresta o el vértice, aguas arriba de la caída")
    ancho_cresta_m: Optional[float] = Field(None, gt=0, le=500, description="Rectangular y Cipolletti")
    contracciones_laterales: Optional[int] = Field(None, ge=0, le=2, description="Solo rectangular (Francis)")
    angulo_vertice_grados: Optional[float] = Field(None, ge=10, le=150, description="Solo triangular")
    altura_cresta_m: float = Field(gt=0, le=100, description="P, de la solera del canal a la cresta")
    ancho_canal_m: float = Field(gt=0, le=1000)
    descarga_libre: bool = Field(description="Lámina aireada y nivel aguas abajo por debajo de la cresta")
    gravedad_m_s2: float = Field(ge=9.7, le=9.9)
    coeficiente_descarga: float = Field(gt=0, le=1.0)
    fuente_coeficiente: str = Field(min_length=3, max_length=240)

    @model_validator(mode="after")
    def _geom(self):
        esperados = {"rectangular": (True, True, False), "cipolletti": (True, False, False),
                     "triangular": (False, False, True)}[self.tipo]
        dados = tuple(x is not None for x in (self.ancho_cresta_m, self.contracciones_laterales,
                                              self.angulo_vertice_grados))
        if dados != esperados:
            raise ValueError("Rectangular: ancho_cresta_m y contracciones_laterales; Cipolletti: solo ancho_cresta_m; "
                             "triangular: solo angulo_vertice_grados")
        H = self.carga_m
        if self.tipo == "triangular":
            boca = 2 * H * math.tan(math.radians(self.angulo_vertice_grados / 2))
        else:
            boca = self.ancho_cresta_m + (H / 2 if self.tipo == "cipolletti" else 0.0)
        if boca > self.ancho_canal_m * (1 + 1e-9):
            raise ValueError("La lámina de agua es más ancha que el canal")
        return self


class ResultadoVertedero(Entrada):
    caudal_m3_s: float
    ancho_efectivo_m: Optional[float] = None
    caudal_integrado_m3_s: float
    residuo_relativo: float
    velocidad_aproximacion_m_s: float
    carga_velocidad_m: float
    pasos: tuple[str, ...]


def resolver_vertedero(s: SolicitudVertedero) -> ResultadoVertedero:
    if not s.descarga_libre:
        raise ValueError("Abstención: el vertedero ahogado necesita una corrección que este motor no tiene")
    H, c, g = s.carga_m, s.coeficiente_descarga, s.gravedad_m_s2
    r2g = math.sqrt(2 * g)
    be = None
    if s.tipo == "triangular":
        t = math.tan(math.radians(s.angulo_vertice_grados / 2))
        q = 8 / 15 * c * r2g * t * H ** 2.5
        ancho = lambda y: 2 * t * (H - y)  # noqa: E731   y: profundidad bajo la superficie
        formula = "Q = (8/15)·C·√(2g)·tan(θ/2)·H^2,5"
    else:
        n = s.contracciones_laterales if s.tipo == "rectangular" else 2
        base = s.ancho_cresta_m - 0.1 * n * H
        if base <= 0 or (n and H > s.ancho_cresta_m / 3):
            raise ValueError("Abstención: H supera b/3, fuera del rango de la contracción lateral de Francis")
        if s.tipo == "rectangular":
            be = base
            q = 2 / 3 * c * r2g * be * H ** 1.5
            ancho = lambda y: be  # noqa: E731
            formula = "Q = (2/3)·C·√(2g)·(b − 0,1nH)·H^1,5"
        else:
            q = 2 / 3 * c * r2g * s.ancho_cresta_m * H ** 1.5
            ancho = lambda y: base + (H - y) / 2  # noqa: E731   talud 1H:4V a cada lado
            formula = "Q = (2/3)·C·√(2g)·b·H^1,5 (el talud 1:4 compensa las contracciones)"
    # y = u² quita la raíz del integrando
    qi = c * _integral(lambda u: ancho(u * u) * r2g * u * 2 * u, 0.0, math.sqrt(H))
    res = abs(q - qi) / q
    if res > TOL:
        raise ValueError(f"Abstención: la integral por franjas no cierra con la fórmula ({res:.2e})")
    va = q / (s.ancho_canal_m * (s.altura_cresta_m + H))
    hv = va * va / (2 * g)
    if hv > 0.1 * H:
        raise ValueError("Abstención: la carga de velocidad de aproximación supera el 10 % de H; la fórmula sin "
                         "corrección no aplica")
    pasos = (f"{formula} = {q:.6g} m³/s", f"Integral de C·b(y)·√(2gy): {qi:.6g} m³/s (residuo {res:.1e})",
             f"Aproximación: V = {va:.4g} m/s, V²/2g = {hv:.4g} m ({100 * hv / H:.2g} % de H, no incluida)")
    return ResultadoVertedero(caudal_m3_s=q, ancho_efectivo_m=be, caudal_integrado_m3_s=qi, residuo_relativo=res,
                              velocidad_aproximacion_m_s=va, carga_velocidad_m=hv, pasos=pasos)


# ───────── compuerta de fondo ─────────
class SolicitudCompuertaFondo(Entrada):
    propiedades: PropiedadesFluido
    ancho_m: float = Field(gt=0, le=500)
    apertura_m: float = Field(gt=0, le=50)
    profundidad_aguas_arriba_m: float = Field(gt=0, le=200)
    profundidad_aguas_abajo_m: float = Field(ge=0, le=200, description="Tirante del canal aguas abajo (0 si es caída libre)")
    coeficiente_contraccion: float = Field(ge=0.5, le=1.0, description="Cc = y₂/a")
    fuente_coeficiente: str = Field(min_length=3, max_length=240)

    @model_validator(mode="after")
    def _geom(self):
        if self.apertura_m >= self.profundidad_aguas_arriba_m:
            raise ValueError("La apertura debe ser menor que la profundidad aguas arriba: la compuerta no toca el agua")
        return self


class ResultadoCompuertaFondo(Entrada):
    caudal_m3_s: float
    profundidad_vena_contraida_m: float
    velocidad_vena_m_s: float
    froude_vena: float
    profundidad_conjugada_m: float = Field(description="Tirante aguas abajo desde el que se ahoga la vena")
    coeficiente_descarga_equivalente: float = Field(description="Cd en Q = Cd·b·a·√(2g·y₁)")
    fuerza_sobre_compuerta_n: float = Field(description="Por cantidad de movimiento, hacia aguas abajo")
    fuerza_hidrostatica_n: float = Field(description="½ρgb(y₁ − a)², como referencia superior")
    residuo_energia_relativo: float
    pasos: tuple[str, ...]


def resolver_compuerta_fondo(s: SolicitudCompuertaFondo) -> ResultadoCompuertaFondo:
    rho, g = s.propiedades.densidad_kg_m3, s.propiedades.gravedad_m_s2
    b, a, y1, y2 = s.ancho_m, s.apertura_m, s.profundidad_aguas_arriba_m, s.coeficiente_contraccion * s.apertura_m
    q = y1 * y2 * math.sqrt(2 * g / (y1 + y2))
    v1, v2 = q / y1, q / y2
    e1, e2 = y1 + v1 * v1 / (2 * g), y2 + v2 * v2 / (2 * g)
    res = abs(e1 - e2) / e1
    if res > TOL:
        raise ValueError(f"Abstención: la energía específica no se conserva bajo la compuerta ({res:.2e})")
    fr = v2 / math.sqrt(g * y2)
    if fr <= 1:
        raise ValueError("Abstención: la vena contraída no es supercrítica; la compuerta no controla el flujo")
    yc = y2 / 2 * (math.sqrt(1 + 8 * fr * fr) - 1)
    if s.profundidad_aguas_abajo_m > yc:
        raise ValueError(f"Abstención: con {s.profundidad_aguas_abajo_m:g} m aguas abajo la vena se ahoga (conjugada "
                         f"{yc:.4g} m); la fórmula de descarga libre no aplica")
    F = rho * g * b * (y1 * y1 - y2 * y2) / 2 - rho * q * b * (v2 - v1)
    pasos = (f"y₂ = Cc·a = {y2:.5g} m; q = y₁y₂√(2g/(y₁ + y₂)) = {q:.6g} m²/s; Q = {q * b:.6g} m³/s",
             f"Energía específica: {e1:.6g} m arriba, {e2:.6g} m en la vena (residuo {res:.1e})",
             f"Fr₂ = {fr:.4g}; conjugada {yc:.4g} m: descarga libre",
             f"Cantidad de movimiento: fuerza sobre la compuerta = {F:.6g} N")
    return ResultadoCompuertaFondo(caudal_m3_s=q * b, profundidad_vena_contraida_m=y2, velocidad_vena_m_s=v2,
                                   froude_vena=fr, profundidad_conjugada_m=yc,
                                   coeficiente_descarga_equivalente=q / (a * math.sqrt(2 * g * y1)),
                                   fuerza_sobre_compuerta_n=F,
                                   fuerza_hidrostatica_n=rho * g * b * (y1 - a) ** 2 / 2,
                                   residuo_energia_relativo=res, pasos=pasos)
