"""Compresibilidad y consolidación 1D (#1243 F3, punto 5).

Asentamiento primario de un estrato compresible dividido en subcapas, con la curva e–log σ′ bilineal (Cr hasta σ′p,
Cc después):
  s = H/(1 + e0) · [Cr·log(min(σ′f, σ′p)/σ′0) + Cc·log(σ′f/max(σ′0, σ′p))]  (cada término solo si aplica).
Tiempo (Terzaghi): U(Tv) = 1 − Σ 2/M²·exp(−M²·Tv), M = π(2m + 1)/2, Tv = cv·t/Hdr².
Secundaria: s_s = Cα·H/(1 + e0)·log(t/tp) para t > tp, con tp el tiempo de U = 95 %. H es el espesor inicial: por conservación de
sólidos H/(1 + e0) = Hp/(1 + ep), con Hp y ep al final de la primaria. H/(1 + ep) mezclaba los dos estados y daba de más (#1243).

Verificación independiente (#1245):
- el asentamiento se recalcula caminando la curva e–log σ′ (e en σ′0, en σ′p y en σ′f) y sumando Δe/(1 + e0)·h;
- U(t) se compara con la solución numérica de ∂u/∂t = cv·∂²u/∂z² por Crank-Nicolson (exceso de presión inicial
  uniforme), integrando u en el espesor. Si la diferencia pasa de 0,5 %, el motor se abstiene.
"""
from __future__ import annotations

import math
from typing import Literal, Optional

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

TOL_CURVA = 1e-9
TOL_TIEMPO = 5e-3
TV_95 = None   # se calcula al cargar el módulo


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


def grado_consolidacion(tv: float) -> float:
    if tv <= 0:
        return 0.0
    if tv < 1e-4:                               # serie lenta: U = √(4Tv/π) para Tv pequeño
        return math.sqrt(4 * tv / math.pi)
    u = 1.0
    for m in range(200):
        M = math.pi * (2 * m + 1) / 2
        term = 2 / M ** 2 * math.exp(-M * M * tv)
        u -= term
        if term < 1e-16:
            break
    return u


def tv_de_u(U: float) -> float:
    lo, hi = 0.0, 10.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if grado_consolidacion(mid) < U:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


TV_95 = tv_de_u(0.95)


def _crank_nicolson(tvs: list[float], n: int = 200) -> list[float]:
    """U promedio por diferencias finitas en z/Hdr ∈ [0, 1] con drenaje en 0 y simetría (flujo nulo) en 1."""
    dz = 1.0 / n
    u = np.ones(n + 1)
    u[0] = 0.0
    out, t = [], 0.0
    import scipy.sparse as sp
    from scipy.sparse.linalg import splu
    lap = sp.diags([np.ones(n), -2 * np.ones(n + 1), np.ones(n)], [-1, 0, 1], format="lil")
    lap[n, n - 1] = 2.0                         # flujo nulo en z = 1
    lap = lap.tocsc() / dz ** 2
    I = sp.identity(n + 1, format="csc")
    for tv in sorted(tvs):
        pasos = max(50, int(math.ceil((tv - t) / 1e-4)))
        pasos = min(pasos, 20000)
        dt = (tv - t) / pasos if tv > t else 0.0
        if dt > 0:
            A = (I - 0.5 * dt * lap).tolil(); A[0, :] = 0; A[0, 0] = 1
            B = (I + 0.5 * dt * lap).tolil(); B[0, :] = 0
            lu, B = splu(A.tocsc()), B.tocsc()
            for _ in range(pasos):
                u = lu.solve(B @ u)
        t = tv
        w = np.ones(n + 1); w[0] = w[-1] = 0.5
        out.append(1.0 - float((w * u).sum() * dz))
    orden = sorted(range(len(tvs)), key=lambda k: tvs[k])
    res = [0.0] * len(tvs)
    for k, v in zip(orden, out):
        res[k] = v
    return res


class SolicitudConsolidacion(_Modelo):
    espesor_m: float = Field(gt=0, le=100)
    subcapas: int = Field(ge=1, le=100, description="Divisiones del estrato para el cálculo")
    indice_vacios_inicial: float = Field(gt=0, le=15)
    indice_compresion: float = Field(gt=0, le=10, description="Cc")
    indice_recompresion: float = Field(gt=0, le=2, description="Cr (o Cs)")
    esfuerzo_efectivo_inicial_superior_kn_m2: float = Field(gt=0, le=5000, description="σ′0 en la cara superior")
    peso_especifico_sumergido_kn_m3: float = Field(ge=0, le=20, description="γ′ del estrato (variación de σ′0)")
    presion_preconsolidacion_superior_kn_m2: float = Field(gt=0, le=10000, description="σ′p en la cara superior")
    preconsolidacion: Literal["constante_ocr", "constante_diferencia"] = Field(
        description="Cómo varía σ′p con la profundidad: OCR constante, o σ′p − σ′0 constante")
    incremento_superior_kn_m2: float = Field(gt=0, le=5000, description="Δσ en la cara superior")
    incremento_inferior_kn_m2: float = Field(gt=0, le=5000, description="Δσ en la cara inferior (lineal entre ambas)")
    coeficiente_consolidacion_m2_s: Optional[float] = Field(None, gt=0, le=1e-2, description="cv, para el tiempo")
    drenaje: Optional[Literal["simple", "doble"]] = None
    tiempos_s: tuple[float, ...] = Field(default=(), max_length=30)
    indice_compresion_secundaria: Optional[float] = Field(None, gt=0, le=0.5, description="Cα")
    tiempo_servicio_s: Optional[float] = Field(None, gt=0, le=1e10)
    fuente_datos: str = Field(min_length=3, max_length=240)

    @model_validator(mode="after")
    def _datos(self):
        if self.indice_recompresion >= self.indice_compresion:
            raise ValueError("Cr debe ser menor que Cc")
        if self.presion_preconsolidacion_superior_kn_m2 < self.esfuerzo_efectivo_inicial_superior_kn_m2 * (1 - 1e-6):
            raise ValueError("Abstención: σ′p < σ′0; el suelo no puede estar subconsolidado en equilibrio (revise los "
                             "datos o la presión de poros en exceso)")
        tiempo = (self.coeficiente_consolidacion_m2_s, self.drenaje)
        if any(x is not None for x in tiempo) and None in tiempo:
            raise ValueError("Para el tiempo dé cv y el drenaje (simple o doble)")
        if self.tiempos_s and None in tiempo:
            raise ValueError("Los tiempos exigen cv y drenaje")
        if any(t <= 0 or t > 1e10 for t in self.tiempos_s):
            raise ValueError("Cada tiempo debe estar entre 0 y 1e10 s")
        sec = (self.indice_compresion_secundaria, self.tiempo_servicio_s)
        if any(x is not None for x in sec) and (None in sec or None in tiempo):
            raise ValueError("La secundaria exige Cα, tiempo_servicio_s, cv y drenaje")
        return self


class Subcapa(_Modelo):
    profundidad_media_m: float
    esfuerzo_inicial_kn_m2: float
    preconsolidacion_kn_m2: float
    esfuerzo_final_kn_m2: float
    tramo: Literal["recompresion", "virgen", "ambos"]
    asentamiento_m: float


class PuntoTiempo(_Modelo):
    tiempo_s: float
    factor_tiempo: float
    grado_consolidacion: float
    grado_numerico: float
    asentamiento_m: float


class ResultadoConsolidacion(_Modelo):
    subcapas: tuple[Subcapa, ...]
    asentamiento_primario_m: float
    asentamiento_por_curva_m: float = Field(description="Caminando la curva e–log σ′ (camino independiente)")
    residuo_curva: float
    indice_vacios_final: float = Field(description="Promedio ponderado al final de la primaria")
    altura_drenaje_m: Optional[float]
    tiempo_50_s: Optional[float]
    tiempo_90_s: Optional[float]
    tiempo_95_s: Optional[float]
    tiempos: tuple[PuntoTiempo, ...]
    residuo_tiempo_maximo: Optional[float]
    asentamiento_secundario_m: Optional[float]
    asentamiento_total_m: float
    pasos: tuple[str, ...]


def _sigma_p(s: SolicitudConsolidacion, s0: float) -> float:
    s0_top = s.esfuerzo_efectivo_inicial_superior_kn_m2
    sp_top = s.presion_preconsolidacion_superior_kn_m2
    if s.preconsolidacion == "constante_ocr":
        return s0 * sp_top / s0_top
    return s0 + (sp_top - s0_top)


def _s_formula(Cr, Cc, e0, h, s0, sp, sf):
    lg = math.log10
    if sf <= sp:
        return Cr * h / (1 + e0) * lg(sf / s0), "recompresion"
    if s0 >= sp:
        return Cc * h / (1 + e0) * lg(sf / s0), "virgen"
    return h / (1 + e0) * (Cr * lg(sp / s0) + Cc * lg(sf / sp)), "ambos"


def _e_curva(e0, Cr, Cc, s0, sp, sigma):
    """e en σ sobre la curva bilineal que pasa por (σ′0, e0)."""
    if sigma <= sp:
        return e0 - Cr * math.log10(sigma / s0)
    e_p = e0 - Cr * math.log10(max(sp, s0) / s0)
    return e_p - Cc * math.log10(sigma / max(sp, s0))


def resolver_consolidacion(s: SolicitudConsolidacion) -> ResultadoConsolidacion:
    H, n, e0 = s.espesor_m, s.subcapas, s.indice_vacios_inicial
    h = H / n
    capas, total, por_curva, ef, e_min = [], 0.0, 0.0, 0.0, math.inf
    for k in range(n):
        z = (k + 0.5) * h
        s0 = s.esfuerzo_efectivo_inicial_superior_kn_m2 + s.peso_especifico_sumergido_kn_m3 * z
        sp = max(_sigma_p(s, s0), s0)
        ds = s.incremento_superior_kn_m2 + (s.incremento_inferior_kn_m2 - s.incremento_superior_kn_m2) * z / H
        sf = s0 + ds
        sk, tramo = _s_formula(s.indice_recompresion, s.indice_compresion, e0, h, s0, sp, sf)
        e_f = _e_curva(e0, s.indice_recompresion, s.indice_compresion, s0, sp, sf)
        if e_f < 0:                                     # #1243: el volumen de vacíos no puede ser negativo
            raise ValueError(f"Abstención: a {z:.3g} m la curva e–log σ′ da un índice de vacíos final de {e_f:.3g}. Con estos "
                             "índices y este incremento de esfuerzo la recta se sale de su rango: revise Cc, e0 y Δσ.")
        por_curva += (e0 - e_f) / (1 + e0) * h
        ef += e_f * h / H
        e_min = min(e_min, e_f)
        total += sk
        capas.append(Subcapa(profundidad_media_m=z, esfuerzo_inicial_kn_m2=s0, preconsolidacion_kn_m2=sp,
                             esfuerzo_final_kn_m2=sf, tramo=tramo, asentamiento_m=sk))
    res_c = abs(total - por_curva) / max(total, 1e-12)
    if res_c > TOL_CURVA:
        raise ValueError(f"Abstención: el asentamiento por fórmula no cierra con la curva e–log σ′ ({res_c:.2e})")
    pasos = [f"{n} subcapas de {h:.4g} m; σ′0 con γ′ = {s.peso_especifico_sumergido_kn_m3:g} kN/m³; σ′p con "
             f"{s.preconsolidacion.replace('_', ' ')}",
             f"Asentamiento primario Σ = {total:.5g} m (por la curva e–log σ′: {por_curva:.5g} m)"]
    hdr = t50 = t90 = t95 = None
    tiempos, res_t, s_sec = [], None, None
    if s.coeficiente_consolidacion_m2_s is not None:
        hdr = H / 2 if s.drenaje == "doble" else H
        cv = s.coeficiente_consolidacion_m2_s
        t50, t90, t95 = (tv_de_u(U) * hdr ** 2 / cv for U in (0.5, 0.9, 0.95))
        if s.tiempos_s:
            tvs = [cv * t / hdr ** 2 for t in s.tiempos_s]
            num = _crank_nicolson([min(tv, 3.0) for tv in tvs])
            res_t = 0.0
            for t, tv, un in zip(s.tiempos_s, tvs, num):
                U = grado_consolidacion(tv)
                res_t = max(res_t, abs(U - un))
                tiempos.append(PuntoTiempo(tiempo_s=t, factor_tiempo=tv, grado_consolidacion=U, grado_numerico=un,
                                           asentamiento_m=U * total))
            if res_t > TOL_TIEMPO:
                raise ValueError(f"Abstención: la serie de Terzaghi no coincide con la solución numérica ({res_t:.2e})")
        pasos.append(f"Hdr = {hdr:g} m (drenaje {s.drenaje}); t50 = {t50:.4g} s, t90 = {t90:.4g} s (Tv 0,197 y 0,848)")
        if s.indice_compresion_secundaria is not None:
            ts = s.tiempo_servicio_s
            de = s.indice_compresion_secundaria * math.log10(ts / t95) if ts > t95 else 0.0
            if e_min - de < 0:
                raise ValueError(f"Abstención: con Cα = {s.indice_compresion_secundaria:g} hasta {ts:.3g} s el índice de vacíos bajaría "
                                 f"de {e_min:.3g} a {e_min - de:.3g}. La recta de Cα se sale de su rango: revise Cα o el tiempo de servicio.")
            s_sec = de * H / (1 + e0)
            pasos.append(f"Secundaria: Cα·H/(1 + e0)·log(t/t95) con t95 = {t95:.4g} s: {s_sec:.4g} m")
    total_final = total + (s_sec or 0.0)
    return ResultadoConsolidacion(subcapas=tuple(capas), asentamiento_primario_m=total, asentamiento_por_curva_m=por_curva,
                                  residuo_curva=res_c, indice_vacios_final=ef, altura_drenaje_m=hdr, tiempo_50_s=t50,
                                  tiempo_90_s=t90, tiempo_95_s=t95, tiempos=tuple(tiempos), residuo_tiempo_maximo=res_t,
                                  asentamiento_secundario_m=s_sec, asentamiento_total_m=total_final, pasos=tuple(pasos))
