"""Ritmo de sismos: ¿un conteo se sale de lo normal? y ¿cuánto acierta un mapa de actividad? (#1525, SM1 y SM5).

Describe. No predice la fecha, el lugar exacto ni la magnitud de un sismo, y no reemplaza la amenaza de la NSR-10.
"""
from __future__ import annotations

import math
from typing import Sequence


def rango_normal_anual(historico: Sequence[int], exposicion: float, cola: float = 0.025) -> tuple[int, int]:
    """Percentiles `cola` y 1 − `cola` del conteo esperado en un año observado solo en la fracción `exposicion`.

    Binomial negativa ajustada por momentos: admite que unos años traen más sismos que otros. Exige al menos 10 años.
    """
    n = len(historico)
    if n < 10:
        raise ValueError("hacen falta al menos 10 años de historia")
    if not 0 < exposicion <= 1:
        raise ValueError("la fracción del año debe estar entre 0 y 1")
    if not 0 < cola < 0.5:
        raise ValueError("la cola debe estar entre 0 y 0,5")
    if any(x < 0 for x in historico) or sum(historico) == 0:
        raise ValueError("la historia no puede tener conteos negativos ni ser toda ceros")
    media = sum(historico) / n
    mu = media * exposicion
    # Contar solo una parte del año añade su propio azar: e²·V + e·(1 − e)·m, no solo e²·V (#1525)
    var = sum((x - media) ** 2 for x in historico) / (n - 1) * exposicion**2 + exposicion * (1 - exposicion) * media
    var = max(var, mu * 1.0001)                      # nunca más regular que el azar puro
    r = mu**2 / (var - mu)
    log_p, log_q = math.log(r / (r + mu)), math.log(mu / (r + mu))
    acumulada, k, bajo = 0.0, 0, None
    while True:
        acumulada += math.exp(math.lgamma(k + r) - math.lgamma(r) - math.lgamma(k + 1) + r * log_p + k * log_q)
        if bajo is None and acumulada >= cola:
            bajo = k
        if acumulada >= 1 - cola:
            return bajo or 0, k
        k += 1


def fraccion_capturada(actividad: Sequence[float], celdas_de_eventos: Sequence[int], fraccion_area: float) -> float:
    """Parte de los eventos que cae en la `fraccion_area` de celdas (de igual área) con más actividad pasada.

    Si el corte cae entre celdas empatadas, cada una cuenta en la proporción que le toca: el resultado no depende de su orden (#1525).
    """
    if not 0 < fraccion_area <= 1:
        raise ValueError("la fracción de área debe estar entre 0 y 1")
    if not len(celdas_de_eventos):
        raise ValueError("sin eventos no hay nada que medir")
    if not all(math.isfinite(a) for a in actividad):
        raise ValueError("la actividad de cada celda debe ser finita")
    if any(int(c) != c or not 0 <= c < len(actividad) for c in celdas_de_eventos):       # −1 leía la última celda (#1525)
        raise ValueError(f"cada celda de evento debe ser un entero entre 0 y {len(actividad) - 1}")
    n = int(fraccion_area * len(actividad))
    if n < 1:
        raise ValueError("la fracción de área no alcanza una celda")
    corte = sorted(actividad, reverse=True)[n - 1]
    parte = (n - sum(a > corte for a in actividad)) / sum(a == corte for a in actividad)
    return sum(1.0 if actividad[c] > corte else parte if actividad[c] == corte else 0.0 for c in map(int, celdas_de_eventos)) / len(celdas_de_eventos)
