"""Cómo se cobra el aligerante de una losa (#528, criterio de obra de Wilmer, 2026-12-27).

La geometría y el cobro van aparte. El volumen del casetón por m² sirve para descontar concreto (V_concreto = espesor − V_casetón) y es el
mismo con cualquier material. Lo que se paga depende de cómo se consigue:

- icopor: se compra y se pierde en una sola losa; se cobra entero.
- madera: se compra y se reutiliza; a cada losa le toca precio / usos, más el mantenimiento.
- plástico o fibra de vidrio: se alquila por vaciado y entra como equipo.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Union

from .models import EquipoItem, MaterialItem, UnidadMedida, _dominio

PRECIO_ICOPOR_COP_M3 = 111_300           # Catálogo de precios StructAI: bloque de un solo uso
DESPERDICIO_ICOPOR = 0.05
# Madera, costa Caribe (Wilmer, 2026-12-27). Precio de fabricar o comprar el casetón, por m² de losa con 0,40 m³/m²; aquí por m³: ÷ 0,40.
#   tríplex reforzado: 95.000–130.000 COP/m², 6 usos, +10 % de desmoldante y reparación → 17.400–23.800 por vaciado
#   guadua o esterilla: 48.000–65.000 COP/m², 3 a 5 usos → unos 14.000 por vaciado
PRECIO_MADERA_COP_M3 = {"guadua": 56_500 / 0.40, "triplex": 112_500 / 0.40}
USOS_MADERA = {"guadua": 4.0, "triplex": 6.0}
MANTENIMIENTO_MADERA = {"guadua": 0.0, "triplex": 0.10}
ALQUILER_PLASTICO_COP_M2 = (9_500, 15_000)   # referencia para avisar, no para calcular


@dataclass(frozen=True)
class Icopor:
    precio_compra_cop_m3: float = PRECIO_ICOPOR_COP_M3

    def __post_init__(self) -> None:
        _dominio("casetón de icopor", {"precio_compra_cop_m3": self.precio_compra_cop_m3}, {})


@dataclass(frozen=True)
class Madera:
    tipo: str
    usos: Optional[float] = None
    precio_compra_cop_m3: Optional[float] = None
    mantenimiento: Optional[float] = None            # fracción sobre la cuota de cada uso

    def __post_init__(self) -> None:
        if self.tipo not in USOS_MADERA:
            raise ValueError(f"tipo de madera debe ser uno de {sorted(USOS_MADERA)}")
        for campo, tabla in (("usos", USOS_MADERA), ("precio_compra_cop_m3", PRECIO_MADERA_COP_M3), ("mantenimiento", MANTENIMIENTO_MADERA)):
            if getattr(self, campo) is None:
                object.__setattr__(self, campo, tabla[self.tipo])
        _dominio("casetón de madera", {"precio_compra_cop_m3": self.precio_compra_cop_m3}, {"mantenimiento": self.mantenimiento})
        if not 1 <= self.usos < float("inf"):
            raise ValueError("usos debe ser 1 o más")


@dataclass(frozen=True)
class PlasticoAlquilado:
    """Sin tarifa por defecto: el catálogo no trae alquiler de casetón plástico."""
    alquiler_cop_m2: float

    def __post_init__(self) -> None:
        _dominio("casetón plástico", {"alquiler_cop_m2": self.alquiler_cop_m2}, {})


Aligerante = Union[Icopor, Madera, PlasticoAlquilado]


def volumen_concreto_m3_m2(espesor_m: float, volumen_caseton_m3_m2: float) -> float:
    """Concreto por m² de losa: el espesor total menos lo que ocupa el casetón."""
    if not 0 < volumen_caseton_m3_m2 < espesor_m < float("inf"):
        raise ValueError(f"El casetón ocupa {volumen_caseton_m3_m2:g} m³/m² y la losa mide {espesor_m:g} m: debe ser mayor que 0 y menor que el espesor")
    return round(espesor_m - volumen_caseton_m3_m2, 6)


def cobro(aligerante: Aligerante, volumen_caseton_m3_m2: float) -> tuple[list[MaterialItem], list[EquipoItem]]:
    """Ítems del aligerante por m² de losa: material si se compra, equipo si se alquila."""
    if isinstance(aligerante, PlasticoAlquilado):
        return [], [EquipoItem("CASET", "Alquiler de casetón plástico, por vaciado", UnidadMedida.M2, 1.0, 1.0, aligerante.alquiler_cop_m2)]
    if isinstance(aligerante, Madera):
        return [MaterialItem("CASET", f"Casetón de {aligerante.tipo}, compra repartida en {aligerante.usos:g} usos", UnidadMedida.M3, volumen_caseton_m3_m2,
                             aligerante.precio_compra_cop_m3 / aligerante.usos, desperdicio=aligerante.mantenimiento)], []
    return [MaterialItem("CASET", "Casetón de icopor, un solo uso", UnidadMedida.M3, volumen_caseton_m3_m2, aligerante.precio_compra_cop_m3,
                         desperdicio=DESPERDICIO_ICOPOR)], []
