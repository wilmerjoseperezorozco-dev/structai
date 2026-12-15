"""Falla de fondo y sifonamiento de excavaciones con tablestaca o pantalla (#547 F2). Preregistro: comentario F2 de #547.

Norma (PDF oficial local, leída el 2026-12-06; solo numeral y lectura propia):
- H.5.1.2.2, Ec. H.5.1-2: en arcillas blandas a firmes, la falla de fondo se revisa con Pv + Σq < Su·Nc / FS; Nc depende de
  la geometría y puede afectarlo el procedimiento constructivo. FS de la Tabla H.2.4-1: como la ecuación usa Su, se toma el
  FSBUM (`excavacion_estabilidad.FS_BASICO`): 1,40 construcción, 1,80 diseño (interpretación propia, HIPÓTESIS).
- H.5.2.4 (red de flujo cuando la cabeza no coincide con el freático) y H.8.2 (la tablestaca se prolonga hasta interceptar
  los estratos permeables).

HIPÓTESIS de investigación (no vienen de la NSR-10):
- Nc de Skempton: 5 (1 + 0,2 D/B)(1 + 0,2 B/L), D/B ≤ 2,5. El usuario puede dar su Nc.
- Flujo: solución por mapeo conforme de una tablestaca de hincado D en medio homogéneo, isótropo y profundo, con la diferencia
  de niveles Δh entre los dos lados: h(z) = (Δh/π)·Re arccos(t/D), t = z·√(1 + D²/z²). El recorrido real del lado retenido es
  más largo que D: usar D a los dos lados es conservador. Con un estrato impermeable cerca NO lo es (advertencia).
- Prisma de Terzaghi de ancho D/2: FS = γ'·D / (γw·h_a), h_a = cabeza en exceso promedio en su base.
"""
from __future__ import annotations

import math
import dataclasses
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import brentq

from .excavacion_estabilidad import FS_BASICO
from .numerico import trapezoid
from .tablestaca import GAMMA_AGUA, CasoPantalla, ResultadoTablestaca

N_PRISMA = 4001


def _finitos(**vals) -> None:
    """#559: NaN e ∞ pasan las comparaciones de rango sin activarlas; se rechazan aquí con el nombre del dato."""
    malos = [k for k, v in vals.items() if v is not None and not math.isfinite(v)]
    if malos:
        raise ValueError(f"valores no finitos: {', '.join(malos)}")


# ---------------------------------------------------------------- falla de fondo (Ec. H.5.1-2)
def nc_skempton(prof_m: float, ancho_m: float, largo_m: float | None = None) -> float:
    """Nc = 5 (1 + 0,2 D/B)(1 + 0,2 B/L), con D/B ≤ 2,5 y B/L ≤ 1; largo None = franja (B/L = 0)."""
    _finitos(prof_m=prof_m, ancho_m=ancho_m, largo_m=largo_m)
    if prof_m < 0 or ancho_m <= 0 or (largo_m is not None and largo_m <= 0):
        raise ValueError("profundidad >= 0, ancho > 0, largo > 0")
    b_l = 0.0 if largo_m is None else min(ancho_m / largo_m, 1.0)
    return 5.0 * (1.0 + 0.2 * min(prof_m / ancho_m, 2.5)) * (1.0 + 0.2 * b_l)


@dataclass(frozen=True)
class FallaFondo:
    pv_kpa: float
    sobrecarga_kpa: float
    su_kpa: float
    nc: float
    fs: float
    fs_requerido: float
    cumple: bool
    estado: str


def falla_fondo(pv_kpa: float, su_kpa: float, nc: float, sobrecarga_kpa: float = 0.0,
                estado: str = "construccion") -> FallaFondo:
    """Ec. H.5.1-2. `pv_kpa`: presión vertical total a la profundidad de excavación (γ·H del lado retenido)."""
    _finitos(pv_kpa=pv_kpa, su_kpa=su_kpa, nc=nc, sobrecarga_kpa=sobrecarga_kpa)
    if pv_kpa < 0 or su_kpa <= 0 or nc <= 0 or sobrecarga_kpa < 0:
        raise ValueError("pv >= 0, Su > 0, Nc > 0, sobrecarga >= 0")
    if (estado, False) not in FS_BASICO:                            # #559: antes KeyError
        raise ValueError(f"estado '{estado}' no reconocido: {sorted({e for e, _ in FS_BASICO})}")
    fs_req = FS_BASICO[(estado, False)][1]
    carga = pv_kpa + sobrecarga_kpa
    fs = math.inf if carga == 0 else su_kpa * nc / carga
    return FallaFondo(pv_kpa, sobrecarga_kpa, su_kpa, nc, fs, fs_req, fs >= fs_req, estado)


# ---------------------------------------------------------------- flujo bajo la tablestaca
def cabeza(x: np.ndarray | float, y: np.ndarray | float, d_m: float, dh_m: float):
    """Cabeza en exceso (sobre el nivel aguas abajo) en (x, y), y ≤ 0 bajo el fondo, pantalla en x = 0 de y = 0 a −D.
    x < 0 aguas arriba (cabeza Δh en la superficie), x > 0 aguas abajo (0)."""
    z = np.asarray(x, dtype=complex) + 1j * np.asarray(y, dtype=float)
    z = np.where(z == 0, 1e-15 + 0j, z)
    t = z * np.sqrt(1.0 + d_m ** 2 / z ** 2)
    return dh_m / math.pi * np.real(np.arccos(t / d_m))


def gradiente_salida(d_m: float, dh_m: float) -> float:
    """Fórmula cerrada en el pie aguas abajo junto a la pantalla: Δh / (π·D)."""
    return dh_m / (math.pi * d_m)


def cabeza_media_prisma(d_m: float, dh_m: float) -> float:
    """h_a: promedio de la cabeza en exceso en la base del prisma (y = −D, 0 < x < D/2)."""
    xs = np.linspace(1e-9 * d_m, d_m / 2.0, N_PRISMA)
    return float(trapezoid(cabeza(xs, -d_m, d_m, dh_m), xs) / (d_m / 2.0))


@dataclass(frozen=True)
class Sifonamiento:
    hincado_m: float
    dh_m: float
    flujo_cortado: bool
    gradiente_salida: float | None
    gradiente_critico: float | None             # None si no hay γsat del estrato (#1098)
    fs_gradiente: float | None
    cabeza_media_prisma_m: float | None
    fs_prisma: float | None
    gradiente_medio_recorrido: float | None      # descriptivo: Δh / (recorrido del lado retenido + D)
    advertencias: tuple[str, ...] = field(default_factory=tuple)
    # #763: "retenido_a_excavacion" (modelo evaluado), "sin_flujo" o "excavacion_a_retenido" (no soportado: FS None)
    sentido_flujo: str = "retenido_a_excavacion"


def sifonamiento(hincado_m: float, dh_m: float, gamma_sat: float, *, recorrido_retenido_m: float | None = None,
                 prof_impermeable_bajo_fondo_m: float | None = None, estratos_bajo_fondo: int = 1) -> Sifonamiento:
    """`hincado_m`: D bajo el fondo. `dh_m`: diferencia de niveles de agua. `recorrido_retenido_m`: longitud de pantalla
    bajo el freático del lado retenido (solo para el gradiente medio descriptivo)."""
    _finitos(hincado_m=hincado_m, dh_m=dh_m, gamma_sat=gamma_sat, recorrido_retenido_m=recorrido_retenido_m,
             prof_impermeable_bajo_fondo_m=prof_impermeable_bajo_fondo_m)
    if hincado_m <= 0 or dh_m < 0 or gamma_sat <= GAMMA_AGUA:
        raise ValueError("hincado > 0, Δh >= 0, gamma_sat > gamma agua")
    g_prima = gamma_sat - GAMMA_AGUA
    ic = g_prima / GAMMA_AGUA
    adv = []
    if estratos_bajo_fondo > 1:
        adv.append("hay más de un estrato bajo el fondo: el modelo homogéneo no representa su contraste de permeabilidad")
    if prof_impermeable_bajo_fondo_m is not None:
        if prof_impermeable_bajo_fondo_m <= hincado_m:
            return Sifonamiento(hincado_m, dh_m, True, None, ic, None, None, None, None,
                                ("la punta llega al estrato impermeable: flujo cortado (H.8.2)",))
        if prof_impermeable_bajo_fondo_m - hincado_m < 2.0 * hincado_m:
            adv.append("estrato impermeable a menos de 2·D bajo la punta: el modelo de medio profundo subestima el gradiente")
    if dh_m == 0:
        return Sifonamiento(hincado_m, 0.0, False, 0.0, ic, math.inf, 0.0, math.inf, 0.0, tuple(adv), sentido_flujo="sin_flujo")
    ie = gradiente_salida(hincado_m, dh_m)
    ha = cabeza_media_prisma(hincado_m, dh_m)
    medio = dh_m / (recorrido_retenido_m + hincado_m) if recorrido_retenido_m is not None else None
    return Sifonamiento(hincado_m, dh_m, False, ie, ic, ic / ie, ha, g_prima * hincado_m / (GAMMA_AGUA * ha), medio, tuple(adv))


def hincado_requerido(dh_m: float, gamma_sat: float, fs_objetivo: float, criterio: str = "prisma") -> float:
    """D que alcanza `fs_objetivo` (sin valor por defecto: la NSR-10 no lo fija). criterio: 'prisma' o 'gradiente'."""
    _finitos(dh_m=dh_m, gamma_sat=gamma_sat, fs_objetivo=fs_objetivo)
    if dh_m <= 0 or fs_objetivo <= 0 or criterio not in ("prisma", "gradiente"):
        raise ValueError("Δh > 0, fs_objetivo > 0, criterio 'prisma' o 'gradiente'")

    def f(d):
        s = sifonamiento(d, dh_m, gamma_sat)
        return (s.fs_prisma if criterio == "prisma" else s.fs_gradiente) - fs_objetivo
    return float(brentq(f, 1e-4 * dh_m, 1e3 * dh_m, xtol=1e-12, rtol=1e-14))


def revisar_sifonamiento(caso: CasoPantalla, r: ResultadoTablestaca, **kw) -> Sifonamiento | None:
    """Sifonamiento de una pantalla de F1: Δh = diferencia de niveles a cada lado y D = empotramiento de diseño.
    None si no hay agua a los dos lados o no hay solución. El suelo bajo el fondo es el estrato en la punta."""
    if r.sin_solucion or caso.nf_activo_m is None or caso.nf_pasivo_m is None:
        return None
    h, d = caso.altura_m, r.empotramiento_m
    dh = max(caso.nf_pasivo_m, 0.0) - caso.nf_activo_m
    if dh < 0:
        # #763: la excavación tiene más carga que el lado retenido; el flujo baja por el lado excavado y sale en el
        # retenido. El modelo (salida en el fondo de la excavación) no representa ese mecanismo: no se evalúa.
        est = caso.estratos[-1]
        # #1098: i_cr = (γsat − γw)/γw exige γsat; con γ (sobre el freático) no se conoce el peso sumergido: no se reporta.
        ic = (est.gamma_sat - GAMMA_AGUA) / GAMMA_AGUA if est.gamma_sat is not None else None
        adv = ["flujo invertido (más carga en la excavación que en el lado retenido): el modelo de salida "
               "en el fondo no lo representa; sifonamiento NO evaluado (#763)"]
        if ic is None:
            adv.append("sin γsat del estrato: gradiente crítico no calculado (#1098)")
        return Sifonamiento(r.empotramiento_m, -dh, False, None, ic, None, None, None, None, tuple(adv),
                            sentido_flujo="excavacion_a_retenido")
    acum, est, bajo = 0.0, caso.estratos[-1], 0
    for e in caso.estratos:
        if acum + e.espesor_m > h and acum < h + d:
            bajo += 1
        if acum <= h + d < acum + e.espesor_m:
            est = e
        acum += e.espesor_m
    res = sifonamiento(d, dh, est.gamma_sat or est.gamma, recorrido_retenido_m=h + d - caso.nf_activo_m,
                       estratos_bajo_fondo=max(bajo, 1), **kw)
    if est.gamma_sat is None:
        # #1098: con γ (menor que γsat) el gradiente crítico y el FS del prisma quedan del lado seguro, pero no son los reales
        res = dataclasses.replace(res, advertencias=res.advertencias + (
            "sin γsat del estrato en la punta: i_cr y el FS del prisma se calcularon con γ; quedan del lado seguro pero no "
            "son los reales: informe γsat (#1098)",))
    return res
