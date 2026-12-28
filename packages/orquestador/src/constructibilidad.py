"""Avisos de obra: lo que cumple la norma pero en obra no se hace, se congestiona o sale más caro de lo que parece.

Fuente: criterio de campo de Wilmer (ingeniero civil, costa Caribe, 2026-12-27; issue #528). Es la experiencia de una persona, no un
requisito de la NSR-10 ni una medición: solo avisa, nunca descarta un diseño ni cambia `cumple`.
"""
from __future__ import annotations

from typing import Optional, Sequence

SEP_VIBRADOR_MM = 70.0        # separación libre por debajo de la cual una aguja de 1½" a 2" no entra en el nudo
PISOS_REGLA_TAMANO = 5        # el criterio de tamaño se dio para edificios de hasta 5 pisos
COLUMNA_SANA_MM, VIGA_SANA_MM = 550.0, 600.0
LUZ_REGLA_M = 8.0             # con luces mayores, la viga de más de 600 mm sí es normal
PISOS_POR_SECCION = 3         # la sección de la columna se cambia cada 3 o 4 pisos
FUENTE = "criterio de obra, no de la NSR-10"


def columnas_distintas_por_obra(n_pisos: int) -> int:
    """Cuántas secciones de columna admite la práctica: una sola hasta 5 pisos; de ahí en adelante, un cambio cada 3 pisos o más."""
    if n_pisos < 1:
        raise ValueError("n_pisos debe ser al menos 1")
    return 1 if n_pisos <= PISOS_REGLA_TAMANO else n_pisos // PISOS_POR_SECCION


def tamano_poco_usual(n_pisos: int, columna_mm: float, viga_h_mm: float, luz_max_m: float) -> Optional[str]:
    """Aviso si un pórtico de hasta 5 pisos necesita secciones que en obra se resuelven con muros; None si no aplica."""
    if n_pisos > PISOS_REGLA_TAMANO:
        return None
    fuera = []
    if columna_mm > COLUMNA_SANA_MM:
        fuera.append(f"columnas de {columna_mm:.0f} mm (en obra, hasta {COLUMNA_SANA_MM:.0f})")
    if viga_h_mm > VIGA_SANA_MM and luz_max_m <= LUZ_REGLA_M:
        fuera.append(f"vigas de {viga_h_mm:.0f} mm de alto (en obra, hasta {VIGA_SANA_MM:.0f} con luces de {LUZ_REGLA_M:g} m o menos)")
    if not fuera:
        return None
    return (f"Constructibilidad: para {n_pisos} piso{'s' if n_pisos > 1 else ''}, {' y '.join(fuera)} no es usual: encarece y quita altura libre. "
            f"Antes de construirlo, estudie muros estructurales, que este cálculo no incluye ({FUENTE}).")


def congestion(pisos_y_libres: Sequence[tuple[int, float, int]]) -> Optional[str]:
    """Aviso si las barras de la columna no dejan entrar el vibrador. Cada tupla: (piso desde 1, separación libre mm, barras)."""
    malos = [x for x in pisos_y_libres if x[1] < SEP_VIBRADOR_MM]
    if not malos:
        return None
    piso, libre, n = min(malos, key=lambda x: x[1])
    donde = ", ".join(str(x) for x in sorted({m[0] for m in malos}))
    return (f"Constructibilidad: en la columna del piso {piso} quedan {libre:.0f} mm libres entre sus {n} barras y la aguja del vibrador (1½\" a 2\") "
            f"pide unos {SEP_VIBRADOR_MM:.0f} mm (pisos: {donde}). Riesgo de hormigueros en el nudo, donde además cruzan las barras de la viga, que aquí no se "
            f"descuentan: use menos barras de mayor diámetro o una sección mayor ({FUENTE}).")


def cambios_de_seccion(columnas_mm: Sequence[float]) -> Optional[str]:
    """Aviso si la columna cambia de sección más seguido de lo que paga la formaleta. `columnas_mm`: de abajo hacia arriba."""
    n = len(columnas_mm)
    cambios = [j for j in range(1, n) if columnas_mm[j] != columnas_mm[j - 1]]
    if not cambios:
        return None
    limites = [0, *cambios, n]
    tramos = [b - a for a, b in zip(limites, limites[1:])]
    if n > PISOS_REGLA_TAMANO and min(tramos) >= PISOS_POR_SECCION:
        return None
    regla = ("en edificios de hasta 5 pisos conviene la misma sección de abajo a arriba y bajar solo el refuerzo" if n <= PISOS_REGLA_TAMANO else
             f"conviene cambiarla cada {PISOS_POR_SECCION} o 4 pisos")
    return (f"Constructibilidad: la columna cambia de sección {len(cambios)} {'vez' if len(cambios) == 1 else 'veces'} en {n} pisos; {regla}: "
            f"la formaleta nueva suele costar más que el concreto ahorrado ({FUENTE}).")


def avisos(columnas_mm: Sequence[float], vigas_h_mm: Sequence[float], luces_m: Sequence[float],
           libres: Sequence[tuple[int, float, int]]) -> list[str]:
    """Todos los avisos de un pórtico ya diseñado, de abajo hacia arriba."""
    return [a for a in (tamano_poco_usual(len(columnas_mm), max(columnas_mm), max(vigas_h_mm), max(luces_m)),
                        congestion(libres), cambios_de_seccion(columnas_mm)) if a]
