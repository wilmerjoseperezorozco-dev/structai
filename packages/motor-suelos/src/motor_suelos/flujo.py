"""Flujo de agua en suelos 1D (#1243 F2): Darcy, permeámetros, permeabilidad equivalente y filtración vertical.

- Permeámetro de carga constante: k = V·L/(A·h·t). Verificación: Darcy de vuelta, Q = k·(h/L)·A = V/t.
- Permeámetro de carga variable: k = a·L/(A·t)·ln(h1/h2). Verificación: se integra dh/dt = −k·A·h/(a·L) con
  Runge-Kutta 4 desde h1 durante t y debe llegar a h2.
- Estratos: kh = Σkᵢhᵢ/H (flujo paralelo) y kv = H/Σ(hᵢ/kᵢ) (en serie). Verificación: en serie, Σ pérdidas por estrato =
  pérdida total; en paralelo, Σ caudales por estrato = kh·i·H.
- Filtración vertical por estratos entre una lámina de agua sobre la superficie y una carga piezométrica en la base:
  carga h(z), u = γw·(h − elevación), σ y σ′. Verificación: σ′ también por pesos efectivos con fuerza de filtración,
  σ′ = γw·lámina·0 + Σ(γ′ ± i·γw)·Δz (+ hacia abajo, − hacia arriba), sin pasar por u. Gradiente crítico
  ic = γ′/γw y factor ic/i en cada estrato con flujo ascendente (sifonamiento).
"""
from __future__ import annotations

import math
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

TOL_REL = 1e-9
PASOS_RK4 = 2000


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


# ───────── permeámetros ─────────
class SolicitudPermeametro(_Modelo):
    tipo: Literal["carga_constante", "carga_variable"]
    longitud_muestra_m: float = Field(gt=0, le=2)
    area_muestra_m2: float = Field(gt=0, le=1)
    tiempo_s: float = Field(gt=0, le=1e7)
    volumen_recogido_m3: Optional[float] = Field(None, gt=0, le=10, description="Carga constante")
    carga_m: Optional[float] = Field(None, gt=0, le=20, description="Carga constante: diferencia de niveles")
    area_tubo_m2: Optional[float] = Field(None, gt=0, le=1, description="Carga variable: área de la bureta")
    carga_inicial_m: Optional[float] = Field(None, gt=0, le=20)
    carga_final_m: Optional[float] = Field(None, gt=0, le=20)
    fuente_datos: str = Field(min_length=3, max_length=240)

    @model_validator(mode="after")
    def _datos(self):
        cc = (self.volumen_recogido_m3, self.carga_m)
        cv = (self.area_tubo_m2, self.carga_inicial_m, self.carga_final_m)
        if self.tipo == "carga_constante" and (None in cc or any(x is not None for x in cv)):
            raise ValueError("Carga constante: volumen_recogido_m3 y carga_m, sin datos de carga variable")
        if self.tipo == "carga_variable":
            if None in cv or any(x is not None for x in cc):
                raise ValueError("Carga variable: area_tubo_m2, carga_inicial_m y carga_final_m, sin datos de carga constante")
            if self.carga_final_m >= self.carga_inicial_m:
                raise ValueError("En carga variable la carga final debe ser menor que la inicial")
        return self


class ResultadoPermeametro(_Modelo):
    permeabilidad_m_s: float
    gradiente_inicial: float
    caudal_m3_s: float = Field(description="Carga constante: V/t; variable: caudal inicial k·i·A")
    verificacion_valor: float = Field(description="Constante: Q = k·i·A; variable: h2 integrado por RK4")
    residuo: float
    verificacion: str
    pasos: tuple[str, ...]


def resolver_permeametro(s: SolicitudPermeametro) -> ResultadoPermeametro:
    L, A, t = s.longitud_muestra_m, s.area_muestra_m2, s.tiempo_s
    if s.tipo == "carga_constante":
        k = s.volumen_recogido_m3 * L / (A * s.carga_m * t)
        q = s.volumen_recogido_m3 / t
        ver = k * (s.carga_m / L) * A
        res = abs(ver - q) / q
        i0 = s.carga_m / L
        pasos = (f"k = V·L/(A·h·t) = {s.volumen_recogido_m3:g}·{L:g}/({A:g}·{s.carga_m:g}·{t:g}) = {k:.4e} m/s",
                 f"Darcy de vuelta: Q = k·(h/L)·A = {ver:.4e} m³/s; V/t = {q:.4e} m³/s")
        texto = "Darcy de vuelta: k·i·A contra V/t"
    else:
        a, h1, h2 = s.area_tubo_m2, s.carga_inicial_m, s.carga_final_m
        k = a * L / (A * t) * math.log(h1 / h2)
        c = k * A / (a * L)
        h, dt = h1, t / PASOS_RK4
        for _ in range(PASOS_RK4):
            k1 = -c * h
            k2 = -c * (h + dt * k1 / 2)
            k3 = -c * (h + dt * k2 / 2)
            k4 = -c * (h + dt * k3)
            h += dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6
        ver, res, i0, q = h, abs(h - h2) / h2, h1 / L, k * h1 / L * A
        pasos = (f"k = a·L/(A·t)·ln(h1/h2) = {a:g}·{L:g}/({A:g}·{t:g})·ln({h1:g}/{h2:g}) = {k:.4e} m/s",
                 f"Integración RK4 de dh/dt = −k·A·h/(a·L) en {PASOS_RK4} pasos: h(t) = {h:.6g} m (medida {h2:g} m)")
        texto = "Integración numérica (RK4) de la ecuación diferencial del ensayo, contra la carga final medida"
    if res > 1e-7:
        raise ValueError(f"Abstención: la verificación del permeámetro no cierra (residuo {res:.2e})")
    return ResultadoPermeametro(permeabilidad_m_s=k, gradiente_inicial=i0, caudal_m3_s=q, verificacion_valor=ver,
                                residuo=res, verificacion=texto, pasos=pasos)


# ───────── estratos y filtración vertical ─────────
class EstratoFlujo(_Modelo):
    espesor_m: float = Field(gt=0, le=200)
    permeabilidad_vertical_m_s: float = Field(gt=0, le=1)
    permeabilidad_horizontal_m_s: float = Field(gt=0, le=1)
    peso_especifico_saturado_kn_m3: float = Field(ge=9.7, le=30)
    fuente_datos: str = Field(min_length=3, max_length=240)


class SolicitudFiltracion(_Modelo):
    estratos: tuple[EstratoFlujo, ...] = Field(min_length=1, max_length=50)
    lamina_agua_superior_m: float = Field(ge=0, le=100, description="Agua sobre la superficie del perfil saturado")
    carga_piezometrica_base_m: float = Field(ge=0, le=300,
                                             description="Altura del agua en un piezómetro en la base, medida desde la base")
    peso_especifico_agua_kn_m3: float = Field(ge=9.7, le=10.2)
    gradiente_horizontal: Optional[float] = Field(None, gt=0, le=10,
                                                  description="Si se da, caudal horizontal por estrato (paralelo)")

    @model_validator(mode="after")
    def _gamma(self):
        if any(e.peso_especifico_saturado_kn_m3 <= self.peso_especifico_agua_kn_m3 for e in self.estratos):
            raise ValueError("γsat debe superar a γw (γ′ > 0)")
        return self


class PuntoFiltracion(_Modelo):
    profundidad_m: float
    carga_total_m: float = Field(description="Respecto a la base del perfil")
    presion_poros_kn_m2: float
    esfuerzo_total_kn_m2: float
    esfuerzo_efectivo_kn_m2: float
    esfuerzo_efectivo_independiente_kn_m2: float


class EstratoResultado(_Modelo):
    indice: int
    perdida_carga_m: float
    gradiente: float
    gradiente_critico: float
    factor_seguridad_sifonamiento: Optional[float] = Field(None, description="Solo con flujo ascendente: ic/i")
    caudal_horizontal_m3_s_m: Optional[float] = Field(None, description="Por metro de ancho, con el gradiente horizontal")


class ResultadoFiltracion(_Modelo):
    direccion: Literal["descendente", "ascendente", "sin_flujo"]
    permeabilidad_vertical_equivalente_m_s: float
    permeabilidad_horizontal_equivalente_m_s: float
    caudal_vertical_m3_s_m2: float = Field(description="Velocidad de descarga v = kv·Δh/H")
    estratos: tuple[EstratoResultado, ...]
    puntos: tuple[PuntoFiltracion, ...]
    sifonamiento: bool = Field(description="σ′ ≤ 0 en algún punto con flujo ascendente")
    residuo_serie: float
    residuo_paralelo: Optional[float]
    residuo_efectivo_kn_m2: float
    pasos: tuple[str, ...]


def resolver_filtracion(s: SolicitudFiltracion) -> ResultadoFiltracion:
    gw = s.peso_especifico_agua_kn_m3
    H = sum(e.espesor_m for e in s.estratos)
    kv = H / sum(e.espesor_m / e.permeabilidad_vertical_m_s for e in s.estratos)
    kh = sum(e.permeabilidad_horizontal_m_s * e.espesor_m for e in s.estratos) / H
    h_sup, h_base = H + s.lamina_agua_superior_m, s.carga_piezometrica_base_m
    dh = h_sup - h_base                                   # > 0 descendente
    v = kv * dh / H
    perdidas = [v * e.espesor_m / e.permeabilidad_vertical_m_s for e in s.estratos]
    res_serie = abs(sum(perdidas) - dh) / max(abs(dh), 1e-12) if dh else 0.0
    if res_serie > 1e-9:
        raise ValueError(f"Abstención: las pérdidas por estrato no suman la pérdida total (residuo {res_serie:.2e})")
    res_par = None
    if s.gradiente_horizontal is not None:
        qs = [e.permeabilidad_horizontal_m_s * s.gradiente_horizontal * e.espesor_m for e in s.estratos]
        res_par = abs(sum(qs) - kh * s.gradiente_horizontal * H) / (kh * s.gradiente_horizontal * H)
    direccion = "sin_flujo" if abs(dh) < 1e-12 else ("descendente" if dh > 0 else "ascendente")
    estratos, puntos = [], []
    z, h, sigma, sig_ef = 0.0, h_sup, gw * s.lamina_agua_superior_m, 0.0
    u0 = gw * (h - H)
    puntos.append(PuntoFiltracion(profundidad_m=0.0, carga_total_m=h, presion_poros_kn_m2=u0, esfuerzo_total_kn_m2=sigma,
                                  esfuerzo_efectivo_kn_m2=sigma - u0, esfuerzo_efectivo_independiente_kn_m2=0.0))
    sifon, res_ef = False, abs(sigma - u0)
    for k, (e, p) in enumerate(zip(s.estratos, perdidas)):
        i = p / e.espesor_m                              # + descendente
        gp = e.peso_especifico_saturado_kn_m3 - gw
        ic = gp / gw
        fs = ic / abs(i) if i < 0 else None
        qh = e.permeabilidad_horizontal_m_s * s.gradiente_horizontal * e.espesor_m if s.gradiente_horizontal else None
        estratos.append(EstratoResultado(indice=k, perdida_carga_m=p, gradiente=abs(i), gradiente_critico=ic,
                                         factor_seguridad_sifonamiento=fs, caudal_horizontal_m3_s_m=qh))
        z += e.espesor_m
        h -= p
        sigma += e.peso_especifico_saturado_kn_m3 * e.espesor_m
        sig_ef += (gp + i * gw) * e.espesor_m
        u = gw * (h - (H - z))
        res_ef = max(res_ef, abs(sigma - u - sig_ef) / max(abs(sigma), 1.0))
        if sigma - u <= 1e-9 and direccion == "ascendente":
            sifon = True
        puntos.append(PuntoFiltracion(profundidad_m=z, carga_total_m=h, presion_poros_kn_m2=u, esfuerzo_total_kn_m2=sigma,
                                      esfuerzo_efectivo_kn_m2=sigma - u, esfuerzo_efectivo_independiente_kn_m2=sig_ef))
    if res_ef > TOL_REL * 10:
        raise ValueError(f"Abstención: σ − u no cierra con σ′ por pesos efectivos y fuerza de filtración ({res_ef:.2e})")
    pasos = (f"kv = H/Σ(hᵢ/kᵢ) = {kv:.4e} m/s; kh = Σkᵢhᵢ/H = {kh:.4e} m/s",
             f"Carga arriba {h_sup:g} m, en la base {h_base:g} m (desde la base): Δh = {dh:g} m, flujo {direccion}",
             f"v = kv·Δh/H = {v:.4e} m/s; pérdida por estrato Δhᵢ = v·hᵢ/kᵢ (Σ = {sum(perdidas):.6g} m)",
             "u = γw·(h − elevación); σ′ = σ − u, comparado con Σ(γ′ ± i·γw)·hᵢ",
             "Flujo ascendente: ic = γ′/γw y FS = ic/i por estrato" + ("; HAY SIFONAMIENTO (σ′ ≤ 0)" if sifon else ""))
    return ResultadoFiltracion(direccion=direccion, permeabilidad_vertical_equivalente_m_s=kv,
                               permeabilidad_horizontal_equivalente_m_s=kh, caudal_vertical_m3_s_m2=abs(v),
                               estratos=tuple(estratos), puntos=tuple(puntos), sifonamiento=sifon, residuo_serie=res_serie,
                               residuo_paralelo=res_par, residuo_efectivo_kn_m2=res_ef, pasos=pasos)
