"""Columna rectangular de concreto reforzado a flexo-compresión biaxial (#445 F2b).

Métodos fijados en el preregistro del issue #445 antes de escribir el código. El Título C de la NSR-10 no trae un
método biaxial explícito: se aplican las hipótesis generales de C.10.2 con el eje neutro inclinado un ángulo cualquiera
(εcu = 0,003, bloque de Whitney 0,85f'c con a = β1·c, acero elastoplástico Es = 200 GPa). El bloque se obtiene
recortando exactamente el rectángulo por la recta a profundidad a medida desde la esquina más comprimida.

- φ: C.9.3.2.2, de 0,65 a 0,90 según εt de la barra más traccionada (igual que columna.py).
- φPn,max = 0,75·φ·Po: C.10-2, estribos (verificado en el PDF, página C-76).
- C.10.3.7: la capacidad de una combinación es el punto del contorno de carga con φPn = Pu y la misma dirección de
  momento que (Mux, Muy).
- C.10.9.1: cuantía entre 1 % y 4 %.
- Bresler (carga recíproca) no está en la NSR-10 (comentario ACI): solo se reporta como comparación.

Coordenadas: x a lo largo de b, y a lo largo de h, origen en el centroide; compresión positiva; Mx = ΣF·y y My = ΣF·x.
Un optimizador propone; el ingeniero firma.
"""
from __future__ import annotations

import math
from typing import Annotated, List, Literal, Optional, Tuple

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator
from scipy.optimize import brentq

from . import schemas_salida as sal
from contrato_motor.entradas import EnteroEstricto, MagnitudFinita  # noqa: E402  (#714: rechaza true/false, NaN y ±inf)
from .columna import (EPS_CU, ES, FACTOR_PN_MAX, PHI_COMPRESION, PHI_TRACCION, phi_de_eps_t,
                      RHO_MAX, RHO_MIN)
from .viga import AREA_MM2, DIAMETRO_MM, admite_traslapo, beta1, estribo_minimo_columna

ANGULO_TOL_RAD = 1e-7
PASO_BARRIDO_GRADOS = 10.0


class _Entrada(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class CombinacionBiaxial(_Entrada):
    pu_kn: MagnitudFinita = Field(..., ge=-50_000, le=100_000, description="Pu, compresión positiva")
    mux_kn_m: MagnitudFinita = Field(..., ge=-20_000, le=20_000, description="Momento alrededor del eje x (flexiona a lo largo de h), ya magnificado")
    muy_kn_m: MagnitudFinita = Field(..., ge=-20_000, le=20_000, description="Momento alrededor del eje y (flexiona a lo largo de b), ya magnificado")


class SolicitudColumnaBiaxial(_Entrada):
    b_mm: MagnitudFinita = Field(..., ge=200, le=2500, description="Lado en x")
    h_mm: MagnitudFinita = Field(..., ge=200, le=2500, description="Lado en y")
    barras_cara_b: EnteroEstricto = Field(..., ge=2, le=15, description="Barras en cada cara paralela a b (incluye las esquinas)")
    barras_cara_h: EnteroEstricto = Field(..., ge=2, le=15, description="Barras en cada cara paralela a h (incluye las esquinas)")
    barra: Literal["5", "6", "7", "8", "9", "10", "11", "14", "18"]
    estribo: Literal["3", "4"] = "3"
    recubrimiento_mm: MagnitudFinita = Field(40, ge=20, le=100, description="Libre hasta el estribo")
    fc_mpa: MagnitudFinita = Field(..., ge=17, le=56)
    fy_mpa: MagnitudFinita = Field(..., ge=240, le=550)
    combinaciones: List[CombinacionBiaxial] = Field(..., min_length=1, max_length=200)
    comparar_bresler: bool = Field(False, description="Agrega la carga recíproca de Bresler y el valor exacto sobre la "
                                                      "misma excentricidad (más lento; solo comparación)")

    @model_validator(mode="after")
    def _estribo_segun_barra(self):
        minimo = estribo_minimo_columna(self.barra)
        if int(self.estribo) < int(minimo):
            raise ValueError(f"Barra longitudinal No. {self.barra} exige estribo No. {minimo} como mínimo (C.7.10.5.1).")
        return self


class Seccion:
    """Geometría y resultantes de la sección para un eje neutro (θ, c)."""

    def __init__(self, s: SolicitudColumnaBiaxial):
        self.b, self.h, self.fc, self.fy = s.b_mm, s.h_mm, s.fc_mpa, s.fy_mpa
        self.b1 = beta1(s.fc_mpa)
        d_b = s.recubrimiento_mm + DIAMETRO_MM[s.estribo] + DIAMETRO_MM[s.barra] / 2
        self.d_borde = d_b
        xb, yb = self.b / 2 - d_b, self.h / 2 - d_b
        pts = [(x, y) for y in (-yb, yb) for x in np.linspace(-xb, xb, s.barras_cara_b)]
        pts += [(x, y) for x in (-xb, xb) for y in np.linspace(-yb, yb, s.barras_cara_h)[1:-1]]
        self.xs = np.array([p[0] for p in pts])
        self.ys = np.array([p[1] for p in pts])
        self.a1 = AREA_MM2[s.barra]
        self.ast = self.a1 * len(pts)
        self.ag = self.b * self.h
        self.po = (0.85 * self.fc * (self.ag - self.ast) + self.fy * self.ast) / 1e3
        self.esquinas = [(-self.b / 2, -self.h / 2), (self.b / 2, -self.h / 2), (self.b / 2, self.h / 2),
                         (-self.b / 2, self.h / 2)]

    def bloque(self, theta: float, a: float) -> Tuple[float, float, float]:
        """Área y centroide de la parte del rectángulo con profundidad ≤ a desde la fibra más comprimida."""
        n = (math.cos(theta), math.sin(theta))
        s_max = max(px * n[0] + py * n[1] for px, py in self.esquinas)
        t = s_max - a

        def dentro(p):
            return p[0] * n[0] + p[1] * n[1] >= t

        poli = []
        m = len(self.esquinas)
        for k in range(m):
            p, q = self.esquinas[k], self.esquinas[(k + 1) % m]
            sp, sq = p[0] * n[0] + p[1] * n[1], q[0] * n[0] + q[1] * n[1]
            if dentro(p):
                poli.append(p)
            if (sp >= t) != (sq >= t):
                u = (t - sp) / (sq - sp)
                poli.append((p[0] + u * (q[0] - p[0]), p[1] + u * (q[1] - p[1])))
        if len(poli) < 3:
            return 0.0, 0.0, 0.0
        area = cx = cy = 0.0
        for k in range(len(poli)):
            (x0, y0), (x1, y1) = poli[k], poli[(k + 1) % len(poli)]
            cr = x0 * y1 - x1 * y0
            area += cr
            cx += (x0 + x1) * cr
            cy += (y0 + y1) * cr
        area /= 2
        if abs(area) < 1e-12:
            return 0.0, 0.0, 0.0
        return abs(area), cx / (6 * area), cy / (6 * area)

    def resultante(self, theta: float, c: float) -> Tuple[float, float, float, float, float]:
        """Pn (kN), Mxn, Myn (kN·m), εt y φ para el eje neutro de dirección θ (hacia la compresión) y profundidad c."""
        n = (math.cos(theta), math.sin(theta))
        s_max = max(px * n[0] + py * n[1] for px, py in self.esquinas)
        delta = s_max - (self.xs * n[0] + self.ys * n[1])       # profundidad de cada barra
        a = self.b1 * c
        area, cx, cy = self.bloque(theta, a)
        eps = EPS_CU * (c - delta) / c
        fs = np.clip(ES * eps, -self.fy, self.fy) - 0.85 * self.fc * (delta <= a)
        f = self.a1 * fs
        cc = 0.85 * self.fc * area
        pn = (cc + f.sum()) / 1e3
        mx = (cc * cy + (f * self.ys).sum()) / 1e6
        my = (cc * cx + (f * self.xs).sum()) / 1e6
        eps_t = EPS_CU * (delta.max() - c) / c
        phi = float(phi_de_eps_t(eps_t, self.fy))
        return pn, mx, my, eps_t, phi

    @property
    def profundidad_max(self) -> float:
        return self.b + self.h

    def c_para_phi_pn(self, theta: float, pu: float) -> float:
        """c tal que φPn(θ, c) = Pu (φPn crece con c salvo el escalón de B-03).

        #559 B-03: con barras puntuales (C.10.2, igual que columna.py) cada barra descuenta 0,85f'c·Ab completo en
        cuanto δ ≤ a; al cruzar una fila φPn cae de golpe (hasta 67 kN con #14) y para ese Pu hay dos raíces de c.
        Se conserva la idealización puntual para no separar la ruta biaxial de la uniaxial; las dos raíces difieren
        < 1 % en φMn (prueba test_b03_raices_multiples_difieren_menos_de_1_pct)."""
        def g(c):
            pn, _, _, _, phi = self.resultante(theta, c)
            return phi * pn - pu
        lo, hi = 1e-6 * self.profundidad_max, 1e3 * self.profundidad_max
        if g(lo) >= 0:      # #559 B-01: Pu en (o a redondeo de) la tracción pura φ·fy·Ast; antes brentq sin cambio de signo
            return lo
        return brentq(g, lo, hi, xtol=1e-9 * self.profundidad_max, rtol=1e-12, maxiter=200)

    def punto_contorno(self, theta: float, pu: float):
        c = self.c_para_phi_pn(theta, pu)
        pn, mx, my, eps_t, phi = self.resultante(theta, c)
        return c, phi * mx, phi * my, eps_t, phi, phi * pn


def _envolver(x: float) -> float:
    return (x + math.pi) % (2 * math.pi) - math.pi


def capacidad_en_direccion(sec: Seccion, pu: float, psi: float):
    """Punto del contorno a φPn = Pu cuya dirección de momento atan2(φMx, φMy) es ψ."""
    def dpsi(theta):
        _, mx, my, _, _, _ = sec.punto_contorno(theta, pu)
        return _envolver(math.atan2(mx, my) - psi)

    paso = math.radians(PASO_BARRIDO_GRADOS)
    thetas = [psi + k * paso for k in range(-9, 10)]
    vals = [dpsi(t) for t in thetas]
    for k in range(len(thetas) - 1):
        v0, v1 = vals[k], vals[k + 1]
        if v0 == 0:
            theta = thetas[k]
            break
        if v0 < 0 < v1 and v1 - v0 < math.pi:
            theta = brentq(dpsi, thetas[k], thetas[k + 1], xtol=ANGULO_TOL_RAD, maxiter=200)
            break
    else:  # pragma: no cover - el barrido de ±90° siempre encierra la dirección en secciones rectangulares
        raise ValueError("No se encontró el eje neutro para la dirección de momento pedida.")
    c, mx, my, eps_t, phi, phi_pn = sec.punto_contorno(theta, pu)
    return theta, c, mx, my, eps_t, phi, phi_pn


def _phi_pn_excentricidad(sec: Seccion, theta: float, e_mm: float) -> float:
    """φPn uniaxial (θ = 0 o 90°) con excentricidad e = φM/φPn."""
    def g(c):
        pn, mx, my, _, phi = sec.resultante(theta, c)
        m = abs(my) if abs(math.cos(theta)) > 0.5 else abs(mx)
        return m * 1e3 - e_mm * pn      # M/P = e  ⇔  M·1000 − e·P = 0 (kN·m → kN·mm)
    lo, hi = 1e-3 * sec.profundidad_max, 1e3 * sec.profundidad_max
    if g(lo) * g(hi) > 0:
        return float("nan")
    c = brentq(g, lo, hi, xtol=1e-9 * sec.profundidad_max, maxiter=200)
    pn, _, _, _, phi = sec.resultante(theta, c)
    return phi * pn


def bresler(sec: Seccion, pu: float, mux: float, muy: float, phi_pn_max: float) -> Tuple[Optional[float], Optional[float]]:
    """(φPn por carga recíproca, φPn exacto sobre la misma excentricidad). Solo para Pu > 0 con ambos momentos."""
    if pu <= 0 or mux == 0 or muy == 0:
        return None, None
    ex, ey = abs(muy) / pu * 1e3, abs(mux) / pu * 1e3      # mm
    pnx = _phi_pn_excentricidad(sec, math.copysign(math.pi / 2, mux), ey)   # flexión alrededor de x
    pny = _phi_pn_excentricidad(sec, 0.0 if muy > 0 else math.pi, ex)
    phi_po = PHI_COMPRESION * sec.po
    if not (pnx > 0 and pny > 0):
        return None, None
    inv = 1 / pnx + 1 / pny - 1 / phi_po
    pb = 1 / inv if inv > 0 else None
    psi = math.atan2(mux, muy)
    m_rel = math.hypot(mux, muy) / pu

    def f(p):
        _, _, mx, my, _, _, _ = capacidad_en_direccion(sec, p, psi)
        return math.hypot(mx, my) - m_rel * p
    lo = 1e-3 * phi_po
    hi = min(phi_pn_max, 0.999 * phi_po)
    try:
        if f(lo) * f(hi) > 0:
            return pb, None
        pe = brentq(f, lo, hi, xtol=1e-6 * phi_po, maxiter=100)
    except ValueError:
        return pb, None
    return pb, pe


def columna_biaxial(s: SolicitudColumnaBiaxial) -> sal.ResultadoColumnaBiaxial:
    sec = Seccion(s)
    rho = sec.ast / sec.ag
    phi_pn_max = FACTOR_PN_MAX * PHI_COMPRESION * sec.po
    phi_pn_traccion = -PHI_TRACCION * s.fy_mpa * sec.ast / 1e3
    avisos: List[str] = []
    sep_b = (s.b_mm - 2 * sec.d_borde) / (s.barras_cara_b - 1) - DIAMETRO_MM[s.barra]
    sep_h = (s.h_mm - 2 * sec.d_borde) / (s.barras_cara_h - 1) - DIAMETRO_MM[s.barra]
    # #559 B-02: con 2·d_borde > b las filas se invertían y min(xs) < max(xs) seguía siendo cierto; además una
    # separación libre negativa (barras superpuestas) se reportaba solo como aviso con cumple=True.
    if s.b_mm - 2 * sec.d_borde <= 0 or s.h_mm - 2 * sec.d_borde <= 0 or min(sep_b, sep_h) < 0:
        raise ValueError(f"El recubrimiento y las barras no caben en la sección (separación libre "
                         f"{min(sep_b, sep_h):.0f} mm).")
    sep_min = max(1.5 * DIAMETRO_MM[s.barra], 40)
    sep_ok = min(sep_b, sep_h) >= sep_min - 1e-9            # #718: incumplir C.7.6.3 hace la columna no conforme, no un aviso
    if not sep_ok:
        avisos.append(f"Separación libre entre barras {min(sep_b, sep_h):.0f} mm menor que {sep_min:.0f} mm = máx(1,5·db, "
                      "40 mm) (C.7.6.3): la columna NO cumple; reduzca barras por cara o use barras mayores.")
    notas: List[str] = []      # avisos de detallado que no ponen el resultado en el borde del dominio
    if not admite_traslapo(s.barra):
        notas.append(f"Barra No. {s.barra}: no se permiten empalmes por traslapo (C.12.14.2.1); usar empalmes mecánicos "
                      "o soldados (C.12.14.3).")
    rho_ok = RHO_MIN - 1e-12 <= rho <= RHO_MAX + 1e-12
    if not rho_ok:
        avisos.append(f"Cuantía {100 * rho:.2f} % fuera de 1 %–4 % (C.10.9.1).")
    salidas: List[sal.CombinacionBiaxialSalida] = []
    for k, cmb in enumerate(s.combinaciones):
        mu = math.hypot(cmb.mux_kn_m, cmb.muy_kn_m)
        base = dict(indice=k + 1, pu_kn=cmb.pu_kn, mux_kn_m=cmb.mux_kn_m, muy_kn_m=cmb.muy_kn_m, mu_resultante_kn_m=mu)
        if cmb.pu_kn > phi_pn_max + 1e-9 or cmb.pu_kn < phi_pn_traccion - 1e-9:
            limite = "φPn,max = 0,75·φ·Po (C.10-2)" if cmb.pu_kn > 0 else "la tracción pura φ·fy·Ast"
            salidas.append(sal.CombinacionBiaxialSalida(
                **base, relacion=None, cumple=False,
                motivo=f"Pu = {cmb.pu_kn:.0f} kN excede {limite}: la sección no resiste la carga axial."))
            continue
        psi = math.atan2(cmb.mux_kn_m, cmb.muy_kn_m) if mu > 0 else 0.0
        theta, c, mx, my, eps_t, phi, phi_pn = capacidad_en_direccion(sec, cmb.pu_kn, psi)
        cap = math.hypot(mx, my)
        relacion = mu / cap if cap > 0 else (0.0 if mu == 0 else math.inf)
        pb = pe = None
        if s.comparar_bresler:
            pb, pe = bresler(sec, cmb.pu_kn, cmb.mux_kn_m, cmb.muy_kn_m, phi_pn_max)
        cumple = relacion <= 1 + 1e-9
        salidas.append(sal.CombinacionBiaxialSalida(
            **base, phi_mnx_kn_m=mx, phi_mny_kn_m=my, phi_mn_direccion_kn_m=cap,
            relacion=relacion if math.isfinite(relacion) else None, angulo_eje_neutro_grados=math.degrees(theta),
            c_mm=c, phi=phi, eps_t=eps_t, cumple=cumple,
            motivo=None if cumple else f"|Mu| = {mu:.1f} kN·m > φMn = {cap:.1f} kN·m en la dirección de la demanda.",
            bresler_phi_pn_kn=pb, exacto_phi_pn_kn=pe))
    rel = [x.relacion for x in salidas if x.relacion is not None]
    cumple = all(x.cumple for x in salidas)
    valor = sal.ValorColumnaBiaxial(
        b_mm=s.b_mm, h_mm=s.h_mm, n_barras=len(sec.xs), ast_mm2=sec.ast, cuantia=rho, cuantia_cumple=rho_ok,
        po_kn=sec.po, phi_pn_max_kn=phi_pn_max, phi_pn_traccion_kn=phi_pn_traccion,
        relacion_maxima=max(rel) if rel else None, cumple=cumple and rho_ok and sep_ok, combinaciones=salidas,
        separacion_libre_mm=min(sep_b, sep_h), separacion_cumple=sep_ok)
    return sal.ResultadoColumnaBiaxial(
        valor=valor, unidad_si="mm, mm², kN, kN·m",
        ecuacion="Compatibilidad de deformaciones con eje neutro inclinado (C.10.2); φ de C.9.3.2.2; φPn,max = 0,75·φ·Po (C.10-2)",
        referencia_normativa="NSR-10 C.9.3.2.2, C.10.2, C.10.3.6.2, C.10.3.7, C.10.9.1",
        supuestos=["Sección rectangular con barras perimetrales iguales; recubrimiento libre hasta el estribo.",
                   "Momentos ya magnificados por esbeltez (C.10.10) por el ingeniero o por la ruta uniaxial.",
                   "Bloque de Whitney recortado exactamente sobre el rectángulo; barras puntuales dentro del bloque "
                   "descuentan 0,85f'c (cerca de una fila puede haber dos ejes neutros para el mismo Pu; difieren < 1 %).",
                   "La NSR-10 no trae método biaxial explícito; Bresler (comentario ACI) solo se reporta como "
                   "comparación.",
                   "Sin detallado sísmico (DES/DMO) ni cortante: use la ruta /concreto/columna para eso.",
                   "Un optimizador propone; el ingeniero firma."],
        advertencias=avisos + notas, en_borde_dominio=bool(avisos))
