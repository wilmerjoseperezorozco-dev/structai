"""Fuerza de un chorro libre sobre una placa o un álabe, fijos o móviles (#1324, punto 3 de #1242).

Volumen de control que se mueve con el sólido a velocidad u en la dirección del chorro (+x). El chorro entra a presión
atmosférica con velocidad relativa w = V − u; las salidas también están a presión atmosférica.
- Placa lisa e inclinada θ con el chorro: sin fricción no hay fuerza a lo largo de la placa; el caudal se divide en dos.
- Álabe con una salida desviada β: la velocidad relativa de salida es k·w (k = 1 sin fricción).
- Un solo sólido móvil recibe ρ·A·w; una serie (rueda) intercepta todo el caudal, ρ·A·V.

Verificación independiente (#1245): balance de energía en ejes fijos. La potencia que trae el chorro debe ser la que recibe
el sólido (F·u), más la cinética de las salidas con su velocidad absoluta, más la disipada en el álabe.
"""
from __future__ import annotations

import math
from typing import Literal, Optional

from pydantic import Field, model_validator

from .calculos import VELOCIDAD_MAX, Entrada, PropiedadesFluido

TOL = 1e-9


class SolicitudChorro(Entrada):
    propiedades: PropiedadesFluido
    solido: Literal["placa", "alabe"]
    diametro_chorro_m: float = Field(gt=0, le=5)
    velocidad_chorro_m_s: float = Field(gt=0, le=VELOCIDAD_MAX, description="V absoluta, en +x")
    velocidad_solido_m_s: float = Field(ge=0, le=VELOCIDAD_MAX, description="u en +x; 0 si está fijo")
    serie: bool = Field(description="true: rueda o serie de placas o álabes que recibe todo el caudal")
    angulo_placa_grados: Optional[float] = Field(None, ge=5, le=90, description="Entre el chorro y la placa; 90 = perpendicular")
    angulo_desvio_grados: Optional[float] = Field(None, gt=0, le=180, description="Álabe: giro del chorro; 180 lo devuelve")
    relacion_velocidad_salida: Optional[float] = Field(None, gt=0, le=1, description="Álabe: k = w salida / w entrada")

    @model_validator(mode="after")
    def _datos(self):
        placa = self.solido == "placa"
        if (self.angulo_placa_grados is not None) != placa:
            raise ValueError("angulo_placa_grados va solo con la placa, y es obligatorio con ella")
        if any((x is not None) == placa for x in (self.angulo_desvio_grados, self.relacion_velocidad_salida)):
            raise ValueError("angulo_desvio_grados y relacion_velocidad_salida van solo con el álabe, y son obligatorios con él")
        if self.serie and self.velocidad_solido_m_s == 0:
            raise ValueError("La serie solo tiene sentido con el sólido en movimiento")
        return self


class SalidaChorro(Entrada):
    caudal_masico_kg_s: float
    velocidad_relativa_x_m_s: float
    velocidad_relativa_y_m_s: float
    velocidad_absoluta_x_m_s: float
    velocidad_absoluta_y_m_s: float


class ResultadoChorro(Entrada):
    velocidad_relativa_m_s: float
    caudal_chorro_m3_s: float
    caudal_masico_interceptado_kg_s: float
    salidas: tuple[SalidaChorro, ...]
    fuerza_sobre_solido_x_n: float = Field(description="Del fluido sobre el sólido")
    fuerza_sobre_solido_y_n: float
    fuerza_sobre_solido_n: float
    reaccion_x_n: float = Field(description="La que sostiene el sólido: contraria a la del fluido")
    reaccion_y_n: float
    potencia_w: float = Field(description="F·u; 0 si está fijo")
    rendimiento: Optional[float] = Field(None, description="Potencia / potencia cinética del chorro; solo si se mueve")
    potencia_disipada_w: float
    residuo_energia: float
    pasos: tuple[str, ...]


def resolver_chorro(s: SolicitudChorro) -> ResultadoChorro:
    rho, V, u = s.propiedades.densidad_kg_m3, s.velocidad_chorro_m_s, s.velocidad_solido_m_s
    if u >= V:
        raise ValueError("Abstención: el sólido va tan rápido o más que el chorro; el chorro no lo alcanza")
    A = math.pi * s.diametro_chorro_m ** 2 / 4
    w = V - u
    m = rho * A * (V if s.serie else w)
    if s.solido == "placa":
        th = math.radians(s.angulo_placa_grados)
        c, sn = math.cos(th), math.sin(th)
        ramas = [(m * (1 + c) / 2, w * c, w * sn)]              # a favor de la placa
        ramas.append((m * (1 - c) / 2, -w * c, -w * sn))        # en contra
        k = 1.0
        # solo hay fuerza normal a la placa: n = (sen θ, −cos θ)
        Fn = m * w * sn
        Fx, Fy = Fn * sn, -Fn * c
        regla = f"Placa: F = ṁ·w·sen θ = {Fn:.6g} N, normal a la placa; el caudal se divide {50 * (1 + c):.4g} % y {50 * (1 - c):.4g} %"
    else:
        b, k = math.radians(s.angulo_desvio_grados), s.relacion_velocidad_salida
        ramas = [(m, k * w * math.cos(b), k * w * math.sin(b))]
        Fx, Fy = m * w * (1 - k * math.cos(b)), -m * k * w * math.sin(b)
        regla = f"Álabe: Fx = ṁ·w·(1 − k·cos β) = {Fx:.6g} N; Fy = −ṁ·k·w·sen β = {Fy:.6g} N"
    # energía en ejes fijos
    entra = m * V * V / 2
    sale = sum(q * ((vx + u) ** 2 + vy * vy) / 2 for q, vx, vy in ramas)
    disipada = m * w * w * (1 - k * k) / 2
    P = Fx * u
    res = abs(entra - sale - disipada - P) / entra
    # cantidad de movimiento vectorial con las ramas
    res_m = max(abs(m * w - sum(q * vx for q, vx, _ in ramas) - Fx), abs(-sum(q * vy for q, _, vy in ramas) - Fy)) / (m * w)
    if max(res, res_m) > TOL:
        raise ValueError(f"Abstención: no cierra el balance de energía ({res:.2e}) o el de cantidad de movimiento ({res_m:.2e})")
    cin = rho * A * V ** 3 / 2
    pasos = (f"w = V − u = {w:.5g} m/s; ṁ = ρ·A·{'V (serie)' if s.serie else 'w'} = {m:.6g} kg/s", regla,
             f"Potencia F·u = {P:.6g} W",
             f"Energía en ejes fijos: entra {entra:.6g} W = sólido {P:.6g} + salidas {sale:.6g} + disipada {disipada:.6g} "
             f"(residuo {res:.1e})")
    return ResultadoChorro(
        velocidad_relativa_m_s=w, caudal_chorro_m3_s=A * V, caudal_masico_interceptado_kg_s=m,
        salidas=tuple(SalidaChorro(caudal_masico_kg_s=q, velocidad_relativa_x_m_s=vx, velocidad_relativa_y_m_s=vy,
                                   velocidad_absoluta_x_m_s=vx + u, velocidad_absoluta_y_m_s=vy) for q, vx, vy in ramas),
        fuerza_sobre_solido_x_n=Fx, fuerza_sobre_solido_y_n=Fy, fuerza_sobre_solido_n=math.hypot(Fx, Fy), reaccion_x_n=-Fx,
        reaccion_y_n=-Fy, potencia_w=P, rendimiento=P / cin if u else None, potencia_disipada_w=disipada,
        residuo_energia=max(res, res_m), pasos=pasos)
