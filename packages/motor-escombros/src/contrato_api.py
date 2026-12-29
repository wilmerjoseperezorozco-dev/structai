"""Salida con contrato uniforme (`ResultadoMotor`) de motor-escombros (#391)."""
from __future__ import annotations

import sys
from pathlib import Path

_RUTA = str(Path(__file__).resolve().parents[2] / "contrato-motor")
if _RUTA not in sys.path:
    sys.path.insert(0, _RUTA)

from contrato_motor import ResultadoMotor  # noqa: E402
from contrato_motor.procedencia import procedencias  # noqa: E402

from .modelo import Masa, ResultadoEstrategia, _ganadora  # noqa: E402

_REF = ("Res. 0472 de 2017 modificada por la Res. 1257 de 2021 (MinAmbiente), art. 19: metas de aprovechamiento de RCD en peso; "
        "Ley 1968 de 2019 (asbesto). Localización de instalaciones con capacidad (programación entera). Datos y fuentes en "
        "docs/investigacion/ESCOMBROS_E0_DATOS_2026-11.md (#389).")
AVISO_ESCOMBROS = ("Compara estrategias de manejo del escombro; no autoriza ninguna demolición. La decide el comité de "
                   "demoliciones con el ingeniero responsable, y solo después de la búsqueda y rescate. Una tarjeta roja "
                   "significa no ocupar, no demoler.")
_SUPUESTOS = [
    "los coeficientes de generación y composición, y todos los costos, los declara quien usa el motor con su fuente; el motor no trae valores por defecto",
    "distancias en línea recta sobre coordenadas locales (km) multiplicadas por factor_ruta",
    "convencional: todo el escombro mezclado a escombrera, el acero no se vende; mina urbana: demolición selectiva, acero a chatarra y pétreo a planta o escombrera",
    "el fibrocemento de edificaciones anteriores a 2021 (o sin año) se trata como asbesto: va a celda de seguridad y nunca a una planta",
    "aprovechamiento = (agregado producido + acero vendido) / total de RCD generado, en peso y con el asbesto en el divisor: la Res. 0472 (art. 2) cuenta los contaminados con peligrosos como RCD no aprovechables y la meta (art. 19) solo descuenta la excavación",
    "el fibrocemento inventariado es adicional a los coeficientes; en edificaciones desde 2021 va con el resto a escombrera",
    "el transporte del acero y del asbesto no se modela por separado (va en sus precios declarados)",
]


def resultados_con_contrato(masas: list[Masa], conv: ResultadoEstrategia, mina: ResultadoEstrategia, sens: dict,
                            meta: float | None, fuentes: list[str]) -> dict[str, ResultadoMotor]:
    adv = [AVISO_ESCOMBROS]
    ganadores = {e["gana"] for e in sens.values()}
    base = _ganadora(conv, mina)          # #777: la única factible, o None si ninguna lo es; antes caía siempre en «convencional»
    inestable = base is not None and any(g is not None and g != base for g in ganadores)
    if inestable:
        adv.append("La estrategia más barata cambia con una variación del 20 % en la generación de escombro o en el transporte: "
                   "la diferencia está dentro de la incertidumbre de los coeficientes.")
    sin_inventario = [m.id for m in masas if m.sospecha_asbesto and m.asbesto_t == 0]
    if sin_inventario:
        adv.append(f"{len(sin_inventario)} edificaciones anteriores a 2021 (o sin año) no declaran fibrocemento: muestree antes de "
                   "demoler. Ninguna planta debe recibir pétreo de una edificación sin el asbesto retirado y certificado.")
    if base is None:
        adv.append("Ninguna estrategia es factible con estos datos: no hay una más barata.")
    elif not (conv.factible and mina.factible):
        adv.append(f"«{base}» es la única estrategia factible: no hubo comparación de costos.")
    if not conv.factible:
        adv.append("La estrategia convencional no es factible: las escombreras no tienen capacidad para todo el escombro.")
    if not mina.factible:
        adv.append("La mina urbana no es factible con estas capacidades" + (" y la meta exigida." if meta is not None else "."))
    if meta is not None and mina.factible and not mina.cumple_meta and mina.aprovechamiento_sin_asbesto + 1e-9 >= meta:
        adv.append(f"El veredicto de la meta depende del asbesto: sin contarlo el aprovechamiento sería del "
                   f"{mina.aprovechamiento_sin_asbesto:.1%}. Consulte a la autoridad ambiental cómo se cuenta.")
    if meta is not None and mina.factible and not mina.cumple_meta:
        adv.append(f"La mina urbana aprovecha el {mina.aprovechamiento:.1%}, por debajo de la meta del {meta:.1%}.")

    def _est(e: ResultadoEstrategia) -> dict:
        return {"factible": e.factible, "costo_total_cop": e.costo_total, "desglose_cop": e.desglose,
                "aprovechamiento": e.aprovechamiento, "aprovechamiento_sin_asbesto": e.aprovechamiento_sin_asbesto, "cumple_meta": e.cumple_meta, "plantas_abiertas": e.plantas_abiertas}

    return {
        "comparacion": ResultadoMotor(
            valor={"convencional": _est(conv), "mina_urbana": _est(mina), "mas_barata": base},
            unidad_si="pesos (COP); fracción en peso (adimensional)",
            ecuacion="mín Σ_p F_p·y_p + Σ f·(τ·d + c_destino) + Σ g·(τ·d + c_escombrera)  s.a.  Σ_d f[b,d] = M_b;  "
                     "Σ_e g[p,e] = (1 − ρ_p)·Σ_b f[b,p];  Σ_b f[b,p] ≤ K_p·y_p;  Σ llegadas a e ≤ K_e;  "
                     "[Σ ρ_p·f + acero ≥ meta·total];  c_planta = proceso − ρ·valor_agregado;  τ = costo_tkm·factor_ruta",
            referencia_normativa=_REF, supuestos=[*_SUPUESTOS, *fuentes], en_borde_dominio=inestable, advertencias=adv),
        "edificaciones": ResultadoMotor(
            valor=[{"id": m.id, "zona": m.zona, "toneladas": m.toneladas, "volumen_m3": m.volumen_m3, "petreo_t": m.petreo_t,
                    "acero_t": m.acero_t, "resto_t": m.resto_t, "asbesto_t": m.asbesto_t, "sospecha_asbesto": m.sospecha_asbesto}
                   for m in masas],
            unidad_si="toneladas (t); metros cúbicos (m³)",
            ecuacion="M = t_por_m2·área;  pétreo, acero y resto = M·fracción;  fibrocemento = m2·kg_m2/1000: asbesto si año < 2021 o sin año, si no resto",
            referencia_normativa=_REF, supuestos=[*_SUPUESTOS, *fuentes], en_borde_dominio=False, advertencias=adv),
    }
