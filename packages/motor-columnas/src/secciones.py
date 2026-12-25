"""Propiedades geométricas de secciones de columna (#490 F0). Unidades: mm, mm², mm⁴.

Sin redondeos de esquina ni filetes: los perfiles se idealizan con placas rectas. Esto subestima A e I en pocos
puntos porcentuales frente a las tablas de fabricante, que el ingeniero puede usar para entrar sus propios valores.
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor.entradas import es_magnitud  # noqa: E402


def _positivos(**kw: float) -> None:
    for k, v in kw.items():
        if not (es_magnitud(v) and v > 0):
            raise ValueError(f"{k} debe ser un número positivo finito, llegó {v!r}")


@dataclass(frozen=True)
class Propiedades:
    area: float
    i_min: float
    i_max: float
    j: Optional[float] = None       # constante torsional de St. Venant, mm⁴ (solo perfil I, #559 C-02)
    cw: Optional[float] = None      # constante de alabeo, mm⁶ (solo perfil I)

    @property
    def r_min(self) -> float:
        return math.sqrt(self.i_min / self.area)


def rectangular(b: float, h: float) -> Propiedades:
    _positivos(b=b, h=h)
    i1, i2 = h * b ** 3 / 12, b * h ** 3 / 12
    return Propiedades(b * h, min(i1, i2), max(i1, i2))


def circular(d: float) -> Propiedades:
    _positivos(d=d)
    i = math.pi * d ** 4 / 64
    return Propiedades(math.pi * d ** 2 / 4, i, i)


def tubo_circular(d: float, t: float) -> Propiedades:
    _positivos(d=d, t=t)
    if 2 * t >= d:
        raise ValueError("el espesor debe ser menor que el radio exterior")
    di = d - 2 * t
    i = math.pi * (d ** 4 - di ** 4) / 64
    return Propiedades(math.pi * (d ** 2 - di ** 2) / 4, i, i)


def tubo_rectangular(b: float, h: float, t: float) -> Propiedades:
    _positivos(b=b, h=h, t=t)
    if 2 * t >= min(b, h):
        raise ValueError("el espesor debe ser menor que la mitad del lado menor")
    bi, hi = b - 2 * t, h - 2 * t
    i1 = (h * b ** 3 - hi * bi ** 3) / 12
    i2 = (b * h ** 3 - bi * hi ** 3) / 12
    return Propiedades(b * h - bi * hi, min(i1, i2), max(i1, i2))


def perfil_i(d: float, bf: float, tf: float, tw: float) -> Propiedades:
    """Perfil I de simetría doble (aletas iguales), sin filetes.

    J y Cw por placas delgadas (#559 C-02): J = (2·bf·tf³ + hw·tw³)/3 y Cw = Iy·h0²/4 con h0 = d − tf (distancia entre
    centroides de aletas; Seaburg y Carter, AISC Design Guide 9, 1997, para perfiles I de simetría doble). Sin filetes,
    J queda algo por debajo del de las tablas de fabricante: del lado seguro para F.2.5.4."""
    _positivos(d=d, bf=bf, tf=tf, tw=tw)
    if 2 * tf >= d or tw >= bf:
        raise ValueError("dimensiones de perfil I inconsistentes")
    hw = d - 2 * tf
    area = 2 * bf * tf + hw * tw
    ix = (bf * d ** 3 - (bf - tw) * hw ** 3) / 12
    iy = 2 * tf * bf ** 3 / 12 + hw * tw ** 3 / 12
    j = (2 * bf * tf ** 3 + hw * tw ** 3) / 3
    cw = iy * (d - tf) ** 2 / 4
    return Propiedades(area, min(ix, iy), max(ix, iy), j, cw)


def culmos(de: float, t: float, centros: list[tuple[float, float]], unidos: bool) -> Propiedades:
    """Uno o varios culmos de guadua del mismo diámetro y espesor (G.12.9.2.4 y G.12.9.2.5).

    unidos=False: inercia = suma de las inercias propias (sin trabajo en conjunto, el caso general).
    unidos=True: el constructor garantiza el trabajo en conjunto en toda la longitud, I = Σ(Ii + Ai·di²).
    """
    _positivos(de=de, t=t)
    if not centros:
        raise ValueError("se requiere al menos un culmo")
    c = tubo_circular(de, t)
    n = len(centros)
    if n == 1 or not unidos:
        return Propiedades(n * c.area, n * c.i_min, n * c.i_min)
    xg = sum(x for x, _ in centros) / n
    yg = sum(y for _, y in centros) / n
    ix = sum(c.i_min + c.area * (y - yg) ** 2 for _, y in centros)
    iy = sum(c.i_min + c.area * (x - xg) ** 2 for x, _ in centros)
    return Propiedades(n * c.area, min(ix, iy), max(ix, iy))
