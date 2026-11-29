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
    "una opción demoler_reconstruir cuesta costo_por_vivienda + costo_escombro_por_vivienda; el motor no estima el escombro",
    "cartera agregada por zona, sin datos de personas (Ley 1581 de 2012)",
]


def advertencias_demolicion(grupos, s: Solucion) -> list[str]:
    """Advertencias de la opción demoler y reconstruir (#390)."""
    adv = []
    sin_escombro = sorted({o.nombre for g in grupos for o in g.opciones
                           if o.tipo == "demoler_reconstruir" and o.costo_escombro_por_vivienda is None})
    if sin_escombro:
        adv.append("Las opciones de demoler y reconstruir " + ", ".join(f"«{n}»" for n in sin_escombro) + " no declaran "
                   "costo_escombro_por_vivienda (demolición, cargue, transporte, disposición y asbesto). Si ese costo ya está "
                   "en costo_por_vivienda, declárelo en 0; si no, la demolición puede parecer más barata de lo que es.")
    # Grupos donde la demolición compite con otra opción y alguna vivienda recibió intervención.
    elegidas: dict[str, set[str]] = {}
    for a in s.asignaciones:
        if a.tipo == "vivienda":
            elegidas.setdefault(a.grupo, set()).add(a.opcion)
    compiten = [g for g in grupos if g.id in elegidas
                and {o.tipo for o in g.opciones} == {"intervencion", "demoler_reconstruir"}]
    demoler = lambda g: {o.nombre for o in g.opciones if o.tipo == "demoler_reconstruir"}
    if compiten and all(elegidas[g.id] <= demoler(g) for g in compiten):
        adv.append("Demoler y reconstruir gana en todos los grupos donde compite con reforzar. Antes de usar el resultado, "
                   "verifique que su costo incluya el escombro y que el riesgo después de reconstruir no esté subestimado; "
                   "un aviso de no ocupar (tarjeta roja) no equivale a demoler.")
    return adv


def resultados_con_contrato(s: Solucion, presupuesto: float, sensib: dict, curva_aproximada: bool = False,
                            extra: list[str] | None = None) -> dict[str, ResultadoMotor]:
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
    adv.extend(extra or [])
    return {
        "asignacion": ResultadoMotor(
            valor=[{"grupo": a.grupo, "zona": a.zona, "opcion": a.opcion, "viviendas": a.viviendas, "costo_cop": a.costo,
                    "riesgo_reducido": a.riesgo_reducido, "riesgo_reducido_por_millon": a.eficiencia, "tipo": a.tipo} for a in s.asignaciones],
            unidad_si="viviendas; pesos (COP); ocupantes-riesgo (adimensional)",
            ecuacion="máx Σ_k y[g,k]·ocup·e_k·r·n + Σ x[g,o,k]·ocup·(r − r_o)·q_k, con e_k = 1 − f_k y q_k = 1 − e_k (q_0 = 1)  "
                     "s.a.  Σ x·costo_o + Σ y·C_k ≤ B;  Σ_o x[g,o,0] + n·Σ_k y[g,k] ≤ n;  Σ_o x[g,o,k] ≤ n·y[g,k];  Σ_k y[g,k] ≤ 1;  "
                     "reducción de cada zona ≥ α·riesgo de la zona;  x entero, y binaria; costo_o incluye el escombro en demoler_reconstruir",
            referencia_normativa=_REF, supuestos=_SUPUESTOS, en_borde_dominio=inestable or not s.exacta, advertencias=adv),
        "resumen": ResultadoMotor(
            valor={"presupuesto_cop": presupuesto, "costo_total_cop": s.costo_total, "presupuesto_sin_usar_cop": presupuesto - s.costo_total,
                   "riesgo_base_total": s.riesgo_base_total, "riesgo_reducido_total": s.riesgo_reducido_total,
                   "fraccion_reducida": s.riesgo_reducido_total / s.riesgo_base_total, "por_zona": s.por_zona},
            unidad_si="pesos (COP); ocupantes-riesgo (adimensional)",
            ecuacion="fracción reducida = riesgo reducido / Σ viviendas·ocup·r_base",
            referencia_normativa=_REF, supuestos=_SUPUESTOS, en_borde_dominio=inestable, advertencias=adv),
    }
