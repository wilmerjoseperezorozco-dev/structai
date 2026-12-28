"""Cómo se cobra el aligerante de una losa (#528, criterio de obra de Wilmer, 2026-12-27).

La geometría y el cobro van aparte. El volumen del casetón por m² sirve para descontar concreto (V_concreto = espesor − V_casetón) y es el
mismo con cualquier material. Lo que se paga depende de cómo se consigue:

- icopor: se compra y se pierde en una sola losa; se cobra entero.
- madera: se compra y se reutiliza; a cada losa le toca precio / usos.
- plástico o fibra de vidrio: se alquila por vaciado y entra como equipo.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Union

from .models import EquipoItem, MaterialItem, UnidadMedida, _dominio

PRECIO_CASETON_COP_M3 = 111_300          # Catálogo de precios StructAI
DESPERDICIO_CASETON = 0.05
USOS_MADERA = {"guadua": 3.5, "triplex": 6.0}   # punto medio de lo visto en obra: esterilla 3–4 usos, tríplex 5–7


@dataclass(frozen=True)
class Icopor:
    precio_compra_cop_m3: float = PRECIO_CASETON_COP_M3

    def __post_init__(self) -> None:
        _dominio("casetón de icopor", {"precio_compra_cop_m3": self.precio_compra_cop_m3}, {})


@dataclass(frozen=True)
class Madera:
    tipo: str
    usos: Optional[float] = None
    precio_compra_cop_m3: float = PRECIO_CASETON_COP_M3

    def __post_init__(self) -> None:
        if self.tipo not in USOS_MADERA:
            raise ValueError(f"tipo de madera debe ser uno de {sorted(USOS_MADERA)}")
        _dominio("casetón de madera", {"precio_compra_cop_m3": self.precio_compra_cop_m3}, {})
        if self.usos is not None and not 1 <= self.usos < float("inf"):
            raise ValueError("usos debe ser 1 o más")

    @property
    def usos_cobrados(self) -> float:
        return USOS_MADERA[self.tipo] if self.usos is None else self.usos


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
        usos, nombre = aligerante.usos_cobrados, f"Casetón de {aligerante.tipo}, compra repartida en {aligerante.usos_cobrados:g} usos"
    else:
        usos, nombre = 1.0, "Casetón de icopor, un solo uso"
    return [MaterialItem("CASET", nombre, UnidadMedida.M3, volumen_caseton_m3_m2, aligerante.precio_compra_cop_m3 / usos,
                         desperdicio=DESPERDICIO_CASETON)], []
