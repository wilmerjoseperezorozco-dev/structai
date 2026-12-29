"""Columna rectangular de concreto reforzado a flexo-compresión uniaxial (en el plano del pórtico) con detallado DMI/DMO/DES.

Diagrama de interacción por compatibilidad de deformaciones (C.10.2, C.10.3): bloque rectangular de Whitney, εcu = 0,003,
acero elastoplástico (Es = 200 GPa), barras perimetrales con n barras por cara (4n − 4 en total). Unidades: mm, MPa, kN, kN·m;
compresión positiva. Todo el chequeo contra las demandas es vectorial (np.interp sobre todas las combinaciones y columnas).

Verificado en el corpus nsr10_chunks (2026-11-08):
  C.10.2/C.10.3.3/.4 (límites 0,002 y 0,005), C.9.3.2.2 (φ = 0,65 con estribos, hasta 0,90 lineal en 0,002–0,005), C.9.3.2.3
  (φ cortante = 0,75), C.10.9.1/.2 (1 %–4 %, mínimo 4 barras), C.10.10.1.1/.2 y C.10-6 (kℓu/r ≤ 22, r = 0,3·h),
  C.21.6.1.1/.2 (≥ 300 mm y relación ≥ 0,4, DES), C.21.6.2.2 (ΣMnc ≥ 1,2·ΣMnb), C.21.6.3.1 (1 %–4 %), C.21.6.4.1 (ℓo ≥ máx(h; ℓn/6; 450)),
  C.21.6.4.3 y C-21-5 (so), C.21.6.4.5 (resto: ≤ mín(6db; 150)), C.21.6.5.1/.2 (Ve por Mpr; Vc = 0 si Pu < Ag·f'c/20),
  C.21.3.5.1/.2/.7/.9/.10/.11 y C-21-2/-3 (DMO: ≥ 250 mm, 1–4 %, Ash, so/2, 2·so fuera de ℓo).
NO verificado en el corpus (declarado en cada verificación):
  - (Pn,max = 0,75·φ·Po para estribos: VERIFICADO en C.10.3.6.2 / C.10-2; el ACI 318-08 da 0,80.)
  - (Ecuaciones C.21-7/-8 de Ash en DES: VERIFICADAS en C.21.6.4.4, coinciden con 0,3·(Ag/Ach − 1) y 0,09; ya eran = 3/2 de las
    C.21-2/-3 de DMO, que sí se verificaron: 0,2 y 0,06).
  - (so y ℓo en DMO: VERIFICADOS en C.21.3.5.6: so ≤ mín(8db; 16·dest; c/3; 150), ℓo ≥ máx(ℓn/6; c; 500).)
  - (Mpr = 1,25·fy con φ = 1,0: VERIFICADO en la notación C.2 y C.21.7.2.1.) Vc = 0,17·√f'c·b·d sin beneficio de la compresión axial (conservador); espaciamiento en DMI
    mín(16db; 48·dest; c) del ACI (C.7.10.5.2 no recuperado).
  - Esbeltez: magnificación VERIFICADA en C.10.10.6/.7 (EI = 0,4·Ec·Ig/(1+βdns) C.10-15; Pc con 0,75 C.10-12/-13; δs = 1/(1−Q) C.10-20;
    M2,mín = Pu(15+0,03h) C.10-17; Ec = 4700√f'c C.8.5.1). Cm = 1,0 es conservador (la norma permite 0,6+0,4·M1/M2, C.10-16).
    El valor de k viene del llamador (Jackson–Moreland / nomogramas NO están en el corpus; la norma da k=1,0 sin desplazamiento, C.10.10.6.3,
    y k ≥ 1,0 con desplazamiento, C.10.10.7.2).
Supuestos: sección con refuerzo simétrico perimetral, recubrimiento libre al estribo, sin torsión, sin biaxial (pórtico plano).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import cached_property, lru_cache
from typing import Optional

import numpy as np

from .viga import (AREA_MM2, DIAMETRO_MM, PHI_CORTANTE, Materiales, Verificacion, beta1, estribo_minimo_columna,
                   verificar_fc_capacidad)

ES = 200_000.0
EPS_CU = 0.003
PHI_COMPRESION = 0.65            # C.9.3.2.2(b), estribos
PHI_TRACCION = 0.90
EPS_COMPRESION = 0.002           # C.10.3.3: permitido solo para Grado 420 (ver eps_compresion)
EPS_TRACCION = 0.005             # C.10.3.4
FACTOR_PN_MAX = 0.75             # C.10-2 según el corpus (ACI: 0,80) — ver docstring
RHO_MIN, RHO_MAX = 0.01, 0.04
FACTOR_MPR = 1.25
NIVELES = ("DMI", "DMO", "DES")
BARRAS_COL = ("5", "6", "7", "8", "9", "10", "11")   # #460 F3; #14/#18 fuera: no admiten traslapo (C.12.14.2.1)
N_CARA = (2, 3, 4, 5, 6)
ESTRIBOS_COL = ("3", "4")
PASO_S = 25.0
S_MIN = 50.0
ESBELTEZ_SIN_EFECTO = 22.0
ESBELTEZ_MAX = 100.0
PHI_RIGIDEZ = 0.75
Q_SIN_AMPLIFICAR = 0.05
AXIAL_BAJO = 0.10                  # C.21.3.2 / C.21.6.1: Pu ≤ Ag·f'c/10 → también reglas de viga (#487)
RHO_MAX_VIGA = 0.025               # C.21.3.4.3 / C.21.5.2.1, cuantía de cada cara
RAZON_SEGUNDO_ORDEN_MAX = 1.4      # C.10.10.2.1: momento total con segundo orden ≤ 1,4 × el de primer orden
DELTA_S_MAX = 1.5                  # C.10.10.7.3: δs por 1/(1−Q) hasta 1,5; por encima, otro método
RATIO_NUDO = 1.2


def eps_compresion(fy: float) -> float:
    """Límite de sección controlada por compresión, C.10.3.3 (#457).

    Es la deformación de fluencia εy = fy/Es; para refuerzo Grado 420 la norma permite fijarlo en 0,002, que se
    conserva para no cambiar ningún resultado de 420. Con fy = 280 queda 0,0014 y con fy = 520, 0,0026.
    """
    return EPS_COMPRESION if abs(fy - 420.0) < 1e-9 else fy / ES


def phi_de_eps_t(eps_t, fy: float):
    """φ de C.9.3.2: 0,65 hasta εt = εy (C.10.3.3), lineal hasta 0,90 en εt = 0,005. Acepta escalar o arreglo."""
    eps_c = eps_compresion(fy)
    return np.clip(PHI_COMPRESION + (PHI_TRACCION - PHI_COMPRESION) * (np.asarray(eps_t, dtype=float) - eps_c)
                   / (EPS_TRACCION - eps_c), PHI_COMPRESION, PHI_TRACCION)


@dataclass(frozen=True)
class SeccionColumna:
    h: float                 # canto en el plano de flexión (mm)
    b: float                 # ancho perpendicular (mm)
    n_cara: int              # barras por cara (≥ 2)
    dia: str
    estribo: str
    recubrimiento: float = 40.0

    @property
    def n_barras(self) -> int:
        return 4 * self.n_cara - 4

    @property
    def ast(self) -> float:
        return self.n_barras * AREA_MM2[self.dia]

    @property
    def rho(self) -> float:
        return self.ast / (self.h * self.b)

    @property
    def d_borde(self) -> float:
        return self.recubrimiento + DIAMETRO_MM[self.estribo] + DIAMETRO_MM[self.dia] / 2

    @property
    def sep_barras(self) -> float:
        """Separación centro a centro entre barras adyacentes de una cara (mm), dirección del lado menor."""
        return (min(self.h, self.b) - 2 * self.d_borde) / (self.n_cara - 1)

    @property
    def hx(self) -> float:
        """Máxima separación centro a centro entre ramas o ganchos (mm): la de la cara mayor, porque el número de barras por
        cara es el mismo en las cuatro (C.21.6.4.2, C-21-5, C.21.3.5.8; #500). La separación libre usa el lado menor."""
        return (max(self.h, self.b) - 2 * self.d_borde) / (self.n_cara - 1)

    @property
    def separacion_libre(self) -> float:
        return self.sep_barras - DIAMETRO_MM[self.dia]


@dataclass(frozen=True)
class Curva:
    P_n: np.ndarray            # kN, nominal (creciente)
    M_n: np.ndarray            # kN·m, nominal
    Pf: np.ndarray             # kN, frontera de diseño φPn (creciente, truncada en φPn,max)
    Mf: np.ndarray             # kN·m, φMn en la frontera
    po: float                  # kN
    p_max_phi: float           # kN, φPn,max
    p_min: float               # kN, tracción pura (negativa)


def _malla_c(h: float, ys: np.ndarray, b1: float, fye: float, eps_c: float = EPS_COMPRESION) -> np.ndarray:
    """Profundidades c del eje neutro para la curva (#455).

    La interpolación lineal entre puntos sobrestima la capacidad cuando una cuerda cruza un quiebre. Por eso se incluyen
    los valores exactos de c de cada quiebre: εt = εy de C.10.3.3 (eps_c) y 0,005 (cambio de φ), fluencia de cada fila en tracción y en
    compresión, el bloque que alcanza cada fila (a = y, a ambos lados del salto) y a = h. La malla llega hasta
    c = 1000h para que la cima sea la de compatibilidad y no una recta hasta Po.
    """
    eps_y = fye / ES
    d_t = float(ys[-1])
    quiebres = [EPS_CU * d_t / (EPS_CU + eps_c), EPS_CU * d_t / (EPS_CU + EPS_TRACCION), h / b1]
    for y in ys:
        quiebres.append(EPS_CU * y / (EPS_CU + eps_y))
        if EPS_CU > eps_y:
            quiebres.append(EPS_CU * y / (EPS_CU - eps_y))
        quiebres += [y / b1 * (1 - 1e-9), y / b1 * (1 + 1e-9)]
    base = np.concatenate([np.geomspace(1e-3 * h, h, 1200), np.linspace(h, 8.0 * h, 300),
                           np.geomspace(8.0 * h, 1000.0 * h, 60)])
    c = np.unique(np.concatenate([base, np.array(quiebres)]))
    return c[c > 0]


def _envolvente_inferior(P: np.ndarray, M: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Envolvente inferior M(P) de la curva, con P estrictamente creciente (#455).

    Cuando el bloque alcanza una fila, P(c) baja un poco (−0,85f'c·As) y para esos P hay varias c, con M distintos;
    la rama de menor M puede ser la de antes o la de después del salto. Antes se aplanaba P con maximum.accumulate y
    quedaban P repetidos con M distintos, donde np.interp no está definido. Ahora la curva se parte en tramos con P
    creciente, y en cada P se toma el menor M de los tramos que lo contienen (lo conservador), agregando los puntos
    donde dos tramos se cruzan para que la interpolación lineal no quede por encima de la envolvente.
    """
    # P saturado (c muy grande) da valores iguales seguidos: no son saltos; se conserva el primero de cada racha
    distinto = np.concatenate([[True], np.diff(P) != 0])
    P, M = P[distinto], M[distinto]
    cortes = np.where(np.diff(P) < 0)[0] + 1
    tramos = [(p, m) for p, m in zip(np.split(P, cortes), np.split(M, cortes)) if len(p) >= 1]
    if len(tramos) == 1:
        return P, M
    # Donde empieza o termina un tramo la envolvente salta en el mismo P: un punto a cada lado deja el escalón vertical
    # (si no, la interpolación lineal lo reparte sobre todo el intervalo vecino).
    delta = 1e-9 * max(float(np.abs(P).max()), 1.0)
    bordes = [x for p, _ in tramos for x in (p[0] - delta, p[-1] + delta)]
    grilla = np.unique(np.concatenate([P, np.array(bordes)]))
    grilla = grilla[(grilla >= P.min()) & (grilla <= P.max())]

    def evaluar(g):
        vals = np.full((len(tramos), len(g)), np.inf)
        for k, (p, m) in enumerate(tramos):
            dentro = (g >= p[0]) & (g <= p[-1])
            vals[k, dentro] = np.interp(g[dentro], p, m) if len(p) > 1 else m[0]
        return vals

    vals = evaluar(grilla)
    arg = vals.argmin(axis=0)
    extra = []
    for i in np.where(arg[:-1] != arg[1:])[0]:
        a, b = arg[i], arg[i + 1]
        g0, g1 = grilla[i], grilla[i + 1]
        va = vals[a, i:i + 2]
        vb = vals[b, i:i + 2]
        if np.all(np.isfinite(va)) and np.all(np.isfinite(vb)):
            d0, d1 = va[0] - vb[0], va[1] - vb[1]
            if d0 * d1 < 0:
                extra.append(g0 + (g1 - g0) * d0 / (d0 - d1))
    if extra:
        grilla = np.unique(np.concatenate([grilla, np.array(extra)]))
        vals = evaluar(grilla)
    return grilla, vals.min(axis=0)


@lru_cache(maxsize=16384)
def curva(h: float, b: float, n_cara: int, dia: str, estribo: str, rec: float, fc: float, fy: float, fy_factor: float = 1.0,
          con_phi: bool = True) -> Curva:
    """Curva de interacción. fy_factor = 1,25 y con_phi = False para la resistencia probable Mpr."""
    sec = SeccionColumna(h, b, n_cara, dia, estribo, rec)
    A1 = AREA_MM2[dia]
    ys = np.linspace(sec.d_borde, h - sec.d_borde, n_cara)
    idx = np.arange(n_cara)
    as_fila = np.where((idx == 0) | (idx == n_cara - 1), n_cara * A1, 2 * A1)
    fye = fy * fy_factor
    b1 = beta1(fc)
    c = _malla_c(h, ys, b1, fye, eps_compresion(fy))
    eps = EPS_CU * (c[:, None] - ys[None, :]) / c[:, None]
    fs = np.clip(ES * eps, -fye, fye)
    a = np.minimum(b1 * c, h)
    dentro = ys[None, :] < a[:, None]
    fuerzas = as_fila[None, :] * (fs - 0.85 * fc * dentro)
    cc = 0.85 * fc * b * a
    Pn = (cc + fuerzas.sum(axis=1)) / 1e3
    Mn = (cc * (h / 2 - a / 2) + (fuerzas * (h / 2 - ys[None, :])).sum(axis=1)) / 1e6
    eps_t = EPS_CU * (ys[-1] - c) / c
    if con_phi:
        phi = phi_de_eps_t(eps_t, fy)
    else:
        phi = np.ones_like(c)
    po = (0.85 * fc * (h * b - sec.ast) + fye * sec.ast) / 1e3
    p_min = -fye * sec.ast / 1e3
    Pn = np.concatenate([[p_min], Pn, [po]])
    Mn = np.concatenate([[0.0], Mn, [0.0]])
    phi = np.concatenate([[phi[0]], phi, [phi[-1]]])
    Pphi, Mphi = _envolvente_inferior(phi * Pn, phi * Mn)
    Pn, Mn = _envolvente_inferior(Pn, Mn)
    p_max = FACTOR_PN_MAX * (PHI_COMPRESION if con_phi else 1.0) * po
    ok = Pphi < p_max
    m_cierre = float(np.interp(p_max, Pphi, Mphi))
    Pf, Mf = np.append(Pphi[ok], p_max), np.append(Mphi[ok], m_cierre)
    return Curva(Pn, Mn, Pf, Mf, po, p_max, p_min)


def phi_mn_arr(cv: Curva, P: np.ndarray) -> np.ndarray:
    """φMn (kN·m) con φPn = P; NaN donde P > φPn,max o P < −φ·fy·Ast."""
    P = np.asarray(P, dtype=float)
    out = np.interp(P, cv.Pf, cv.Mf)
    return np.where((P > cv.p_max_phi + 1e-9) | (P < cv.Pf[0] - 1e-9), np.nan, out)


def mn_arr(cv: Curva, P: np.ndarray) -> np.ndarray:
    """Mn nominal (φ = 1) con Pn = P (C.21.6.2.2: fuerza axial mayorada); NaN fuera de rango."""
    P = np.asarray(P, dtype=float)
    out = np.interp(P, cv.P_n, cv.M_n)
    return np.where((P > cv.po + 1e-9) | (P < cv.p_min - 1e-9), np.nan, out)


def phi_mn_a(cv: Curva, Pu: float) -> float:
    return float(phi_mn_arr(cv, np.array([Pu]))[0])


def mn_a(cv: Curva, Pu: float) -> float:
    return float(mn_arr(cv, np.array([Pu]))[0])


@dataclass(frozen=True)
class DemandaColumna:
    """Demandas del análisis para TODAS las columnas (ambos extremos) y combinaciones, en el eje del nudo."""
    P: np.ndarray                 # (m,) Pu (kN, compresión +) de cada punto combinación×columna
    M_ns: np.ndarray              # (m, 2) momentos de cargas gravitacionales en los extremos (kN·m, con signo)
    M_s: np.ndarray               # (m, 2) momentos de sismo (kN·m, con signo)
    V: float                      # kN, cortante máximo de las combinaciones (ya con δs)
    V_sismo: float                # kN, cortante máximo producido solo por E (con δs)
    delta_s: float                # 1/(1−Q) máximo de los entrepisos (1,0 si Q ≤ 0,05)
    k_lu_max_m: float             # máx k·ℓu (m), k aportado por el llamador
    lu_min_m: float
    lu_max_m: float
    beta_dns: float | np.ndarray  # axial sostenida / axial mayorada de la MISMA combinación (C.10.10.6.2): escalar o uno por punto
    nudos: tuple                  # ((interior: bool, p_inf (nE,), p_sup (nE,) | None), ...)
    P_sismo: Optional[np.ndarray] = None    # Pu de las combinaciones con E (para Ve); None = todas
    # Pu máximo de cada columna en todas las combinaciones (kN); None = una sola columna, máx(P). Fija el alcance de C.21.3.2 /
    # C.21.6.1: si alguna columna que usa este armado no pasa de Ag·f'c/10, el armado cumple además las reglas de viga (#487).
    pu_max_por_columna: Optional[np.ndarray] = None

    @cached_property
    def nudos_concatenados(self) -> Optional[tuple]:
        """Los Pu de todos los nudos en un solo arreglo, para evaluar ΣMnc con una interpolación por curva en vez de una por
        nudo (#221: `_scwb` era el 60 % del diseño de columna). None si no hay nudos o si la forma no permite concatenar.
        Se calcula una vez por demanda: el diseño integral evalúa la misma demanda con varias vigas candidatas."""
        if not self.nudos:
            return None
        inf = [np.asarray(pi, dtype=float).ravel() for _, pi, _ in self.nudos]
        largos = np.array([x.size for x in inf])
        if (largos == 0).any():
            return None
        inicios = np.concatenate([[0], np.cumsum(largos)[:-1]])
        con_sup = [k for k, (_, _, ps) in enumerate(self.nudos) if ps is not None]
        sup = [np.asarray(self.nudos[k][2], dtype=float).ravel() for k in con_sup]
        if any(x.size != largos[k] for x, k in zip(sup, con_sup)):
            return None
        pos_sup = (np.concatenate([np.arange(inicios[k], inicios[k] + largos[k]) for k in con_sup]) if con_sup
                   else np.zeros(0, dtype=int))
        p_sup = np.concatenate(sup) if sup else np.zeros(0)
        interior = np.array([bool(i) for i, _, _ in self.nudos])
        return np.concatenate(inf), inicios, pos_sup, p_sup, interior


@dataclass(frozen=True)
class DisenoColumna:
    h: float
    b: float
    n_cara: int
    dia: str
    estribo: str
    nivel: str
    s_conf: float
    s_fuera: float
    lo_mm: float
    n_estribos: int
    verificaciones: tuple[Verificacion, ...]

    @property
    def n_barras(self) -> int:
        return 4 * self.n_cara - 4

    def separacion_libre(self, recubrimiento: float) -> float:
        """Distancia libre mínima entre barras del perímetro (mm)."""
        return SeccionColumna(self.h, self.b, self.n_cara, self.dia, self.estribo, recubrimiento).separacion_libre

    @property
    def ganchos_por_estribo(self) -> int:
        """Ganchos suplementarios por juego de estribos: el diseño supone una rama en cada barra del perímetro (Av = n·Ab y hx,
        C.7.10.5.3); el estribo perimetral toma las esquinas, así que quedan n_cara − 2 por dirección (#488)."""
        return 2 * (self.n_cara - 2)

    @property
    def n_ganchos(self) -> int:
        """Total en la altura: los ganchos acompañan a todos los estribos, dentro y fuera de ℓo (el cortante fuera de ℓo
        también usa n ramas)."""
        return self.ganchos_por_estribo * self.n_estribos

    @property
    def cumple(self) -> bool:
        return all(v.cumple for v in self.verificaciones)


def _redondeo(s: float) -> float:
    return math.floor(s / PASO_S) * PASO_S


def ash_requerido(sec: SeccionColumna, s: float, m: Materiales, nivel: str) -> float:
    """Área total de estribos por dirección (mm²). DES: C.21-7/-8 (verificadas en C.21.6.4.4); DMO: C.21-2/-3 (verificadas)."""
    cov = sec.recubrimiento
    # #716: bc y Ach se miden entre los bordes EXTERNOS del refuerzo transversal (NSR-10 C.2, notación de bc y Ach).
    # `recubrimiento` es libre hasta la cara exterior del estribo (ver d_borde), así que bc = lado − 2·cov, sin restar
    # medio estribo (antes se restaba y subestimaba Ash). Se usa el lado mayor: Ash por dirección queda conservador.
    bc = max(sec.h, sec.b) - 2 * cov
    ag, ach = sec.h * sec.b, (sec.h - 2 * cov) * (sec.b - 2 * cov)
    k1, k2 = (0.3, 0.09) if nivel == "DES" else (0.2, 0.06)
    return max(k1 * s * bc * m.fc / m.fyt * (ag / ach - 1), k2 * s * bc * m.fc / m.fyt)


def so_des(hx: float) -> float:
    """C.21.6.4.3 con la ecuación C-21-5: so = 100 + (350 − hx)/3, entre 100 y 150 mm."""
    return min(150.0, max(100.0, 100.0 + (350.0 - hx) / 3.0))


def contar_estribos_col(altura_mm: float, lo: float, s_conf: float, s_fuera: float) -> int:
    if lo <= 0:
        return math.ceil(altura_mm / s_conf) + 1
    lo = min(lo, altura_mm / 2)
    n_conf = 2 * (math.ceil((lo - 25.0) / s_conf) + 1)
    return n_conf + max(0, math.ceil((altura_mm - 2 * lo) / s_fuera) - 1)


def k_lu_sin_desplazamiento_m(dem: DemandaColumna) -> float:
    """k·ℓu para Pc de δns: min(k·ℓu dado, ℓu máximo), es decir k ≤ 1 (C.10.10.6.3)."""
    return min(dem.k_lu_max_m, dem.lu_max_m)


def beta_dns_por_combinacion(coef_d: np.ndarray, axial_d: float, axial_gravedad: np.ndarray, puntos: int) -> np.ndarray:
    """βdns del piso en cada combinación (C.10.10.6.2), repetido para los `puntos` columna de esa combinación: carga permanente
    mayorada entre carga axial mayorada por gravedad, ambas del piso. En 1,4D y 0,9D ± E vale 1 (#680). El sismo y el viento no
    entran al denominador: su suma en el piso es casi nula y omitirla deja βdns del lado seguro."""
    total = np.asarray(axial_gravedad, dtype=float)
    beta = np.divide(np.asarray(coef_d, dtype=float) * axial_d, total, out=np.ones_like(total), where=total > 0)
    return np.repeat(np.clip(beta, 0.0, 1.0), puntos)


def segundo_orden(h: float, b: float, dem: DemandaColumna, m: Materiales) -> Optional[tuple[np.ndarray, float, float]]:
    """(Mu de diseño por punto, esbeltez kℓu/r, razón M2º/M1º de C.10.10.2.1); None si kℓu/r > 100 o Pu ≥ ~0,75·Pc.

    La razón se toma por combinación: M1º = max(|Mns + Ms|, M2,mín) y M2º = δns·max(|Mns + δs·Ms|, M2,mín), con
    M2,mín solo en el procedimiento de magnificación (kℓu/r > 22). Depende de la sección y de las demandas, no del armado (#485)."""
    r = 0.3 * h
    esb = dem.k_lu_max_m * 1000 / r
    if esb > ESBELTEZ_MAX:
        return None
    m1 = np.abs(dem.M_ns + dem.M_s).max(axis=1)
    ms = np.abs(dem.M_ns + dem.delta_s * dem.M_s).max(axis=1)
    if esb <= ESBELTEZ_SIN_EFECTO:
        return ms, esb, _razon(ms, m1)
    ec = 4700.0 * math.sqrt(m.fc)
    ei = 0.4 * ec * (b * h**3 / 12) / (1 + dem.beta_dns)
    # δns es el magnificador sin desplazamiento lateral (C.10.10.6): su k es el del elemento arriostrado, ≤ 1, y
    # C.10.10.6.3 permite 1,0. El k ≥ 1 del pórtico con desplazamiento (C.10.10.7.2) va en la esbeltez y en δs, no aquí
    # (#492). Si el llamador da k < 1 se respeta.
    pc = math.pi**2 * ei / (k_lu_sin_desplazamiento_m(dem) * 1000) ** 2 / 1e3   # kN
    pu = np.maximum(dem.P, 0.0)
    den = 1.0 - pu / (PHI_RIGIDEZ * pc)
    if (den <= 0.05).any():
        return None
    dns = np.maximum(1.0 / den, 1.0)
    # C.10-11 con C.10.10.6.5: Mc = δns·M2 y M2 no se toma menor que M2,mín; el mínimo también se magnifica (#496)
    m_min = pu * (15.0 + 0.03 * h) / 1e3
    mc = dns * np.maximum(ms, m_min)
    return mc, esb, _razon(mc, np.maximum(m1, m_min))


def _razon(m2: np.ndarray, m1: np.ndarray) -> float:
    """max(M2º/M1º) sobre las combinaciones con momento de primer orden; 1,0 si ninguna lo tiene."""
    con = m1 > 1e-9
    return float((m2[con] / m1[con]).max()) if con.any() else 1.0


def momentos_diseno(h: float, b: float, dem: DemandaColumna, m: Materiales) -> Optional[tuple[np.ndarray, float]]:
    """(Mu de diseño por punto, esbeltez) con magnificación; None si la columna es demasiado esbelta o inestable, o si el
    segundo orden pasa de 1,4 veces el primero (C.10.10.2.1, #485)."""
    so = segundo_orden(h, b, dem, m)
    if so is None or so[2] > RAZON_SEGUNDO_ORDEN_MAX + 1e-9:
        return None
    return so[0], so[1]


def _geometria(h: float, b: float, nivel: str) -> Optional[list[Verificacion]]:
    geom: list[Verificacion] = []
    if nivel == "DES":
        geom.append(Verificacion("Dimensión menor ≥ 300 mm", 300.0, min(h, b), "mm", min(h, b) >= 300.0, "C.21.6.1.1"))
        geom.append(Verificacion("Relación menor/mayor ≥ 0,4", 0.4, min(h, b) / max(h, b), "-", min(h, b) / max(h, b) >= 0.4, "C.21.6.1.2"))
    elif nivel == "DMO":
        geom.append(Verificacion("Dimensión menor ≥ 250 mm", 250.0, min(h, b), "mm", min(h, b) >= 250.0, "C.21.3.5.1"))
    return None if any(not g.cumple for g in geom) else geom


def _scwb(cv: Curva, dem: DemandaColumna, mnb_int: float, mnb_ext: float, cv_sup: Optional[Curva] = None) -> float:
    """Menor cociente ΣMnc/(1,2·ΣMnb) sobre todos los nudos y combinaciones con sismo; NaN si algún Mn no existe.

    Ruta vectorizada: el mismo valor, bit a bit, que el recorrido nudo por nudo (`_scwb_por_nudo`). La interpolación es
    elemento a elemento y dividir entre un ΣMnb positivo es monótono, así que min(aᵢ)/d = min(aᵢ/d)."""
    v = dem.nudos_concatenados
    if v is None:
        return _scwb_por_nudo(cv, dem, mnb_int, mnb_ext, cv_sup)
    p_inf, inicios, pos_sup, p_sup, interior = v
    mc = mn_arr(cv, p_inf)
    if p_sup.size:
        mc[pos_sup] = mc[pos_sup] + mn_arr(cv_sup if cv_sup is not None else cv, p_sup)
    if np.isnan(mc).any():
        return math.nan
    minimos = np.minimum.reduceat(mc, inicios)
    peor = math.inf
    if interior.any():
        peor = min(peor, float(minimos[interior].min()) / (RATIO_NUDO * max(mnb_int, 1e-9)))
    if not interior.all():
        peor = min(peor, float(minimos[~interior].min()) / (RATIO_NUDO * max(mnb_ext, 1e-9)))
    return peor


def _scwb_por_nudo(cv: Curva, dem: DemandaColumna, mnb_int: float, mnb_ext: float, cv_sup: Optional[Curva] = None) -> float:
    """Recorrido nudo por nudo (referencia de `_scwb` y ruta para nudos que no se pueden concatenar)."""
    peor = math.inf
    for interior, p_inf, p_sup in dem.nudos:
        mc = mn_arr(cv, p_inf)
        if p_sup is not None:
            mc = mc + mn_arr(cv_sup if cv_sup is not None else cv, p_sup)
        if np.isnan(mc).any():
            return math.nan
        mnb = mnb_int if interior else mnb_ext
        peor = min(peor, float(mc.min()) / (RATIO_NUDO * max(mnb, 1e-9)))
    return peor


def axial_bajo(h: float, b: float, dem: DemandaColumna, m: Materiales) -> bool:
    """True si alguna columna que usa este armado tiene Pu,máx ≤ Ag·f'c/10 (C.21.3.2 en DMO, C.21.6.1 en DES, #487)."""
    pmax = dem.pu_max_por_columna if dem.pu_max_por_columna is not None else np.array([float(np.max(dem.P))])
    return float(np.min(pmax)) <= AXIAL_BAJO * h * b * m.fc / 1000.0


# Alcance del Ve por capacidad: 2·máx Mpr sobre todo el rango de Pu y la luz libre mínima acota Mpr,inf + Mpr,sup de una
# columna prismática (#717).
NOTA_EXTREMOS_IGUALES = "Ve = 2·máx Mpr/ℓu supone la misma sección y el mismo refuerzo en los dos extremos de la columna"


def disenar_columna(h: float, b: float, dem: DemandaColumna, nivel: str, m: Materiales, *, recubrimiento: float = 40.0,
                    mnb_int: float = 0.0, mnb_ext: float = 0.0, cv_sup: Optional[Curva] = None) -> list[DisenoColumna]:
    """Diseños factibles (uno por combinación de barras y estribo que cumple) para una columna h×b; vacío si ninguno.

    mnb_int / mnb_ext: ΣMnb de las vigas que llegan a un nudo interior / exterior (kN·m); se usa en DES (C.21.6.2.2) y en
    DMO si `dem.nudos` no está vacío (C.21.3.6.2, #484).
    cv_sup: curva de la columna del piso superior (si difiere de esta); None = misma sección. Solo entra en columna
    fuerte–viga débil: el Ve de C.21.6.5.1 usa las Mpr de los dos extremos de ESTA columna, que es prismática (misma sección
    y mismo refuerzo arriba y abajo). Un tramo con sección o refuerzo distinto entre extremos no está representado (#717)."""
    if nivel not in NIVELES:
        raise ValueError(f"nivel '{nivel}' no válido: {NIVELES}")
    verificar_fc_capacidad(m.fc, nivel)
    geom = _geometria(h, b, nivel)
    if geom is None:
        return []
    md = momentos_diseno(h, b, dem, m)
    if md is None:
        return []
    Mu, esb = md
    P = dem.P
    raiz = math.sqrt(m.fc)
    lu_min, lu_max = dem.lu_min_m * 1000, dem.lu_max_m * 1000
    Pv = dem.P_sismo if (dem.P_sismo is not None and dem.P_sismo.size) else P
    # Axial bajo en DMO/DES: además de las reglas de columna (más exigentes en ρ mínima, Ash y so), las de viga (#487)
    reglas_viga = nivel in ("DMO", "DES") and axial_bajo(h, b, dem, m)
    rho_min_viga = max(0.25 * raiz / m.fy, 1.4 / m.fy)                     # C.10-3
    salida: list[DisenoColumna] = []
    for n in N_CARA:
        for dia in BARRAS_COL:
            for est in ESTRIBOS_COL:
                if int(est) < int(estribo_minimo_columna(dia)):       # C.7.10.5.1: #11 pide estribo #4 (#460)
                    continue
                sec = SeccionColumna(h, b, n, dia, est, recubrimiento)
                if not (RHO_MIN <= sec.rho <= RHO_MAX) or sec.separacion_libre < max(40.0, 1.5 * DIAMETRO_MM[dia]):
                    continue
                cv = curva(h, b, n, dia, est, recubrimiento, m.fc, m.fy)
                cap = phi_mn_arr(cv, P)
                if np.isnan(cap).any() or (cap + 1e-9 < Mu).any():
                    continue
                verifs = list(geom)
                verifs.append(Verificacion("Flexo-compresión φMn(Pu) ≥ Mu (todas las combinaciones y columnas)",
                                           float(np.max(Mu / np.maximum(cap, 1e-9))), 1.0, "-", True, "C.10.3 / C.9.3.2.2",
                                           "demanda/capacidad máxima; Mu incluye magnificación"))
                verifs.append(Verificacion("Cuantía 1 % ≤ ρ ≤ 4 %", sec.rho, RHO_MAX, "-", True,
                                           "C.21.6.3.1" if nivel == "DES" else "C.21.3.5.2 / C.10.9.1"))
                if reglas_viga:
                    d_v = h - sec.d_borde
                    # C.21.5.1.2 (ℓn ≥ 4d) es condición de alcance de C.21.5, no de resistencia: no filtra; el contrato lo
                    # advierte (decisión declarada en #487 tras ver el resultado)
                    rho_cara = n * AREA_MM2[dia] / (b * d_v)
                    if not (rho_min_viga <= rho_cara <= RHO_MAX_VIGA):
                        continue
                    verifs.append(Verificacion("Axial bajo: ρ de cada cara entre ρmín (C.10-3) y 0,025", rho_cara, RHO_MAX_VIGA,
                                               "-", True, "C.21.3.4.3" if nivel == "DMO" else "C.21.5.2.1",
                                               "Pu,máx ≤ Ag·f'c/10: se aplican además las reglas de viga (C.21.3.2 / C.21.6.1)"))
                verifs.append(Verificacion("Esbeltez kℓu/r (magnificada si > 22)", esb, ESBELTEZ_MAX, "-", True, "C.10-6",
                                           "magnificación C.10.10.6/.7 verificada; k lo aporta el llamador (nomograma no está en el corpus)"))
                # Columna fuerte–viga débil: DES (C.21.6.2.2) y también DMO en la NSR-10 (C.21.3.6.2, #484). En DMO solo si el
                # llamador trae los nudos; sin ellos no se verifica y el contrato lo avisa.
                if nivel == "DES" or (nivel == "DMO" and dem.nudos):
                    razon = _scwb(cv, dem, mnb_int, mnb_ext, cv_sup)
                    if math.isnan(razon) or razon < 1.0 - 1e-9:
                        continue
                    verifs.append(Verificacion("ΣMnc ≥ 1,2·ΣMnb (columna fuerte–viga débil)", 1.0, razon, "-", True,
                                               "C.21.6.2.2" if nivel == "DES" else "C.21.3.6.2",
                                               "capacidad/demanda mínima sobre todos los nudos y sentidos; sin aporte de losa"))
                d_cort = h - sec.d_borde
                d_est, a_leg = DIAMETRO_MM[est], AREA_MM2[est]
                av = n * a_leg                                  # n ramas en el plano (ganchos en todas las barras perimetrales)
                vc_pleno = 0.17 * raiz * b * d_cort / 1000
                lim_vs = 0.66 * raiz * b * d_cort / 1000
                s_ties = min(16 * DIAMETRO_MM[dia], 48 * d_est, min(h, b))
                if nivel == "DMI":
                    lo = 0.0
                    vs_req = max(0.0, dem.V / PHI_CORTANTE - vc_pleno)
                    if vs_req > lim_vs:
                        continue
                    s_sh = math.inf if vs_req == 0 else av * m.fyt_cortante * d_cort / (vs_req * 1000)
                    s_conf = s_fuera = _redondeo(min(s_ties, s_sh))
                    ref_c, nota_c = "C.11.2.1.1 / C.11.4.7.2", "espaciamiento DMI del ACI (C.7.10.5.2 no recuperado)"
                    ve = dem.V
                    vc = vc_pleno
                else:
                    cv_pr = curva(h, b, n, dia, est, recubrimiento, m.fc, m.fy, FACTOR_MPR if nivel == "DES" else 1.0, False)
                    mom = mn_arr(cv_pr, Pv)
                    if np.isnan(mom).any():
                        continue
                    ve = max(2 * float(mom.max()) / (lu_min / 1000), dem.V)
                    sismo_domina = dem.V_sismo >= 0.5 * ve and float(Pv.max()) < (h * b * m.fc / 20) / 1000
                    vc = 0.0 if (nivel == "DES" and sismo_domina) else vc_pleno
                    vs_req = max(0.0, ve / PHI_CORTANTE - vc)
                    if vs_req > lim_vs:
                        continue
                    s_sh = math.inf if vs_req == 0 else av * m.fyt_cortante * d_cort / (vs_req * 1000)
                    vs_req_f = max(0.0, ve / PHI_CORTANTE - vc_pleno)
                    s_sh_f = math.inf if vs_req_f == 0 else av * m.fyt_cortante * d_cort / (vs_req_f * 1000)
                    lo = max(h, lu_max / 6, 450.0)
                    if nivel == "DES":
                        hx = sec.hx
                        if hx > 350.0:
                            continue
                        s_norma = min(min(h, b) / 4, 6 * DIAMETRO_MM[dia], so_des(hx))
                        s_fuera_norma = min(6 * DIAMETRO_MM[dia], 150.0)
                        ref_c, nota_c = "C.21.6.5.1/.2", "Mpr=1,25fy y φ=1,0 verificados (notación C.2)"
                    else:
                        # C.21.3.5.8: ramas o ganchos a no más de 350 mm centro a centro, también en DMO (#486)
                        hx = sec.hx
                        if hx > 350.0:
                            continue
                        # C.21.3.5.6 (verbatim en el corpus): so ≤ mín(8db; 16·dest; menor dimensión/3; 150) y
                        # ℓo ≥ máx(luz libre/6; mayor dimensión; 500)
                        s_norma = min(8 * DIAMETRO_MM[dia], 16 * d_est, min(h, b) / 3, 150.0)
                        lo = max(lu_max / 6, max(h, b), 500.0)
                        ref_c, nota_c = "C.21.3.3", "C.21.3.3(a)/(b) y C.21.3.5.6 verificados en el corpus"
                    nota_c += "; " + NOTA_EXTREMOS_IGUALES
                    if reglas_viga:
                        # C.21.3.4.6 / C.21.5.3.1-2: zona de 2h con s ≤ mín(d/4; 8db; 24·dest; 300); fuera, s ≤ d/2
                        # (C.21.3.4.8 / C.21.5.3.4). Se suman a las de columna, que se conservan (#487)
                        d_v = h - sec.d_borde
                        lo = max(lo, 2 * h)
                        s_norma = min(s_norma, d_v / 4, 8 * DIAMETRO_MM[dia], 24 * d_est, 300.0)
                    s_ash = av / ash_requerido(sec, 1.0, m, nivel)
                    s_conf = _redondeo(min(s_norma, s_sh, s_ash))
                    if nivel == "DMO":
                        # C.21.3.5.11: fuera de ℓo, s ≤ 2 veces la separación **usada** en ℓo, no la de norma (#486)
                        s_fuera_norma = 2 * s_conf
                        verifs.append(Verificacion("hx entre ramas ≤ 350 mm", hx, 350.0, "mm", True, "C.21.3.5.8"))
                    if reglas_viga:
                        s_fuera_norma = min(s_fuera_norma, (h - sec.d_borde) / 2)
                    s_fuera = _redondeo(min(s_fuera_norma, s_sh_f, s_ties))
                    verifs.append(Verificacion("s en ℓo ≤ so", s_conf, s_norma, "mm", s_conf <= s_norma + 1e-9,
                                               "C.21.6.4.3 / C-21-5" if nivel == "DES" else "C.21.3.5.6"))
                    verifs.append(Verificacion("Ash,prov ≥ Ash,req", ash_requerido(sec, s_conf, m, nivel), av, "mm²",
                                               av + 1e-9 >= ash_requerido(sec, s_conf, m, nivel),
                                               "C.21-7/-8" if nivel == "DES" else "C.21-2/-3"))
                    verifs.append(Verificacion("s fuera de ℓo", s_fuera, s_fuera_norma, "mm", s_fuera <= s_fuera_norma + 1e-9,
                                               "C.21.6.4.5" if nivel == "DES" else "C.21.3.5.11"))
                if s_conf < S_MIN or s_fuera < S_MIN:
                    continue
                phi_vn = PHI_CORTANTE * (vc + av * m.fyt_cortante * d_cort / s_conf / 1000)
                verifs.append(Verificacion("Cortante φ(Vc+Vs) ≥ Ve", ve, phi_vn, "kN", phi_vn + 1e-9 >= ve, ref_c, nota_c))
                d = DisenoColumna(h, b, n, dia, est, nivel, s_conf, s_fuera, lo,
                                  contar_estribos_col(lu_max, lo, s_conf, s_fuera), tuple(verifs))
                if d.cumple:
                    salida.append(d)
    return salida
