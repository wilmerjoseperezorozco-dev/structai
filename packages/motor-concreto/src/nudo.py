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
