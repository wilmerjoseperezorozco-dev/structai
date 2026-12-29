"""Salida con contrato uniforme de motor-geometria (#1282)."""
from __future__ import annotations

from . import proporciones, triangulos
from .nucleo import CONDICION_AVISO
from .schemas import (ResultadoAngulo, ResultadoComponentes, ResultadoSemejanza, ResultadoTriangulo, SolicitudAngulo,
                      SolicitudComponentes, SolicitudSemejanza, SolicitudTriangulo)

_REF = "Geometría y trigonometría plana euclidiana; sin norma aplicable (fundamento de los demás motores, épica #1282)"


def angulo_contrato(s: SolicitudAngulo) -> ResultadoAngulo:
    return ResultadoAngulo(
        valor=proporciones.angulo(s), unidad_si="grados, radianes y grados centesimales (gon)",
        ecuacion="360° = 400 gon = 2π rad; azimut = 90° − ángulo desde +x (mód. 360°)", referencia_normativa=_REF,
        supuestos=["El azimut se mide desde el norte en sentido horario; no se corrige la declinación magnética ni la convergencia.",
                   "Los segundos se redondean a la centésima; el valor decimal no se redondea."], en_borde_dominio=False)


def triangulo_contrato(s: SolicitudTriangulo) -> ResultadoTriangulo:
    v, adv = triangulos.resolver(s)
    if v.abstencion:
        adv.append(f"Abstención ({v.abstencion.regla}): {v.abstencion.motivo}")
    if v.n_soluciones == 0:
        adv.append("No existe ningún triángulo con esos datos: el lado a no alcanza a cerrar la figura.")
    if v.n_soluciones == 2:
        adv.append("Hay DOS triángulos distintos con esos datos. El motor no elige: decida con otra medida o con el croquis.")
    mal = v.numero_condicion is None or v.numero_condicion > CONDICION_AVISO
    if mal and v.numero_condicion is not None and not v.abstencion:
        adv.append(f"Problema sensible: un error relativo en los datos se amplifica unas {v.numero_condicion:.0f} veces.")
    return ResultadoTriangulo(
        valor=v, unidad_si="lados en m, ángulos en grados decimales, área en m²",
        ecuacion="a/sen A = b/sen B = c/sen C; a² = b² + c² − 2bc·cos A; A + B + C = 180°", referencia_normativa=_REF,
        supuestos=["Triángulo plano: sin curvatura terrestre ni reducción de distancias a la horizontal.",
                   "El lado a es opuesto al ángulo A, b al B y c al C.",
                   "Cada intervalo es el mínimo y el máximo de esa salida con cada dato en cualquier valor de su incertidumbre, sin relación "
                   "entre ellos. No es una probabilidad."],
        en_borde_dominio=mal, advertencias=adv)


def semejanza_contrato(s: SolicitudSemejanza) -> ResultadoSemejanza:
    v = proporciones.semejanza(s)
    return ResultadoSemejanza(
        valor=v, unidad_si="lados en m; razones adimensionales", ecuacion="a′/a = b′/b = c′/c = k; área′/área = k²",
        referencia_normativa=_REF,
        supuestos=["Quien llama declara que los triángulos son semejantes (dos ángulos iguales): el motor no lo puede comprobar con los datos.",
                   "Los lados se comparan con sus homólogos: a con a′, b con b′ y c con c′."],
        en_borde_dominio=v.abstencion is not None,
        advertencias=[f"Abstención ({v.abstencion.regla}): {v.abstencion.motivo}"] if v.abstencion else [])


def componentes_contrato(s: SolicitudComponentes) -> ResultadoComponentes:
    return ResultadoComponentes(
        valor=proporciones.componentes(s), unidad_si="la misma unidad de la magnitud dada; inclinación en grados",
        ecuacion="Vertical: normal = V·cos θ, paralela = V·sen θ. Normal al plano: horizontal = N·sen θ, vertical = N·cos θ",
        referencia_normativa=_REF,
        supuestos=["Las componentes se dan como magnitudes positivas; el sentido lo pone quien llama según su croquis.",
                   "horizontal y vertical son una descomposición, y normal y paralela son otra de la misma magnitud: no se suman entre sí."],
        en_borde_dominio=False)
