"""Asentamiento del terreno vecino detrás de una excavación apuntalada o anclada (#547 F4a). Preregistro y enmienda F4 en #547.

Norma (PDF oficial local, leída el 2026-12-06; solo numeral y lectura propia):
- H.5.1.3.2: el asentamiento del terreno vecino depende de la cedencia lateral del soporte. La NSR-10 no da un método para
  estimarlo: todo este módulo es HIPÓTESIS empírica.

Fuente de las constantes (leída el 2026-12-06; números con cita, sin texto): FHWA-IF-99-015 (GEC 4, 1999), dominio público.
- Figura 59 (p. 120): envolventes adimensionales s/H contra x/H. I arenas, II arcillas firmes a muy duras, III arcillas
  blandas a medias.
- §5.11.1 (p. 119): referencias promedio y máxima de movimiento lateral y asentamiento en arenas y arcillas firmes.

Tamizado de riesgo (#547 F4b; fuente leída el 2026-12-06): FHWA-NHI-10-034 (2009), §7.6.1, Tabla 7-9 (Rankin, 1988):
categorías 1–4 por pendiente máxima del edificio y asentamiento máximo. Combinación (la más severa) y bordes (a la superior):
HIPÓTESIS de lectura propia, la tabla no lo dice. La Tabla 7-8 (Wahls) pide distorsión angular sin giro rígido y no se usa.

Lo que este módulo NO hace: no calcula el movimiento de la pared (eso pide interacción suelo-estructura, F6), no aplica el
criterio de Boscardin & Cording ni el de Burland (sin fuente leída con sus números) y no predice: entrega una ENVOLVENTE y
un tamizado inicial que orientan el monitoreo. La pendiente media sobre el vecino incluye el giro rígido.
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

# Tabla 7-9 (Rankin, 1988): bordes entre categorías 1|2, 2|3, 3|4
RANKIN_PENDIENTE = (1.0 / 500.0, 1.0 / 200.0, 1.0 / 50.0)
RANKIN_ASENTAMIENTO_M = (0.010, 0.050, 0.075)
ETIQUETAS_RANKIN = {1: "riesgo bajo", 2: "riesgo leve", 3: "riesgo moderado", 4: "riesgo alto"}   # etiquetas propias

AVISO = ("Envolvente empírica (FHWA GEC 4, Fig. 59) y tamizado inicial (Rankin 1988), no una predicción de esta obra: "
         "orienta la instrumentación y el "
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


def _categoria(valor: float, bordes: tuple[float, float, float]) -> int:
    """1 + número de bordes alcanzados; un valor en el borde exacto va a la categoría superior."""
    return 1 + sum(valor >= b for b in bordes)


@dataclass(frozen=True)
class TamizadoRankin:
    categoria: int
    por_pendiente: int
    por_asentamiento: int
    etiqueta: str


def tamizado_rankin(pendiente_maxima: float, asentamiento_maximo_m: float) -> TamizadoRankin:
    """Tabla 7-9 de FHWA-NHI-10-034 (Rankin, 1988). Categoría = la más severa de las dos (HIPÓTESIS de lectura)."""
    if pendiente_maxima < 0 or asentamiento_maximo_m < 0:
        raise ValueError("pendiente y asentamiento >= 0 (en valor absoluto)")
    cp = _categoria(pendiente_maxima, RANKIN_PENDIENTE)
    ca = _categoria(asentamiento_maximo_m, RANKIN_ASENTAMIENTO_M)
    c = max(cp, ca)
    return TamizadoRankin(c, cp, ca, ETIQUETAS_RANKIN[c])


def pendiente_maxima(h_m: float, clase: str, d_cercano_m: float, d_lejano_m: float,
                     asentamiento_pared_m: float | None = None) -> float:
    """Mayor pendiente local de la envolvente dentro de (d_cercano, d_lejano): la del tramo inclinado si lo cruza, si no 0."""
    _validar(h_m, clase)
    frac, meseta, fin, _ = CURVAS[clase]
    s0 = frac * h_m if asentamiento_pared_m is None else asentamiento_pared_m
    cruza = d_cercano_m < fin * h_m and d_lejano_m > meseta * h_m
    return s0 / ((fin - meseta) * h_m) if cruza else 0.0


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
    pendiente_maxima: float                         # mayor pendiente local bajo el vecino (Tabla 7-9 usa esta)
    tamizado: TamizadoRankin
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
    pmax = pendiente_maxima(h_m, clase, d_cercano_m, d_lejano_m, s0)
    tam = tamizado_rankin(pmax, max(s1, s2))
    if tam.categoria >= 2:
        adv.append(f"tamizado Rankin categoría {tam.categoria}: requiere evaluación estructural del vecino y monitoreo")
    return EfectoVecino(
        curva, s0, fin * h_m, d_cercano_m < fin * h_m, s1, s2, max(s1, s2), s1 - s2,
        (s1 - s2) / (d_lejano_m - d_cercano_m), pmax, tam,
        tuple(f * h_m for f in LATERAL_PAREDES_COMPETENTES) if competente else None,
        tuple(f * h_m for f in ASENTAMIENTO_PAREDES_COMPETENTES) if competente else None,
        tuple(adv))
