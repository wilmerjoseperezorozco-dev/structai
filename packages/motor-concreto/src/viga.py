"""Verificación de una viga rectangular de concreto reforzado (NSR-10 Título C).

Alcance del prototipo (declarado, no ocultar):
  - Viga simplemente apoyada, carga gravitacional uniforme, sección rectangular.
  - Una sola capa de barras longitudinales, estribos uniformes, concreto de peso normal (λ = 1).
  - Cortante crítico a d de la cara del apoyo (C.11.1.3.1); aquí se usa Vu = wu·(L/2 − d).
  - NO incluye detallado sísmico del Capítulo C.21 (DES/DMO), torsión, ni deflexiones a largo plazo.
Unidades: mm, MPa, kN, kN·m.

Fórmulas verificadas contra el corpus nsr10_chunks (numerales entre paréntesis).
NO recuperados del corpus (marcados): φ de cortante = 0,75 (C.9.3.2.3) y l/16 de la Tabla C.9.5(a).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

# Diámetros nominales de barra (mm) por designación #3..#8 y área (mm²)
# Diámetros nominales, Tabla C.3.5.3-2 (#460: #9 a #18 cotejados con el PDF oficial). El área sale de πd²/4, no de la
# columna redondeada de la tabla (p. ej. #8: 506,7 frente a 510 mm²), para no cambiar ningún resultado de #3 a #8.
DIAMETRO_MM = {"3": 9.5, "4": 12.7, "5": 15.9, "6": 19.1, "7": 22.2, "8": 25.4,
               "9": 28.7, "10": 32.3, "11": 35.8, "14": 43.0, "18": 57.3}
AREA_MM2 = {k: math.pi / 4 * d**2 for k, d in DIAMETRO_MM.items()}


def _numero(dia: str) -> int:
    if dia not in DIAMETRO_MM:
        raise ValueError(f"Barra No. {dia} no está en la Tabla C.3.5.3-2 del motor: {', '.join(DIAMETRO_MM)}.")
    return int(dia)


def factor_doblado(dia: str) -> float:
    """Diámetro mínimo de doblado en múltiplos de db, Tabla C.7.2 (barras longitudinales y ganchos)."""
    n = _numero(dia)
    return 6.0 if n <= 8 else (8.0 if n <= 11 else 10.0)


def estribo_minimo_columna(dia: str) -> str:
    """Estribo mínimo para una barra longitudinal de columna, C.7.10.5.1: #3 hasta #10; #4 para #11, #14 y #18."""
    return "3" if _numero(dia) <= 10 else "4"


def admite_traslapo(dia: str) -> bool:
    """C.12.14.2.1: las barras mayores que No. 36 (#14 y #18) no se empalman por traslapo (salvo C.12.16.2, C.15.8.2.3)."""
    return _numero(dia) <= 11

PHI_FLEXION = 0.90          # C.9.3.2.1, sección controlada por tensión
PHI_CORTANTE = 0.75         # C.9.3.2.3 — verificado en el corpus (2026-11-08)
EPS_CU = 0.003              # C.10.2.3
EPS_T_MIN = 0.005           # sección controlada por tensión (C.10.3.4); el límite 0,004 de C.10.3.5 es menos exigente
ALTURA_MIN_SIMPLE_L_SOBRE = 16.0   # Tabla C.9.5(a) — verificado en el corpus (etapa 1, 2026-11)
GAMMA_CONCRETO_REFORZADO_KN_M3 = 2400 * 9.8 / 1000   # 23,52 kN/m³: Tabla B.3.2-1 × g de B.3.2, igual que motor-cargas (#463)
PESO_UNIT_CONCRETO_KN_M3 = GAMMA_CONCRETO_REFORZADO_KN_M3


def cuantia_minima_retraccion(fy: float) -> float:
    """C.7.12.2.1 (cotejado con el PDF oficial, pág. 361): 0,0020 con Grado 280 o 350, 0,0018 con Grado 420 y
    0,0018·420/fy solo si fy > 420; nunca menos de 0,0014. Un fy < 420 que no es grado colombiano (p. ej. 60 ksi)
    toma 0,0020, la lectura conservadora (#467)."""
    if fy < 420:
        r = 0.0020
    elif fy == 420:
        r = 0.0018
    else:
        r = 0.0018 * 420 / fy
    return max(r, 0.0014)


FC_MIN_ESTRUCTURAL_MPA = 17.0  # C.1.1.1 (cotejado con el PDF oficial, pág. 303): concreto estructural f'c ≥ 17 MPa (#480)
FC_MIN_DMO_DES_MPA = 21.0    # C.21.1.4.2 (cotejado con el PDF oficial): f'c ≥ 21 MPa en DMO y DES (#474)


def verificar_fc_capacidad(fc: float, nivel: Optional[str]) -> None:
    """C.1.1.1: f'c ≥ 17 MPa en todo concreto estructural, con cualquier nivel o sin él (#480).
    C.21.1.4.2: en capacidad moderada (DMO) y especial (DES) f'c no puede ser menor que 21 MPa.

    El título de C.21.1.4 (PDF oficial, pág. 478) nombra DMO y DES; C.21.1.4.1, heredado de la ACI, enumera pórticos
    especiales, muros especiales y vigas de acople. Se adopta la lectura del título (DMO y DES), la más conservadora.
    La exención de la NSR-10 para edificaciones de hasta 3 pisos cuyo sistema sísmico es de muros de carga no aplica a
    pórticos ni a los elementos que diseña este motor, así que no se modela. En DMI rige solo el mínimo de C.1.1.1."""
    if fc < FC_MIN_ESTRUCTURAL_MPA:
        raise ValueError(f"f'c = {fc:g} MPa es menor que {FC_MIN_ESTRUCTURAL_MPA:g} MPa, mínimo del concreto estructural "
                         f"(C.1.1.1); un concreto de menor resistencia solo sirve para usos no estructurales, como solados")
    if nivel in ("DMO", "DES") and fc < FC_MIN_DMO_DES_MPA:
        raise ValueError(f"f'c = {fc:g} MPa es menor que {FC_MIN_DMO_DES_MPA:g} MPa, mínimo para {nivel} (C.21.1.4.2); "
                         f"use un concreto de 21 MPa o más")


FYT_MAX_CORTANTE_MPA = 420.0  # C.11.4.2 (cotejado con el PDF oficial, pág. 392): fy y fyt en cortante ≤ 420 MPa (#475)


def _finito_positivo(nombre: str, x: float) -> None:
    """#559 lote 2b (V-03): rechaza cero, negativos, NaN e infinitos en magnitudes físicas."""
    if not (isinstance(x, (int, float)) and math.isfinite(x) and x > 0):
        raise ValueError(f"{nombre} debe ser un número finito y positivo (recibido {x!r})")


def beta1(fc: float) -> float:
    """C.10.2.7.3."""
    _finito_positivo("f'c", fc)
    return min(0.85, max(0.65, 0.85 - 0.05 * (fc - 28.0) / 7.0))


@dataclass(frozen=True)
class Materiales:
    fc: float = 21.0     # MPa
    fy: float = 420.0    # MPa longitudinal
    fyt: float = 420.0   # MPa estribos

    def __post_init__(self) -> None:
        for n, x in (("fc", self.fc), ("fy", self.fy), ("fyt", self.fyt)):
            _finito_positivo(n, x)

    @property
    def fyt_cortante(self) -> float:
        """fyt usado en el diseño del refuerzo de cortante: ≤ 420 MPa (C.11.4.2, remitido por C.21.1.5.5 en DMO/DES).
        El confinamiento (Ash, C.21.6.4.4) usa m.fyt con su propio límite (C.21.1.5.4). La excepción de 550 MPa para
        refuerzo electrosoldado de alambre corrugado no aplica: el motor diseña estribos de barra (#475)."""
        return min(self.fyt, FYT_MAX_CORTANTE_MPA)


@dataclass(frozen=True)
class Seccion:
    b: float                  # mm
    h: float                  # mm
    barras_n: int
    barras_dia: str           # "5" = #5
    estribo_dia: str          # "3" = #3
    estribo_s: float          # mm
    ramas: int = 2
    recubrimiento: float = 40.0   # mm libres al estribo (C.7.7)
    barras_sup_n: int = 0         # barras superiores del mismo diámetro (diseño sísmico: refuerzo simétrico); solo afecta cantidades/costo y separación

    def __post_init__(self) -> None:
        for n, x in (("b", self.b), ("h", self.h), ("estribo_s", self.estribo_s)):
            _finito_positivo(n, x)
        if not (math.isfinite(self.recubrimiento) and self.recubrimiento >= 0):
            raise ValueError("recubrimiento debe ser finito y no negativo")
        if self.barras_n < 1 or self.ramas < 1:
            raise ValueError("barras_n y ramas deben ser ≥ 1")
        if self.d <= 0:
            raise ValueError("la sección no tiene peralte efectivo (d ≤ 0)")

    @property
    def d(self) -> float:
        return self.h - self.recubrimiento - DIAMETRO_MM[self.estribo_dia] - DIAMETRO_MM[self.barras_dia] / 2

    @property
    def As(self) -> float:
        return self.barras_n * AREA_MM2[self.barras_dia]

    @property
    def Av(self) -> float:
        return self.ramas * AREA_MM2[self.estribo_dia]


@dataclass(frozen=True)
class Cargas:
    """Cargas de servicio distribuidas en kN/m, SIN peso propio (se calcula aquí)."""
    muerta: float
    viva: float
    luz_m: float

    def __post_init__(self) -> None:
        _finito_positivo("luz_m", self.luz_m)
        for n, x in (("muerta", self.muerta), ("viva", self.viva)):
            if not (math.isfinite(x) and x >= 0):
                raise ValueError(f"carga {n} debe ser finita y no negativa (recibido {x!r})")


@dataclass(frozen=True)
class Verificacion:
    nombre: str
    demanda: float
    capacidad: float
    unidad: str
    cumple: bool
    norma: str
    nota: str = ""

    @property
    def razon(self) -> float:
        return self.demanda / self.capacidad if self.capacidad else math.inf


@dataclass(frozen=True)
class Resultado:
    cumple: bool
    wu: float
    Mu: float
    Vu: float
    verificaciones: tuple[Verificacion, ...] = field(default_factory=tuple)

    def fallas(self) -> list[Verificacion]:
        return [v for v in self.verificaciones if not v.cumple]


def factor_fy_altura_minima(fy: float) -> float:
    """Tabla C.9.5(a), nota: para fy distinto de 420 MPa los valores se multiplican por (0,4 + fy/700).
    #559 lote 2b (V-02): la ruta de viga lo omitía (con fy = 550 exigía 387,5 mm en vez de 459,5 mm para 6,2 m)."""
    return 0.4 + fy / 700.0


def peso_propio_kn_m(b_mm: float, h_mm: float) -> float:
    return PESO_UNIT_CONCRETO_KN_M3 * b_mm / 1000 * h_mm / 1000


def combinacion_ultima(c: Cargas, b_mm: float, h_mm: float) -> tuple[float, float, float]:
    """wu = máx(1,4 D; 1,2 D + 1,6 L) (B.2.4-1 y B.2.4-2), D incluye el peso propio. Devuelve (wu, Mu, V en el eje del apoyo).

    #559 lote 2b (V-01): antes solo 1,2D + 1,6L; con L pequeña gobierna 1,4D."""
    D = c.muerta + peso_propio_kn_m(b_mm, h_mm)
    wu = max(1.4 * D, 1.2 * D + 1.6 * c.viva)
    return wu, wu * c.luz_m**2 / 8, wu * c.luz_m / 2


def momento_nominal(s: Seccion, m: Materiales) -> tuple[float, float, float]:
    """(φMn en kN·m, a en mm, εt)."""
    a = s.As * m.fy / (0.85 * m.fc * s.b)
    Mn = s.As * m.fy * (s.d - a / 2) / 1e6
    c = a / beta1(m.fc)
    eps_t = EPS_CU * (s.d - c) / c if c > 0 else math.inf
    return PHI_FLEXION * Mn, a, eps_t


ES_MPA = 200_000.0           # C.8.5.2


def momento_nominal_doble(As: float, As_comp: float, b: float, d: float, d_prima: float, fc: float, fy: float) -> float:
    """Mn (kN·m) de una sección con acero a tracción As (fluyendo a fy) y acero a compresión As_comp en d', por
    equilibrio y compatibilidad (C.10.2): fs' = Es·0,003·(c − d')/c acotado a ±fy, descontando el concreto desplazado
    cuando la barra queda dentro del bloque. fy puede ser 1,25·fy para Mpr. #559 lote 2b (S-05): sin la segunda capa
    Mpr y la demanda por capacidad quedaban subestimados (≈ 1 %)."""
    for nombre, x in (("As", As), ("b", b), ("d", d), ("f'c", fc), ("fy", fy)):
        _finito_positivo(nombre, x)
    if not (math.isfinite(As_comp) and As_comp >= 0 and math.isfinite(d_prima) and 0 <= d_prima < d):
        raise ValueError("As' ≥ 0 y 0 ≤ d' < d")
    b1 = beta1(fc)
    T = As * fy

    def fuerzas(c: float) -> tuple[float, float, float]:
        a = b1 * c
        fs = max(-fy, min(fy, ES_MPA * EPS_CU * (c - d_prima) / c))
        desplazado = 0.85 * fc if a > d_prima else 0.0
        return 0.85 * fc * b * a, As_comp * (fs - desplazado), a

    lo, hi = 1e-9 * d, d
    for _ in range(200):                                  # C(c) crece con c: bisección hasta el equilibrio
        mid = 0.5 * (lo + hi)
        cc, cs, _ = fuerzas(mid)
        if cc + cs < T:
            lo = mid
        else:
            hi = mid
    cc, cs, a = fuerzas(0.5 * (lo + hi))
    return (cc * (d - a / 2) + cs * (d - d_prima)) / 1e6


def as_minimo(s: Seccion, m: Materiales) -> float:
    """C.10.5.1."""
    return max(math.sqrt(m.fc) / (4 * m.fy), 1.4 / m.fy) * s.b * s.d


def espaciamiento_libre(s: Seccion) -> tuple[float, float]:
    """(libre disponible entre barras, mínimo exigido) en mm. C.7.6.1: máx(db, 25 mm)."""
    db = DIAMETRO_MM[s.barras_dia]
    ancho = s.b - 2 * (s.recubrimiento + DIAMETRO_MM[s.estribo_dia])
    libre = (ancho - s.barras_n * db) / (s.barras_n - 1) if s.barras_n > 1 else math.inf
    return libre, max(db, 25.0)


def verificar(s: Seccion, m: Materiales, c: Cargas) -> Resultado:
    wu, Mu, _ = combinacion_ultima(c, s.b, s.h)
    Vu = wu * (c.luz_m / 2 - s.d / 1000)
    v: list[Verificacion] = []

    phiMn, _, eps_t = momento_nominal(s, m)
    v.append(Verificacion("Flexión φMn ≥ Mu", Mu, phiMn, "kN·m", phiMn >= Mu, "C.10.2 / C.9.3.2.1"))
    v.append(Verificacion("Ductilidad εt ≥ 0,005", EPS_T_MIN, eps_t, "-", eps_t >= EPS_T_MIN,
                          "C.10.3.4 / C.10.3.5", "exigencia conservadora: sección controlada por tensión"))
    v.append(Verificacion("As ≥ As,mín", as_minimo(s, m), s.As, "mm²", s.As >= as_minimo(s, m), "C.10.5.1"))

    libre, minimo = espaciamiento_libre(s)
    v.append(Verificacion("Separación libre entre barras", minimo, libre, "mm", libre >= minimo, "C.7.6.1"))

    raiz = math.sqrt(m.fc)
    Vc = 0.17 * raiz * s.b * s.d / 1000                           # C.11.2.1.1
    Vs = s.Av * m.fyt_cortante * s.d / s.estribo_s / 1000                  # C.11.4.7.2
    phiVn = PHI_CORTANTE * (Vc + Vs)
    v.append(Verificacion("Cortante φ(Vc+Vs) ≥ Vu", Vu, phiVn, "kN", phiVn >= Vu, "C.11.2.1.1 / C.11.4.7.2",
                          "φ=0,75 verificado (C.9.3.2.3)"))
    Vs_max = 0.66 * raiz * s.b * s.d / 1000                       # C.11.4.7.9
    v.append(Verificacion("Vs ≤ 0,66√f'c·b·d", Vs, Vs_max, "kN", Vs <= Vs_max, "C.11.4.7.9"))
    s_max = min(s.d / 2, 600.0) if Vs <= 0.33 * raiz * s.b * s.d / 1000 else min(s.d / 4, 300.0)   # C.11.4.5.1
    v.append(Verificacion("Separación de estribos s ≤ s,máx", s.estribo_s, s_max, "mm", s.estribo_s <= s_max, "C.11.4.5.1"))
    if Vu > PHI_CORTANTE * Vc / 2:                                # C.11.4.6.1
        av_min = max(0.062 * raiz * s.b * s.estribo_s / m.fyt_cortante, 0.35 * s.b * s.estribo_s / m.fyt_cortante)   # C.11.4.6.3
        v.append(Verificacion("Av ≥ Av,mín", av_min, s.Av, "mm²", s.Av >= av_min, "C.11.4.6.3"))

    h_min = c.luz_m * 1000 / ALTURA_MIN_SIMPLE_L_SOBRE * factor_fy_altura_minima(m.fy)
    v.append(Verificacion("Altura mínima h ≥ l/16 (sin verificar deflexiones)", h_min, s.h, "mm", s.h >= h_min,
                          "Tabla C.9.5(a)", "l/16 vigas simplemente apoyadas, multiplicado por (0,4 + fy/700) cuando "
                          "fy ≠ 420 MPa (nota de la tabla)"))
    return Resultado(all(x.cumple for x in v), wu, Mu, Vu, tuple(v))
