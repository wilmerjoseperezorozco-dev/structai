"""Tablestaca o pantalla en voladizo o con un apoyo, con ESTRATOS y NIVEL FREÁTICO a cada lado (#547 F1).

Generaliza `excavacion_contencion.py` (voladizo) y `excavacion_apuntalada.py` (un apoyo, apoyo libre en el pie), que siguen
iguales: sin agua y con un solo estrato este módulo los reproduce (validación V1 del preregistro de #547 F0).

Norma (PDF oficial local, leída el 2026-12-06; solo numeral y lectura propia):
- H.5.1.2.2: con tablestacas o muros colados se evalúan el empotramiento y el momento resistente mínimo de los elementos.
  La falla de fondo (Ec. H.5.1-2) y el flujo de agua (H.5.2.4, H.8.2) van en F2.
- Tabla H.6.9-1: volcamiento ≥ 3,00 (estático). La NSR-10 no da un factor específico para el hincado de una pantalla:
  el empuje pasivo se reduce con `fs_pasivo` (sin valor por defecto) y la salida reporta además la razón
  M_resistente / M_actuante con el pasivo SIN reducir, para que el ingeniero la compare con el 3,00 (HIPÓTESIS, F0 de #547).

HIPÓTESIS de investigación (no vienen de la NSR-10):
- Rankine por estrato, pared lisa, terreno horizontal; tensión del activo truncada a cero.
  Con agua, la parte efectiva se trunca y se suma u: en la grieta de tracción el activo nunca baja de u (grieta llena).
- Agua HIDROSTÁTICA a cada lado, sin flujo. Si los niveles difieren, en la realidad hay flujo bajo la pantalla que cambia
  las presiones: eso va en F2. El agua nunca se divide por `fs_pasivo`.
- Con φ = 0 (análisis no drenado, c = Su) Ka = Kp = 1 y σ'v + u = σv total: la misma fórmula da el análisis en totales.
- `fs_pasivo` reduce Kp a Kp/FS pero el coeficiente movilizado no baja de 1: dividir también σv por FS haría la
  resistencia menor que el peso del suelo y, con φ = 0, la pantalla nunca tendría solución. Con φ = 0 queda σv + 2Su/FS
  (el factor sobre la resistencia no drenada). Con Kp/FS > 1 (arenas usuales) coincide con los módulos anteriores.
- Voladizo: equilibrio de momentos respecto de la punta con el pasivo completo hasta ella y `factor_longitud` que amplía el
  empotramiento (método simplificado; el valor lo fija el usuario con su fuente). Un apoyo: apoyo libre en el pie.
- Sección: momento de servicio × 1,6 (factor de H en B.2.4, como `muro_pantalla.py`) y φ = 0,9 en acero (Título F).
  En concreto, el refuerzo sale de `muro_refuerzo.franja`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq

from .muro_refuerzo import Franja, franja, suelo as cobertura_suelo
from .numerico import trapezoid
from .validacion import exigir_finitos
from .viga import Materiales

GAMMA_AGUA = 9.81
FACTOR_H = 1.6
PHI_FLEXION_ACERO = 0.9
N_POR_TRAMO = 1500


@dataclass(frozen=True)
class Estrato:
    espesor_m: float
    gamma: float                    # sobre el nivel freático (kN/m³)
    c_kpa: float                    # cohesión efectiva, o Su si phi = 0
    phi_deg: float
    gamma_sat: float | None = None  # bajo el nivel freático; si None, igual a gamma

    def __post_init__(self) -> None:
        vals = (self.espesor_m, self.gamma, self.c_kpa, self.phi_deg) + (() if self.gamma_sat is None else (self.gamma_sat,))
        if not all(math.isfinite(v) for v in vals):                    # #559: NaN o ∞ no pasan las comparaciones
            raise ValueError("estrato: todos los valores deben ser finitos")
        if self.espesor_m <= 0 or self.gamma <= 0 or self.c_kpa < 0 or not 0.0 <= self.phi_deg < 60.0:
            raise ValueError("estrato: espesor > 0, gamma > 0, c >= 0 y 0 <= phi < 60°")
        if self.gamma_sat is not None and self.gamma_sat <= GAMMA_AGUA:
            raise ValueError("estrato: gamma_sat > peso unitario del agua")


@dataclass(frozen=True)
class CasoPantalla:
    """Profundidades medidas desde la cabeza de la pantalla (= terreno del lado retenido). El último estrato se prolonga."""
    estratos: tuple[Estrato, ...]
    altura_m: float                         # profundidad de excavación
    sobrecarga_kpa: float = 0.0
    nf_activo_m: float | None = None        # nivel freático del lado retenido; None = sin agua
    nf_pasivo_m: float | None = None        # nivel del agua del lado excavado; < altura = excavación inundada

    def __post_init__(self) -> None:
        vals = (self.altura_m, self.sobrecarga_kpa) + tuple(v for v in (self.nf_activo_m, self.nf_pasivo_m) if v is not None)
        if not all(math.isfinite(v) for v in vals):                    # #559
            raise ValueError("caso: altura, sobrecarga y niveles freáticos deben ser finitos")
        if not self.estratos or self.altura_m <= 0 or self.sobrecarga_kpa < 0:
            raise ValueError("caso: al menos un estrato, altura > 0, sobrecarga >= 0")
        for nf in (self.nf_activo_m, self.nf_pasivo_m):
            if nf is not None and nf < 0:
                raise ValueError("caso: niveles freáticos >= 0")


@dataclass(frozen=True)
class ResultadoTablestaca:
    tipo: str                                   # "voladizo" | "un_apoyo"
    sin_solucion: bool
    empotramiento_calculado_m: float | None     # D del equilibrio, antes de `factor_longitud`
    empotramiento_m: float | None               # D de diseño
    longitud_total_m: float | None
    momento_max_knm_por_m: float | None          # servicio
    reaccion_apoyo_kn_por_m: float | None
    razon_momentos_sin_reducir: float | None     # M_res / M_act con pasivo sin reducir y D de diseño (comparar con H.6.9-1)
    residuo_fuerzas_kn_por_m: float | None
    residuo_momentos_knm_por_m: float | None
    empuje_agua_neto_kn_por_m: float | None
    # #759: profundidad de empotramiento con la que se calcularon diagrama, momento máximo, reacción, residuos y empuje de agua. Es la
    # del EQUILIBRIO (método de apoyo libre); la longitud adicional de `factor_longitud` o del empotramiento mínimo es un
    # margen geométrico que no entra en el diagrama, porque con pasivo pleno en ese tramo la pantalla no estaría en
    # equilibrio. El momento máximo no cambia: ocurre sobre el punto de cortante nulo, por encima de esa profundidad.
    empotramiento_diagrama_m: float | None = None


def _malla(caso: CasoPantalla, prof: float) -> np.ndarray:
    """z de 0 a prof con todos los quiebres (estratos, niveles freáticos, fondo) repetidos para captar los saltos."""
    cortes = [0.0, prof, caso.altura_m]
    acum = 0.0
    for e in caso.estratos[:-1]:
        acum += e.espesor_m
        cortes.append(acum)
    cortes += [nf for nf in (caso.nf_activo_m, caso.nf_pasivo_m) if nf is not None]
    cortes = sorted({c for c in cortes if 0.0 <= c <= prof})
    partes = []
    for a, b in zip(cortes[:-1], cortes[1:]):
        partes.append(np.linspace(a, b, N_POR_TRAMO + 1))          # cantidad fija: el equilibrio es continuo en D
    return np.concatenate(partes) if partes else np.array([0.0, prof])


def _estrato_en(caso: CasoPantalla, z: np.ndarray, desde_abajo: bool) -> np.ndarray:
    """Índice del estrato en cada z. En un quiebre repetido, el primer punto toma el estrato de arriba y el segundo el de abajo."""
    bordes = np.cumsum([e.espesor_m for e in caso.estratos[:-1]])
    idx = np.searchsorted(bordes, z, side="right" if desde_abajo else "left")
    return idx


def _sigma_v_efectivo(caso: CasoPantalla, z: np.ndarray, z0: float, nf: float | None) -> np.ndarray:
    """σ'v exacta (lineal por tramos) desde z0 (cabeza o fondo de excavación) hasta z: quiebres en estratos y freático."""
    tope = max(float(z.max()), z0)
    bordes = list(np.cumsum([e.espesor_m for e in caso.estratos[:-1]]))
    quiebres = sorted({z0, tope, *[b for b in bordes if z0 < b < tope], *([nf] if nf is not None and z0 < nf < tope else [])})
    sv = [0.0]
    for a, b in zip(quiebres[:-1], quiebres[1:]):
        e = caso.estratos[min(int(np.searchsorted(bordes, 0.5 * (a + b), side="right")), len(caso.estratos) - 1)]
        sumergido = nf is not None and 0.5 * (a + b) > nf
        sv.append(sv[-1] + (b - a) * (((e.gamma_sat or e.gamma) - GAMMA_AGUA) if sumergido else e.gamma))
    return np.interp(z, quiebres, sv, left=0.0) if len(quiebres) > 1 else np.zeros_like(z)


FACTORIZACIONES = ("kp", "resistencia")


def _validar_factorizar(factorizar: str) -> None:
    if factorizar not in FACTORIZACIONES:
        raise ValueError("factorizar debe ser 'kp' (Kp_mov, enmienda F1) o 'resistencia' (c/F y tanφ/F, enmienda F1b)")


def _presiones(caso: CasoPantalla, d: float, fs_pasivo: float, factorizar: str = "kp"):
    """(z, empuje del lado retenido, resistencia del lado excavado) en kPa, cada uno con su agua.
    'kp': pasivo con Kp_mov = máx(Kp/FS, 1) y 2c√Kp/FS; activo sin reducir (enmienda F1).
    'resistencia': c/FS y tanφ/FS a los dos lados, sin otra reducción del pasivo (enmienda F1b)."""
    h = caso.altura_m
    z = _malla(caso, h + d)
    rep = np.concatenate([[False], np.diff(z) == 0.0])            # segundo punto de un quiebre repetido → estrato de abajo
    idx = np.where(rep, _estrato_en(caso, z, True), _estrato_en(caso, z, False))
    idx = np.minimum(idx, len(caso.estratos) - 1)
    phi = np.radians([caso.estratos[i].phi_deg for i in idx])
    c = np.array([caso.estratos[i].c_kpa for i in idx])
    if factorizar == "resistencia":
        phi, c = np.arctan(np.tan(phi) / fs_pasivo), c / fs_pasivo
    ka = np.tan(np.pi / 4 - phi / 2) ** 2
    kp = np.tan(np.pi / 4 + phi / 2) ** 2
    sva = _sigma_v_efectivo(caso, z, 0.0, caso.nf_activo_m)
    ua = GAMMA_AGUA * np.maximum(z - caso.nf_activo_m, 0.0) if caso.nf_activo_m is not None else np.zeros_like(z)
    act = np.maximum(ka * (sva + caso.sobrecarga_kpa) - 2.0 * c * np.sqrt(ka), 0.0) + ua
    nfp = caso.nf_pasivo_m                                          # < altura: excavación inundada (agua libre sobre el fondo)
    svp = _sigma_v_efectivo(caso, z, h, nfp)
    up = GAMMA_AGUA * np.maximum(z - nfp, 0.0) if nfp is not None else np.zeros_like(z)
    fp = 1.0 if factorizar == "resistencia" else fs_pasivo
    kp_mov = np.maximum(kp / fp, 1.0)                               # nunca bajo el estado isótropo (φ = 0 → σv + 2Su/FS)
    pas = np.where(z > h, kp_mov * svp + 2.0 * c * np.sqrt(kp) / fp, 0.0) + up
    return z, act, pas, ua, up


def _integral(f: np.ndarray, z: np.ndarray) -> float:
    return float(trapezoid(f, z))


def _diagramas(z, act, pas, reaccion: float = 0.0, prof_apoyo: float | None = None):
    """Cortante y momento desde la cabeza. M(z) = z·V(z) − ∫ s·p(s) ds: la misma cuadratura del equilibrio, así el
    momento en la punta (o respecto del apoyo) cierra con el valor que anuló `brentq`."""
    p = act - pas
    dz = np.diff(z)
    corte = np.concatenate([[0.0], np.cumsum(0.5 * (p[1:] + p[:-1]) * dz)])
    primer = np.concatenate([[0.0], np.cumsum(0.5 * ((p * z)[1:] + (p * z)[:-1]) * dz)])
    momento = z * corte - primer
    if prof_apoyo is not None:
        corte = corte - reaccion * (z >= prof_apoyo)
        momento = momento - reaccion * np.maximum(z - prof_apoyo, 0.0)
    return corte, momento


def dimensionar_voladizo(caso: CasoPantalla, fs_pasivo: float, *, factorizar: str, factor_longitud: float,
                         empotramiento_min_m: float = 0.0) -> ResultadoTablestaca:
    """Equilibrio de momentos respecto de la punta. `factor_longitud` (obligatorio) amplía el D calculado; 1,0 = sin ampliar.
    `factorizar` (obligatorio, sin valor por defecto): 'kp' o 'resistencia'. El mismo FS significa cosas distintas en cada uno."""
    _validar_factorizar(factorizar)
    exigir_finitos("tablestaca en voladizo", fs_pasivo=fs_pasivo, factor_longitud=factor_longitud,
                   empotramiento_min_m=empotramiento_min_m)
    if fs_pasivo < 1.0 or factor_longitud < 1.0 or empotramiento_min_m < 0:
        raise ValueError("fs_pasivo >= 1, factor_longitud >= 1, empotramiento_min >= 0")
    h = caso.altura_m

    def f(d, fs=fs_pasivo):
        z, act, pas, _, _ = _presiones(caso, d, fs, factorizar)
        return _integral((pas - act) * ((h + d) - z), z)
    lo, hi = 1e-3, 20.0 * h
    if f(lo) >= 0:
        d = 0.0
    elif f(hi) <= 0:
        return ResultadoTablestaca("voladizo", True, *([None] * 9))
    else:
        d = brentq(f, lo, hi, xtol=1e-12, rtol=1e-14)
    d_tot = max(d * factor_longitud, empotramiento_min_m)
    z, act, pas, ua, up = _presiones(caso, d, fs_pasivo, factorizar)          # #759: diagrama de equilibrio
    corte, momento = _diagramas(z, act, pas)
    # razón con pasivo sin reducir y D de diseño, respecto de la punta
    z1, a1, p1, _, _ = _presiones(caso, d_tot, 1.0)
    brazo = (h + d_tot) - z1
    m_act = _integral(a1 * brazo, z1)
    razon = _integral(p1 * brazo, z1) / m_act if m_act > 0 else math.inf
    return ResultadoTablestaca("voladizo", False, d, d_tot, h + d_tot, float(np.abs(momento).max()), None, razon,
                               float(corte[-1]), float(momento[-1]), _integral(ua - up, z), d)


def dimensionar_un_apoyo(caso: CasoPantalla, prof_apoyo_m: float, fs_pasivo: float, *, factorizar: str,
                         factor_longitud: float) -> ResultadoTablestaca:
    """Apoyo libre en el pie: momentos respecto del apoyo = 0 da D; el apoyo toma la fuerza neta.
    `factorizar` (obligatorio): 'kp' o 'resistencia' (ver `dimensionar_voladizo`)."""
    _validar_factorizar(factorizar)
    exigir_finitos("tablestaca con un apoyo", prof_apoyo_m=prof_apoyo_m, fs_pasivo=fs_pasivo, factor_longitud=factor_longitud)
    h = caso.altura_m
    if not 0.0 <= prof_apoyo_m < h or fs_pasivo < 1.0 or factor_longitud < 1.0:
        raise ValueError("0 <= prof_apoyo < altura, fs_pasivo >= 1, factor_longitud >= 1")

    def f(d, fs=fs_pasivo):
        z, act, pas, _, _ = _presiones(caso, d, fs, factorizar)
        return _integral((act - pas) * (z - prof_apoyo_m), z)
    lo, hi = 1e-3, 20.0 * h
    if f(lo) <= 0:
        d = lo
    elif f(hi) >= 0:
        return ResultadoTablestaca("un_apoyo", True, *([None] * 9))
    else:
        d = brentq(f, lo, hi, xtol=1e-12, rtol=1e-14)
    d_tot = d * factor_longitud
    z, act, pas, ua, up = _presiones(caso, d, fs_pasivo, factorizar)
    reaccion = _integral(act - pas, z)
    corte, momento = _diagramas(z, act, pas, reaccion, prof_apoyo_m)
    z1, a1, p1, _, _ = _presiones(caso, d_tot, 1.0)
    brazo = z1 - prof_apoyo_m
    m_act = _integral(a1 * brazo, z1)
    razon = _integral(p1 * brazo, z1) / m_act if m_act > 0 else math.inf
    res_m = float(momento[-1])                                      # del diagrama: con ΣF = 0, momento en la punta = ΣM
    return ResultadoTablestaca("un_apoyo", False, d, d_tot, h + d_tot, float(np.abs(momento).max()), reaccion, razon,
                               float(corte[-1]), res_m, _integral(ua - up, z), d)


@dataclass(frozen=True)
class SeccionAcero:
    mu_knm_por_m: float
    fy_mpa: float
    modulo_requerido_cm3_por_m: float           # W = Mu / (φ fy); buscar un perfil con W ≥ este valor


def seccion_acero(r: ResultadoTablestaca, fy_mpa: float) -> SeccionAcero:
    exigir_finitos("sección de acero", fy_mpa=fy_mpa)
    if r.sin_solucion or r.momento_max_knm_por_m is None or fy_mpa <= 0:
        raise ValueError("sin solución o fy inválido")
    mu = FACTOR_H * r.momento_max_knm_por_m
    return SeccionAcero(mu, fy_mpa, mu * 1e6 / (PHI_FLEXION_ACERO * fy_mpa) / 1e3)


def seccion_concreto(r: ResultadoTablestaca, espesor_mm: float, mat: Materiales) -> Franja:
    """Pantalla de concreto (muro colado) por franja de 1 m con `muro_refuerzo.franja`; cortante no evaluado aquí (vu = 0)."""
    exigir_finitos("sección de concreto", espesor_mm=espesor_mm)
    if r.sin_solucion or r.momento_max_knm_por_m is None:
        raise ValueError("sin solución")
    return franja("pantalla", FACTOR_H * r.momento_max_knm_por_m, 0.0, espesor_mm, cobertura_suelo, mat)
