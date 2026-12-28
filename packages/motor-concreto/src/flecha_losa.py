"""Flecha calculada de una losa en una dirección, maciza o nervada: NSR-10 C.9.5.2.2 a C.9.5.2.6 (refs #713, #292, #1591).

Hace falta cuando el espesor es menor que el de la tabla C.9.5(a) o cuando la losa carga tabiques frágiles. Franja continua sobre apoyos
simples (ecuación de los tres momentos), viva en los vanos que más flecha dan, inercia efectiva de la ecuación C.9-8 en cada nivel de
carga y flecha diferida con la C.9-11.
"""
from __future__ import annotations

import math
from typing import Annotated, List, Literal, Union

import numpy as np
from pydantic import Field, model_validator

from . import losas_comunes as lc
from . import schemas_salida as sal

ES = 200000.0
_XI = {0: 0.0, 3: 1.0, 6: 1.2, 12: 1.4}                          # C.9.5.2.5; 5 años o más: 2,0
XI_FINAL = 2.0


class SeccionMaciza(lc.Entrada):
    tipo: Literal["maciza"]
    espesor_mm: float = Field(..., ge=60, le=600)


class SeccionNervada(lc.Entrada):
    tipo: Literal["nervada"]
    altura_total_mm: float = Field(..., ge=120, le=1000)
    loseta_superior_mm: float = Field(..., ge=30, le=200)
    ancho_nervio_mm: float = Field(..., ge=60, le=500)
    separacion_nervios_mm: float = Field(..., ge=200, le=3000)


class SolicitudFlechaLosa(lc.Entrada):
    seccion: Annotated[Union[SeccionMaciza, SeccionNervada], Field(discriminator="tipo")]
    luces_m: List[Annotated[float, Field(ge=1, le=15, allow_inf_nan=False)]] = Field(..., min_length=1, max_length=12, description="Entre ejes")
    acero_inferior_mm2: List[Annotated[float, Field(gt=0, le=20000, allow_inf_nan=False)]] = Field(
        ..., max_length=12, description="En el centro de cada vano: por metro en la maciza, por nervio en la nervada")
    acero_superior_mm2: List[Annotated[float, Field(gt=0, le=20000, allow_inf_nan=False)]] = Field(
        ..., max_length=12, description="En cada apoyo interior, con la misma base; lista vacía con un solo vano")
    recubrimiento_a_centro_barra_mm: float = Field(..., ge=15, le=100, description="De la cara al centro de la barra, arriba y abajo")
    carga_muerta_kn_m2: float = Field(..., gt=0, le=60, description="Total de servicio, CON el peso propio")
    carga_viva_kn_m2: float = Field(..., gt=0, le=50)
    fraccion_viva_permanente: float = Field(..., ge=0, le=1, description="Parte de la viva que siempre está: la decide el ingeniero")
    uso: Literal["cubierta", "entrepiso"]
    elementos_apoyados: Literal["ninguno", "no_fragiles", "fragiles"] = Field(..., description="Tabiques, enchapes o vidrios ligados a la losa")
    meses_hasta_colocarlos: Literal[0, 3, 6, 12] = Field(..., description="Desde el descimbrado; 0 si no hay o no se sabe")
    fc_mpa: float = Field(..., ge=21, le=56)

    @model_validator(mode="after")
    def _listas(self):
        n = len(self.luces_m)
        if len(self.acero_inferior_mm2) != n or len(self.acero_superior_mm2) != n - 1:
            raise ValueError(f"Con {n} vanos hacen falta {n} aceros inferiores y {n - 1} superiores.")
        h, bf, hf, bw = _medidas(self.seccion)
        if hf >= h or bw > bf:
            raise ValueError("La loseta debe ser menor que la altura total y el nervio menor que la separación.")
        pp = lc.GAMMA * (bf * hf + bw * (h - hf)) / bf / 1000
        if self.carga_muerta_kn_m2 < pp - 1e-6:
            raise ValueError(f"La carga muerta ({self.carga_muerta_kn_m2:g} kN/m²) es menor que el peso propio del concreto ({pp:.2f} kN/m²).")
        return self


class FlechaVano(sal._Valor):
    vano: int
    luz_m: float
    ma_centro_kn_m: float = Field(description="Momento de servicio D + L en el centro, por franja")
    mcr_kn_m: float
    inercia_bruta_mm4: float
    inercia_fisurada_mm4: float
    inercia_efectiva_mm4: float = Field(description="Con D + L; promedio de centro y apoyos interiores (C.9.5.2.4)")
    inmediata_muerta_mm: float
    inmediata_viva_mm: float
    diferida_mm: float = Field(description="Flujo plástico y retracción, a 5 años o más")
    total_mm: float = Field(description="Muerta + viva + diferida")
    comprobaciones: List[lc.Comprobacion]


class ValorFlechaLosa(sal._Valor):
    cumple: bool
    franja: Literal["un_metro", "un_nervio"]
    vanos: List[FlechaVano]
    vano_critico: int


class ResultadoFlechaLosa(sal.ResultadoMotor):
    valor: ValorFlechaLosa


def _medidas(s):
    """(h, bf, hf, bw) de la franja, en mm."""
    if s.tipo == "maciza":
        return s.espesor_mm, 1000.0, s.espesor_mm / 2, 1000.0
    return s.altura_total_mm, s.separacion_nervios_mm, s.loseta_superior_mm, s.ancho_nervio_mm


def inercia_fisurada(As: float, d: float, bf: float, hf: float, bw: float, n: float) -> float:
    """Sección transformada fisurada con la compresión del lado de bf, en mm⁴."""
    kd = (-n * As + math.sqrt((n * As) ** 2 + 2 * bf * n * As * d)) / bf
    if kd <= hf or bf <= bw:
        return bf * kd ** 3 / 3 + n * As * (d - kd) ** 2
    a, b, c = bw / 2, (bf - bw) * hf + n * As, -((bf - bw) * hf ** 2 / 2 + n * As * d)
    kd = (-b + math.sqrt(b * b - 4 * a * c)) / (2 * a)
    return bf * kd ** 3 / 3 - (bf - bw) * (kd - hf) ** 3 / 3 + n * As * (d - kd) ** 2


def inercia_efectiva(ma: float, mcr: float, ig: float, icr: float) -> float:
    if ma <= mcr:
        return ig
    r = (mcr / ma) ** 3
    return min(ig, r * ig + (1 - r) * icr)


def momentos_apoyo(luces, w) -> np.ndarray:
    """Momentos negativos (positivos aquí) en los n + 1 apoyos: ecuación de los tres momentos, EI constante."""
    n = len(luces)
    X = np.zeros(n + 1)
    if n > 1:
        A, b = np.zeros((n - 1, n - 1)), np.zeros(n - 1)
        for k in range(n - 1):
            A[k, k] = 2 * (luces[k] + luces[k + 1])
            if k:
                A[k, k - 1] = luces[k]
            if k < n - 2:
                A[k, k + 1] = luces[k + 1]
            b[k] = (w[k] * luces[k] ** 3 + w[k + 1] * luces[k + 1] ** 3) / 4
        X[1:-1] = np.linalg.solve(A, b)
    return X


def flecha_maxima(L, w, xa, xb, ei) -> float:
    """Mayor flecha hacia abajo del vano; x en m, w en kN/m, momentos en kN·m, ei en kN·m². Resultado en m."""
    x = np.linspace(0, L, 201)
    y = w * x * (L ** 3 - 2 * L * x ** 2 + x ** 3) / 24 - x * (L - x) * (xa * (2 * L - x) + xb * (L + x)) / (6 * L)
    return max(0.0, float(y.max()) / ei)


def flecha_losa(s: SolicitudFlechaLosa) -> ResultadoFlechaLosa:
    h, bf, hf, bw = _medidas(s.seccion)
    d = h - s.recubrimiento_a_centro_barra_mm
    if d < 0.5 * h:
        raise ValueError("El centro de la barra queda por encima de media altura: revise el recubrimiento.")
    ec, fr = 4700 * math.sqrt(s.fc_mpa), 0.62 * math.sqrt(s.fc_mpa)
    nm = ES / ec
    ig, ys = lc.inercia_t(bf, hf, bw, h)
    mcr_pos, mcr_neg = fr * ig / (h - ys) / 1e6, fr * ig / ys / 1e6
    L = s.luces_m
    n = len(L)
    b_m = bf / 1000
    D, V, psi = s.carga_muerta_kn_m2 * b_m, s.carga_viva_kn_m2 * b_m, s.fraccion_viva_permanente
    icr_pos = [inercia_fisurada(a, d, bf, hf, bw, nm) for a in s.acero_inferior_mm2]
    icr_neg = [inercia_fisurada(a, d, bw, h, bw, nm) for a in s.acero_superior_mm2]

    def caso(i, viva):
        """(flecha mm, Ie, M en el centro) del vano i con D en todos y `viva` en i, i ± 2, …"""
        w = [D + (viva if (k - i) % 2 == 0 else 0.0) for k in range(n)]
        X = [float(v) for v in momentos_apoyo(L, w)]
        m = w[i] * L[i] ** 2 / 8 - (X[i] + X[i + 1]) / 2
        ie = inercia_efectiva(abs(m), mcr_pos if m >= 0 else mcr_neg, ig, icr_pos[i])
        ap = [inercia_efectiva(X[k], mcr_neg, ig, icr_neg[k - 1]) for k in (i, i + 1) if 0 < k < n]
        if ap:
            ie = (ie + sum(ap) / len(ap)) / 2
        return 1000 * flecha_maxima(L[i], w[i], X[i], X[i + 1], ec * ie * 1e-9), ie, m

    vanos, avisos = [], []
    for i in range(n):
        dm, _, _ = caso(i, 0.0)
        ds, _, _ = caso(i, psi * V)
        dt, ie, m = caso(i, V)
        dv, dif = dt - dm, XI_FINAL * ds                         # ρ′ = 0: lado seguro
        lim = 1000 * L[i]
        div = 180 if s.uso == "cubierta" else 360
        comp = [lc.maximo("Flecha inmediata por viva", dv, lim / div, "mm", "Tabla C.9.5(b)")]
        if s.elementos_apoyados != "ninguno":
            div = 480 if s.elementos_apoyados == "fragiles" else 240
            comp.append(lc.maximo("Flecha después de colocar los tabiques",
                                  (XI_FINAL - _XI[s.meses_hasta_colocarlos]) * ds + dv, lim / div, "mm", "Tabla C.9.5(b)"))
        vanos.append(FlechaVano(vano=i + 1, luz_m=L[i], ma_centro_kn_m=m, mcr_kn_m=mcr_pos, inercia_bruta_mm4=ig, inercia_fisurada_mm4=icr_pos[i],
                                inercia_efectiva_mm4=ie, inmediata_muerta_mm=dm, inmediata_viva_mm=dv, diferida_mm=dif, total_mm=dt + dif,
                                comprobaciones=comp))
    crit = max(vanos, key=lambda v: max(c.valor / c.limite for c in v.comprobaciones))
    cumple = all(c.cumple for v in vanos for c in v.comprobaciones)
    if not cumple:
        avisos.append(f"La flecha no cumple; manda el vano {crit.vano}. Suba el espesor antes que el acero: la rigidez crece casi con el cubo de la altura.")
    if any(v.ma_centro_kn_m <= mcr_pos for v in vanos):
        avisos.append("Algún vano queda sin fisurar en el cálculo. En obra, los puntales y la carga de construcción suelen fisurarlo antes: la flecha real "
                      "puede ser mayor.")
    return ResultadoFlechaLosa(
        valor=ValorFlechaLosa(cumple=cumple, franja="un_metro" if s.seccion.tipo == "maciza" else "un_nervio", vanos=vanos, vano_critico=crit.vano),
        unidad_si="mm, kN·m, mm⁴", ecuacion="Ie = (Mcr/Ma)³·Ig + [1 − (Mcr/Ma)³]·Icr; λ = ξ/(1 + 50ρ′); Δ = 5wL⁴/384EI − M·L²/16EI en el centro",
        referencia_normativa="NSR-10 C.9.5.2.2 a C.9.5.2.6 y Tabla C.9.5(b)",
        supuestos=["Losa en UNA dirección sobre apoyos que no bajan; extremos libres de girar (da más flecha que uno empotrado).",
                   "Viva en el vano estudiado y alternos. Sin acero a compresión en la flecha diferida (ρ′ = 0).",
                   "Ec = 4700·√f'c y fr = 0,62·√f'c. Con agregados de rigidez baja el Ec real es menor y la flecha, mayor.",
                   "No incluye voladizos ni la flecha de las vigas de apoyo.", lc.FIRMA],
        en_borde_dominio=False, advertencias=avisos)
