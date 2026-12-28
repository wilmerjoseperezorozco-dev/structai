"""Arrugamiento del alma sin huecos y su interacción con la flexión, NSR-10 F.4.3.3.4.1 y F.4.3.3.5.1(a). Issue #81.

Pn = C·t²·Fy·senθ·(1 − CR·√(R/t))·(1 + CN·√(N/t))·(1 − Ch·√(h/t)) (F.4.3.3-56).

Los coeficientes C, CR, CN, Ch y φw salen de la Tabla F.4.3.3-2 (canales y C de alma sencilla) según la condición de
apoyo, la de la aleta y el caso de carga. El corpus del proyecto describe la tabla pero no trae sus valores; los de
TABLA_F_4_3_3_2 se transcribieron de la NSR-10 impresa (Minvivienda / AIS, 2010, pág. F-344) el 2026-11-22.

Lectura de las celdas combinadas del límite R/t: en la impresa, algunas filas de «extremo» no traen límite propio y
comparten la celda de la fila de «interior» del mismo grupo. Así se leen aquí, y coincide con la Tabla C3.4.1-2 de
AISI S100-07, de donde viene la tabla.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from .numeros import es_finito

N_MIN_MM = 19.0            # F.4.3.3.4.1: longitud de apoyo mínima
H_T_MAX = 200.0            # Tabla F.4.3.3-2
N_T_MAX = 210.0
N_H_MAX = 2.0
PHI_INTERACCION = 0.90     # F.4.3.3-61

# Tabla F.4.3.3-2 (NSR-10 impresa, pág. F-344): (apoyo, aleta, carga, posición) → (C, CR, CN, Ch, φw, R/t máx).
TABLA_F_4_3_3_2: dict = {
    ("sujeta", "rigidizada", "una_aleta", "extremo"): (4.0, 0.14, 0.35, 0.02, 0.85, 9.0),
    ("sujeta", "rigidizada", "una_aleta", "interior"): (13.0, 0.23, 0.14, 0.01, 0.90, 5.0),
    ("sujeta", "rigidizada", "dos_aletas", "extremo"): (7.5, 0.08, 0.12, 0.048, 0.85, 12.0),
    ("sujeta", "rigidizada", "dos_aletas", "interior"): (20.0, 0.10, 0.08, 0.031, 0.85, 12.0),
    ("no_sujeta", "rigidizada", "una_aleta", "extremo"): (4.0, 0.14, 0.35, 0.02, 0.80, 5.0),
    ("no_sujeta", "rigidizada", "una_aleta", "interior"): (13.0, 0.23, 0.14, 0.01, 0.90, 5.0),
    ("no_sujeta", "rigidizada", "dos_aletas", "extremo"): (13.0, 0.32, 0.05, 0.04, 0.90, 3.0),
    ("no_sujeta", "rigidizada", "dos_aletas", "interior"): (24.0, 0.52, 0.15, 0.001, 0.80, 3.0),
    ("no_sujeta", "no_rigidizada", "una_aleta", "extremo"): (4.0, 0.40, 0.60, 0.03, 0.85, 2.0),
    ("no_sujeta", "no_rigidizada", "una_aleta", "interior"): (13.0, 0.32, 0.10, 0.01, 0.85, 1.0),
    ("no_sujeta", "no_rigidizada", "dos_aletas", "extremo"): (2.0, 0.11, 0.37, 0.01, 0.75, 1.0),
    ("no_sujeta", "no_rigidizada", "dos_aletas", "interior"): (13.0, 0.47, 0.25, 0.04, 0.80, 1.0),
}


@dataclass(frozen=True)
class CoeficientesArrugamiento:
    C: float
    CR: float
    CN: float
    Ch: float
    phi_w: float
    R_t_max: float
    fila: str          # cita de la fila de la Tabla F.4.3.3-2 (apoyo, aleta, caso de carga)

    def __post_init__(self) -> None:
        for nombre in ("C", "CR", "CN", "Ch", "R_t_max"):
            v = getattr(self, nombre)
            if not (v >= 0 and es_finito(v)):
                raise ValueError(f"{nombre} = {v} inválido (Tabla F.4.3.3-2).")
        if not self.C > 0:
            raise ValueError("C debe ser positivo (Tabla F.4.3.3-2).")
        if not 0 < self.phi_w <= 1:
            raise ValueError(f"φw = {self.phi_w} fuera de (0, 1] (Tabla F.4.3.3-2).")
        if not self.fila.strip():
            raise ValueError("Cite la fila de la Tabla F.4.3.3-2 de donde salen los coeficientes.")


@dataclass(frozen=True)
class ResultadoArrugamiento:
    Pn: float        # N
    phi_w: float
    alfa: float      # Pnc/Pn efectivo: F.4.3.3-58 limitado por la carga interior (1 si no aplica el voladizo)
    relaciones: dict


def alfa_voladizo(Lo: float, h: float, t: float) -> float:
    """α de F.4.3.3-58 para carga de extremo sobre una aleta con voladizo. Vale 1 fuera de 0,5 ≤ Lo/h ≤ 1,5 o con
    h/t > 154 (F.4.3.3.4.1)."""
    for nombre, v in (("Lo", Lo), ("h", h), ("t", t)):
        if not (v > 0 and es_finito(v)):
            raise ValueError(f"{nombre} = {v} inválido (F.4.3.3-58).")
    if not (0.5 <= Lo / h <= 1.5) or h / t > 154:
        return 1.0
    return max(1.0, 1.34 * (Lo / h) ** 0.26 / (0.009 * (h / t) + 0.3))


def arrugamiento_alma(h: float, t: float, Fy: float, N: float, R: float, coef: CoeficientesArrugamiento,
                      theta_grados: float = 90.0, Lo: float | None = None,
                      coef_interior: CoeficientesArrugamiento | None = None) -> ResultadoArrugamiento:
    """F.4.3.3-56 (y F.4.3.3-57 si se da Lo, para reacción de extremo sobre una aleta con voladizo).

    h = porción plana del alma; R = radio interior de doblez; N = longitud de apoyo. θ = 90° en la Tabla F.4.3.3-2.
    Con Lo, quien llama responde por que la fila sea de carga de extremo sobre una aleta y entrega `coef_interior`, la fila
    de carga interior sobre una aleta: Pnc no puede superar ese valor (F.4.3.3.4.1, #902). Si la geometría queda fuera de
    la fila interior, el tope no se puede calcular y no se toma el aumento por voladizo (α = 1)."""
    norma = "NSR-10 F.4.3.3.4.1"
    for nombre, v in (("h", h), ("t", t), ("Fy", Fy), ("N", N)):
        if not (v > 0 and es_finito(v)):
            raise ValueError(f"{nombre} = {v} inválido: debe ser positivo ({norma}).")
    if not (R >= 0 and es_finito(R)):
        raise ValueError(f"R = {R} inválido ({norma}).")
    if theta_grados != 90.0:
        raise ValueError("La Tabla F.4.3.3-2 (C de alma sencilla) exige θ = 90°.")
    rel = {"h_t": h / t, "N_t": N / t, "N_h": N / h, "R_t": R / t}
    if N < N_MIN_MM:
        raise ValueError(f"N = {N} mm < {N_MIN_MM:.0f} mm, la longitud de apoyo mínima ({norma}).")
    for clave, lim, nombre in (("h_t", H_T_MAX, "h/t"), ("N_t", N_T_MAX, "N/t"), ("N_h", N_H_MAX, "N/h"),
                               ("R_t", coef.R_t_max, "R/t")):
        if rel[clave] > lim:
            raise ValueError(f"{nombre} = {rel[clave]:.2f} > {lim:g}: fuera de la Tabla F.4.3.3-2 ({coef.fila}).")
    Pn = (coef.C * t * t * Fy * math.sin(math.radians(theta_grados)) * (1 - coef.CR * math.sqrt(R / t))
          * (1 + coef.CN * math.sqrt(N / t)) * (1 - coef.Ch * math.sqrt(h / t)))
    if not Pn > 0:
        raise ValueError(f"Pn = {Pn} no positivo: coeficientes incompatibles con la geometría ({coef.fila}).")
    alfa = 1.0
    if Lo is not None:
        if coef_interior is None:
            raise ValueError("Con voladizo Lo falta la fila de carga interior sobre una aleta, que limita Pnc (F.4.3.3.4.1).")
        alfa = alfa_voladizo(Lo, h, t)
        if alfa > 1.0:
            try:
                tope = arrugamiento_alma(h, t, Fy, N, R, coef_interior, theta_grados).Pn
            except ValueError:
                tope = Pn
            alfa = max(1.0, min(alfa, tope / Pn))
    return ResultadoArrugamiento(Pn=alfa * Pn, phi_w=coef.phi_w, alfa=alfa, relaciones=rel)


def interaccion_flexion_arrugamiento(Pu: float, Mu: float, Pn: float, Mnxo: float) -> float:
    """0,91·(P̄/Pn) + M̄/Mnxo ≤ 1,33·φ, φ = 0,90 (F.4.3.3-61), alma sencilla no reforzada. Devuelve la razón respecto
    a 1,33·φ (≤ 1 cumple)."""
    for nombre, v in (("Pu", Pu), ("Mu", Mu)):
        if not (v >= 0 and es_finito(v)):
            raise ValueError(f"{nombre} = {v} inválido: use la magnitud (F.4.3.3-61).")
    for nombre, v in (("Pn", Pn), ("Mnxo", Mnxo)):
        if not (v > 0 and es_finito(v)):
            raise ValueError(f"{nombre} = {v} inválido (F.4.3.3-61).")
    return (0.91 * Pu / Pn + Mu / Mnxo) / (1.33 * PHI_INTERACCION)


def coeficientes_tabla(apoyo: str, aleta: str, carga: str, posicion: str) -> "CoeficientesArrugamiento":
    """Fila de la Tabla F.4.3.3-2. apoyo: «sujeta» | «no_sujeta»; aleta: «rigidizada» (incluye parcialmente
    rigidizada) | «no_rigidizada»; carga: «una_aleta» | «dos_aletas»; posicion: «extremo» | «interior».

    Las definiciones de carga y posición son las de F.4.3.3.4.1: una aleta si entre cargas opuestas hay ≥ 1,5h;
    extremo si del borde de la carga al extremo del miembro hay ≤ 1,5h."""
    clave = (apoyo, aleta, carga, posicion)
    if clave not in TABLA_F_4_3_3_2:
        validas = sorted({k[:2] for k in TABLA_F_4_3_3_2})
        raise ValueError(f"La Tabla F.4.3.3-2 no tiene la fila {clave}. Combinaciones de apoyo y aleta con fila: "
                         f"{validas} (no hay fila para aleta no rigidizada sujeta al apoyo).")
    C, CR, CN, Ch, phi, rt = TABLA_F_4_3_3_2[clave]
    return CoeficientesArrugamiento(C=C, CR=CR, CN=CN, Ch=Ch, phi_w=phi, R_t_max=rt,
                                    fila="Tabla F.4.3.3-2: " + ", ".join(clave))
