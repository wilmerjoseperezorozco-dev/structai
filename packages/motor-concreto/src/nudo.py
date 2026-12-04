"""Cortante en nudos viga-columna de pórticos DES, NSR-10 C.21.7 (#418, F1).

Texto cotejado con el PDF oficial (C.21.7: págs. 489–490; C.9.3.4: pág. 371). Solo concreto de peso normal.

- Demanda (C.21.7.2.1): fuerzas en el refuerzo de las vigas en la cara del nudo con 1,25·fy, menos el cortante de la columna:
  nudo interior Vu = 1,25·fy·máx(As⁻izq + As⁺der; As⁻der + As⁺izq) − Vcol; nudo exterior Vu = 1,25·fy·máx(As⁻; As⁺) − Vcol.
- Capacidad (C.21.7.4.1): Vn = γ·√f'c·Aj con γ = 1,7 (cuatro caras confinadas), 1,2 (tres caras o dos opuestas) o 1,0;
  Aj = hc·bj, bj = bc salvo que la columna sea más ancha que la viga: bj ≤ mín(bw + hc; 2·x).
- φ = 0,85 para cortante en nudos (C.9.3.4(c)).

En DMO la NSR-10 no pide este chequeo: C.21.3.5.12 remite a C.11.10 (refuerzo transversal). Vcol viene del análisis del
ingeniero; si no se da, se toma 0 (lado seguro: aumenta Vu).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal, Optional

from .viga import Verificacion

PHI_NUDO = 0.85                                   # C.9.3.4(c)
FACTOR_FY_PROBABLE = 1.25                         # C.21.7.2.1
GAMMA_CONFINAMIENTO = {"cuatro_caras": 1.7, "tres_caras_o_dos_opuestas": 1.2, "otro": 1.0}   # C.21.7.4.1
Confinamiento = Literal["cuatro_caras", "tres_caras_o_dos_opuestas", "otro"]


@dataclass(frozen=True)
class ResultadoNudo:
    vu_n: float                  # demanda de cortante en el nudo (C.21.7.2.1)
    bj_mm: float                 # ancho efectivo del nudo
    aj_mm2: float                # área efectiva Aj = hc·bj
    gamma: float                 # coeficiente de confinamiento de C.21.7.4.1
    vn_n: float                  # resistencia nominal γ·√f'c·Aj
    phi_vn_n: float              # φ·Vn con φ = 0,85
    cumple: bool
    verificaciones: tuple[Verificacion, ...]

    @property
    def utilizacion(self) -> float:
        return self.vu_n / self.phi_vn_n


def ancho_efectivo(bc: float, hc: float, bw: float, x: Optional[float] = None) -> float:
    """bj de C.21.7.4.1. x: menor distancia perpendicular del eje de la viga al lado de la columna (centrada: bc/2)."""
    if x is None:
        x = bc / 2
    if not 0 < x <= bc / 2 + 1e-9:
        raise ValueError("x debe estar entre 0 y bc/2 (el eje de la viga dentro de la columna)")
    if bc <= bw:
        return bc
    return min(bc, bw + hc, 2 * x)


def demanda_nudo(fy: float, as_neg_izq: float, as_pos_izq: float, as_neg_der: float = 0.0, as_pos_der: float = 0.0,
                 vcol_n: float = 0.0) -> float:
    """Vu de C.21.7.2.1. Para nudo exterior deje as_neg_der = as_pos_der = 0."""
    for nombre, v in (("fy", fy), ("As⁻izq", as_neg_izq), ("As⁺izq", as_pos_izq), ("As⁻der", as_neg_der),
                      ("As⁺der", as_pos_der), ("Vcol", vcol_n)):
        if v < 0:
            raise ValueError(f"{nombre} no puede ser negativo")
    t = FACTOR_FY_PROBABLE * fy
    return max(t * (as_neg_izq + as_pos_der), t * (as_neg_der + as_pos_izq)) - vcol_n


def chequear_nudo(*, nivel: str, fc: float, fy: float, hc: float, bc: float, bw: float, confinamiento: Confinamiento,
                  as_neg_izq: float, as_pos_izq: float, as_neg_der: float = 0.0, as_pos_der: float = 0.0,
                  vcol_n: float = 0.0, x: Optional[float] = None) -> ResultadoNudo:
    """Cortante del nudo DES (C.21.7.2.1, C.21.7.4.1, C.9.3.4(c)). hc: dimensión de la columna paralela a la viga."""
    if nivel != "DES":
        raise ValueError("C.21.7 aplica solo a nudos de pórticos DES; en DMO la NSR-10 remite a C.11.10 (C.21.3.5.12), "
                         "que pide refuerzo transversal y no este chequeo de cortante")
    if confinamiento not in GAMMA_CONFINAMIENTO:
        raise ValueError(f"confinamiento '{confinamiento}' no válido: {tuple(GAMMA_CONFINAMIENTO)}")
    for nombre, v in (("f'c", fc), ("hc", hc), ("bc", bc), ("bw", bw)):
        if v <= 0:
            raise ValueError(f"{nombre} debe ser positivo")
    vu = demanda_nudo(fy, as_neg_izq, as_pos_izq, as_neg_der, as_pos_der, vcol_n)
    bj = ancho_efectivo(bc, hc, bw, x)
    aj = hc * bj
    gamma = GAMMA_CONFINAMIENTO[confinamiento]
    vn = gamma * math.sqrt(fc) * aj
    phi_vn = PHI_NUDO * vn
    v = (Verificacion("Cortante del nudo φVn ≥ Vu", vu / 1000, phi_vn / 1000, "kN", phi_vn >= vu,
                      "C.21.7.4.1 / C.21.7.2.1 / C.9.3.4(c)",
                      f"Vu con 1,25·fy en las vigas menos Vcol; Vn = {gamma}·√f'c·Aj, Aj = {hc:.0f}·{bj:.0f} mm²; φ = 0,85"),)
    return ResultadoNudo(vu, bj, aj, gamma, vn, phi_vn, phi_vn >= vu, v)


# ── C.21.7.3: refuerzo transversal del nudo (#418 F3b) ────────────────────────────────────────────────────────────────
TOPE_S_NUDO_CONFINADO = 150.0          # C.21.7.3.2: el espaciamiento de C.21.6.4.3 se puede incrementar a 150 mm
FRACCION_ASH_CONFINADO = 0.5           # C.21.7.3.2: al menos la mitad de C.21.6.4.4(b)
RECUBRIMIENTO_MAX = 100.0              # C.21.6.4.7
HX_MAX = 350.0                         # C.21.6.4.2


@dataclass(frozen=True)
class RefuerzoNudo:
    s_mm: float                  # separación de los juegos dentro del nudo
    n_juegos: int                # juegos de estribo + ganchos dentro de la altura de la viga menos alta
    ash_prov_mm2: float          # área por dirección: una rama por barra de la cara (estribo + ganchos)
    ash_req_mm2: float           # Ash exigido a esa separación (completo o la mitad, C.21.7.3.2)
    reducido: bool               # True si aplica C.21.7.3.2 (vigas en las cuatro caras con bw ≥ 0,75·c)
    cumple: bool
    verificaciones: tuple[Verificacion, ...]


def refuerzo_transversal_nudo(*, nivel: str, h: float, b: float, n_cara: int, dia: str, estribo: str, fc: float,
                              fyt: float, h_viga_min: float, cuatro_caras: bool, bw_max: float = 0.0,
                              recubrimiento: float = 40.0) -> RefuerzoNudo:
    """Refuerzo transversal del nudo DES (C.21.7.3), con el mismo estribo y ganchos de la columna (una rama por barra).

    cuatro_caras: llegan vigas a los cuatro lados y cada una mide al menos 3/4 del ancho de la columna (C.21.7.3.2).
    bw_max: ancho de la viga más ancha; si supera la columna, sus barras pasan fuera del núcleo (C.21.7.3.3, fuera de
    alcance: se reporta como verificación que no cumple)."""
    from .columna import PASO_S, SeccionColumna, ash_requerido, so_des   # import local: columna no depende de nudo
    from .viga import AREA_MM2, DIAMETRO_MM, Materiales

    if nivel != "DES":
        raise ValueError("C.21.7.3 aplica a nudos de pórticos DES; en DMO la NSR-10 remite a C.11.10 (C.21.3.5.12)")
    for nombre, v in (("h", h), ("b", b), ("f'c", fc), ("fyt", fyt), ("h_viga_min", h_viga_min)):
        if v <= 0:
            raise ValueError(f"{nombre} debe ser positivo")
    if n_cara < 2:
        raise ValueError("n_cara debe ser ≥ 2")
    sec = SeccionColumna(h, b, n_cara, dia, estribo, recubrimiento)
    m = Materiales(fc=fc, fy=420.0, fyt=fyt)
    ash_prov = n_cara * AREA_MM2[estribo]
    ash_por_mm = ash_requerido(sec, 1.0, m, "DES")
    frac = FRACCION_ASH_CONFINADO if cuatro_caras else 1.0
    s_ash = ash_prov / (frac * ash_por_mm)
    if cuatro_caras:
        s_lim, ref_s = TOPE_S_NUDO_CONFINADO, "C.21.7.3.2"
    else:
        s_lim, ref_s = min(min(h, b) / 4, 6 * DIAMETRO_MM[dia], so_des(sec.hx)), "C.21.7.3.1 / C.21.6.4.3 / C-21-5"
    s = math.floor(min(s_lim, s_ash) / PASO_S) * PASO_S
    if s <= 0:
        raise ValueError("el estribo de la columna no alcanza el Ash del nudo ni con la separación mínima")
    n = math.ceil(h_viga_min / s - 1e-9)
    ash_req = frac * ash_por_mm * s
    ref_ash = "C.21.7.3.2 (mitad de C.21.6.4.4(b))" if cuatro_caras else "C.21.7.3.1 / C.21.6.4.4(b) / C-21-7, C-21-8"
    vs = (
        Verificacion("Ash del nudo ≥ Ash requerido", ash_prov, ash_req, "mm²", ash_prov + 1e-9 >= ash_req, ref_ash,
                     f"{n_cara} ramas #{estribo} por dirección a s = {s:.0f} mm"),
        Verificacion("s en el nudo ≤ s máxima", s, s_lim, "mm", s <= s_lim + 1e-9, ref_s),
        Verificacion("hx entre ramas ≤ 350 mm", sec.hx, HX_MAX, "mm", sec.hx <= HX_MAX + 1e-9, "C.21.7.3.1 / C.21.6.4.2"),
        Verificacion("Recubrimiento del refuerzo transversal ≤ 100 mm", recubrimiento, RECUBRIMIENTO_MAX, "mm",
                     recubrimiento <= RECUBRIMIENTO_MAX, "C.21.7.3.1 / C.21.6.4.7"),
        Verificacion("Viga no más ancha que la columna (barras de viga dentro del núcleo)", bw_max, b, "mm",
                     bw_max <= b + 1e-9, "C.21.7.3.3",
                     "si la viga es más ancha, el confinamiento de sus barras exteriores queda fuera de alcance"),
    )
    return RefuerzoNudo(s, n, ash_prov, ash_req, cuatro_caras, all(v.cumple for v in vs), vs)
