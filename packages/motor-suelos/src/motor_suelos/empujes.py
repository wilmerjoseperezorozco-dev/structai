"""Empujes de tierra (#1243 F2, punto 4): Rankine por estratos y Coulomb con cuña de prueba.

Rankine (activo, pasivo o en reposo) en estratos con freático, sobrecarga y cohesión:
  σh′ = Ka·σv′ − 2c′√Ka (activo), Kp·σv′ + 2c′√Kp (pasivo), K0·σv′ (reposo, K0 = (1 − sin φ′)·OCR^sin φ′,
  Jaky con Mayne y Kulhawy); u hidrostática aparte. En activo las tracciones se anulan (grieta de tracción).
  Verificación (#1245):
  - en cada cota con σh′ > 0, el par (σv′, σh′) cumple Mohr-Coulomb, (σ1 − σ3)/2 = c′cos φ′ + (σ1 + σ3)/2·sin φ′
    (activo y pasivo), sin pasar por la fórmula de K;
  - el empuje y su brazo se integran también punto a punto con Simpson sobre una malla fina.

Coulomb (activo y pasivo, suelo granular homogéneo y seco), con muro de trasdós inclinado θ, relleno inclinado α,
fricción muro-suelo δ y, si se declaran kh y kv, Mononobe-Okabe (activo):
  K por la fórmula cerrada; P = ½·γ·H²·(1 − kv)·K + q·H·K·cos θ/cos(θ − α).
  Verificación (#1245): cuña de prueba. Para cada ángulo ρ del plano de falla se resuelve el equilibrio de la cuña
  (peso, inercia, sobrecarga, reacción del suelo a φ′ y del muro a δ) y se toma el máximo (activo) o el mínimo (pasivo).
  Debe coincidir con la fórmula; si no, el motor se abstiene.

Convención de θ: ángulo del trasdós con la vertical, positivo cuando la parte alta del trasdós se aleja del relleno
(el relleno queda sobre el trasdós; aumenta el empuje activo).
"""
from __future__ import annotations

import math
from typing import Literal, Optional

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

TOL_MC = 1e-9
TOL_INTEGRAL = 1e-6
TOL_CUNA = 1e-6


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


# ───────── Rankine ─────────
class EstratoEmpuje(_Modelo):
    espesor_m: float = Field(gt=0, le=100)
    peso_especifico_natural_kn_m3: float = Field(ge=5, le=30)
    peso_especifico_saturado_kn_m3: float = Field(ge=9.7, le=30)
    angulo_friccion_grados: float = Field(ge=0, le=50)
    cohesion_kn_m2: float = Field(ge=0, le=500)
    fuente_datos: str = Field(min_length=3, max_length=240)

    @model_validator(mode="after")
    def _datos(self):
        if self.angulo_friccion_grados == 0 and self.cohesion_kn_m2 == 0:
            raise ValueError("Un estrato con φ′ = 0 y c′ = 0 no tiene resistencia: no hay estado de Rankine")
        if self.peso_especifico_saturado_kn_m3 < self.peso_especifico_natural_kn_m3:
            raise ValueError("γsat no puede ser menor que γ natural")
        return self


class SolicitudRankine(_Modelo):
    estado: Literal["activo", "pasivo", "reposo"]
    estratos: tuple[EstratoEmpuje, ...] = Field(min_length=1, max_length=30)
    profundidad_freatico_m: Optional[float] = Field(None, ge=0, le=100, description=(
        "Profundidad del nivel freático en m, positiva hacia abajo desde la superficie del relleno (el cero de los estratos). "
        "None: sin agua en la altura del muro"))
    sobrecarga_kn_m2: float = Field(ge=0, le=1000)
    peso_especifico_agua_kn_m3: float = Field(ge=9.7, le=10.2)
    ocr: Optional[float] = Field(None, ge=1, le=50, description="Reposo: relación de sobreconsolidación (1 = NC)")

    @model_validator(mode="after")
    def _ocr(self):
        if (self.estado == "reposo") != (self.ocr is not None):
            raise ValueError("ocr se declara solo, y siempre, en el estado de reposo")
        if self.estado == "reposo" and any(e.angulo_friccion_grados == 0 for e in self.estratos):
            raise ValueError("K0 por Jaky exige φ′ > 0 en todos los estratos")
        if any(e.peso_especifico_saturado_kn_m3 <= self.peso_especifico_agua_kn_m3 for e in self.estratos):
            raise ValueError("γsat debe superar a γw")
        return self


class PuntoEmpuje(_Modelo):
    profundidad_m: float
    estrato: int
    esfuerzo_vertical_efectivo_kn_m2: float
    presion_poros_kn_m2: float
    coeficiente: float
    esfuerzo_horizontal_efectivo_kn_m2: float = Field(description="Antes de anular tracciones")
    presion_total_kn_m2: float = Field(description="max(σh′, 0) en activo + u")
    residuo_mohr_coulomb: Optional[float] = Field(None, description="Solo activo y pasivo con σh′ > 0")


class ResultadoRankine(_Modelo):
    estado: str
    altura_m: float
    coeficientes: tuple[float, ...] = Field(description="K por estrato")
    puntos: tuple[PuntoEmpuje, ...]
    profundidad_grieta_m: Optional[float] = Field(None, description=(
        "Activo con cohesión: profundidad donde termina la primera zona con σh′ < 0. Es igual a la altura si no hay cruce."))
    empuje_suelo_kn_m: float
    empuje_agua_kn_m: float
    empuje_total_kn_m: float
    brazo_desde_base_m: float
    empuje_total_simpson_kn_m: float
    brazo_simpson_m: float
    residuo_integral: float
    residuo_mohr_coulomb_maximo: Optional[float]
    pasos: tuple[str, ...]


def _k(estado: str, phi: float, ocr: Optional[float]) -> float:
    s = math.sin(math.radians(phi))
    if estado == "activo":
        return (1 - s) / (1 + s)
    if estado == "pasivo":
        return (1 + s) / (1 - s)
    return (1 - s) * ocr ** s


class _PerfilRankine:
    def __init__(self, s: SolicitudRankine):
        self.s = s
        self.H = sum(e.espesor_m for e in s.estratos)
        self.zw = s.profundidad_freatico_m if s.profundidad_freatico_m is not None else math.inf
        self.K = [_k(s.estado, e.angulo_friccion_grados, s.ocr) for e in s.estratos]

    def estrato(self, z: float) -> int:
        """Estrato que contiene la cota z (se llama con el punto medio de un tramo)."""
        z0 = 0.0
        for k, e in enumerate(self.s.estratos):
            z0 += e.espesor_m
            if z < z0:
                return k
        return len(self.s.estratos) - 1

    def sv_u(self, z: float) -> tuple[float, float]:
        sv, z0, gw = self.s.sobrecarga_kn_m2, 0.0, self.s.peso_especifico_agua_kn_m3
        for e in self.s.estratos:
            z1 = min(z0 + e.espesor_m, z)
            if z1 > z0:
                seco = max(0.0, min(z1, self.zw) - z0)
                sv += e.peso_especifico_natural_kn_m3 * seco + e.peso_especifico_saturado_kn_m3 * (z1 - z0 - seco)
            z0 += e.espesor_m
            if z0 >= z:
                break
        u = gw * max(0.0, z - self.zw)
        return sv - u, u

    def sh(self, z: float, k: int) -> float:
        e = self.s.estratos[k]
        sv, _ = self.sv_u(z)
        K = self.K[k]
        if self.s.estado == "activo":
            return K * sv - 2 * e.cohesion_kn_m2 * math.sqrt(K)
        if self.s.estado == "pasivo":
            return K * sv + 2 * e.cohesion_kn_m2 * math.sqrt(K)
        return K * sv

    def presion(self, z: float, k: int) -> float:
        sh = self.sh(z, k)
        return (max(sh, 0.0) if self.s.estado == "activo" else sh) + self.sv_u(z)[1]


def resolver_rankine(s: SolicitudRankine) -> ResultadoRankine:
    p = _PerfilRankine(s)
    H = p.H
    cortes = [0.0]
    for e in s.estratos:
        cortes.append(cortes[-1] + e.espesor_m)
    if 0 < p.zw < H and all(abs(p.zw - c) > 1e-12 for c in cortes):
        cortes.append(p.zw)
    cortes = sorted(cortes)
    puntos, res_mc = [], []
    F = M = Fw = Mw = 0.0
    grieta = None
    cerrada = False                                  # ya se pasó de la primera zona en tracción a compresión (#1382)
    for a, b in zip(cortes, cortes[1:]):
        k = p.estrato((a + b) / 2)
        e = s.estratos[k]
        for z in (a, b):
            sv, u = p.sv_u(z)
            sh = p.sh(z, k)
            r = None
            if s.estado != "reposo" and sh > 1e-9 and sv > 1e-9:
                s1, s3 = (sv, sh) if s.estado == "activo" else (sh, sv)
                ph = math.radians(e.angulo_friccion_grados)
                r = abs((s1 - s3) / 2 - e.cohesion_kn_m2 * math.cos(ph) - (s1 + s3) / 2 * math.sin(ph)) / max(s1, 1.0)
                res_mc.append(r)
            puntos.append(PuntoEmpuje(profundidad_m=z, estrato=k, esfuerzo_vertical_efectivo_kn_m2=sv,
                                      presion_poros_kn_m2=u, coeficiente=p.K[k], esfuerzo_horizontal_efectivo_kn_m2=sh,
                                      presion_total_kn_m2=p.presion(z, k), residuo_mohr_coulomb=r))
        # tramo lineal: parte efectiva (recortada en activo) y agua
        s_a, s_b = p.sh(a, k), p.sh(b, k)
        if s.estado == "activo" and (s_a < 0 or s_b < 0):
            if s_a < 0 and s_b > 0:
                zc = a + (b - a) * (-s_a) / (s_b - s_a)
                if not cerrada:
                    grieta, cerrada = zc, True       # el cero real, aunque la tracción venga de un tramo anterior
                a_eff, s_a = zc, 0.0
            elif s_a <= 0 and s_b <= 0:
                if not cerrada:
                    grieta = b
                a_eff, s_a, s_b = b, 0.0, 0.0
            else:                                  # s_a ≥ 0 > s_b: positivo arriba, recorta abajo
                zc = a + (b - a) * s_a / (s_a - s_b)
                if not cerrada:
                    grieta = b                       # la tracción empieza en zc y llega al menos hasta b
                F += s_a * (zc - a) / 2
                M += s_a * (zc - a) / 2 * (H - (a + (zc - a) / 3))
                a_eff = b
                s_a = s_b = 0.0
        else:
            a_eff = a
            cerrada = cerrada or grieta is not None
        L = b - a_eff
        if L > 0:
            F += (s_a + s_b) / 2 * L
            # brazo: trapecio con s_a arriba, s_b abajo; centroide desde la base del tramo
            if s_a + s_b != 0:
                yb = L * (2 * s_a + s_b) / (3 * (s_a + s_b))
                M += (s_a + s_b) / 2 * L * (H - b + yb)
        u_a, u_b = p.sv_u(a)[1], p.sv_u(b)[1]
        Lw = b - a
        Fw += (u_a + u_b) / 2 * Lw
        if u_a + u_b > 0:
            Mw += (u_a + u_b) / 2 * Lw * (H - b + Lw * (2 * u_a + u_b) / (3 * (u_a + u_b)))
    total = F + Fw
    brazo = (M + Mw) / total if total > 0 else 0.0
    # Simpson independiente sobre cada tramo
    Fs = Ms = 0.0
    for a, b in zip(cortes, cortes[1:]):
        k = p.estrato((a + b) / 2)
        n = 400
        zs = np.linspace(a, b, n + 1)
        f = np.array([p.presion(float(z), k) for z in zs])
        w = np.ones(n + 1); w[1:-1:2] = 4; w[2:-1:2] = 2
        h = (b - a) / n
        Fs += float((w * f).sum() * h / 3)
        Ms += float((w * f * (H - zs)).sum() * h / 3)
    brazo_s = Ms / Fs if Fs > 0 else 0.0
    res_int = abs(Fs - total) / max(total, 1e-9)
    # con grieta el recorte no es polinómico en el tramo: Simpson converge más lento
    tol_int = 1e-4 if grieta is not None else TOL_INTEGRAL
    if res_int > tol_int:
        raise ValueError(f"Abstención: el empuje por tramos no cierra con la integración de Simpson ({res_int:.2e})")
    mc = max(res_mc) if res_mc else None
    if mc is not None and mc > TOL_MC:
        raise ValueError(f"Abstención: los esfuerzos no cumplen Mohr-Coulomb ({mc:.2e})")
    pasos = (f"K por estrato ({s.estado}): " + ", ".join(f"{x:.4f}" for x in p.K),
             "σv′ = q + Σγh − u; u = γw·(z − zw)",
             {"activo": "σh′ = Ka·σv′ − 2c′√Ka; tracciones anuladas (grieta)",
              "pasivo": "σh′ = Kp·σv′ + 2c′√Kp",
              "reposo": f"σh′ = K0·σv′, K0 = (1 − sin φ′)·OCR^sin φ′ con OCR = {s.ocr:g}" if s.ocr else ""}[s.estado],
             f"Empuje: suelo {F:.4g} + agua {Fw:.4g} = {total:.4g} kN/m a {brazo:.4g} m de la base",
             f"Simpson: {Fs:.6g} kN/m (residuo {res_int:.1e})"
             + (f"; Mohr-Coulomb residuo máx. {mc:.1e}" if mc is not None else ""))
    return ResultadoRankine(estado=s.estado, altura_m=H, coeficientes=tuple(p.K), puntos=tuple(puntos),
                            profundidad_grieta_m=grieta, empuje_suelo_kn_m=F, empuje_agua_kn_m=Fw, empuje_total_kn_m=total,
                            brazo_desde_base_m=brazo, empuje_total_simpson_kn_m=Fs, brazo_simpson_m=brazo_s,
                            residuo_integral=res_int, residuo_mohr_coulomb_maximo=mc, pasos=pasos)


# ───────── Coulomb y Mononobe-Okabe ─────────
class SolicitudCoulomb(_Modelo):
    estado: Literal["activo", "pasivo"]
    altura_m: float = Field(gt=0, le=50, description="Altura vertical del trasdós")
    peso_especifico_kn_m3: float = Field(ge=5, le=30)
    angulo_friccion_grados: float = Field(gt=0, le=50)
    friccion_muro_grados: float = Field(ge=0, le=50, description="δ")
    inclinacion_trasdos_grados: float = Field(ge=-30, le=30, description="θ desde la vertical (ver convención)")
    inclinacion_relleno_grados: float = Field(ge=-30, le=40, description="α del relleno sobre la horizontal")
    sobrecarga_kn_m2: float = Field(ge=0, le=1000)
    kh: float = Field(0, ge=0, le=0.6, description="Coeficiente sísmico horizontal declarado (Mononobe-Okabe)")
    kv: float = Field(0, ge=-0.3, le=0.3, description="Vertical, + hacia arriba (reduce el peso)")
    fuente_datos: str = Field(min_length=3, max_length=240)

    @model_validator(mode="after")
    def _datos(self):
        if self.friccion_muro_grados > self.angulo_friccion_grados:
            raise ValueError("Abstención: δ > φ′; la fricción muro-suelo no puede superar la del suelo")
        if self.inclinacion_relleno_grados >= self.angulo_friccion_grados and self.estado == "activo":
            raise ValueError("Abstención: el relleno es más empinado que φ′; el talud no es estable por sí solo")
        if (self.kh or self.kv) and self.estado == "pasivo":
            raise ValueError("Mononobe-Okabe se ofrece solo en estado activo")
        return self


class ResultadoCoulomb(_Modelo):
    estado: str
    coeficiente: float = Field(description="Ka, Kp o K_AE por la fórmula cerrada")
    coeficiente_cuna: float
    angulo_plano_falla_grados: float = Field(description="Del plano crítico de la cuña, sobre la horizontal")
    empuje_kn_m: float
    empuje_cuna_kn_m: float = Field(description="Con la sobrecarga, por la cuña de prueba")
    componente_horizontal_kn_m: float
    componente_vertical_kn_m: float
    angulo_sismico_grados: Optional[float]
    residuo_cuna: float
    pasos: tuple[str, ...]


def _formula(s: SolicitudCoulomb) -> tuple[float, float]:
    f, d, t, a = (math.radians(x) for x in (s.angulo_friccion_grados, s.friccion_muro_grados,
                                            s.inclinacion_trasdos_grados, s.inclinacion_relleno_grados))
    psi = math.atan(s.kh / (1 - s.kv)) if s.kh else 0.0
    if s.estado == "activo":
        if f - a - psi < 0:
            raise ValueError("Abstención: φ′ − α − ψ < 0; con esta aceleración la cuña no tiene equilibrio "
                             "(Mononobe-Okabe sin solución)")
        raiz = math.sqrt(math.sin(f + d) * math.sin(f - a - psi) / (math.cos(d + t + psi) * math.cos(t - a)))
        K = math.cos(f - t - psi) ** 2 / (math.cos(psi) * math.cos(t) ** 2 * math.cos(d + t + psi) * (1 + raiz) ** 2)
    else:
        arg = math.sin(f + d) * math.sin(f + a) / (math.cos(d - t) * math.cos(a - t))
        if arg >= 1:
            raise ValueError("Abstención: la fórmula pasiva de Coulomb no tiene solución con estos ángulos")
        K = math.cos(f + t) ** 2 / (math.cos(t) ** 2 * math.cos(d - t) * (1 - math.sqrt(arg)) ** 2)
    return K, psi


def _cuna(s: SolicitudCoulomb, q: float) -> tuple[float, float]:
    """Empuje crítico por cuña de prueba y ángulo del plano (grados)."""
    H, g = s.altura_m, s.peso_especifico_kn_m3
    f, d, t, a = (math.radians(x) for x in (s.angulo_friccion_grados, s.friccion_muro_grados,
                                            s.inclinacion_trasdos_grados, s.inclinacion_relleno_grados))
    A = np.array([0.0, 0.0])
    B = np.array([-H * math.tan(t), H])                  # relleno a la derecha (+x)
    ua = np.array([math.cos(a), math.sin(a)])
    tw = (B - A) / np.linalg.norm(B - A)                  # trasdós, hacia arriba
    n_muro = np.array([tw[1], -tw[0]])                    # normal del muro hacia el relleno (+x)
    activo = s.estado == "activo"
    p_dir = n_muro + (1 if activo else -1) * math.tan(d) * tw
    p_dir /= np.linalg.norm(p_dir)

    def empuje(rho: float) -> float:
        dr = np.array([math.cos(rho), math.sin(rho)])
        # A + λ·dr = B + μ·ua
        M2 = np.column_stack([dr, -ua])
        lam, mu = np.linalg.solve(M2, B - A)
        if lam <= 0 or mu <= 0:
            return math.nan
        C = A + lam * dr
        area = abs((B[0] - A[0]) * (C[1] - A[1]) - (C[0] - A[0]) * (B[1] - A[1])) / 2
        W = g * area
        lq = mu                                            # longitud de superficie BC (inclinada)
        Q = q * lq * math.cos(a)                           # sobrecarga por m² de proyección horizontal
        carga = np.array([-s.kh * (W + Q), -(1 - s.kv) * (W + Q)])   # inercia hacia el muro (−x)
        n_in = np.array([-dr[1], dr[0]])                   # normal del plano hacia la cuña (arriba-izquierda)
        r_dir = n_in + (1 if activo else -1) * math.tan(f) * dr   # activo: la cuña baja hacia A; fricción hacia C
        r_dir /= np.linalg.norm(r_dir)
        P, R = np.linalg.solve(np.column_stack([p_dir, r_dir]), -carga)
        return P if R > 0 else math.nan

    lo = max(a, 0.0) + 1e-4
    hi = math.pi / 2 + t - 1e-4
    rhos = np.linspace(lo, hi, 2001)
    vals = np.array([empuje(r) for r in rhos])
    ok = ~np.isnan(vals)
    if not ok.any():
        raise ValueError("Abstención: ninguna cuña de prueba está en equilibrio")
    i = int(np.nanargmax(vals) if activo else np.nanargmin(vals))
    a1, b1 = rhos[max(i - 1, 0)], rhos[min(i + 1, len(rhos) - 1)]
    for _ in range(80):                                    # sección dorada
        c1, d1 = b1 - (b1 - a1) / 1.618033988749895, a1 + (b1 - a1) / 1.618033988749895
        fc, fd = empuje(c1), empuje(d1)
        if (fc > fd) == activo:
            b1 = d1
        else:
            a1 = c1
    r = (a1 + b1) / 2
    return empuje(r), math.degrees(r)


def resolver_coulomb(s: SolicitudCoulomb) -> ResultadoCoulomb:
    K, psi = _formula(s)
    H, g, q = s.altura_m, s.peso_especifico_kn_m3, s.sobrecarga_kn_m2
    t, a, d = (math.radians(x) for x in (s.inclinacion_trasdos_grados, s.inclinacion_relleno_grados,
                                         s.friccion_muro_grados))
    P0, rho = _cuna(s, 0.0)
    K_cuna = P0 / (0.5 * g * H * H * (1 - s.kv))
    P = 0.5 * g * H * H * (1 - s.kv) * K + q * H * K * math.cos(t) / math.cos(t - a) * (1 - s.kv)
    Pq, _ = _cuna(s, q)
    res = max(abs(K_cuna - K) / K, abs(Pq - P) / P)
    if res > TOL_CUNA:
        raise ValueError(f"Abstención: la fórmula de Coulomb no coincide con la cuña de prueba (residuo {res:.2e})")
    ang = t + d if s.estado == "activo" else t - d          # dirección del empuje respecto a la horizontal
    pasos = (f"K = {K:.5f} por la fórmula de {'Mononobe-Okabe' if s.kh else 'Coulomb'}"
             + (f" (ψ = atan(kh/(1 − kv)) = {math.degrees(psi):.3f}°)" if s.kh else ""),
             f"Cuña de prueba: K = {K_cuna:.5f}, plano crítico a {rho:.3f}° sobre la horizontal",
             f"P = ½γH²(1 − kv)K + qHK·cos θ/cos(θ − α) = {P:.4g} kN/m (cuña: {Pq:.4g}; residuo {res:.1e})",
             f"Inclinado {math.degrees(ang):.2f}° sobre la horizontal: Ph = {P * math.cos(ang):.4g}, "
             f"Pv = {P * math.sin(ang):.4g} kN/m")
    return ResultadoCoulomb(estado=s.estado, coeficiente=K, coeficiente_cuna=K_cuna, angulo_plano_falla_grados=rho,
                            empuje_kn_m=P, empuje_cuna_kn_m=Pq, componente_horizontal_kn_m=P * math.cos(ang),
                            componente_vertical_kn_m=P * math.sin(ang),
                            angulo_sismico_grados=math.degrees(psi) if s.kh else None, residuo_cuna=res, pasos=pasos)
