"""Asentamiento del terreno vecino detrás de una excavación apuntalada o anclada (#547 F4a). Preregistro y enmienda F4 en #547.

Norma (PDF oficial local, leída el 2026-12-06; solo numeral y lectura propia):
- H.5.1.3.2: el asentamiento del terreno vecino depende de la cedencia lateral del soporte. La NSR-10 no da un método para
  estimarlo: todo este módulo es HIPÓTESIS empírica.

Fuente de las constantes (leída el 2026-12-06; números con cita, sin texto): FHWA-IF-99-015 (GEC 4, 1999), dominio público.
- Figura 59 (p. 120): envolventes adimensionales s/H contra x/H. I arenas, II arcillas firmes a muy duras, III arcillas
  blandas a medias.
- §5.11.1 (p. 119): referencias promedio y máxima de movimiento lateral y asentamiento en arenas y arcillas firmes.

Lo que este módulo NO hace: no calcula el movimiento de la pared (eso pide interacción suelo-estructura, F6), no clasifica
daño (Boscardin & Cording / Burland, aplazado hasta leer la fuente) y no predice: entrega una ENVOLVENTE que orienta el
monitoreo. La pendiente media sobre el vecino incluye el giro rígido y no es la distorsión angular.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

# clase: (s/H en la pared, fin de la meseta x/H, cero en x/H, curva de la Figura 59)
CURVAS = {
    "arena": (0.003, 0.0, 2.0, "I"),
    "arcilla_firme": (0.003, 0.0, 3.0, "II"),
    "arcilla_blanda": (0.010, 0.75, 2.0, "III"),
}
# §5.11.1, solo arenas y arcillas firmes: (promedio, máximo) como fracción de H
LATERAL_PAREDES_COMPETENTES = (0.002, 0.005)
ASENTAMIENTO_PAREDES_COMPETENTES = (0.0015, 0.005)

AVISO = ("Envolvente empírica (FHWA GEC 4, Fig. 59), no una predicción de esta obra: orienta la instrumentación y el "
         "monitoreo de vecinos; no reemplaza el criterio del ingeniero ni permite concluir ausencia de daño.")


def _validar(h_m: float, clase: str) -> None:
    if h_m <= 0:
        raise ValueError("profundidad de excavación > 0")
    if clase not in CURVAS:
        raise ValueError(f"clase de suelo: una de {tuple(CURVAS)}")


def asentamiento(x_m, h_m: float, clase: str, asentamiento_pared_m: float | None = None):
    """Asentamiento (m) a la distancia x (m) de la cara de la excavación. Con `asentamiento_pared_m` se conserva la forma de la
    envolvente y se escala al valor dado (p. ej. medido); sin él se usa el de la Figura 59."""
    _validar(h_m, clase)
    frac, meseta, fin, _ = CURVAS[clase]
    s0 = frac * h_m if asentamiento_pared_m is None else asentamiento_pared_m
    if s0 < 0:
        raise ValueError("asentamiento en la pared >= 0")
    xr = np.asarray(x_m, dtype=float) / h_m
    if np.any(xr < 0):
        raise ValueError("distancia >= 0")
    forma = np.where(xr <= meseta, 1.0, np.clip((fin - xr) / (fin - meseta), 0.0, 1.0))
    s = s0 * forma
    return float(s) if np.ndim(s) == 0 else s


@dataclass(frozen=True)
class EfectoVecino:
    curva: str
    asentamiento_pared_m: float
    alcance_m: float                                # más allá la envolvente es cero
    en_zona: bool
    asentamiento_borde_cercano_m: float
    asentamiento_borde_lejano_m: float
    asentamiento_maximo_m: float
    asentamiento_diferencial_m: float
    pendiente_media: float                          # (s1 − s2)/(d2 − d1); incluye giro rígido, NO es distorsión angular
    referencia_lateral_m: tuple[float, float] | None        # (promedio, máximo) §5.11.1; None en arcilla blanda
    referencia_asentamiento_m: tuple[float, float] | None
    advertencias: tuple[str, ...] = field(default_factory=tuple)
    aviso: str = AVISO


def efecto_vecino(h_m: float, clase: str, d_cercano_m: float, d_lejano_m: float, *,
                  asentamiento_pared_m: float | None = None, fs_fondo: float | None = None,
                  fs_fondo_requerido: float | None = None) -> EfectoVecino:
    """Vecino entre d_cercano y d_lejano (m) medidos desde la cara de la excavación, en la dirección perpendicular.
    `fs_fondo` / `fs_fondo_requerido`: opcionales, de F2 (`tablestaca_fondo.falla_fondo`)."""
    _validar(h_m, clase)
    if not 0 <= d_cercano_m < d_lejano_m:
        raise ValueError("0 <= d_cercano < d_lejano")
    frac, meseta, fin, curva = CURVAS[clase]
    s0 = frac * h_m if asentamiento_pared_m is None else asentamiento_pared_m
    s1 = asentamiento(d_cercano_m, h_m, clase, s0)
    s2 = asentamiento(d_lejano_m, h_m, clase, s0)
    adv = []
    competente = clase in ("arena", "arcilla_firme")
    if clase == "arcilla_blanda":
        adv.append("arcilla blanda a media: los asentamientos crecen rápido si la estabilidad de fondo es marginal (GEC 4 §5.11.1)")
    if fs_fondo is not None and fs_fondo_requerido is not None and fs_fondo < fs_fondo_requerido:
        adv.append("FS de falla de fondo por debajo del requerido: la envolvente deja de ser representativa")
    if asentamiento_pared_m is not None and asentamiento_pared_m > frac * h_m:
        adv.append("el asentamiento dado supera el de la envolvente de la Figura 59")
    return EfectoVecino(
        curva, s0, fin * h_m, d_cercano_m < fin * h_m, s1, s2, max(s1, s2), s1 - s2,
        (s1 - s2) / (d_lejano_m - d_cercano_m),
        tuple(f * h_m for f in LATERAL_PAREDES_COMPETENTES) if competente else None,
        tuple(f * h_m for f in ASENTAMIENTO_PAREDES_COMPETENTES) if competente else None,
        tuple(adv))
