"""Motor Escombros — capa pública consumida por apps/api/routers/escombros.py (#391).

Mismo patrón que motor-priorizacion: recibe el Request Pydantic y devuelve dict.
"""
from __future__ import annotations

from .contrato_api import AVISO_ESCOMBROS, procedencias, resultados_con_contrato
from .modelo import estimar, resolver_estrategia, sensibilidad, _ganadora
from .schemas import (CoeficienteTipologia, Costos, Edificacion, Escombrera, EscombrosRequest, EscombrosResponse,
                      PlantaCandidata, SaludEscombros)

__all__ = ["AVISO_ESCOMBROS", "CoeficienteTipologia", "Costos", "Edificacion", "Escombrera", "EscombrosRequest",
           "EscombrosResponse", "PlantaCandidata", "SaludEscombros", "calcular_escombros", "estimar", "resolver_estrategia"]


def _estrategia(e) -> dict:
    return {"nombre": e.nombre, "factible": e.factible, "costo_total": e.costo_total, "desglose": e.desglose,
            "aprovechamiento": e.aprovechamiento, "aprovechamiento_sin_asbesto": e.aprovechamiento_sin_asbesto, "cumple_meta": e.cumple_meta, "plantas_abiertas": e.plantas_abiertas,
            "flujos": e.flujos}


def calcular_escombros(req: EscombrosRequest) -> dict:
    masas = estimar(req)
    conv = resolver_estrategia(req, masas, mina=False)
    mina = resolver_estrategia(req, masas, mina=True)
    sens = sensibilidad(req)
    comunes, asbesto = sum(m.petreo_t + m.acero_t + m.resto_t for m in masas), sum(m.asbesto_t for m in masas)
    ahorro = conv.costo_total - mina.costo_total if conv.factible and mina.factible else None
    return {
        "edificaciones": [{"id": m.id, "zona": m.zona, "toneladas": m.toneladas, "volumen_m3": m.volumen_m3, "petreo_t": m.petreo_t,
                           "acero_t": m.acero_t, "resto_t": m.resto_t, "asbesto_t": m.asbesto_t, "sospecha_asbesto": m.sospecha_asbesto}
                          for m in masas],
        "toneladas_totales": comunes, "toneladas_asbesto": asbesto, "toneladas_rcd": comunes + asbesto,
        "convencional": _estrategia(conv),
        "mina_urbana": _estrategia(mina),
        "ahorro_mina_urbana": ahorro,
        "sensibilidad": sens,
        "aviso_escombros": AVISO_ESCOMBROS,
        "resultados": {k: v.model_dump() for k, v in resultados_con_contrato(
            masas, conv, mina, sens, req.meta_aprovechamiento, procedencias(req)).items()},
        "metodologia": ("Estimación por edificación con coeficientes declarados por tipología; localización de plantas de "
                        "trituración con capacidad y asignación de flujos a planta o escombrera por programación entera mixta "
                        "(scipy.optimize.milp / HiGHS), comparada con la estrategia convencional."),
    }
