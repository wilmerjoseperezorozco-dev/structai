"""Salida con contrato uniforme de motor-vulnerabilidad-vivienda (#357).

Se agrega a la respuesta de /vulnerabilidad-vivienda/evaluar como campo `resultados`, sin quitar los campos de siempre.
"""
from __future__ import annotations

import sys
from pathlib import Path

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

from .checklist import ASPECTO_LABEL, ResultadoVulnerabilidad  # noqa: E402

_REF = ("AIS/FOREC (2004), Manual de construcción, evaluación y rehabilitación sismo resistente de viviendas de "
        "mampostería, Cap. II (checklist ponderado); alcance NSR-10 Título E")


def resultados_con_contrato(r: ResultadoVulnerabilidad) -> dict[str, ResultadoMotor]:
    base = ["15 criterios calificados 1 (baja), 2 (media) o 3 (alta) por quien inspecciona",
            "vivienda de mampostería de 1 o 2 pisos (alcance del Título E)",
            "el promedio de cada aspecto se redondea a nivel entero antes de ponderar, como en el ejemplo del manual"]
    adv = ["Evaluación cualitativa por inspección visual: no reemplaza un estudio de vulnerabilidad con análisis "
           "estructural (NSR-10 A.10).",
           "Versión 0 determinística; no es una adaptación de FEMA P-154 (#51)."]
    # La global se redondea a nivel con «mitad hacia arriba»: 1,5 y 2,5 son los quiebres de clase.
    borde = any(abs(r.calificacion_global - q) <= 0.1 + 1e-9 for q in (1.5, 2.5))
    return {
        "calificacion_global": ResultadoMotor(
            valor={"calificacion": r.calificacion_global, "clasificacion": r.clasificacion},
            unidad_si="adimensional (escala 1 a 3)",
            ecuacion="V = Σ peso_aspecto · nivel_aspecto; BAJA < 1,5 ≤ MEDIA < 2,5 ≤ ALTA",
            referencia_normativa=_REF, supuestos=base, en_borde_dominio=borde,
            advertencias=adv + (["La calificación está a 0,1 o menos de un cambio de clase: revise los criterios "
                                 "dudosos."] if borde else [])),
        "aspectos": ResultadoMotor(
            valor=[{"aspecto": a.aspecto, "nombre": ASPECTO_LABEL[a.aspecto], "promedio": a.calificacion_promedio,
                    "nivel": a.calificacion, "peso": a.peso, "ponderada": a.ponderada} for a in r.aspectos],
            unidad_si="adimensional (escala 1 a 3)",
            ecuacion="nivel = redondeo mitad hacia arriba del promedio de los criterios del aspecto",
            referencia_normativa=_REF, supuestos=base, en_borde_dominio=False),
    }
