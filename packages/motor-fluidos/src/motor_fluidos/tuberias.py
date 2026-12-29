"""Pérdidas en tuberías a presión (#1242 F2): Darcy-Weisbach con f laminar o de Colebrook-White y pérdidas menores.

Resuelve los tres problemas clásicos: la pérdida (Q y D dados), el caudal (h y D dados) y el diámetro (h y Q dados).

Verificación independiente (#1245):
- turbulento: f por Newton sobre 1/√f contra la solución cerrada de Colebrook con la función omega de Wright;
- laminar: el caudal se recupera integrando el perfil parabólico de Poiseuille que produce esa pérdida;
- caudal y diámetro: la pérdida recalculada debe dar la disponible; si cae en el salto laminar–turbulento, abstención.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Literal, Optional

from pydantic import Field, model_validator
from scipy.special import wrightomega

from .calculos import CAUDAL_MAX, Entrada, PropiedadesFluido, _gauss

_RUTA = str(Path(__file__).resolve().parents[3] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)
from contrato_motor import hazen_williams as _hw  # noqa: E402

RE_LAMINAR = 2000.0        # debajo: f = 64/Re
RE_TURBULENTO = 4000.0     # entre los dos: transición, f no está definido por la teoría
RUGOSIDAD_REL_MAX = 0.05   # límite del diagrama de Moody
D_MIN, D_MAX = 1e-3, 20.0
Q_MIN = 1e-12
TOL_F = 1e-9
TOL_H = 1e-8


class PerdidaMenor(Entrada):
    descripcion: str = Field(min_length=1, max_length=80)
    k: float = Field(ge=0, le=1000, description="Coeficiente K sobre V²/2g de esta tubería")
    cantidad: int = Field(ge=1, le=1000)


class SolicitudTuberia(Entrada):
    propiedades: PropiedadesFluido
    fluido_newtoniano: bool = Field(description="Declaración obligatoria: con false el motor se abstiene")
    incognita: Literal["perdida", "caudal", "diametro"]
    longitud_m: float = Field(gt=0, le=1e6)
    rugosidad_m: float = Field(ge=0, le=0.05, description="ε absoluta")
    fuente_rugosidad: str = Field(min_length=3, max_length=240)
    caudal_m3_s: Optional[float] = Field(None, gt=0, le=CAUDAL_MAX)
    diametro_m: Optional[float] = Field(None, ge=D_MIN, le=D_MAX, description="Interior")
    perdida_disponible_m: Optional[float] = Field(None, gt=0, le=10_000, description="Fricción más menores")
    perdidas_menores: tuple[PerdidaMenor, ...] = Field((), max_length=50)
    fuente_perdidas_menores: Optional[str] = Field(None, min_length=3, max_length=240)
    coeficiente_hazen_williams: Optional[float] = Field(None, ge=40, le=160, description="C, solo para comparar")

    @model_validator(mode="after")
    def _datos(self):
        dados = {"perdida": self.perdida_disponible_m, "caudal": self.caudal_m3_s, "diametro": self.diametro_m}
        if dados[self.incognita] is not None:
            raise ValueError(f"La incógnita es {self.incognita}: no declare también su valor")
        faltan = [k for k, v in dados.items() if k != self.incognita and v is None]
        if faltan:
            raise ValueError(f"Para hallar {self.incognita} faltan datos: {', '.join(faltan)}")
        if self.perdidas_menores and self.fuente_perdidas_menores is None:
            raise ValueError("Declare la fuente de los coeficientes K (fuente_perdidas_menores)")
        return self


class ResultadoTuberia(Entrada):
    caudal_m3_s: float
    diametro_m: float
    velocidad_m_s: float
    reynolds: float
    regimen: Literal["laminar", "transicion", "turbulento"]
    rugosidad_relativa: float
    factor_friccion: float
    factor_friccion_swamee_jain: Optional[float] = Field(None, description="Solo en su rango de validez")
    factor_friccion_laminar_en_transicion: Optional[float] = Field(None, description="64/Re, la otra cota")
    perdida_friccion_m: float
    perdidas_menores_m: float
    perdida_total_m: float
    gradiente_hidraulico: float
    caida_presion_pa: float = Field(description="ρgh por pérdidas, sin cambio de elevación")
    potencia_disipada_w: float
    perdida_hazen_williams_m: Optional[float] = None
    diferencia_hazen_williams: Optional[float] = Field(None, description="(HW − Darcy)/Darcy, solo fricción")
    c_hazen_williams_equivalente: Optional[float] = None
    valor_verificacion: float = Field(description="Turbulento: f por la omega de Wright; laminar: Q del perfil")
    residuo_relativo: float
    pasos: tuple[str, ...]


def colebrook(re: float, rel: float) -> float:
    """f de Colebrook-White por Newton en x = 1/√f: x + 2·log10(ε/3,7D + 2,51x/Re) = 0."""
    a, b, k = rel / 3.7, 2.51 / re, 2 / math.log(10)
    x = 8.0
    for _ in range(100):
        y = a + b * x
        dx = (x + k * math.log(y)) / (1 + k * b / y)
        x -= dx
        if abs(dx) < 1e-14 * x:
            break
    return 1 / (x * x)


def colebrook_wright(re: float, rel: float) -> float:
    """Solución cerrada: con c = 2,51·k/Re, y = c·ω(ε/(3,7D·c) − ln c) y 1/√f = −k·ln y, donde ω + ln ω = z."""
    k = 2 / math.log(10)
    c = 2.51 * k / re
    w = float(wrightomega(rel / 3.7 / c - math.log(c)))
    return 1 / (k * math.log(c * w)) ** 2


def swamee_jain(re: float, rel: float) -> Optional[float]:
    if not (5e3 <= re <= 1e8 and 1e-6 <= rel <= 1e-2):
        return None
    return 0.25 / math.log10(rel / 3.7 + 5.74 / re ** 0.9) ** 2


def _estado(s: SolicitudTuberia, q: float, d: float):
    rho, mu, g = s.propiedades.densidad_kg_m3, s.propiedades.viscosidad_dinamica_pa_s, s.propiedades.gravedad_m_s2
    v = 4 * q / (math.pi * d * d)
    re = rho * v * d / mu
    f = 64 / re if re < RE_LAMINAR else colebrook(re, s.rugosidad_m / d)
    hv = v * v / (2 * g)
    k = sum(p.k * p.cantidad for p in s.perdidas_menores)
    return v, re, f, f * s.longitud_m / d * hv, k * hv


def _biseccion(fun, lo: float, hi: float, objetivo: float, que: str) -> float:
    """fun creciente; bisección en escala logarítmica."""
    if not fun(lo) <= objetivo <= fun(hi):
        raise ValueError(f"Abstención: no hay {que} dentro del dominio del motor que dé la pérdida disponible")
    a, b = math.log(lo), math.log(hi)
    for _ in range(200):
        m = (a + b) / 2
        if fun(math.exp(m)) < objetivo:
            a = m
        else:
            b = m
    x = math.exp((a + b) / 2)
    if abs(fun(x) - objetivo) > TOL_H * objetivo:
        raise ValueError(f"Abstención: la pérdida disponible cae en el salto entre flujo laminar y turbulento; {que} "
                         "no queda definido")
    return x


def resolver_tuberia(s: SolicitudTuberia) -> ResultadoTuberia:
    if not s.fluido_newtoniano:
        raise ValueError("Abstención: Darcy-Weisbach con 64/Re y Colebrook solo vale para fluidos newtonianos")
    rho, mu, g = s.propiedades.densidad_kg_m3, s.propiedades.viscosidad_dinamica_pa_s, s.propiedades.gravedad_m_s2
    q, d = s.caudal_m3_s, s.diametro_m

    def total(qq, dd):
        e = _estado(s, qq, dd)
        return e[3] + e[4]

    if s.incognita == "caudal":
        q = _biseccion(lambda x: total(x, d), Q_MIN, CAUDAL_MAX, s.perdida_disponible_m, "un caudal")
    elif s.incognita == "diametro":
        # la pérdida baja con D: se busca en 1/D para tener una función creciente
        # Colebrook no vale con ε/D > 0,05: el intervalo no puede entrar ahí (#1242)
        d_min = max(D_MIN, s.rugosidad_m / RUGOSIDAD_REL_MAX * (1 + 1e-12))
        d = 1 / _biseccion(lambda x: total(q, 1 / x), 1 / D_MAX, 1 / d_min, s.perdida_disponible_m, "un diámetro")
    v, re, f, hf, hm = _estado(s, q, d)
    rel = s.rugosidad_m / d
    if rel > RUGOSIDAD_REL_MAX:
        raise ValueError(f"Abstención: ε/D = {rel:.3g} supera {RUGOSIDAD_REL_MAX:g}, fuera del diagrama de Moody")
    if v > 100:
        raise ValueError(f"Abstención: V = {v:.4g} m/s está fuera del rango razonable de una tubería a presión")

    if re < RE_LAMINAR:
        regimen, r = "laminar", d / 2
        # u(y) = ρg·hf·(R² − y²)/(4μL); Q = ∫u·2πy dy
        ver = _gauss(lambda y: rho * g * hf * (r * r - y * y) / (4 * mu * s.longitud_m) * 2 * math.pi * y, 0.0, r)
        res = abs(ver - q) / q
        paso_v = f"Perfil de Poiseuille integrado: Q = {ver:.6g} m³/s (residuo {res:.1e})"
        paso_f = f"Laminar: f = 64/Re = {f:.5g}"
    else:
        regimen = "transicion" if re < RE_TURBULENTO else "turbulento"
        ver = colebrook_wright(re, rel)
        res = abs(ver - f) / f
        paso_v = f"Colebrook en forma cerrada (omega de Wright): f = {ver:.6g} (residuo {res:.1e})"
        paso_f = f"Colebrook-White con ε/D = {rel:.4g}: f = {f:.5g}"
    if res > TOL_F:
        raise ValueError(f"Abstención: la verificación del factor de fricción no cierra ({res:.2e})")

    hw = dif = None
    c_eq = _hw.coeficiente_equivalente(hf, q, s.longitud_m, d)
    if s.coeficiente_hazen_williams is not None:
        hw = _hw.perdida_m(q, s.longitud_m, s.coeficiente_hazen_williams, d)
        dif = (hw - hf) / hf
    h = hf + hm
    pasos = (f"V = 4Q/(πD²) = {v:.5g} m/s; Re = ρVD/μ = {re:.5g} ({regimen})", paso_f, paso_v,
             f"hf = f·(L/D)·V²/2g = {hf:.5g} m; menores ΣK·V²/2g = {hm:.5g} m; total = {h:.5g} m")
    return ResultadoTuberia(
        caudal_m3_s=q, diametro_m=d, velocidad_m_s=v, reynolds=re, regimen=regimen, rugosidad_relativa=rel,
        factor_friccion=f, factor_friccion_swamee_jain=swamee_jain(re, rel),
        factor_friccion_laminar_en_transicion=64 / re if regimen == "transicion" else None,
        perdida_friccion_m=hf, perdidas_menores_m=hm, perdida_total_m=h, gradiente_hidraulico=hf / s.longitud_m,
        caida_presion_pa=rho * g * h, potencia_disipada_w=rho * g * q * h, perdida_hazen_williams_m=hw,
        diferencia_hazen_williams=dif,
        c_hazen_williams_equivalente=c_eq if s.coeficiente_hazen_williams is not None else None,
        valor_verificacion=ver, residuo_relativo=res, pasos=pasos)
