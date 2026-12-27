"""Edad de la curva nivel–caudal con que se publicó una serie (graduado de EN25 y EN11).

El caudal de una estación no se mide a diario: se calcula del nivel con una curva. Si el cauce cambia y la curva no, el
caudal publicado arrastra un error que nadie ve. `edad_curva` compara cada año con los últimos 365 días y dice desde
cuándo no hay cambio detectable. `revisar_caudal` aplica la abstención DVT-EN11-1488 cuando hubo una rotura después.

Una curva antigua no es una curva mala: en un cauce estable puede seguir vigente. Sin una rotura declarada solo se
informa la edad. Función pura: no consulta la red ni completa datos.
"""
from __future__ import annotations

from bisect import bisect_right
from datetime import date, timedelta
from statistics import median
from typing import Literal, Mapping, Optional

from pydantic import BaseModel, ConfigDict

from .abstencion import ReglaAbstencion, debe_abstenerse

TOLERANCIA, TOLERANCIA_M3S, FRACCION, DIAS_MIN = 0.02, 0.02, 0.90, 30  # preregistro EN25
SESGO_REF, DISPERSION, FRACCION_B = 0.01, 0.15, 0.80  # preregistro EN25b
Curva = tuple[list[int], list[float]]


class EdadCurva(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    estado: Literal["EVALUADA", "NO_EVALUABLE"]
    motivo: Optional[str] = None
    sin_cambio_desde: Optional[int] = None
    ultimo_ano: Optional[int] = None
    ultimo_ano_distinto: Optional[int] = None
    edad_anos: Optional[int] = None


def _curva(pares: list[tuple[float, float]]) -> Curva:
    por_nivel: dict[int, list[float]] = {}
    for h, q in pares:
        por_nivel.setdefault(round(h), []).append(q)
    niveles = sorted(por_nivel)
    return niveles, [median(por_nivel[n]) for n in niveles]


def _caudal(c: Curva, h: float) -> float:
    i = min(bisect_right(c[0], h), len(c[0]) - 1)
    if i == 0:
        return c[1][0]
    a, b = c[0][i - 1], c[0][i]
    return c[1][i - 1] + (c[1][i] - c[1][i - 1]) * (h - a) / (b - a)


def _misma(c: Curva, pares: list[tuple[float, float]]) -> Optional[bool]:
    """¿Los pares salen de la curva? None si menos de 30 días caen en su rango: no se extrapola."""
    dentro = [(q, _caudal(c, h)) for h, q in pares if c[0][0] <= h <= c[0][-1]]
    if len(dentro) < DIAS_MIN:
        return None
    return sum(abs(q - r) <= max(TOLERANCIA * abs(r), TOLERANCIA_M3S) for q, r in dentro) >= FRACCION * len(dentro)


def _por_ano(dias: list[date], pares: Mapping[date, tuple[float, float]]) -> dict[int, list[tuple[float, float]]]:
    por_ano: dict[int, list[tuple[float, float]]] = {}
    for d in dias:
        por_ano.setdefault(d.year, []).append(pares[d])
    return por_ano


def _recorrer(por_ano: Mapping[int, list[tuple[float, float]]], ultimo: int, misma) -> EdadCurva:
    """Cuenta hacia atrás hasta el primer año distinto; un año sin días suficientes (None) se salta."""
    desde, distinto = ultimo, None
    for ano in sorted(por_ano, reverse=True):
        r = misma(por_ano[ano])
        if r is False:
            distinto = ano
            break
        if r:
            desde = ano
    return EdadCurva(estado="EVALUADA", sin_cambio_desde=desde, ultimo_ano=ultimo, ultimo_ano_distinto=distinto, edad_anos=ultimo - desde)


def edad_curva(niveles_cm: Mapping[date, float], caudales_m3s: Mapping[date, float]) -> EdadCurva:
    """Años que lleva sin cambio detectable la curva usada en los últimos 365 días con nivel y caudal.

    La edad es un mínimo. Con promedios diarios, un año puede salir distinto sin que la curva cambiara: en EN25c pasó en 18 de 39
    años revisados hora por hora. Un `ultimo_ano_distinto` no prueba que la curva se renovó.
    """
    dias = sorted(set(niveles_cm) & set(caudales_m3s))
    if not dias:
        return EdadCurva(estado="NO_EVALUABLE", motivo="sin nivel y caudal a la vez")
    pares = {d: (niveles_cm[d], caudales_m3s[d]) for d in dias}
    recientes = [pares[d] for d in dias if d > dias[-1] - timedelta(days=365)]
    if len(recientes) < 2 * DIAS_MIN:
        return EdadCurva(estado="NO_EVALUABLE", motivo="pocos días recientes")
    if _misma(_curva(recientes[::2]), recientes[1::2]) is not True:
        return EdadCurva(estado="NO_EVALUABLE", motivo="el nivel diario no reproduce el caudal")
    curva = _curva(recientes)
    return _recorrer(_por_ano(dias, pares), dias[-1].year, lambda p: _misma(curva, p))


def _razones(c: Curva, pares: list[tuple[float, float]], corte: float) -> tuple[list[float], list[float]]:
    """Caudal publicado / caudal de la curva, en nivel bajo y alto, solo dentro del rango de la curva."""
    bajo: list[float] = []
    alto: list[float] = []
    for h, q in pares:
        if c[0][0] <= h <= c[0][-1] and (r := _caudal(c, h)) > 0:
            (bajo if h <= corte else alto).append(q / r)
    return bajo, alto


def edad_curva_por_sesgo(niveles_cm: Mapping[date, float], caudales_m3s: Mapping[date, float]) -> EdadCurva:
    """Como `edad_curva`, para ríos que cambian en horas: no exige cada día, mira si el sesgo mediano cambia (EN25b, método B).

    NO PASÓ su compuerta (acierto 89 %, exigido 90 %; 15 % de curvas nuevas dadas por antiguas, tope 5 %). Queda para
    repetir el censo: ningún motor debe decidir con ella.
    """
    dias = sorted(set(niveles_cm) & set(caudales_m3s))
    if not dias:
        return EdadCurva(estado="NO_EVALUABLE", motivo="sin nivel y caudal a la vez")
    pares = {d: (niveles_cm[d], caudales_m3s[d]) for d in dias}
    recientes = [pares[d] for d in dias if d > dias[-1] - timedelta(days=365)]
    if len(recientes) < 2 * DIAS_MIN:
        return EdadCurva(estado="NO_EVALUABLE", motivo="pocos días recientes")
    corte = median(h for h, _ in recientes)
    mitades = _razones(_curva(recientes[::2]), recientes[1::2], corte)
    todas = mitades[0] + mitades[1]
    estable = all(m and abs(median(m) - 1) <= SESGO_REF for m in mitades)
    if not estable or sum(abs(x - 1) <= DISPERSION for x in todas) < FRACCION_B * len(todas):
        return EdadCurva(estado="NO_EVALUABLE", motivo="el nivel diario no reproduce el caudal ni en promedio")
    curva = _curva(recientes)

    def misma(p: list[tuple[float, float]]) -> Optional[bool]:
        con_datos = [m for m in _razones(curva, p, corte) if len(m) >= DIAS_MIN]
        return all(abs(median(m) - 1) <= TOLERANCIA for m in con_datos) if con_datos else None
    return _recorrer(_por_ano(dias, pares), dias[-1].year, misma)


def revisar_caudal(edad: EdadCurva, rotura: date) -> Optional[ReglaAbstencion]:
    """La regla que impide usar el caudal publicado si la curva ya se usaba antes del año de la rotura, o None.

    None no autoriza a usarlo: con estado NO_EVALUABLE significa que no se sabe, y quien llama debe decirlo.
    """
    if edad.sin_cambio_desde is None or edad.sin_cambio_desde >= rotura.year:
        return None
    return debe_abstenerse({"tema": "caudal_desde_nivel", "curva": "anterior_a_rotura"})
