"""Motor Priorización — capa pública consumida por apps/api/routers/priorizacion.py (#378).

Mismo patrón que motor-vulnerabilidad-vivienda: el wrapper recibe el Request Pydantic y devuelve dict;
un error de dominio se devuelve como {"error": ...} y el router lo convierte en 422.
"""
from __future__ import annotations

import time
from dataclasses import asdict

from .contrato_api import AVISO_PRIORIZACION, advertencias_demolicion, resultados_con_contrato
from .optimizacion import SinSolucion, coincidencia, curva, resolver, sensibilidad
from .schemas import GrupoVivienda, ObraGrupo, OpcionIntervencion, PriorizacionRequest, PriorizacionResponse, SaludPriorizacion

SEGUNDOS_PARA_REPETIR_EXACTO = 1.5

__all__ = ["AVISO_PRIORIZACION", "GrupoVivienda", "ObraGrupo", "OpcionIntervencion", "PriorizacionRequest", "PriorizacionResponse", "SaludPriorizacion", "SinSolucion",
           "coincidencia", "curva", "priorizar", "resolver", "sensibilidad"]


def priorizar(req: PriorizacionRequest) -> dict:
    t0 = time.perf_counter()
    try:
        s = resolver(req.grupos, req.presupuesto, req.reduccion_minima_por_zona)
    except SinSolucion as e:
        return {"error": str(e)}
    # Si la resolución exacta ya fue lenta, la curva y la sensibilidad usan la heurística para acotar el tiempo de respuesta.
    rapido = s.exacta and time.perf_counter() - t0 <= SEGUNDOS_PARA_REPETIR_EXACTO
    sens = sensibilidad(req.grupos, req.presupuesto, req.reduccion_minima_por_zona, s, exacto=rapido)
    return {
        "asignaciones": [asdict(a) for a in s.asignaciones],
        "optimo_exacto": s.exacta,
        "brecha_optimalidad": s.brecha,
        "costo_total": s.costo_total,
        "presupuesto_sin_usar": req.presupuesto - s.costo_total,
        "riesgo_base_total": s.riesgo_base_total,
        "riesgo_reducido_total": s.riesgo_reducido_total,
        "por_zona": s.por_zona,
        "curva_presupuesto": curva(req.grupos, req.presupuesto, req.reduccion_minima_por_zona, req.puntos_curva, exacto=rapido),
        "sensibilidad": sens,
        "aviso_priorizacion": AVISO_PRIORIZACION,
        "resultados": {k: v.model_dump() for k, v in resultados_con_contrato(s, req.presupuesto, sens, curva_aproximada=s.exacta and not rapido,
                                                                     extra=advertencias_demolicion(req.grupos, s)).items()},
        "metodologia": ("Programación lineal entera (scipy.optimize.milp / HiGHS), "
                        + ("con el óptimo demostrado (brecha 0)" if s.exacta else
                           f"sin demostrar el óptimo: heurística de la relajación lineal, con brecha de hasta {s.brecha:.2%}")
                        + ": mochila con opciones excluyentes "
                        "por grupo de viviendas, obras opcionales que cubren todo un grupo (linealizadas), presupuesto y equidad opcional por zona. Las asignaciones se ordenan por "
                        "riesgo reducido por millón de pesos."),
    }
