"""Pantalla con varios niveles de apoyo (puntales o anclajes): envolventes aparentes, cargas en los apoyos, etapas de
excavación y capacidad del anclaje (#547 F3). Preregistro: comentario F3 de #547.

Norma (PDF oficial local, leída el 2026-12-06; solo numeral y lectura propia):
- H.5.1.2 (p. 1462): los empujes sobre puntales y anclajes salen de una envolvente de presiones sustentada por modelos y
  experiencia local; en arcillas depende del tipo y del fisuramiento; con freático somero el empuje es por lo menos el del
  agua; se incluyen sobrecargas; la precarga de anclajes varía por relajación y temperatura.
- H.5.1.2.3 (p. 1463): el anclaje se revisa por (a) tensor, (b) adherencia tensor–lechada, (c) adherencia lechada–terreno y
  (d) capacidad del terreno en la perforación.
- H.8.3 (p. 1480): se exige la secuencia completa de ejecución.

HIPÓTESIS de investigación (no vienen de la NSR-10; números de la literatura, sin texto):
- Envolventes de Peck (1969) en la forma de Terzaghi, Peck y Mesri. Arena: 0,65·Ka·γ·H, generalizada a estratos como
  1,3·Pa'/H (Pa' = empuje activo efectivo de Rankine sin cohesión hasta H), más Ka·q y la presión de agua. Arcilla blanda a
  media (γH/Su > 4): trapecio 0 → p_max en 0,25H, p_max = máx(γH + q − 4·m·Su, 0,3·γH). Arcilla firme fisurada: trapecio
  0,25H–0,5H–0,25H con p_max = coef·γH, coef entre 0,2 y 0,4 (lo da el usuario). En arcilla la presión nunca baja de u.
- Cargas en los apoyos por áreas tributarias con articulación en cada apoyo interior; el último vano se apoya en el suelo
  del fondo. El momento de la pantalla es el mayor de los vanos.
- Etapas: cada etapa excava hasta el apoyo siguiente más una sobreexcavación; la etapa 1 es un voladizo y las siguientes un
  apoyo en el último nivel instalado (los de arriba se ignoran: conservador para el momento y para la carga de ese apoyo).
  Es una COTA, no un valor de diseño: en el caso ilustrativo del PR #551 da 8,6 veces el momento de la envolvente. El
  momento de diseño sale de la envolvente; las etapas sirven para hallar la etapa crítica y el hincado. El análisis
  continuo por etapa (viga sobre todos los apoyos instalados y resortes de suelo) queda para #547 F6.
- Anclaje: los τ, la fracción admisible del tensor y el FS del bulbo los da el usuario (la norma pide experiencia local);
  el modo (d) no tiene método en la NSR-10: se reporta la presión media en el bulbo y se advierte.
"""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass, field

import numpy as np

from .numerico import trapezoid
from .validacion import exigir_finitos
from .tablestaca import (GAMMA_AGUA, CasoPantalla, ResultadoTablestaca, _sigma_v_efectivo, dimensionar_un_apoyo,
                         dimensionar_voladizo)

N_MALLA = 20001


# ---------------------------------------------------------------- envolventes aparentes
@dataclass(frozen=True)
class Envolvente:
    tipo: str                       # "arena" | "arcilla_blanda" | "arcilla_blanda_gec4" | "arcilla_firme"
    altura_m: float
    z: np.ndarray = field(repr=False)
    p_kpa: np.ndarray = field(repr=False)
    p_max_kpa: float
    fuerza_kn_por_m: float


def _malla(h: float, *quiebres) -> np.ndarray:
    """Malla de 0 a h con los quiebres de la envolvente incluidos: el trapecio es exacto en lo lineal por tramos."""
    extra = [q for q in quiebres if q is not None and 0.0 < q < h]
    return np.union1d(np.linspace(0.0, h, N_MALLA), np.array(extra, dtype=float))


def _agua(z: np.ndarray, nf: float | None) -> np.ndarray:
    return GAMMA_AGUA * np.maximum(z - nf, 0.0) if nf is not None else np.zeros_like(z)


def envolvente_arena(caso: CasoPantalla) -> Envolvente:
    h = caso.altura_m
    bordes0 = np.cumsum([e.espesor_m for e in caso.estratos[:-1]])
    z = _malla(h, caso.nf_activo_m, *bordes0)
    bordes = np.cumsum([e.espesor_m for e in caso.estratos[:-1]])
    idx = np.minimum(np.searchsorted(bordes, z, side="right"), len(caso.estratos) - 1)
    ka = np.tan(np.pi / 4 - np.radians([caso.estratos[i].phi_deg for i in idx]) / 2) ** 2
    sv = _sigma_v_efectivo(caso, z, 0.0, caso.nf_activo_m)
    pa_efectivo = float(trapezoid(ka * sv, z))
    p_suelo = 1.3 * pa_efectivo / h + float(trapezoid(ka, z)) / h * caso.sobrecarga_kpa
    p = p_suelo + _agua(z, caso.nf_activo_m)
    return Envolvente("arena", h, z, p, float(p.max()), float(trapezoid(p, z)))


def envolvente_arcilla_blanda(altura_m: float, gamma: float, su_kpa: float, sobrecarga_kpa: float = 0.0,
                              m: float = 1.0, nf_m: float | None = None) -> Envolvente:
    if altura_m <= 0 or gamma <= 0 or su_kpa <= 0 or m <= 0:
        raise ValueError("altura, gamma, Su y m > 0")
    h = altura_m
    p_max = max(gamma * h + sobrecarga_kpa - 4.0 * m * su_kpa, 0.3 * gamma * h)
    z = _malla(h, 0.25 * h, nf_m, None if nf_m is None else nf_m + p_max / GAMMA_AGUA)
    p = np.maximum(np.minimum(z / (0.25 * h), 1.0) * p_max, _agua(z, nf_m))
    return Envolvente("arcilla_blanda", h, z, p, float(p.max()), float(trapezoid(p, z)))


# ---------------------------------------------------------------- F3b (#554): Henkel (1971) según FHWA GEC 4
# FHWA-IF-99-015 (1999): Ec. 9 y Fig. 23c (p. 50), §5.2.6 y Ec. 11–12 (p. 57–58), Fig. 29 (p. 59). Solo números con cita.
NS_ARCILLA_FIRME = 4.0          # Ns < 4: arcilla firme a dura (envolvente_arcilla_firme)
NS_HENKEL = 5.14                # Ns > 5,14: Henkel; entre 4 y 5,14, KA constante
KA_TRANSICION = 0.22


def ka_henkel(altura_m: float, gamma: float, su_kpa: float, su_base_kpa: float, d_m: float) -> float:
    """Ec. 12: KA = 1 − 4Su/(γH) + 2√2 (d/H)(1 − 5,14 Sub/(γH)). d: profundidad de la superficie de falla bajo el fondo."""
    if altura_m <= 0 or gamma <= 0 or su_kpa <= 0 or su_base_kpa <= 0 or d_m < 0:
        raise ValueError("altura, gamma, Su y Sub > 0; d >= 0")
    gh = gamma * altura_m
    return 1.0 - 4.0 * su_kpa / gh + 2.0 * math.sqrt(2.0) * (d_m / altura_m) * (1.0 - 5.14 * su_base_kpa / gh)


def ka_gec4(altura_m: float, gamma: float, su_kpa: float, su_base_kpa: float, d_m: float) -> tuple[float, float, str]:
    """(KA, Ns, régimen). Ns = γH/Sub (Ec. 9: Su bajo el fondo). 4 < Ns < 5,14 → 0,22; Ns ≥ 5,14 → Henkel."""
    ka_h = ka_henkel(altura_m, gamma, su_kpa, su_base_kpa, d_m)
    ns = gamma * altura_m / su_base_kpa
    if ns <= NS_ARCILLA_FIRME:
        raise ValueError(f"Ns = {ns:.3f} <= 4: arcilla firme a dura, usar envolvente_arcilla_firme")
    if ns < NS_HENKEL:
        return KA_TRANSICION, ns, "transicion"
    return ka_h, ns, "henkel"


def envolvente_arcilla_blanda_gec4(altura_m: float, gamma: float, su_kpa: float, su_base_kpa: float, d_m: float,
                                   nf_m: float | None = None) -> Envolvente:
    """Fig. 23c con el KA de `ka_gec4`: p = KA·γH, subida lineal en el 0,25H superior. Sin sobrecarga (la Ec. 12 no la
    incluye) y sin el piso de 0,3γH de `envolvente_arcilla_blanda` (no está en la Fig. 23c). Válido con Su y Sub
    constantes; si no, equilibrio límite (§5.7.3, fuera de alcance)."""
    ka, _, _ = ka_gec4(altura_m, gamma, su_kpa, su_base_kpa, d_m)
    h = altura_m
    p_max = ka * gamma * h
    z = _malla(h, 0.25 * h, nf_m, None if nf_m is None else nf_m + p_max / GAMMA_AGUA)
    p = np.maximum(np.minimum(z / (0.25 * h), 1.0) * p_max, _agua(z, nf_m))
    return Envolvente("arcilla_blanda_gec4", h, z, p, float(p.max()), float(trapezoid(p, z)))


def envolvente_arcilla_firme(altura_m: float, gamma: float, coef: float, nf_m: float | None = None) -> Envolvente:
    if altura_m <= 0 or gamma <= 0 or not 0.2 <= coef <= 0.4:
        raise ValueError("altura y gamma > 0; coef entre 0,2 y 0,4")
    h = altura_m
    p_max = coef * gamma * h
    z = _malla(h, 0.25 * h, 0.75 * h, nf_m)
    forma = np.minimum(np.minimum(z / (0.25 * h), 1.0), np.maximum((h - z) / (0.25 * h), 0.0))
    p = np.maximum(forma * p_max, _agua(z, nf_m))
    return Envolvente("arcilla_firme", h, z, p, float(p.max()), float(trapezoid(p, z)))


# ---------------------------------------------------------------- cargas en los apoyos (áreas tributarias)
@dataclass(frozen=True)
class CargasApoyos:
    niveles_m: tuple[float, ...]
    reacciones_kn_por_m: tuple[float, ...]
    reaccion_fondo_kn_por_m: float
    momento_max_knm_por_m: float
    residuo_kn_por_m: float


def _tramo(z, p, a, b):
    """Viga simple entre a y b con la carga p: (reacción en a, reacción en b, momento máximo)."""
    sel = (z >= a) & (z <= b)
    zz, pp = z[sel], p[sel]
    if len(zz) < 2:
        return 0.0, 0.0, 0.0
    f = float(trapezoid(pp, zz))
    rb = float(trapezoid(pp * (zz - a), zz)) / (b - a)
    ra = f - rb
    corte = ra - np.concatenate([[0.0], np.cumsum(0.5 * (pp[1:] + pp[:-1]) * np.diff(zz))])
    mom = np.concatenate([[0.0], np.cumsum(0.5 * (corte[1:] + corte[:-1]) * np.diff(zz))])
    return ra, rb, float(np.abs(mom).max())


def cargas_apoyos(env: Envolvente, niveles_m: tuple[float, ...]) -> CargasApoyos:
    niv = tuple(sorted(niveles_m))
    if not niv or niv[0] < 0 or niv[-1] >= env.altura_m:
        raise ValueError("al menos un apoyo y todos sobre el fondo")
    z = np.union1d(env.z, np.array(niv))                          # los apoyos caen en la malla (la envolvente es lineal
    p = np.interp(z, env.z, env.p_kpa)                              # por tramos: interpolar no cambia el trapecio)
    reac = [0.0] * len(niv)
    sel = z <= niv[0]                                               # voladizo superior → todo al primer apoyo
    reac[0] += float(trapezoid(p[sel], z[sel]))
    m_top = float(trapezoid(p[sel] * (niv[0] - z[sel]), z[sel]))
    m_max = abs(m_top)
    for i in range(len(niv) - 1):
        ra, rb, mm = _tramo(z, p, niv[i], niv[i + 1])
        reac[i] += ra
        reac[i + 1] += rb
        m_max = max(m_max, mm)
    ra, rfondo, mm = _tramo(z, p, niv[-1], env.altura_m)
    reac[-1] += ra
    m_max = max(m_max, mm)
    return CargasApoyos(niv, tuple(reac), rfondo, m_max, sum(reac) + rfondo - env.fuerza_kn_por_m)


# ---------------------------------------------------------------- etapas de excavación (H.8.3)
@dataclass(frozen=True)
class Etapa:
    numero: int
    profundidad_m: float
    apoyo_m: float | None                   # None = voladizo
    resultado: ResultadoTablestaca


@dataclass(frozen=True)
class Secuencia:
    etapas: tuple[Etapa, ...]
    etapa_momento: int | None
    etapa_hincado: int | None


def etapas(caso: CasoPantalla, niveles_m: tuple[float, ...], sobreexcavacion_m: float, fs_pasivo: float, *,
           factorizar: str, factor_longitud: float) -> Secuencia:
    niv = tuple(sorted(niveles_m))
    if sobreexcavacion_m < 0 or not niv or niv[-1] >= caso.altura_m:
        raise ValueError("sobreexcavación >= 0 y apoyos sobre el fondo final")
    prof = [min(a + sobreexcavacion_m, caso.altura_m) for a in niv] + [caso.altura_m]
    out = []
    for k, d in enumerate(prof):
        c = dataclasses.replace(caso, altura_m=d)
        if k == 0:
            r = dimensionar_voladizo(c, fs_pasivo, factorizar=factorizar, factor_longitud=factor_longitud)
            out.append(Etapa(1, d, None, r))
        else:
            a = niv[k - 1]
            out.append(Etapa(k + 1, d, a, dimensionar_un_apoyo(c, a, fs_pasivo, factorizar=factorizar, factor_longitud=factor_longitud)))
    ok = [e for e in out if not e.resultado.sin_solucion]
    em = max(ok, key=lambda e: e.resultado.momento_max_knm_por_m).numero if ok else None
    eh = max(ok, key=lambda e: e.resultado.longitud_total_m).numero if ok else None
    return Secuencia(tuple(out), em, eh)


# ---------------------------------------------------------------- anclaje (H.5.1.2.3)
@dataclass(frozen=True)
class Anclaje:
    carga_kn: float
    capacidad_tensor_kn: float
    capacidad_tensor_lechada_kn: float
    capacidad_lechada_terreno_kn: float
    modo_gobierna: str
    cumple: bool
    bulbo_requerido_m: float
    presion_media_bulbo_kpa: float
    advertencias: tuple[str, ...]


def anclaje(reaccion_kn_por_m: float, separacion_m: float, inclinacion_deg: float, *, aps_mm2: float, fpu_mpa: float,
            fraccion_tensor: float, d_tendon_mm: float, tau_tendon_lechada_kpa: float, d_perforacion_mm: float,
            tau_lechada_terreno_kpa: float, fs_bulbo: float, bulbo_m: float) -> Anclaje:
    """Carga T = reacción × separación / cos(inclinación). Capacidades: (a) fracción·fpu·Aps; (b) τ_b·π·d_t·L_b;
    (c) τ_u·π·D_perf·L_b / FS. Bulbo requerido = el mayor L_b que piden (b) y (c)."""
    exigir_finitos("anclaje", reaccion_kn_por_m=reaccion_kn_por_m, separacion_m=separacion_m,
                   inclinacion_deg=inclinacion_deg, aps_mm2=aps_mm2, fpu_mpa=fpu_mpa, fraccion_tensor=fraccion_tensor,
                   d_tendon_mm=d_tendon_mm, tau_tendon_lechada_kpa=tau_tendon_lechada_kpa,
                   d_perforacion_mm=d_perforacion_mm, tau_lechada_terreno_kpa=tau_lechada_terreno_kpa,
                   fs_bulbo=fs_bulbo, bulbo_m=bulbo_m)
    vals = (reaccion_kn_por_m, separacion_m, aps_mm2, fpu_mpa, fraccion_tensor, d_tendon_mm, tau_tendon_lechada_kpa,
            d_perforacion_mm, tau_lechada_terreno_kpa, fs_bulbo, bulbo_m)
    if min(vals) <= 0 or not 0 <= inclinacion_deg < 90 or fraccion_tensor > 1 or fs_bulbo < 1:
        raise ValueError("valores positivos, 0 <= inclinación < 90°, fracción <= 1, FS >= 1")
    t = reaccion_kn_por_m * separacion_m / math.cos(math.radians(inclinacion_deg))
    cap_a = fraccion_tensor * fpu_mpa * aps_mm2 / 1e3
    por_m_b = tau_tendon_lechada_kpa * math.pi * d_tendon_mm / 1e3
    por_m_c = tau_lechada_terreno_kpa * math.pi * d_perforacion_mm / 1e3 / fs_bulbo
    caps = {"tensor": cap_a, "tensor_lechada": por_m_b * bulbo_m, "lechada_terreno": por_m_c * bulbo_m}
    if not all(math.isfinite(v) for v in (t, *caps.values())):      # #762: un modo no evaluable nunca da «cumple»
        raise ValueError("anclaje: carga o capacidad no finita (desbordamiento numérico); revise las magnitudes")
    modo = min(caps, key=caps.get)
    adv = ("modo (d) capacidad del terreno en la perforación: la NSR-10 no da método; se reporta la presión media en el bulbo",
           "la precarga varía con el tiempo por relajación y temperatura (H.5.1.2)")
    return Anclaje(t, cap_a, caps["tensor_lechada"], caps["lechada_terreno"], modo, min(caps.values()) >= t,
                   max(t / por_m_b, t / por_m_c), t / (math.pi * d_perforacion_mm / 1e3 * bulbo_m), adv)
