"""Salida con contrato uniforme (`ResultadoMotor`) de motor-priorizacion (#378)."""
from __future__ import annotations

import sys
from pathlib import Path

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402

from .optimizacion import Solucion  # noqa: E402

_REF = ("Sin norma que fije el método. Formulación de mochila entera con opciones excluyentes de la literatura de carteras "
        "de reforzamiento (p. ej. Stanford 1992; MDPI Applied Sciences 11(12):5539, 2021); ver "
        "docs/investigacion/VIVIENDA_PRIORIZACION_2026-11.md")
AVISO_PRIORIZACION = ("Orienta la priorización técnica; no asigna subsidios ni reemplaza la inspección ni el estudio de cada "
                      "vivienda. Ningún resultado indica que una vivienda quede segura o habitable.")
_SUPUESTOS = [
    "el índice de riesgo por vivienda (riesgo_base y riesgo_residual) lo define y lo declara quien usa el motor; el motor no lo calcula",
    "las viviendas de un grupo son intercambiables: el motor dice cuántas intervenir, no cuáles",
    "el riesgo reducido se suma entre grupos (ocupantes × reducción del índice)",
    "una obra de grupo multiplica el riesgo que queda en cada vivienda del grupo por su factor_riesgo (efectos multiplicativos)",
    "cartera agregada por zona, sin datos de personas (Ley 1581 de 2012)",
]


def resultados_con_contrato(s: Solucion, presupuesto: float, sensib: dict, curva_aproximada: bool = False) -> dict[str, ResultadoMotor]:
    inestable = any(e["factible"] and e["coincidencia_asignacion"] is not None and e["coincidencia_asignacion"] < 0.8
                    for e in sensib.values())
    adv = [AVISO_PRIORIZACION]
    if inestable:
        adv.append("La asignación cambia más del 20 % ante una variación del 20 % en costos o efectividad: el orden depende "
                   "de supuestos inciertos; revise los índices de riesgo y los costos antes de usarlo.")
    if not s.exacta:
        adv.append(f"La cartera es grande y el optimizador se detuvo por tiempo: la asignación puede estar hasta "
                   f"{s.brecha:.1%} por debajo del óptimo. Divida la cartera por zonas para obtener el óptimo exacto.")
    if curva_aproximada:
        adv.append("La asignación es óptima, pero la curva de presupuesto y la sensibilidad se calcularon con la heurística "
                   "para acotar el tiempo: sus valores pueden quedar un poco por debajo del óptimo.")
    if s.riesgo_reducido_total == 0:
        adv.append("Con este presupuesto no alcanza para ninguna intervención.")
    return {
        "asignacion": ResultadoMotor(
            valor=[{"grupo": a.grupo, "zona": a.zona, "opcion": a.opcion, "viviendas": a.viviendas, "costo_cop": a.costo,
                    "riesgo_reducido": a.riesgo_reducido, "riesgo_reducido_por_millon": a.eficiencia, "tipo": a.tipo} for a in s.asignaciones],
            unidad_si="viviendas; pesos (COP); ocupantes-riesgo (adimensional)",
            ecuacion="máx Σ x·ocup·(r_base − r_residual) + Σ y·ocup·(1−f)·r_base·n − Σ z·ocup·(1−f)·(r_base − r_residual)  s.a.  Σ x·costo + Σ y·C ≤ B;  z ≥ x − n·(1−y);  Σ_obras y ≤ 1;  Σ_opciones x ≤ viviendas del grupo;  "
                     "reducción de cada zona ≥ α·riesgo de la zona;  x entero",
            referencia_normativa=_REF, supuestos=_SUPUESTOS, en_borde_dominio=inestable or not s.exacta, advertencias=adv),
        "resumen": ResultadoMotor(
            valor={"presupuesto_cop": presupuesto, "costo_total_cop": s.costo_total, "presupuesto_sin_usar_cop": presupuesto - s.costo_total,
                   "riesgo_base_total": s.riesgo_base_total, "riesgo_reducido_total": s.riesgo_reducido_total,
                   "fraccion_reducida": s.riesgo_reducido_total / s.riesgo_base_total, "por_zona": s.por_zona},
            unidad_si="pesos (COP); ocupantes-riesgo (adimensional)",
            ecuacion="fracción reducida = riesgo reducido / Σ viviendas·ocup·r_base",
            referencia_normativa=_REF, supuestos=_SUPUESTOS, en_borde_dominio=inestable, advertencias=adv),
    }
