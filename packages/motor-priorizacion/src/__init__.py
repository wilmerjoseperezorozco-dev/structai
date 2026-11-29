"""Motor Priorización — capa pública consumida por apps/api/routers/priorizacion.py (#378).

Mismo patrón que motor-vulnerabilidad-vivienda: el wrapper recibe el Request Pydantic y devuelve dict;
un error de dominio se devuelve como {"error": ...} y el router lo convierte en 422.
"""
from __future__ import annotations

from dataclasses import asdict

from .contrato_api import AVISO_PRIORIZACION, resultados_con_contrato
from .optimizacion import SinSolucion, coincidencia, curva, resolver, sensibilidad
from .schemas import GrupoVivienda, OpcionIntervencion, PriorizacionRequest, PriorizacionResponse, SaludPriorizacion

__all__ = ["AVISO_PRIORIZACION", "GrupoVivienda", "OpcionIntervencion", "PriorizacionRequest", "PriorizacionResponse", "SaludPriorizacion", "SinSolucion",
           "coincidencia", "curva", "priorizar", "resolver", "sensibilidad"]


def priorizar(req: PriorizacionRequest) -> dict:
    try:
        s = resolver(req.grupos, req.presupuesto, req.reduccion_minima_por_zona)
    except SinSolucion as e:
        return {"error": str(e)}
    sens = sensibilidad(req.grupos, req.presupuesto, req.reduccion_minima_por_zona, s)
    return {
        "asignaciones": [asdict(a) for a in s.asignaciones],
        "optimo_exacto": s.exacta,
        "brecha_optimalidad": s.brecha,
        "costo_total": s.costo_total,
        "presupuesto_sin_usar": req.presupuesto - s.costo_total,
        "riesgo_base_total": s.riesgo_base_total,
        "riesgo_reducido_total": s.riesgo_reducido_total,
        "por_zona": s.por_zona,
        "curva_presupuesto": curva(req.grupos, req.presupuesto, req.reduccion_minima_por_zona, req.puntos_curva, exacto=s.exacta),
        "sensibilidad": sens,
        "aviso_priorizacion": AVISO_PRIORIZACION,
        "resultados": {k: v.model_dump() for k, v in resultados_con_contrato(s, req.presupuesto, sens).items()},
        "metodologia": ("Programación lineal entera (scipy.optimize.milp / HiGHS, brecha 0): mochila con opciones excluyentes "
                        "por grupo de viviendas, presupuesto y equidad opcional por zona. Las asignaciones se ordenan por "
                        "riesgo reducido por millón de pesos."),
    }
