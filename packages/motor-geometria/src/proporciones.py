"""Ángulos, semejanza y componentes sobre un plano inclinado (#1283, #1284)."""
from __future__ import annotations

import math
from fractions import Fraction

from . import nucleo as nu
from .schemas import (Abstencion, AnguloCentesimal, AnguloDecimal, AnguloGMS, AnguloRadianes, AnguloRumbo, Direccion,
                      PlanoPorPendiente, SolicitudAngulo, SolicitudComponentes, SolicitudSemejanza, ValorAngulo, ValorComponentes,
                      ValorSemejanza)
from .triangulos import aal_1, area_heron, exigir_triangulo, lll_2


def _grados(a) -> Fraction:
    if isinstance(a, AnguloDecimal):
        return nu.exacto(a.grados)
    if isinstance(a, AnguloGMS):
        g = nu.de_gms(a.grados, a.minutos, a.segundos)
        return -g if a.negativo else g
    if isinstance(a, AnguloCentesimal):
        return nu.exacto(a.gon) * Fraction(9, 10)
    if isinstance(a, AnguloRadianes):
        return Fraction(math.degrees(a.radianes))
    r = nu.de_gms(a.grados, a.minutos, a.segundos)
    return {("N", "E"): r, ("S", "E"): 180 - r, ("S", "W"): 180 + r, ("N", "W"): 360 - r}[a.desde, a.hacia] % 360


def angulo(s: SolicitudAngulo) -> ValorAngulo:
    if isinstance(s.angulo, AnguloRumbo) and s.referencia == "x_antihorario":
        raise ValueError("Un rumbo se mide desde el norte o el sur: no admite la referencia x_antihorario.")
    g = _grados(s.angulo)
    reducido = g % 360                                # exacto: el seno de 36 000,5° no hereda el error de 100 vueltas
    rad = math.radians(float(reducido))
    sen, cos = math.sin(rad), math.cos(rad)
    vuelta = math.degrees(math.atan2(sen, cos)) % 360
    dif = abs(vuelta - float(reducido))
    direccion = None
    if s.referencia != "ninguna" or isinstance(s.angulo, AnguloRumbo):
        az = (90 - g) % 360 if s.referencia == "x_antihorario" else reducido
        r = math.radians(float(az))
        direccion = Direccion(azimut_grados=float(az), angulo_x_grados=float((90 - az) % 360), rumbo=nu.rumbo(az),
                              proyeccion_este=math.sin(r), proyeccion_norte=math.cos(r))
    return ValorAngulo(grados_decimales=float(g), gms=nu.a_gms(g), radianes=math.radians(float(g)), gon=float(g * Fraction(10, 9)),
                       seno=sen, coseno=cos, tangente=None if reducido in (90, 270) else math.tan(rad), direccion=direccion,
                       verificacion=nu.comparar("Conversión exacta en fracciones", "Regreso desde el seno y el coseno (atan2)",
                                                [math.radians(min(dif, 360 - dif))]))


def semejanza(s: SolicitudSemejanza) -> ValorSemejanza:
    lados = {"a": s.a_m, "b": s.b_m, "c": s.c_m}
    exigir_triangulo(*lados.values())
    cond = max(lados.values()) ** 2 / (2 * area_heron(*lados.values())) if area_heron(*lados.values()) > 0 else math.inf
    if cond > nu.CONDICION_MAX:
        return ValorSemejanza(razon=None, a_m=None, b_m=None, c_m=None, razon_areas=None, verificacion=None, abstencion=Abstencion(
            regla="mal_condicionado", motivo="El triángulo conocido es casi una línea: sus ángulos no quedan definidos y la semejanza no "
                                             "se puede comprobar."))
    k = nu.exacto(s.valor_conocido_m) / nu.exacto(lados[s.lado_conocido])
    uno = [float(nu.exacto(v) * k) for v in lados.values()]
    # Camino 2: solo los ángulos del triángulo conocido y el lado dado, por ley de senos
    ang = dict(zip("abc", lll_2(*lados.values())[0][3:]))
    p, q, r = s.lado_conocido, *(x for x in "abc" if x != s.lado_conocido)
    t = aal_1(ang[p], ang[q], s.valor_conocido_m)[0]
    dos = {p: t[0], q: t[1], r: t[2]}
    v = nu.comparar("Proporción entre lados homólogos (fracciones exactas)", "Ley de senos con los ángulos del triángulo conocido",
                    [(x - dos[n]) / max(uno) for x, n in zip(uno, "abc")], cond)
    if not v.coincide:
        return ValorSemejanza(razon=None, a_m=None, b_m=None, c_m=None, razon_areas=None, verificacion=v, abstencion=Abstencion(
            regla="caminos_no_coinciden", motivo="La proporción y la ley de senos no dan lo mismo: no se entrega ningún lado."))
    return ValorSemejanza(razon=float(k), a_m=uno[0], b_m=uno[1], c_m=uno[2], razon_areas=float(k * k), verificacion=v, abstencion=None)


def componentes(s: SolicitudComponentes) -> ValorComponentes:
    if isinstance(s.plano, PlanoPorPendiente):
        h, v = s.plano.horizontal, s.plano.vertical
        teta = math.atan2(v, h)
    else:
        teta = math.radians(s.plano.grados)
        h, v = 1.0, math.tan(teta)
    hip = math.hypot(h, v)
    m, (se, co), (se2, co2) = s.magnitud, (math.sin(teta), math.cos(teta)), (v / hip, h / hip)

    def partes(se: float, co: float) -> list[float]:           # horizontal, vertical, normal, paralela
        return [m * x for x in {"vertical": (0, 1, co, se), "horizontal": (1, 0, se, co),
                                "normal_al_plano": (se, co, 1, 0), "paralela_al_plano": (co, se, 0, 1)}[s.direccion]]
    uno, dos = partes(se, co), partes(se2, co2)
    return ValorComponentes(
        inclinacion_grados=math.degrees(teta), horizontal=uno[0], vertical=uno[1], normal_al_plano=uno[2], paralela_al_plano=uno[3],
        longitud_inclinada_por_metro_horizontal=hip / h,
        verificacion=nu.comparar("Seno y coseno de la inclinación", "Triángulos semejantes con el triángulo de la pendiente",
                                 [(x - y) / m for x, y in zip(uno, dos)]))
