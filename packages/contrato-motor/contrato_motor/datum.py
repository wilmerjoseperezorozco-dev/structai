"""Cero vertical común del nivel freático (#1097).

Todos los motores que reciben el agua la miden igual: profundidad en metros, positiva hacia abajo, desde la superficie del
terreno. Es el mismo cero de los estratos y del desplante. Cómo pasar de cotas a profundidades: docs/DATUM_NIVEL_FREATICO.md.
"""
from __future__ import annotations

from typing import Optional

DATUM_NIVEL_FREATICO = ("Profundidad del nivel freático en m, positiva hacia abajo desde la superficie del terreno "
                        "(0 = agua en la superficie)")


def declarar_nivel_freatico(profundidad_m: Optional[float], mismo_cero_que: str) -> str:
    """Supuesto que la respuesta declara: a qué profundidad está el agua y con qué comparte el cero."""
    if profundidad_m is None:
        return "Nivel freático: no se declaró agua."
    return (f"Nivel freático a {profundidad_m:g} m bajo la superficie del terreno, el mismo cero que {mismo_cero_que} "
            "(docs/DATUM_NIVEL_FREATICO.md).")
