"""Propiedades del agua líquida pura por temperatura (#1242, punto 1), con las formulaciones de IAPWS.

- Densidad y viscosidad a 0,1 MPa: IAPWS SR6-08(2011), ecuaciones 2 y 7, tablas 1 y 5.
- Presión de vapor y densidad del líquido saturado: IAPWS SR1-86(1992), ecuaciones 1 y 2.
- Tensión superficial agua–vapor: IAPWS R1-76(2014).
Los coeficientes se copiaron de esos documentos y las pruebas reproducen sus valores de control.

Verificación en cada respuesta (#1245): la densidad a 0,1 MPa contra la del líquido saturado, que es otra ecuación.
"""
from __future__ import annotations

import math

from pydantic import Field

from .calculos import G_ESTANDAR, Entrada, PropiedadesFluido

FUENTE = "IAPWS SR6-08(2011), SR1-86(1992) y R1-76(2014), agua pura a 0,1 MPa"
_R, _TR, _P0, _TA, _TB = 461.51805, 10.0, 1.0e5, 593.0, 232.0
_A5 = 1.93763157e-2
_A = ((4, 6.74458446e3), (5, -2.22521604e5), (7, 1.00231247e8), (8, -1.63552118e9), (9, 8.32299658e9))
_B = ((1, 5.78545292e-3), (2, -1.53195665e-2), (3, 3.11337859e-2), (4, -4.23546241e-2), (5, 3.38713507e-2),
      (6, -1.19946761e-2))
_MU = ((280.68, -1.9), (511.45, -7.7), (61.131, -19.6), (0.45903, -40.0))
_TC, _PC, _RHOC = 647.096, 22.064e6, 322.0
_PV = ((1, -7.85951783), (1.5, 1.84408259), (3, -11.7866497), (3.5, 22.6807411), (4, -15.9618719), (7.5, 1.80122502))
_RS = ((1 / 3, 1.99274064), (2 / 3, 1.09965342), (5 / 3, -0.510839303), (16 / 3, -1.75493479), (43 / 3, -45.5170352),
       (110 / 3, -6.74694450e5))
TOL_DENSIDAD = 2e-4    # la compresibilidad entre la saturación y 0,1 MPa vale ~5e-5


def densidad(t_k: float) -> float:
    a, b = _TR / (_TA - t_k), _TR / (t_k - _TB)
    return _P0 / (_R * _TR * (_A5 + sum(c * a ** n for n, c in _A) + sum(c * b ** m for m, c in _B)))


def viscosidad(t_k: float) -> float:
    return 1e-6 * sum(a * (t_k / 300) ** b for a, b in _MU)


def presion_vapor(t_k: float) -> float:
    tau = 1 - t_k / _TC
    return _PC * math.exp(_TC / t_k * sum(a * tau ** n for n, a in _PV))


def densidad_saturada(t_k: float) -> float:
    tau = 1 - t_k / _TC
    return _RHOC * (1 + sum(b * tau ** n for n, b in _RS))


def tension_superficial(t_k: float) -> float:
    tau = 1 - t_k / _TC
    return 0.2358 * tau ** 1.256 * (1 - 0.625 * tau)


class SolicitudAgua(Entrada):
    temperatura_c: float = Field(ge=0.01, le=99.0, description="Agua líquida a presión cercana a la atmosférica")
    gravedad_m_s2: float = Field(default=G_ESTANDAR, ge=9.7, le=9.9)


class ResultadoAgua(Entrada):
    propiedades: PropiedadesFluido = Field(description="Lista para usar en los demás endpoints de /fluidos")
    peso_especifico_n_m3: float
    viscosidad_cinematica_m2_s: float
    tension_superficial_n_m: float
    presion_vapor_pa_abs: float
    densidad_saturada_kg_m3: float = Field(description="Por SR1-86, camino independiente")
    residuo_relativo_densidad: float
    pasos: tuple[str, ...]


def resolver_agua(s: SolicitudAgua) -> ResultadoAgua:
    t = s.temperatura_c + 273.15
    rho, mu, pv, sig, rs = densidad(t), viscosidad(t), presion_vapor(t), tension_superficial(t), densidad_saturada(t)
    res = abs(rho - rs) / rs
    if res > TOL_DENSIDAD:
        raise ValueError(f"Abstención: las dos formulaciones de densidad no coinciden ({res:.2e})")
    pasos = (f"T = {t:.2f} K; ρ = {rho:.3f} kg/m³ (SR6) contra {rs:.3f} (SR1-86), diferencia {res:.1e}",
             f"μ = {mu:.4e} Pa·s; ν = μ/ρ = {mu / rho:.4e} m²/s; γ = ρg = {rho * s.gravedad_m_s2:.1f} N/m³",
             f"pv = {pv:.1f} Pa abs; σ = {sig:.5f} N/m")
    return ResultadoAgua(
        propiedades=PropiedadesFluido(densidad_kg_m3=rho, viscosidad_dinamica_pa_s=mu, gravedad_m_s2=s.gravedad_m_s2,
                                      fuente_propiedades=f"{FUENTE}, a {s.temperatura_c:g} °C"),
        peso_especifico_n_m3=rho * s.gravedad_m_s2, viscosidad_cinematica_m2_s=mu / rho, tension_superficial_n_m=sig,
        presion_vapor_pa_abs=pv, densidad_saturada_kg_m3=rs, residuo_relativo_densidad=res, pasos=pasos)
